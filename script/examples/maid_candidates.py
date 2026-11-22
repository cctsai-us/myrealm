"""《我的女僕》四位候選女僕立繪：透過 gpu_mgmt 呼叫 ComfyUI（Z-Image-Turbo），產完自動傳到 ms:~/Downloads/。

四種畫風各產一組，方便比較：game（日系手遊立繪）、novel（輕小說插畫厚塗）、watercolor（水彩繪本風）、chibi（Q 版）。

在 ai-02 上執行：
    conda activate gpu_mgmt
    python maid_candidates.py                  # 全部：4 位 × 4 畫風 × 2 張 + 合照 4 畫風 × 2 張，共 40 張
    python maid_candidates.py 3                # 只產候選人三（4 畫風）
    python maid_candidates.py lineup           # 只產四人合照（4 畫風）
    python maid_candidates.py all novel        # 全部，但只用輕小說畫風
"""
import sys, time, httpx
from pathlib import Path

API = "http://127.0.0.1:8620"
H = {"X-Api-Key": Path("~/dev/gpu_mgmt/var/comfyui_client.key").expanduser().read_text().strip()}
VARIATIONS = 2  # 每位候選人、每種畫風產幾張（不同種子）

# 四人共用的協會制服與畫面條件（固定不變，方便之後拆圖層做 Live2D）
UNIFORM = (
    "wearing the same maid association uniform: a dusty mauve grayish-purple dress with knee-length full skirt "
    "over a layered white petticoat, elbow-length puff sleeves with white lace cuffs tied with pink satin ribbon bows, "
    "white blouse collar with a large black bow at the neck, a wide white layered lace capelet collar edged with pink ribbon "
    "and tied in front with a pink bow, bodice front panel with two vertical rows of small pearl buttons and white lace trim, "
    "sheer white striped apron with lace edging and a white waistband, skirt hem with a black band and pink-and-white lace trim, "
    "white lace headdress, black shoes"
)
STYLES = {
    "game": "Japanese mobile game character art, 2D anime style, clean crisp lineart, cel shading, vivid colors, high detail",
    "novel": "Japanese light novel illustration, painterly thick coating (atsunuri), rich lighting and soft shadows, delicate detailed rendering",
    "watercolor": "soft watercolor picture-book illustration, gentle pastel colors, light pencil lines, warm and cozy mood",
    "chibi": "chibi super-deformed anime style, big head small body (2-head proportion), cute simple shapes, flat colors",
}
POSE = (
    "full body standing pose, front view, arms relaxed at her sides not covering the body, "
    "eyes clearly visible, hair not covering the face, plain light gray background, no text, no watermark"
)

CANDIDATES = {
    1: ("cand1_satsuki",
        "an adult woman in her mid 20s, tall and long-limbed, sharp almond-shaped eyes, calm composed expression, "
        "long straight black hair, quiet and dignified presence"),
    2: ("cand2_irene",
        "an adult woman in her mid 20s, average height with a full, curvy, well-proportioned figure, "
        "round gentle face, soft drooping eyes, warm kind smile, curly golden blonde hair pinned up in an elegant bun"),
    3: ("cand3_rin",
        "an adult woman aged 20, petite and slim, youthful round face, big bright eyes, wide cheerful grin, "
        "short brown hair in two small low twin tails, energetic pose with one hand on hip"),
    4: ("cand4_shiori",
        "an adult woman in her mid 20s, slightly tall and slender, sharp facial features, thin rectangular glasses, "
        "cool intelligent expression, short silver bob haircut"),
}

LINEUP = (
    "four adult maids standing side by side in a row in the grand hall of an old Victorian mansion, "
    "all wearing the identical maid association uniform (dusty mauve dress with puff sleeves, large black neck bow, white lace capelet with pink ribbon, pearl buttons, sheer white lace apron, black-banded lace hem), "
    "clearly different heights and builds. From left: a tall long-limbed woman with long straight black hair and calm face; "
    "an average-height curvy woman with golden blonde hair in a bun and a warm smile; "
    "a petite slim adult woman with short brown twin tails and a cheerful grin; "
    "a slender woman with short silver bob hair and glasses and a cool expression. "
    "A portrait of a person seen from behind hangs on the wall. Soft morning light, no text"
)


def workflow(prompt: str, prefix: str, seed: int, w: int = 960, h: int = 1280) -> dict:
    """howto 第 5 節的 Z-Image-Turbo 流程圖（8 步，可商用）。"""
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
        "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}},
        "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
        "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
        "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0],
              "latent_image": ["7", 0], "seed": seed, "steps": 8, "cfg": 1.0,
              "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
        "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
        "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": prefix}},
    }


def submit(prompt: str, prefix: str, seed: int, w: int = 960, h: int = 1280) -> str:
    r = httpx.post(f"{API}/jobs", params={"send_to": "ms"}, headers=H, timeout=30,
                   json={"kind": "comfyui_image", "input": {"workflow": workflow(prompt, prefix, seed, w, h)}})
    r.raise_for_status()
    return r.json()["id"]


def wait(jid: str) -> dict:
    while True:
        j = httpx.get(f"{API}/jobs/{jid}", params={"wait": 30}, headers=H, timeout=60).json()
        if j["status"] in ("done", "failed"):
            return j


def main() -> None:
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    styles = {sys.argv[2]: STYLES[sys.argv[2]]} if len(sys.argv) > 2 else STYLES
    jobs = []  # (標籤, 工作 id)
    for si, (sname, style) in enumerate(styles.items()):
        if arg == "all" or arg.isdigit():
            picks = CANDIDATES if arg == "all" else {int(arg): CANDIDATES[int(arg)]}
            for n, (prefix, look) in picks.items():
                prompt = f"{look}, {UNIFORM}. {style}, {POSE}"
                for v in range(VARIATIONS):
                    seed = 20261122 + n * 100 + v  # 同一位候選人在各畫風用相同種子，方便比較
                    name = f"{prefix}_{sname}_s{seed}"
                    jobs.append((name, submit(prompt, name, seed)))
        if arg in ("all", "lineup"):
            for v in range(VARIATIONS):
                seed = 20261122 + 900 + v
                name = f"lineup_{sname}_s{seed}"
                jobs.append((name, submit(f"{LINEUP}. {style}", name, seed, w=1536, h=1024)))

    print(f"已送出 {len(jobs)} 個工作")
    t0 = time.time()
    for label, jid in jobs:
        j = wait(jid)
        out = j.get("output") or {}
        sent = out.get("sent") or {}
        files = [f["filename"] for f in out.get("files", [])]
        print(f"{label:40s} {j['status']:6s} {files} sent_ok={sent.get('ok')} {j.get('error') or ''}")
    print(f"完成，共 {time.time() - t0:.0f} 秒。圖片在 ms 的 ~/Downloads/")

if __name__ == "__main__":
    main()
