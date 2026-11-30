"""3D model by id (owner 11-29): backend/data/global/models3d.json -> the file under ASSET_ROOT, sha256 checked; a mismatch
or a missing file stops with an error (never a silent fallback). No rig_prep paths anywhere else.
  python3 script/models3d.py <id>            -> prints the path, e.g. base_female, mask_male_lv3
  python3 script/models3d.py --list [kind]   -> every id (kind: base / mask)
  from models3d import path; path("base_female")"""
import hashlib, json, os, sys                                        # checksum, list, ASSET_ROOT, args
from pathlib import Path                                             # files

ROOT = Path(__file__).resolve().parents[1]                           # repo root
LIST = ROOT / "backend/data/global/models3d.json"                    # the model list (in git; the glb files are not)
ASSETS = Path(os.getenv("ASSET_ROOT") or "/media/cctsai/ai-data-02/cctsai/myrealm/assets")   # same default as controller/asset.py


def models(kind: str | None = None) -> list[dict]:                  # every entry, or one kind
    return [m for m in json.loads(LIST.read_text(encoding="utf-8")) if kind is None or m["kind"] == kind]


def path(mid: str) -> str:                                           # id -> checked file path
    m = next((x for x in models() if x["id"] == mid), None)          # the entry
    if m is None:
        sys.exit(f"models3d: no id {mid}")
    p = ASSETS / m["path"]                                           # under ASSET_ROOT
    if not p.is_file():
        sys.exit(f"models3d: file missing for {mid}: {p}")
    h = hashlib.sha256(p.read_bytes()).hexdigest()                   # the file decides
    if h != m["sha256"]:
        sys.exit(f"models3d: sha256 mismatch for {mid}")
    return str(p)                                                    # safe to use


if __name__ == "__main__":
    if sys.argv[1] == "--list":                                      # ids, one per line
        print("\n".join(m["id"] for m in models(sys.argv[2] if len(sys.argv) > 2 else None)))
    else:
        print(path(sys.argv[1]))                                     # one path
