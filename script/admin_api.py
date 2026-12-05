"""script/admin.sh from Python (owner 12-05): METHOD PATH [body] -> the JSON answer; any non-200 stops the script.
Shared by the 商業區 import tools."""
import json, subprocess, sys, tempfile                               # admin.sh, a temp body file
from pathlib import Path                                             # repo root

ROOT = Path(__file__).resolve().parent.parent


def api(method: str, path: str, body=None) -> dict:
    args = [str(ROOT / "script" / "admin.sh"), method, path]
    if body is not None:                                             # the body goes in a file (never in argv)
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False); json.dump(body, f, ensure_ascii=False); f.close(); args.append("@" + f.name)
    out = subprocess.run(args, check=True, capture_output=True, text=True).stdout
    text, _, code = out.rpartition("\nHTTP ")
    if not code.strip().startswith("200"): sys.exit(f"{method} {path}: HTTP {code.strip()} {text[:300]}")
    return json.loads(text)
