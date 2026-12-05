"""E2E (owner 12-05): the admin player page's 女僕履歷 through the real dev domain — read only. Every admin write the page
might send is aborted. Checks: every maid the API lists is a row with the same level and four stats; clicking a maid
loads her history (rows = API rows); the kind filter lists every kind. Screenshots to <dir>.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/qt/bin/python -I script/e2e/maid_log_page.py <dir> <player_id>"""
import os                                                            # settings from env_run
import sys                                                           # argv, exit code

import httpx                                                         # read-back through the dev domain
from playwright.sync_api import sync_playwright                      # headless Chromium

HOST = "https://mymaid-admin-dev1.yoii.ai"                           # the dev admin domain (never localhost)
API = HOST + "/api/v1/admin"                                         # same-origin admin API behind Access
H = {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"], "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}
OUT, PID = sys.argv[1], sys.argv[2]                                  # screenshots, the player shown
STATS = ("strength", "intelligence", "endurance", "stamina")
results: list[tuple[bool, str]] = []


def check(ok: bool, what: str) -> None:
    results.append((bool(ok), what)); print(("通過 " if ok else "失敗 ") + what, flush=True)


c = httpx.Client(base_url=API, headers=H, timeout=30)
maids = c.get(f"/players/{PID}/maids").json()                        # what the DB holds
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1600, "height": 1100})
    blocked: list[str] = []

    def route(rt):                                                   # token only to the admin host; no admin writes at all
        rq = rt.request
        if rq.url.startswith(HOST) and "/api/" in rq.url and rq.method not in ("GET", "HEAD", "OPTIONS"):
            blocked.append(f"{rq.method} {rq.url}"); return rt.abort()
        rt.continue_(headers={**rq.headers, **H}) if rq.url.startswith(HOST) else rt.continue_()
    ctx.route("**/*", route)
    pg = ctx.new_page()
    errs: list[str] = []
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    pg.goto(f"{HOST}/zh-TW/players/{PID}", wait_until="networkidle")
    box = pg.locator("div.rounded.border", has=pg.locator("h2", has_text="女僕履歷"))
    box.wait_for()
    rows = box.locator("table").first.locator("tbody tr")
    check(rows.count() == len(maids), f"女僕列表 {rows.count()} 列 = API {len(maids)} 位")
    for i, m in enumerate(maids):
        cells = rows.nth(i).locator("td").all_inner_texts()
        want = [str(m["now"]["level"])] + [str(m["now"][s]) if m["now"][s] is not None else "—" for s in STATS]
        check(cells[1:6] == want and m["maid_id"] in cells[0], f"{m['name'].get('zh_tw')}：等級與四項屬性 {want}")
    pg.screenshot(path=f"{OUT}/maid_log_01_list.png", full_page=True)
    for i, m in enumerate(maids[:2]):                                # click: her history
        rows.nth(i).click(); pg.wait_for_timeout(1500)
        api_rows = c.get(f"/players/{PID}/maids/{m['maid_id']}/log", params={"limit": 50}).json()["rows"]
        shown = box.locator("table").nth(1).locator("tbody tr").count() if box.locator("table").count() > 1 else 0
        check(shown == len(api_rows), f"點 {m['name'].get('zh_tw')}：履歷 {shown} 筆 = API {len(api_rows)} 筆")
        pg.screenshot(path=f"{OUT}/maid_log_0{i + 2}_{m['maid_id']}.png", full_page=True)
    opts = box.locator("select option").all_inner_texts()
    check(len(opts) == 15, f"事件篩選有「全部」+ 14 種：{'、'.join(o.split('（')[0] for o in opts)}")
    check(not errs, f"瀏覽器沒有錯誤（{errs[:2]}）"); check(not blocked, f"頁面沒有送出任何寫入（{blocked[:2]}）")
    b.close()
bad = [w for ok, w in results if not ok]
print(f"{len(results) - len(bad)}/{len(results)} 通過"); sys.exit(1 if bad else 0)
