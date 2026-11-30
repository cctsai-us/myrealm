"""Pose probe on era pictures (owner 11-27 'fix that pose problem', doc/pose_report.md). Everything comes from the
pictures' own ComfyUI metadata + pose_edit_probe.json; nothing is registered, nothing written to the DB.
  a: her 2.5D picture -> Qwen-Image-Edit new pose -> cut-out only (as the rift mask exception, no 2.5D pass)
  b: her raw picture's own graph + seed with the pose words -> her 2.5D picture's own pass graph + seed
python script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/examples/era_pose_probe.py <a|b> <raw png> <2.5D png> <pose key>"""
import base64, json, random, sys                                     # images, graphs, edit seed, args
from pathlib import Path                                             # files

from PIL import Image                                                # metadata, light-grey backing

ROOT = Path(__file__).resolve().parents[2]                           # repo root
sys.path.insert(0, str(ROOT / "backend"))                            # reuse the worker
from provider import gpu_mgmt                                        # noqa: E402  the only way to the GPUs
from worker import render                                            # noqa: E402  outfit_graph(), WAIT_S

TPL = json.loads((ROOT / "backend/data/templates/render/pose_edit_probe.json").read_text(encoding="utf-8"))   # pose texts
OUT = Path("/media/cctsai/ai-data-02/cctsai/myrealm_probes/pose_era")   # big disk, own folder
WAY, RAW, P25, KEY = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]   # way, raw, 2.5D, pose key
POSE = TPL["poses"][KEY]                                             # the pose words
G25 = json.loads(Image.open(P25).info["prompt"])                     # the exact 2.5D pass that made her picture
NAME = f"{P25.stem}_{KEY}_{WAY}"                                     # new name, never over a source
REF = Path(sys.argv[5]) if len(sys.argv) > 5 else None              # pose reference picture (AnyPose), optional


def b64(p: Path) -> str:                                             # a file for gpu_mgmt
    return base64.b64encode(p.read_bytes()).decode()                 # base64 text


def put_pose(g: dict) -> None:                                       # put the pose words in a graph's prompt (node 5)
    sw, t = TPL["swap"], g["5"]["inputs"]["text"]                    # replace her "standing, front view": one pose only, no clash
    if sw["from"] not in t:                                          # never guess
        sys.exit(f"prompt has no '{sw['from']}'")                    # stop
    g["5"]["inputs"]["text"] = t.replace(sw["from"], sw["to"].format(pose=POSE), 1)   # pose words in


def skeleton(ref: Path) -> Path:                                     # the reference's DWPose skeleton: no hair, face or clothes to copy
    sk = OUT / f"skeleton_{ref.stem}.png"                            # one per reference
    if sk.exists():                                                  # made before
        return sk                                                    # reuse
    bp = json.loads((render.TEMPLATES / "battle_pose.json").read_text(encoding="utf-8"))["graph"]["13"]["inputs"]   # existing skeleton settings
    g = {"12": {"class_type": "LoadImage", "inputs": {"image": ref.name}},   # the reference picture
         "13": {"class_type": "AnimaPoseControl", "inputs": {**bp, "image": ["12", 0]}},   # DWPose skeleton
         "18": {"class_type": "SaveImage", "inputs": {"images": ["13", 0], "filename_prefix": f"skeleton_{ref.stem}"}}}   # save it
    out = gpu_mgmt.run("comfyui_anima", {"workflow": g, "images": {ref.name: b64(ref)}}, render.WAIT_S, gpu_id="ai-02/3")   # pose nodes: ai-02/2|3 only
    sk.write_bytes(gpu_mgmt.fetch(out["files"][0]["url"]))           # saved
    return sk                                                        # the skeleton picture


def way_a() -> bytes:                                                # edit her 2.5D picture, cut-out only
    im = Image.open(P25).convert("RGBA")                             # transparent 2.5D picture
    bg = Image.new("RGBA", im.size, (230, 230, 232, 255))            # light grey, as era_rift_mask.py
    sc = TPL["edit_scale"]                                           # shrink her so tall maids keep head room after the edit
    sm = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)   # same scale for every maid
    bg.alpha_composite(sm, ((im.width - sm.width) // 2, im.height - sm.height - (im.height - sm.height) // 5))   # centered, most free space on top
    flat = OUT / f"_in_{NAME}.png"                                   # edit input, one per job (parallel runs never share it)
    bg.convert("RGB").save(flat)                                     # saved
    ap = TPL["anypose"] if REF else None                             # pose copied from image 2
    g = render.outfit_graph({"prompt": ap["prompt"] if ap else TPL["edit"].format(pose=POSE)}, flat.name, REF.name if ap else None)   # pose only; looks and clothes come from her picture
    if ap: g["1"]["inputs"]["unet_name"] = ap["unet"]                # AnyPose merged edit model
    g["8"]["inputs"]["seed"] = random.randint(1, 2**31 - 1)          # KSampler seed (template has a placeholder)
    for n, src in (("31", "5"), ("32", "6")):                        # positive, negative conditioning
        g[n] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": [src, 0], "reference_latents_method": "index_timestep_zero"}}   # 2511 ref method (model file lacks the flag)
    g["8"]["inputs"]["positive"], g["8"]["inputs"]["negative"] = ["31", 0], ["32", 0]   # sampler uses the fixed conditioning
    g["30"] = {"class_type": G25["30"]["class_type"], "inputs": {**G25["30"]["inputs"], "image": ["9", 0]}}   # her RMBG
    g["10"]["inputs"]["images"], g["10"]["inputs"]["filename_prefix"] = ["30", 0], NAME   # save the cut-out
    imgs = {flat.name: b64(flat), **({REF.name: b64(REF)} if ap else {})}   # her picture (+ the pose reference)
    out = gpu_mgmt.run("comfyui_edit", {"workflow": g, "images": imgs}, render.WAIT_S, gpu_id=ap["gpu_id"] if ap else "ai-02/0")
    return gpu_mgmt.fetch(out["files"][0]["url"])                    # plain edits card -> the picture


def way_b() -> bytes:                                                # regenerate with her own graph + seed
    g = json.loads(Image.open(RAW).info["prompt"])                   # her raw picture's graph (seed inside)
    put_pose(g)                                                      # + pose words
    g["10"]["inputs"]["filename_prefix"] = NAME + "_raw"             # output name
    out = gpu_mgmt.run("comfyui_anima", {"workflow": g, "images": {}}, render.WAIT_S, gpu_id="ai-02/2")   # Anima card
    raw = gpu_mgmt.fetch(out["files"][0]["url"])                     # new raw picture
    (OUT / f"{NAME}_raw.png").write_bytes(raw)                       # keep every step
    s = json.loads(json.dumps(G25))                                  # her 2.5D pass (copy)
    put_pose(s)                                                      # same pose words
    src = f"{NAME}_raw.png"                                          # input name
    s["20"]["inputs"]["image"], s["10"]["inputs"]["filename_prefix"] = src, NAME   # new raw in, name out
    out = gpu_mgmt.run("comfyui_anima", {"workflow": s, "images": {src: base64.b64encode(raw).decode()}},
                       render.WAIT_S, gpu_id="ai-02/2")              # same card, same seed as her picture
    return gpu_mgmt.fetch(out["files"][0]["url"])                    # the 2.5D picture


def pass_25d(png: bytes) -> bytes:                                   # her own 2.5D pass (graph + seed from her picture)
    s = json.loads(json.dumps(G25))                                  # copy
    put_pose(s)                                                      # + pose words
    src = f"{NAME}_edit.png"                                         # input name
    s["20"]["inputs"]["image"], s["10"]["inputs"]["filename_prefix"] = src, NAME   # edit in, name out
    hk = TPL["head_keep"]                                            # keep the edit's head (hair, headwear, face)
    s["40"] = {"class_type": hk["class_type"], "inputs": {**hk["inputs"], "images": ["20", 0]}}   # mask = all but the head (inverted)
    s["41"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["40", 1]}}   # repaint only outside the head
    s["8"]["inputs"]["latent_image"] = ["41", 0]                     # sampler uses the masked latent
    out = gpu_mgmt.run("comfyui_anima", {"workflow": s, "images": {src: base64.b64encode(png).decode()}},
                       render.WAIT_S, gpu_id="ai-02/3")   # Anima + FaceSegment model: ai-02 only; ai-02/2 runs FLUX for myrealm_01 (0050tech 11-27)
    return gpu_mgmt.fetch(out["files"][0]["url"])                    # 2.5D cut-out


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)                           # output folder
    if WAY == "ap25":                                                # AnyPose copies the skeleton, not the reference person
        REF = skeleton(REF)                                          # image 2 = skeleton
    if WAY in ("a25", "ap25"):                                       # pose edit (ap25: from the reference picture), then her own 2.5D pass
        edit = way_a(); (OUT / f"{NAME}_edit.png").write_bytes(edit); png = pass_25d(edit)   # keep both steps
    else:                                                            # a or b as before
        png = way_a() if WAY == "a" else way_b()
    (OUT / f"{NAME}.png").write_bytes(png)                           # saved
    print(OUT / f"{NAME}.png", flush=True)                           # path only
