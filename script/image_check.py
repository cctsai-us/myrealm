"""建議移除 (owner 12-03): the reviewer's tool, admin API only (run through script/env_run.py; prints exception types only).
  todo N                          pictures not looked at yet, one JSON line each (asset_id, path, variant, figure_code, status)
  record <asset_id> ok            passes every rule in setting image_check_rules
  record <asset_id> flag <reason> suggest removing; reason = the broken rule"""
import json, os, sys

import httpx

API = os.getenv("MYREALM_API_URL", "http://127.0.0.1:4800").rstrip("/") + "/api/v1/admin"   # this project's API
H = {"X-Admin-Key": os.environ["ADMIN_KEY"]}                         # from envs/.env.dev via env_run, never argv


def main(a: list[str]) -> None:
    try:
        if len(a) == 2 and a[0] == "todo":
            r = httpx.get(f"{API}/image-checks/todo", params={"limit": int(a[1])}, headers=H, timeout=60)
            r.raise_for_status()
            for x in r.json():
                print(json.dumps(x, ensure_ascii=False))             # one picture per line
        elif len(a) >= 3 and a[0] == "record" and a[2] in ("ok", "flag"):
            r = httpx.post(f"{API}/image-checks", headers=H, timeout=60,
                           json={"asset_id": a[1], "result": a[2], "reason": " ".join(a[3:]) or None})
            r.raise_for_status()
            print(r.json()["result"])                                # ok / flag
        else:
            print(__doc__)
    except Exception as e:                                           # no secrets in output
        print("error", type(e).__name__)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
