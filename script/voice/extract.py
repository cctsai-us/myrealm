"""Pick ~10 clean clips of one candidate's voice from her downloaded interviews, for the owner to listen to.

CUDA_VISIBLE_DEVICES='' python -I script/voice/extract.py <name> [--clips 10]
  in:  /media/cctsai/ai-data-02/cctsai/tts_data/candidates/<name>/*.wav  (first file = the one she talks most in)
  out: .../candidates/<name>/clips/<name>_NN.wav (vocals only), then scp to ms:~/Downloads/voice_<name>/
CPU only (GPU work must go through gpu_mgmt). HF_TOKEN is read from envs/.env.dev by this script, never printed."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import torch

ROOT = Path("/media/cctsai/ai-data-02/cctsai/tts_data/candidates")
ENV = Path(__file__).resolve().parents[2] / "envs/.env.dev"
MAX_S = 1200                     # diarize only the first 20 min of each file (enough for 10 clips, keeps CPU time down)
MIN_LEN, MAX_LEN = 5.0, 12.0     # clip length in seconds
MIN_SIM = 0.5                    # cosine similarity to her reference voice for a speaker to count as her


def token() -> str:
    for line in ENV.read_text().splitlines():
        if line.startswith("HF_TOKEN="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("HF_TOKEN missing in envs/.env.dev")


def ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def cos(a: np.ndarray, b: np.ndarray) -> float:
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--clips", type=int, default=10)
    a = ap.parse_args()
    assert not torch.cuda.is_available(), "run with CUDA_VISIBLE_DEVICES=''"
    torch.set_num_threads(16)
    from pyannote.audio import Pipeline
    try:
        pipe = Pipeline.from_pretrained("pyannote/speaker-diarization-community-1", token=token())
    except Exception as e:  # noqa: BLE001 - never echo anything that may hold the token
        raise SystemExit(f"pipeline load failed: {type(e).__name__}")
    src = ROOT / a.name
    files = sorted(src.glob("*.wav"))
    order = {p.stem: i for i, p in enumerate(files)}
    want = [l.split()[1:] for l in (ROOT / "order.txt").read_text().splitlines() if l.split()[:1] == [a.name]]
    if want:                                               # keep the video order from doc/voice_candidates.md
        files = [src / f"{i}.wav" for i in want[0] if (src / f"{i}.wav").exists()]
    ref, cands = None, []                                  # her voice; (score, file, start, end)
    with tempfile.TemporaryDirectory() as tmp:
        for f in files:
            cut = Path(tmp) / f"{f.stem}.wav"
            ff("-i", str(f), "-t", str(MAX_S), "-ac", "1", "-ar", "16000", str(cut))
            out = pipe(str(cut))
            ann = out.exclusive_speaker_diarization          # no overlapping speech
            labels = out.speaker_diarization.labels()
            emb = {l: out.speaker_embeddings[i] for i, l in enumerate(labels)}
            talk = {l: ann.label_duration(l) for l in ann.labels()}
            if not talk:
                continue
            if ref is None:                                  # first file: she is whoever talks most
                her = max(talk, key=talk.get)
                ref = emb[her]
                sim = 1.0
            else:                                            # later files: the speaker closest to her voice
                her = max(talk, key=lambda l: cos(emb[l], ref))
                sim = cos(emb[her], ref)
            print(f"{f.stem}: {len(talk)} speakers, hers {talk[her]:.0f}s, similarity {sim:.2f}", flush=True)
            if sim < MIN_SIM:
                continue
            for seg in ann.label_timeline(her).support(collar=0.3):
                if MIN_LEN <= seg.duration:
                    cands.append((sim, f, seg.start, min(seg.end, seg.start + MAX_LEN)))
        if not cands:
            raise SystemExit("no usable clip")
        by_file: dict = {}                                   # longest segments first, per video
        for c in sorted(cands, key=lambda c: -(c[3] - c[2])):
            by_file.setdefault(c[1], []).append(c)
        pick = []                                            # round-robin over the videos
        while len(pick) < a.clips and any(by_file.values()):
            for lst in by_file.values():
                if lst and len(pick) < a.clips:
                    pick.append(lst.pop(0))
        raw = Path(tmp) / "raw"
        raw.mkdir()
        for n, (_, f, s, e) in enumerate(sorted(pick, key=lambda c: (order.get(c[1].stem, 0), c[2])), 1):
            ff("-ss", f"{s:.2f}", "-to", f"{e:.2f}", "-i", str(f), str(raw / f"{a.name}_{n:02d}.wav"))
        sep = Path(tmp) / "sep"                              # Demucs: drop background music, keep vocals
        subprocess.run([sys.executable, "-m", "demucs", "--two-stems", "vocals", "-n", "htdemucs", "-d", "cpu",
                        "-o", str(sep), *map(str, sorted(raw.glob("*.wav")))], check=True, capture_output=True)
        dst = src / "clips"
        dst.mkdir(exist_ok=True)
        for v in sorted(sep.glob("htdemucs/*/vocals.wav")):
            ff("-i", str(v), "-af", "loudnorm=I=-18:TP=-1.5", "-ar", "44100", str(dst / f"{v.parent.name}.wav"))
    clips = sorted(dst.glob(f"{a.name}_*.wav"))
    subprocess.run(["ssh", "-o", "BatchMode=yes", "ms", f"mkdir -p ~/Downloads/voice_{a.name}"], check=True)
    r = subprocess.run(["scp", "-q", "-o", "BatchMode=yes", *map(str, clips), f"ms:~/Downloads/voice_{a.name}/"])
    print(f"{a.name}: {len(clips)} clips, sent={r.returncode == 0}", flush=True)


if __name__ == "__main__":
    main()
