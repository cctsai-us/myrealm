"""E2E (owner 12-04): 我的莊園 › Metros through the real dev domain — menu item, dropdown (only 選用 metros), every group
opens, every value on the page equals GET /metros/{id}/view, one edit saved and read back, then the old value saved back.
Only PUT /metros/{id}/view of the picked metro goes through; any other write is caught and answered with a fake 200.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/qt/bin/python -I script/e2e/metro_view_page.py <screenshot_dir>"""
import json                                                          # bodies
import os                                                            # settings from env_run
import sys                                                           # argv, exit code

import httpx                                                         # the admin API, to compare against
from playwright.sync_api import sync_playwright                      # headless Chromium

HOST = "https://mymaid-admin-dev1.yoii.ai"                           # the dev admin domain (never localhost)
H = {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"],          # service token: only ever sent to HOST
     "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}
API = httpx.Client(base_url=HOST + "/api/v1/admin", headers={**H, "X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=60)
OUT = sys.argv[1]                                                    # where screenshots go
results: list[tuple[bool, str]] = []                                 # (passed, what)
caught: list[tuple[str, str]] = []                                   # writes stopped in the browser
allow: list[str] = []                                                # the one PUT path let through


def check(ok: bool, what: str) -> None:                              # one verified fact
    results.append((bool(ok), what))
    print(("通過 " if ok else "失敗 ") + what, flush=True)


def route(rt):                                                       # gate EVERY request at the context
    r = rt.request
    if not r.url.startswith(HOST):
        return rt.continue_()
    path = r.url[len(HOST):].split("?")[0]
    if r.method in ("POST", "PUT", "PATCH", "DELETE") and path not in allow:
        caught.append((r.method, path))                              # never reaches the server
        return rt.fulfill(status=200, content_type="application/json", body="{}")
    rt.continue_(headers={**r.headers, **H})                         # token for HOST only


def leaves(v, at="", spec=None):                                     # every leaf value with its path, in the template's key order
    if isinstance(v, dict):
        keys = list(v) if not isinstance(spec, dict) or "<key>" in spec else list(spec)
        for k in keys: yield from leaves(v[k], f"{at}.{k}" if at else k, (spec or {}).get(k) if isinstance(spec, dict) and "<key>" not in spec else (spec or {}).get("<key>") if isinstance(spec, dict) else None)
    elif isinstance(v, list) and v and isinstance(v[0], (dict, list)):
        for i, x in enumerate(v): yield from leaves(x, f"{at}[{i}]", spec[0] if isinstance(spec, list) else None)
    else:
        yield at, v


picked = [m for m in API.get("/metros").json()["metros"] if m.get("picked")]   # what the dropdown must list
mid = picked[0]["id"]                                                # the first picked metro
allow.append(f"/api/v1/admin/metros/{mid}/view")                     # its PUT only
before = API.get(f"/metros/{mid}/view").json()["view"]               # the file's row, through the API

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1500, "height": 1100})
    ctx.route("**/*", route)
    pg = ctx.new_page()
    errs: list[str] = []
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    pg.goto(HOST + "/zh-TW/estates", wait_until="networkidle")
    check(pg.locator("a[href$='/estates/metro-view']").count() > 0, "我的莊園 下有 Metros 選單")
    pg.goto(HOST + "/zh-TW/estates/metro-view", wait_until="networkidle")
    opts = pg.eval_on_selector_all("select option", "o => o.map(x => x.value).filter(Boolean)")
    check(opts == [m["id"] for m in picked], f"下拉只列選用的都市：{opts}")
    pg.select_option("select", mid); pg.wait_for_timeout(2000)
    pg.eval_on_selector_all("details", "d => d.forEach(x => x.open = true)"); pg.wait_for_timeout(500)
    groups = pg.eval_on_selector_all("details > summary", "s => s.map(x => x.innerText)")
    spec = API.get("/schemas/estates/metro_view.json").json()["schema"][0]   # the page follows the template's order
    tops = [k for k in spec if k not in ("id", "metro", "updated_at")]   # its groups
    check(groups == tops, f"{len(tops)} 組都在且能展開：{groups}")
    pg.screenshot(path=f"{OUT}/metro_view_full.png", full_page=True)
    check("81×81" in pg.inner_text("body"), "地形高度只顯示 81×81，不是 6561 個輸入框")
    n_inputs = pg.locator("input").count()
    check(n_inputs < 400, f"輸入框數量 {n_inputs}")
    # every number / colour / checkbox on the page vs the API, in page order = template order
    vals = pg.eval_on_selector_all("details input:not([placeholder])", """i => i.map(x => x.type === 'checkbox' ? x.checked : x.value)""")
    want = [v for k, v in leaves({k: before[k] for k in tops}, "", {k: spec[k] for k in tops})
            if not k.startswith("area.heights") and k != "area.terrain"]
    flat = []                                                        # [a,b] leaves are one box each
    for v in want: flat.extend(v if isinstance(v, list) else [v])
    def same(g, e) -> bool:                                          # one input's value vs the API's
        if isinstance(e, bool) or isinstance(g, bool): return g == e # checkbox
        if e is None: return g == ""                                 # null shows as an empty box
        if isinstance(e, (int, float)): return g != "" and float(g) == float(e)   # numbers: 35 == "35"
        return str(g).lower() == str(e).lower()                      # text, #hex (colour inputs are lower case)
    got, exp = vals, flat
    bad = [(i, g, e) for i, (g, e) in enumerate(zip(got, exp)) if not same(g, e)]
    check(len(got) == len(exp) and not bad, f"頁面 {len(got)} 個值＝API {len(exp)} 個值；不同：{bad[:5]}")
    # one edit: camera.fov +1, save, read back, then the old value back
    fov = pg.locator("details:has(> summary:text-is('camera')) input").first
    old = fov.input_value(); fov.fill(str(float(old) + 1))
    pg.get_by_role("button", name="儲存").click(); pg.wait_for_timeout(2000)
    mid_v = API.get(f"/metros/{mid}/view").json()["view"]
    check(mid_v["camera"]["fov"] == float(old) + 1 and pg.get_by_text("已儲存").count() > 0, f"改 fov {old}→{float(old)+1}，存檔讀回相同")
    fov.fill(old); pg.get_by_role("button", name="儲存").click(); pg.wait_for_timeout(2000)
    after = API.get(f"/metros/{mid}/view").json()["view"]
    check({k: after[k] for k in after if k != "updated_at"} == {k: before[k] for k in before if k != "updated_at"}, "改回原值，其餘欄位都沒變")
    check(not caught, f"沒有其他寫入：{caught}")
    check(not errs, f"沒有 console 錯誤：{errs[:3]}")
    b.close()

ok = all(r for r, _ in results)
print(f"{'全部通過' if ok else '有失敗'}：{sum(r for r, _ in results)}/{len(results)}")
sys.exit(0 if ok else 1)
