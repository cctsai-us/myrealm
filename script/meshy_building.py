#!/usr/bin/env python3
"""Meshy custom building (owner 12-05, doc/glb_building_guide.md), three steps:
  make  <prompt file>                         myrealm env + env_run (MESHY_API_KEY): text-to-3d (one call, textured),
                                              poll, download glb + thumbnail to ASSET_ROOT/meshy/models/<task>/
  fit   <raw glb> <out glb> <commerce> <n> [--turn deg]
                                              mask3d env: turn so the front faces +Z, uniform scale so the width is
                                              n squares (plot_w_m × n − gap_m, owner 12-05; depth free), foot centre at the
                                              origin; size -> <out>.json; renders front/back/left/right
  place <glb> <commerce> <square_id> <n> <building json>
                                              upload to the media pool, POST /commerce/{id}/place (squares decide where and
                                              which way it faces), print the server's facing check
Prints exception types only (CLAUDE.md)."""
import json, math, sys, time                                         # args, polling
from pathlib import Path                                             # files

ROOT = Path(__file__).resolve().parent.parent
ASSETS = Path("/media/cctsai/ai-data-02/cctsai/myrealm/assets")      # ASSET_ROOT default (controller/asset.py), big disk


def make(prompt_file: str) -> None:
    sys.path.insert(0, str(ROOT / "backend"))
    from provider import meshy                                       # the Meshy client (key from the environment)
    body = {"prompt": Path(prompt_file).read_text().strip(), "ai_model": "latest", "should_texture": True,
            "texture_model": "meshy-7", "target_formats": ["glb"]}   # docs v2: one call = mesh + texture
    tid = meshy.create_text_to_3d(body); print("task", tid, flush=True)
    while True:
        t = meshy.task(tid); s = t.get("status")
        print("status", s, t.get("progress"), flush=True)
        if s == "SUCCEEDED": break
        if s in ("FAILED", "CANCELED", "EXPIRED"): sys.exit(f"meshy {s}: {(t.get('task_error') or {}).get('message', '')[:200]}")
        time.sleep(15)
    out = t.get("output") or t; d = ASSETS / "meshy" / "models" / tid; d.mkdir(parents=True, exist_ok=True)   # the meshy folder's layout
    (d / "model.glb").write_bytes(meshy.download(out["model_urls"]["glb"]))
    if out.get("thumbnail_url"): (d / "thumbnail.png").write_bytes(meshy.download(out["thumbnail_url"]))
    (d / "task.json").write_text(json.dumps({k: v for k, v in t.items() if k != "output"}, ensure_ascii=False))
    print("saved", d, "credits", t.get("consumed_credits"))


def fit(raw: str, out: str, commerce: str, n: int, turn: float) -> None:
    import numpy as np, trimesh                                      # mask3d env
    s = trimesh.load(raw, force="scene")
    s.apply_transform(trimesh.transformations.rotation_matrix(math.radians(turn), [0, 1, 0]))   # front -> +Z
    sys.path.insert(0, str(ROOT / "script")); from admin_api import api
    c = api("GET", f"/commerce/{commerce}")["commerce"]; W = c["plot_w_m"] * n - c["gap_m"]   # the width n squares give
    lo, hi = s.bounds; size = hi - lo
    k = W / size[0]                                                  # uniform: the width is exactly W, depth follows
    s.apply_transform(trimesh.transformations.scale_matrix(k))
    lo, hi = s.bounds; s.apply_translation([-(lo[0] + hi[0]) / 2, -lo[1], -(lo[2] + hi[2]) / 2])   # foot centre at the origin
    s.export(out); lo, hi = s.bounds; size = hi - lo
    print("size m", [round(float(x), 2) for x in size], "floors", round(float(size[1]) / 3.75, 2))
    Path(out).with_suffix(".json").write_text(json.dumps({"w_m": round(float(size[0]), 3), "d_m": round(float(size[2]), 3), "h_m": round(float(size[1]), 3)}))
    import os; os.environ.setdefault("PYOPENGL_PLATFORM", "osmesa"); import pyrender; from PIL import Image   # 4 views
    sc = pyrender.Scene.from_trimesh_scene(s, ambient_light=[0.45, 0.45, 0.45]); r = pyrender.OffscreenRenderer(640, 640); ims = []
    c = (hi + lo) / 2; dist = float(max(size)) * 2.2
    for name, ang in (("front", 0), ("right", 90), ("back", 180), ("left", 270)):
        a = math.radians(ang); eye = c + np.array([math.sin(a) * dist, dist * 0.35, math.cos(a) * dist])
        f = c - eye; f /= np.linalg.norm(f); rgt = np.cross(f, [0, 1, 0]); rgt /= np.linalg.norm(rgt); up = np.cross(rgt, f)
        M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = rgt, up, -f, eye
        cam = sc.add(pyrender.PerspectiveCamera(yfov=math.radians(35)), pose=M); lt = sc.add(pyrender.DirectionalLight(intensity=3.5), pose=M)
        col, _ = r.render(sc); ims.append(Image.fromarray(col)); sc.remove_node(cam); sc.remove_node(lt)
    sheet = Image.new("RGB", (1280, 1280), "white"); [sheet.paste(im, ((i % 2) * 640, (i // 2) * 640)) for i, im in enumerate(ims)]
    sheet.save(out.replace(".glb", "_views.png")); print("views", out.replace(".glb", "_views.png"), "(front, right / back, left)")


def place(glb: str, commerce: str, square_id: str, n: int, bjson: str) -> None:
    import base64; sys.path.insert(0, str(ROOT / "script")); from admin_api import api
    size = json.loads(Path(glb).with_suffix(".json").read_text())   # from fit: the model's real depth
    a = api("POST", "/assets/upload", {"kind": "media", "filename": Path(glb).name, "data_b64": base64.b64encode(Path(glb).read_bytes()).decode()})
    body = {**json.loads(Path(bjson).read_text()), "model": a["id"], "square_id": square_id, "n": n, "d_m": size["d_m"]}
    r = api("POST", f"/commerce/{commerce}/place", body); b = r["building"]   # read back inside the server's answer
    print("asset", a["id"], "building", b["id"], "address", b["address"], "w_m", b["w_m"], "glb w_m", size["w_m"], "rot", b["rot_deg"], "check", r["check"])

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "make": make(a[1])
    elif a[0] == "fit": fit(a[1], a[2], a[3], int(a[4]), float(a[6]) if len(a) > 6 and a[5] == "--turn" else 0.0)
    elif a[0] == "place": place(a[1], a[2], a[3], int(a[4]), a[5])
