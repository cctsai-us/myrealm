"""Team picture probe (owner 11-27 'a generic script to take any 4 maids'): 4 maid 2.5D pictures (with their ComfyUI
metadata) -> each posed by its slot in pose_edit_probe.json "team" (era_pose_probe.py a25: pose edit + her own 2.5D
pass) -> team_compose.py. Nothing registered, nothing written to the DB.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/examples/team_probe.py <out.png> <m1.png> <m2.png> <m3.png> <m4.png>"""
import concurrent.futures as cf, json, os, subprocess, sys      # parallel, layout, cwd, child runs, args
from pathlib import Path                                         # files

ROOT = Path(__file__).resolve().parents[2]                       # repo root
os.chdir(ROOT)                                                   # team_compose reads its layout by a repo path
sys.path.insert(0, str(ROOT / "script" / "examples"))            # reuse the compose step
import team_compose                                              # noqa: E402  main(out, files)

TEAM = json.loads((ROOT / "backend/data/templates/render/pose_edit_probe.json").read_text(encoding="utf-8"))["team"]   # layout
SLOTS = TEAM["slots"]                                            # the 4 slots
PROBE = str(ROOT / "script/examples/era_pose_probe.py")          # pose edit + 2.5D pass


def has_back_word(png: str) -> bool:                             # e.g. a hat: she goes to the back row
    from PIL import Image                                        # her picture's own prompt (metadata)
    t = json.loads(Image.open(png).info["prompt"])["5"]["inputs"]["text"]   # her 2.5D prompt
    return any(w in t for w in TEAM["back_words"])               # words from the layout data


def arrange(maids: list[str]) -> list[str]:                      # maids in slot order
    back = [m for m in maids if has_back_word(m)]                # hat wearers
    rest = [m for m in maids if m not in back]                   # everyone else, given order
    order = {n: back.pop(0) for n in TEAM["back_slots"] if back} # back slots first
    left = back + rest                                           # extra hat wearers, then the rest
    return [order.get(s["slot"]) or left.pop(0) for s in SLOTS]  # fill the other slots


def one(slot: dict, png: str) -> str:                            # one maid in her slot's pose -> her new picture path
    r = subprocess.run([sys.executable, PROBE, "a25", png, png, slot["pose"]], capture_output=True, text=True)   # env from env_run
    if r.returncode:                                             # stop on any failure, never guess
        sys.exit(f"slot {slot['slot']} failed: {r.stderr.strip().splitlines()[-1:]}")   # last error line only
    return r.stdout.strip().splitlines()[-1]                     # era_pose_probe prints the path last


def blend(team_png: str, maid_png: str, out: str) -> None:       # Meshy plan B step 3: whole picture, low denoise (owner 11-28)
    import base64, io                                            # image transport
    from PIL import Image                                        # pictures + metadata
    sys.path.insert(0, str(ROOT / "backend"))
    from provider import gpu_mgmt                                # the only way to the GPUs
    b = TEAM["blend"]                                            # prompt + denoise (data)
    g = json.loads(Image.open(maid_png).info["prompt"])          # our 2.5D graph (Anima + mymaid25d), from her picture
    g["5"]["inputs"]["text"], g["8"]["inputs"]["denoise"] = b["prompt"], b["denoise"]   # team words, light pass
    g["20"]["inputs"]["image"], g["10"]["inputs"]["filename_prefix"] = "team_in.png", "team_blend"
    t = Image.open(team_png).convert("RGBA")                     # the stacked team (transparent)
    rgb = Image.alpha_composite(Image.new("RGBA", t.size, "white"), t).convert("RGB")   # on white for the model
    buf = io.BytesIO(); rgb.save(buf, "PNG")
    o = gpu_mgmt.run("comfyui_anima", {"workflow": g, "images": {"team_in.png": base64.b64encode(buf.getvalue()).decode()}},
                     1800, gpu_id="ai-02/3")                     # Anima card (RMBG at the end keeps it transparent)
    Path(out).write_bytes(gpu_mgmt.fetch(o["files"][0]["url"])); print(out, flush=True)


if __name__ == "__main__" and sys.argv[1] == "--blend":          # --blend <team.png> <a maid picture with our 2.5D graph> <out.png>
    blend(sys.argv[2], sys.argv[3], sys.argv[4]); sys.exit(0)
if __name__ == "__main__":
    out, maids = sys.argv[1], arrange(sys.argv[2:6])             # output, 4 pictures in slot order (hats to the back)
    with cf.ThreadPoolExecutor(max_workers=4) as ex:             # 4 at once (gpu_mgmt queues them)
        files = list(ex.map(one, SLOTS, maids))                  # posed pictures, slot order
    team_compose.main(out, files)                                # stack by the layout
