"""The test browser (owner 12-03): a real Chrome on the test screen (:99, seen at mymaid-e2e-dev1.yoii.ai) signed in
as a tester with a tester login code, on the real dev game. --manual: open the game and leave it to the owner;
--flow NAME: run that flow (flows.py), a screenshot + PASS/FAIL per step, saved under E2E_DIR/<time>-<flow>/.
Run through script/e2e/run.sh (settings from envs/.env.dev via env_run; secrets never printed)."""
import argparse                                                      # --tester, --manual / --flow, --slow
import base64                                                        # pictures inside report.html
import html                                                          # report.html
import io                                                            # framed screenshots in memory
import json                                                          # result.json
import subprocess                                                    # the report to the Mac
import os                                                            # settings from the env, DISPLAY
import sys                                                           # exit codes
import time                                                          # step timings, run folder name
from pathlib import Path                                             # the run folder

import httpx                                                         # admin API (tester tick, login code)
from PIL import Image, ImageDraw                                     # the red frame on a FAIL's box
from playwright.sync_api import sync_playwright                      # the browser

import flows                                                         # the flows: name -> function(run)

GAME = "https://mymaid-dev1.yoii.ai/zh-TW/app/index.html"            # the real dev game (never localhost)
ADMIN = "https://mymaid-admin-dev1.yoii.ai/api/v1/admin"             # the real dev admin API
E2E_DIR = Path("/media/cctsai/ai-data-02/cctsai/myrealm/e2e")       # owner 12-03: runs live here (19 TB disk)
PHONE = {"width": 430, "height": 932}                                # the game's phone size


class Run:
    """What a flow uses: the page, the tester's player API, check() and shot(); the results go to result.json."""

    def __init__(self, page, code: str, folder: Path | None, slow: int):
        self.page, self.code, self.folder, self.slow = page, code, folder, slow   # folder None = manual (no files)
        self.steps: list[dict] = []                                  # one row per check
        self.vars: dict = {}                                         # what read / capture steps got (the script's paths)
        self.errors: list[dict] = []                                 # owner 12-03: everything that went wrong (errors.jsonl)
        self.quiet = False                                           # sim: no step screenshots, no prints (errors still kept)
        self.t0 = time.time()                                        # the run's start

    def api(self, path: str) -> dict:
        """GET a player API as the tester (the same server the page talks to): the numbers to check against."""
        r = httpx.get(f"https://mymaid-dev1.yoii.ai/api/v1/player{path}", headers={**cf(), "Authorization": f"Bearer {self.code}"}, timeout=30)
        r.raise_for_status()                                         # a failed read fails the step
        return r.json()

    def admin_api(self, path: str) -> dict:
        """GET an admin API (settings, paytable …): what the game is set to, to check against."""
        r = admin().get(path)
        r.raise_for_status()
        return r.json()

    def error(self, kind: str, detail: str, frame: list | None = None) -> None:
        """Owner 12-03: one thing that went wrong (page error, console error, HTTP 4xx/5xx, failed request, FAIL,
        a tap that changed nothing, a stuck screen), with a screenshot; written to errors.jsonl at once."""
        try:
            shot = self.shot(f"err_{kind}", frame, force=True)       # the page as it was
        except Exception:
            shot = None                                              # the page itself is gone
        row = {"at": int(time.time() * 1000), "kind": kind, "detail": detail[:500], "shot": shot}
        self.errors.append(row)
        if self.folder:
            with (self.folder / "errors.jsonl").open("a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def action(self, name: str, secs: float) -> None:
        """Sim: one action done; her balances after it, from the server (actions.jsonl = the economy data)."""
        row = {"at": int(time.time() * 1000), "action": name, "secs": secs, "balances": self.api("/slot")["balances"]}
        with (self.folder / "actions.jsonl").open("a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def shot(self, name: str, frame: list | None = None, force: bool = False) -> str | None:
        """A screenshot of the page now, numbered in the run folder; frame [x, y, w, h]: that box in red."""
        if not self.folder or (self.quiet and not force):
            return None
        f = self.folder / f"{len(self.steps) + len(self.errors) + 1:04d}_{name.replace('/', '_')}.png"   # 01_tap home.spin_button.png …
        im = Image.open(io.BytesIO(self.page.screenshot())).convert("RGB")
        if frame:                                                    # a FAIL: frame the box it is about
            x, y, w, h = frame
            ImageDraw.Draw(im).rectangle([x, y, x + w, y + h], outline=(255, 0, 0), width=4)
        im.save(f)
        return f.name

    def check(self, name: str, ok: bool, detail: str = "", frame: list | None = None) -> bool:
        """One step's result: printed at once (the owner watches), kept for result.json and report.html."""
        row = {"step": name, "ok": bool(ok), "detail": detail, "at_s": round(time.time() - self.t0, 1), "shot": self.shot(name, frame)}
        if not ok:
            self.error("fail", f"{name}：{detail}", frame)           # a FAIL is an error too
        if self.quiet:
            return bool(ok)                                          # sim: only errors are kept
        self.steps.append(row)
        print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail else ""), flush=True)
        self.page.wait_for_timeout(self.slow)                        # --slow: time to watch each step
        return bool(ok)


def cf() -> dict:
    """Cloudflare Access service token headers (dev domains); values from the env, never printed."""
    return {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"], "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}


def admin() -> httpx.Client:
    """The admin API on the dev domain, with the admin key (from the env)."""
    return httpx.Client(base_url=ADMIN, headers={**cf(), "X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=60)


def tester_code(tail: str) -> str:
    """The tester whose id ends with `tail`: ticked again (指定結果 counts from spin 1 again), then a login code."""
    a = admin()
    ps = [p for p in a.get("/players", params={"limit": 200}).json()["players"] if p["id"].endswith(tail)]
    if len(ps) != 1:
        sys.exit(f"找不到唯一一位 id 結尾是 {tail} 的玩家（找到 {len(ps)} 位）")
    pid = ps[0]["id"]
    a.put(f"/players/{pid}/tester", json={"on": True}).raise_for_status()   # 測試員 from now (spin count restarts)
    r = a.post(f"/players/{pid}/tester-login")                        # 404 = TESTER_LOGIN not on; 409 = not a tester
    r.raise_for_status()
    return r.json()["code"]


def open_game(p, code: str, run_ref: list, headless: bool):
    """A browser signed in as the tester `code` on the dev game, every error going to run_ref[0].error()."""
    b = p.chromium.launch(headless=headless, args=[] if headless else ["--window-position=0,0", f"--window-size={PHONE['width'] + 30},{PHONE['height'] + 120}"])
    c = b.new_context(viewport=PHONE, is_mobile=True, has_touch=True, extra_http_headers=cf())   # a phone, past Cloudflare Access
    c.route("**/liff/edge/**", lambda r: r.fulfill(status=200, content_type="application/javascript", body=""))   # the real LIFF SDK would replace the test sign-in
    c.add_init_script("window.liff = { init: async () => {}, isLoggedIn: () => true, login: () => {}, isInClient: () => true, "
                      f"getIDToken: () => {json.dumps(code)} }};")   # the game signs in with the tester code (no LINE)
    page = c.new_page()
    err = lambda k, d: run_ref[0].error(k, d) if run_ref and run_ref[0] else None   # before Run exists: nothing to record
    page.on("pageerror", lambda e: err("page_error", str(e)))                        # an uncaught JS error
    page.on("console", lambda m: err("console", m.text) if m.type == "error" else None)   # console.error
    page.on("response", lambda r: err("http", f"{r.status} {r.request.method} {r.url}") if r.status >= 400 else None)   # 4xx / 5xx
    page.on("requestfailed", lambda r: err("request_failed", f"{r.method} {r.url} {r.failure}"))   # never answered
    page.goto(GAME, wait_until="domcontentloaded")                   # the real dev game
    return b, page


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tester", required=True, help="the tester player's id (its last 6 characters are enough)")
    m = ap.add_mutually_exclusive_group(required=True)
    m.add_argument("--manual", action="store_true", help="open the game and leave it to you")
    m.add_argument("--flow", choices=flows.names(), help="run this flow (script/e2e/flows/<name>.json)")
    ap.add_argument("--slow", type=int, default=800, help="ms to wait after each step (to watch)")
    a = ap.parse_args()
    code = tester_code(a.tester)                                     # a fresh tester login code
    folder = None
    if a.flow:
        folder = E2E_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}-{a.flow}"   # e.g. 20261203-221500-sortie
        folder.mkdir(parents=True)                                   # parents: the e2e folder itself on the first run
    os.environ.setdefault("DISPLAY", ":99")                          # the test screen (myrealm-e2e-display)
    with sync_playwright() as p:
        ref: list = [None]                                           # the Run, once there is one (errors go to it)
        b, page = open_game(p, code, ref, headless=False)            # on the test screen
        if a.manual:
            print("測試瀏覽器已開好，請到 https://mymaid-e2e-dev1.yoii.ai 操作；關掉視窗或按 Ctrl-C 結束", flush=True)
            page.wait_for_event("close", timeout=0)                  # until the owner closes it
            return 0
        run = Run(page, code, folder, a.slow)
        ref[0] = run                                                 # from now on errors are recorded
        try:
            flows.run_flow(run, a.flow)                              # the script's steps
        except Exception as e:                                       # the runner itself broke: recorded as a FAIL
            run.check("error", False, type(e).__name__ + ": " + str(e)[:200])
        b.close()
    ok = all(s["ok"] for s in run.steps)
    (folder / "result.json").write_text(json.dumps({"flow": a.flow, "tester": a.tester, "ok": ok, "steps": run.steps}, ensure_ascii=False, indent=1))
    rep = report(folder, a.flow, run.steps, ok, run.errors)          # one page, pictures inside
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes", str(rep), f"ms:~/Downloads/e2e_{folder.name}.html"], check=False)   # to the owner's Mac
    print(("全部通過" if ok else "有失敗") + f"：{folder}（報告已送到 Mac：~/Downloads/e2e_{folder.name}.html）", flush=True)
    return 0 if ok else 1


ISSUES = Path(__file__).parent / "issues.json"                         # owner 12-03: what each problem is (category, severity …)
CAT = {"bug": "程式錯誤", "missing_feature": "缺少功能", "": "未分類"}   # the report's words for issues.json categories
SEV = {"critical": "嚴重", "high": "高", "medium": "中", "low": "低", "": ""}


def classify(e: dict) -> dict:
    """The first issues.json rule matching this error (kind + regex on its detail); {} = unclassified."""
    import re                                                        # here: only the report needs it
    rules = json.loads(ISSUES.read_text(encoding="utf-8"))["rules"] if ISSUES.exists() else []
    return next((r for r in rules if r["kind"] == e["kind"] and re.search(r["detail"], e["detail"])), {})


def issues(errors: list[dict]) -> list[dict]:
    """The run's problems, each once (owner 12-03): grouped by issues.json rule (else kind + detail), with how often,
    which players, the first one's screenshot, and the rule's category / severity / reason / suggestion (4 languages).
    Bugs first, by severity, then by how often."""
    groups: dict[tuple, list] = {}                                   # the same problem once
    for e in errors:
        r = classify(e)
        groups.setdefault((r.get("id") or e["kind"], "" if r else e["detail"][:120]), []).append((e, r))
    order = {"bug": 0, "missing_feature": 1, "": 2}                  # bugs, missing features, unclassified
    rank = {"critical": 0, "high": 1, "medium": 2, "low": 3, "": 4}
    out = [{"id": r.get("id", ""), "kind": e["kind"], "detail": e["detail"], "count": len(v),
            "players": sorted({x[0].get("player", "") for x in v} - {""}), "shot": e.get("shot"),
            "category": r.get("category", ""), "severity": r.get("severity", ""),
            "reason": r.get("reason") or {}, "suggestion": r.get("suggestion") or {}}
           for v in groups.values() for e, r in [v[0]]]
    return sorted(out, key=lambda i: (order[i["category"]], rank[i["severity"]], -i["count"]))


def sim_gather(folder: Path) -> tuple[list[dict], list[dict]]:
    """A sim run's errors (each with its player and screenshot path) and per player: actions, errors, last balances."""
    errors, players = [], []
    for d in sorted(x for x in folder.iterdir() if x.is_dir()):     # one folder per player
        es = [e | {"shot": f"{d.name}/{e['shot']}" if e["shot"] else None, "player": d.name}
              for e in map(json.loads, (d / "errors.jsonl").read_text().splitlines())] if (d / "errors.jsonl").exists() else []
        acts = [json.loads(l) for l in (d / "actions.jsonl").read_text().splitlines()] if (d / "actions.jsonl").exists() else []
        errors += es
        players.append({"name": d.name, "actions": len(acts), "errors": len(es), "balances": acts[-1]["balances"] if acts else {}})
    return errors, players


def report(folder: Path, flow: str, steps: list[dict], ok: bool, errors: list[dict] | None = None,
           players: list[dict] | None = None, minutes: float | None = None) -> Path:
    """report.json (the admin 測試報告 tab reads it) and report.html (one file for the Mac, pictures inside), same data
    (owner 12-03): the problems, a screenshot in the first column (box in red), what it is in the second; then the
    players (sim) and the steps (flow runs)."""
    data = {"run": folder.name, "flow": flow, "ok": ok, "minutes": minutes, "issues": issues(errors or []),
            "errors": len(errors or []), "players": players or [], "steps": steps}
    (folder / "report.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    def img(n):                                                      # a screenshot, embedded (one file to send)
        return f'<img src="data:image/png;base64,{base64.b64encode((folder / n).read_bytes()).decode()}" width="320">' if n and (folder / n).exists() else ""
    def info(i):                                                     # the second column
        lines = [("問題", i["kind"]), ("內容", i["detail"]), ("次數", f'{i["count"]} 次'), ("玩家", "、".join(i["players"])),
                 ("分類", CAT[i["category"]]), ("嚴重程度", SEV[i["severity"]]),
                 ("原因", i["reason"].get("zh_tw", "")), ("建議", i["suggestion"].get("zh_tw", ""))]
        return "".join(f"<div><b>{k}</b>：{html.escape(str(t))}</div>" for k, t in lines if t)
    probs = "".join(f'<tr><td>{img(i["shot"])}</td><td>{info(i)}</td></tr>' for i in data["issues"])
    who = "".join(f'<tr><td>{html.escape(x["name"])}</td><td>{x["actions"]}</td><td>{x["errors"]}</td><td>{html.escape(json.dumps(x["balances"], ensure_ascii=False))}</td></tr>'
                  for x in data["players"])
    st = "".join(f'<tr><td>{img(s["shot"]) if not s["ok"] else ""}</td><td><b class="{"ok" if s["ok"] else "bad"}">{"PASS" if s["ok"] else "FAIL"}</b> '
                 f'{html.escape(s["step"])}<div>{html.escape(s["detail"])}</div><div>{s["at_s"]} 秒</div></td></tr>' for s in sorted(steps, key=lambda s: s["ok"]))
    body = (f'<h2>問題（{len(data["issues"])} 種，共 {data["errors"]} 次）</h2><table>{probs}</table>' if errors else "<h2>沒有問題</h2>") \
        + (f'<h2>模擬玩家（{len(data["players"])} 位，{minutes} 分鐘）</h2><table><tr><td>玩家</td><td>動作數</td><td>錯誤數</td><td>最後餘額</td></tr>{who}</table>' if players else "") \
        + (f'<h2>步驟</h2><table>{st}</table>' if steps else "")
    f = folder / "report.html"
    f.write_text(f'<!DOCTYPE html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(flow)} {folder.name}</title>'
                 '<style>body{font-family:sans-serif;margin:16px}table{border-collapse:collapse;width:100%}td{border-bottom:1px solid #ddd;padding:8px;vertical-align:top}'
                 'td:first-child{width:330px}td div{margin:2px 0}.bad{color:#c00}.ok{color:#080}</style>'
                 f'<h1>{html.escape(flow)}：{"全部通過" if ok else "有問題"}（{html.escape(folder.name)}）</h1>{body}', encoding="utf-8")
    return f


def rebuild(folder: Path) -> Path:
    """report.json + report.html again from a run's saved files (runs made before report.json, or after issues.json changed)."""
    if (folder / "result.json").exists():                            # a flow run
        r = json.loads((folder / "result.json").read_text())
        es = [json.loads(l) for l in (folder / "errors.jsonl").read_text().splitlines()] if (folder / "errors.jsonl").exists() else []
        return report(folder, r["flow"], r["steps"], r["ok"], es)
    errors, players = sim_gather(folder)                             # a sim run (minutes were not saved before)
    old = json.loads((folder / "report.json").read_text()) if (folder / "report.json").exists() else {}
    return report(folder, "sim", [], not errors, errors, players, old.get("minutes"))


if __name__ == "__main__":
    if sys.argv[1:2] == ["rebuild"]:                                 # run.sh rebuild <run folder name> ...: reports again
        for n in sys.argv[2:]:
            print(rebuild(E2E_DIR / n), flush=True)
        sys.exit(0)
    sys.exit(main())
