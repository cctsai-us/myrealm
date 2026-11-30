"""3D base body renders for every maid picture (owner 11-29: "every pic must use 3d", only the male/female base bodies).
The glb comes from data/global/models3d.json by id and must match its sha256, else ValueError (the job fails with the
reason). Renders are cached at ASSET_ROOT/models3d/renders/<id>/<animation>_<frame>_<yaw>_<w>x<h>_rgba.png + .json (the
body3d record written into every picture's .json). Rendering = script/rift_3d_render.py through gpu_mgmt pyscript blender."""
import hashlib                                                       # sha256 of the glb
import json                                                          # list, records
import os                                                            # ASSET_ROOT
from pathlib import Path                                             # files

from provider import gpu_mgmt                                        # the only way to the GPUs

ROOT = Path(__file__).resolve().parents[2]                           # repo root
LIST = ROOT / "backend/data/global/models3d.json"                    # every 3D model (id, path, sha256)
RENDER_SRC = ROOT / "script/rift_3d_render.py"                       # Blender render script (in the repo)
ASSETS = Path(os.getenv("ASSET_ROOT") or "/media/cctsai/ai-data-02/cctsai/myrealm/assets")   # same default as controller/asset.py
WAIT_S = float(os.getenv("RENDER_WAIT_S", "1800"))                   # a render may queue behind other projects


def _entry(model_id: str) -> dict:                                   # the models3d.json entry
    m = next((x for x in json.loads(LIST.read_text(encoding="utf-8")) if x["id"] == model_id), None)
    if m is None:
        raise ValueError(f"body3d: not in models3d.json: {model_id}")
    return m


def render(model_id: str, animation: str, frame: str, body_yaw: float, width: int, height: int) -> dict:
    """The base body in one pose and angle; cached. Returns the body3d record (id, sha256, pose, camera, render file)."""
    m = _entry(model_id)                                             # must be a known model
    glb = ASSETS / m["path"]
    if not glb.is_file() or hashlib.sha256(glb.read_bytes()).hexdigest() != m["sha256"]:   # never render an unknown body
        raise ValueError(f"body3d: file missing or sha256 mismatch: {model_id}")
    d = ASSETS / "models3d" / "renders" / model_id
    d.mkdir(parents=True, exist_ok=True)
    stem = f"{animation}_{frame}_{body_yaw:g}_{width}x{height}"      # e.g. FightIdle_Armature_1_35_832x1216
    png, rec = d / f"{stem}_rgba.png", d / f"{stem}.json"
    if png.is_file() and rec.is_file():                              # cached render of this exact model
        r = json.loads(rec.read_text(encoding="utf-8"))
        if r.get("sha256") == m["sha256"]:
            return r
    run = ASSETS / "models3d" / "rift_3d_render.py"                   # gpu_mgmt runs scripts only under the big disk
    if not run.is_file() or run.read_bytes() != RENDER_SRC.read_bytes():   # keep the copy the same as the repo
        run.write_bytes(RENDER_SRC.read_bytes())
    o = gpu_mgmt.run("pyscript", {"script": str(run), "blender": True, "out_dir": str(d),
                     "args": [str(glb), str(d), stem, animation, str(frame), str(width), str(height), "0", "0", "0", str(body_yaw)]},
                     WAIT_S, gpu_id="ai-02/3")                       # Blender on the image card
    if not png.is_file():                                            # the render must exist
        raise RuntimeError(f"body3d: no render for {model_id} {stem}")
    r = {"id": model_id, "sha256": m["sha256"], "animation": animation, "frame": str(frame), "body_yaw": body_yaw,
         "camera": {"width": width, "height": height, "framing": "rift_3d_render.py bounding box, front"},
         "render": {"gpu_job_id": o.get("job_id"), "file": str(png)}}  # the body3d record
    rec.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    from controller.asset import to_s3                               # owner rule: every asset local + S3 (11-29)
    for f in d.glob(f"{stem}*"):                                     # the render, its depth / skeleton and the record
        if f.is_file() and f.suffix in (".png", ".json"):
            to_s3(f)
    return r
