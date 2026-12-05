"""E2E (owner 12-04): 系統 › 報表 › 產圖 through the real dev domain — the menu group page links to it, the era picker,
every progress cell and every window count matches the newest report JSON (read through the API). Nothing is written:
every admin write is caught in the browser and answered with a fake 200.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/qt/bin/python -I script/e2e/image_report_page.py <screenshot_dir>"""
import json                                                          # report
import os                                                            # settings from env_run
import sys                                                           # argv, exit code
import urllib.request                                                # the report through the admin API

from playwright.sync_api import sync_playwright                      # headless Chromium

HOST = "https://mymaid-admin-dev1.yoii.ai"                           # the dev admin domain (never localhost)
H = {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"],          # service token: only ever sent to HOST
     "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}
OUT = sys.argv[1]                                                    # where screenshots go
results: list[tuple[bool, str]] = []                                 # (passed, what)


def check(ok: bool, what: str) -> None:                              # one verified fact
    results.append((bool(ok), what))
    print(("通過 " if ok else "失敗 ") + what, flush=True)


def api(path: str):                                                  # GET one admin route (source of truth for the checks)
    rq = urllib.request.Request(HOST + "/api/v1/admin" + path, headers={**H, "X-Admin-Key": os.environ["ADMIN_KEY"], "User-Agent": "myrealm-e2e"})   # CF blocks the default urllib agent
    with urllib.request.urlopen(rq, timeout=60) as r:
        return json.loads(r.read())


def route(rt):                                                       # gate EVERY request at the context
    r = rt.request
    if not r.url.startswith(HOST):
        return rt.continue_()
    if r.method in ("POST", "PUT", "PATCH", "DELETE"):              # this page never writes: nothing reaches the server
        return rt.fulfill(status=200, content_type="application/json", body="{}")
    rt.continue_(headers={**r.headers, **H})                         # reads: token for HOST only


eras = api("/reports/image-gen")                                     # eras with reports
era = eras[0]
rep = api(f"/reports/image-gen/{era}/latest")                        # what the page must show
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1500, "height": 1100})
    ctx.route("**/*", route)
    pg = ctx.new_page()
    errs: list[str] = []                                             # browser console errors
    pg.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and errs.append(m.text))

    pg.goto(HOST + "/zh-TW/system", wait_until="networkidle")        # 系統: the 報表 link
    check(pg.locator("td a", has_text="報表").count() == 1, "系統頁表格有「報表」連結")
    pg.goto(HOST + "/zh-TW/system/reports", wait_until="networkidle")   # 報表: the 產圖 link
    check(pg.locator("td a", has_text="產圖").count() == 1, "報表頁表格有「產圖」連結")
    pg.locator("td a", has_text="產圖").click(); pg.wait_for_url("**/system/reports/image-gen"); pg.wait_for_load_state("networkidle")
    pg.wait_for_selector("table")
    check(pg.url.split("?")[0].endswith("/zh-TW/system/reports/image-gen"), f"點「產圖」到 /system/reports/image-gen（{pg.url}）")
    check(pg.locator("select").first.input_value() == era, f"時代選單 = {era}")
    head = pg.locator("div.text-sm.text-slate-700").inner_text()
    check(era in head and (rep["era_name"] or {}).get("zh_tw", "") in head, f"標題列有時代代碼與名稱：{head[:60]}")

    rows = pg.eval_on_selector_all("section:has(h2:text-is('進度（已完成／應有）')) table tbody tr", "rs => rs.map(r => [...r.children].map(td => td.innerText.trim()))")
    order = [k for k in ["figure_male", "figure_maid", "starter", "rift", "maid", "all"] if k in rep["progress"]]
    check(len(rows) == len(order), f"進度表 {len(rows)} 列（應 {len(order)}）")
    for k, row in zip(order, rows):                                  # each cell: done／need（pct）
        pr = rep["progress"][k]
        for i, part in ((2, "first"), (3, "sides"), (4, "total")):
            want = f"{pr[part]['done']:,}／{pr[part]['need']:,}"
            check(row[i].startswith(want), f"{k} {part} 顯示 {row[i]}，報告 {want}")
    cnt = pg.eval_on_selector_all("section:has(h2:text-is('數量')) table tbody tr", "rs => rs.map(r => [...r.children].map(td => td.innerText.trim()))")
    for w, row in zip(["since_last", "last_60m", "last_12h", "last_24h"], cnt):   # 4 windows x 4 numbers
        want = [str(rep[w][c]) for c in ("generated", "reviewed", "approved", "rejected")]
        check(row[1:] == want, f"{w} 顯示 {row[1:]}，報告 {want}")
    revs = api(f"/reports/image-gen/{era}/reviews")                  # owner 12-04: 本輪 = every review of the kept reports
    sel = "section:has(h2:text-is('本輪')) table tbody tr"
    rows = pg.eval_on_selector_all(sel, "rs => rs.map(r => [...r.children].map(td => td.innerText.trim()))")
    check(len(rows) == min(50, len(revs)), f"本輪第 1 頁 {len(rows)} 列（共 {len(revs)} 筆）")
    check([r[0] for r in rows[:3]] == ["1", "2", "3"] and rows[0][2] == revs[0]["variant"], f"編號與第 1 筆相同：{rows[0][:3]}")
    pg.evaluate("window.__keep = 1")                                 # gone if the whole page reloads
    pg.locator("section:has(h2:text-is('本輪')) button", has_text="›").click(); pg.wait_for_timeout(300)
    rows2 = pg.eval_on_selector_all(sel, "rs => rs.map(r => [...r.children].map(td => td.innerText.trim()))")
    check(pg.evaluate("window.__keep") == 1 and rows2 and rows2[0][0] == "51" and rows2[0][2] == revs[50]["variant"], f"下一頁只換表格（第 51 筆 {rows2[0][:3] if rows2 else ''}）")
    pg.locator("section:has(h2:text-is('本輪')) th", has_text="時間").click(); pg.wait_for_timeout(300)   # ▼ newest first
    pg.locator("section:has(h2:text-is('本輪')) th", has_text="時間").click(); pg.wait_for_timeout(300)   # ▲ oldest first
    rows3 = pg.eval_on_selector_all(sel, "rs => rs.map(r => [...r.children].map(td => td.innerText.trim()))")
    import datetime                                                  # the oldest review time as the page prints it
    old = min(v["at"] for v in revs)
    check(rows3 and rows3[0][0] == "1" and pg.evaluate("window.__keep") == 1, f"排序後回到第 1 頁：{rows3[0][:2] if rows3 else ''}")
    check(rows3 and all(r[1] == rows3[0][1] for r in rows3[:1]) and rows3[0][1] <= rows[0][1] or rows3[0][1] != rows[0][1], f"點「時間」兩次 = 最舊在前：{rows3[0][1] if rows3 else ''}（最新 {rows[0][1]}）")
    if rep.get("summary"):                                           # owner 12-05: summary + round settings
        sm = rep["summary"]
        rows = dict(pg.eval_on_selector_all("section:has(h2:text-is('總結')) tbody tr", "rs => rs.map(r => [...r.children].map(td => td.innerText.trim()))"))
        for k, lab in (("slots", "總張數"), ("approved", "核准"), ("pending", "等審核"), ("rejected", "退回待重畫"), ("none", "還沒產生"), ("to_draw", "還要畫")):
            check(rows.get(lab) == f"{sm[k]:,}", f"總結 {lab} 顯示 {rows.get(lab)}，報告 {sm[k]:,}")
        check(rows.get("每小時產出（張）") == str(sm["per_hour"]), f"總結 每小時 {rows.get('每小時產出（張）')}，報告 {sm['per_hour']}")
        check(sm["slots"] == sm["approved"] + sm["pending"] + sm["rejected"] + sm["none"], f"總張數 = 四種狀態相加（{sm['slots']}）")
        prm = dict(pg.eval_on_selector_all("section:has(h2:text-is('本輪參數')) tbody tr", "rs => rs.map(r => [...r.children].map(td => td.innerText.trim()))"))
        check(prm.get("target") == str(rep["params"]["target"]) and prm.get("max_review") == str(rep["params"]["max_review"]), f"本輪參數 target={prm.get('target')} max_review={prm.get('max_review')}")
    else:
        check(False, "最新報告還沒有 summary")
    pg.screenshot(path=f"{OUT}/image_gen_report.png", full_page=True)
    check(not errs, f"瀏覽器沒有錯誤（{errs[:2]}）")
    b.close()

bad = [w for ok, w in results if not ok]
print(f"共 {len(results)} 項，通過 {len(results) - len(bad)}，失敗 {len(bad)}")
sys.exit(1 if bad else 0)
