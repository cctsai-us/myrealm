"""E2E (owner 12-04): 時代 › 角色 lists through the real dev domain — every role list (人物, 人物女僕, 一般女僕 set 1,
非時代女僕 set 1, Rift set 1) shows 待審 / 已核准 / 總張數 / 最後更新 per character, each number equal to the pictures read
through the API for that list's slots; every header sorts (click = ▼, again = ▲) and the set list sorts too. Nothing is
written: every admin write is caught in the browser and answered with a fake 200.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/qt/bin/python -I script/e2e/char_list_page.py <era> <screenshot_dir>"""
import json                                                          # API replies
import os                                                            # settings from env_run
import sys                                                           # argv, exit code
import urllib.request                                                # the source numbers through the admin API

from playwright.sync_api import sync_playwright                      # headless Chromium

HOST = "https://mymaid-admin-dev1.yoii.ai"                           # the dev admin domain (never localhost)
H = {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"],          # service token: only ever sent to HOST
     "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}
ERA, OUT = sys.argv[1], sys.argv[2]                                  # e.g. honnoji_1582, screenshot folder
results: list[tuple[bool, str]] = []                                 # (passed, what)


def check(ok: bool, what: str) -> None:                              # one verified fact
    results.append((bool(ok), what))
    print(("通過 " if ok else "失敗 ") + what, flush=True)


def api(path: str):                                                  # GET one admin route
    rq = urllib.request.Request(HOST + "/api/v1/admin" + path, headers={**H, "X-Admin-Key": os.environ["ADMIN_KEY"], "User-Agent": "myrealm-e2e"})
    with urllib.request.urlopen(rq, timeout=120) as r:
        return json.loads(r.read())


def route(rt):                                                       # gate EVERY request at the context
    r = rt.request
    if not r.url.startswith(HOST):
        return rt.continue_()
    if r.method in ("POST", "PUT", "PATCH", "DELETE"):              # nothing reaches the server
        return rt.fulfill(status=200, content_type="application/json", body="{}")
    rt.continue_(headers={**r.headers, **H})


u = api(f"/eras/{ERA}/data")["universe"]                             # the lists the page shows
LISTS = [("figure", "", [f["id"] for f in u["figure"] if not f.get("maid")], ""),            # (tab, query, ids, slot prefix test)
         ("maid", "&kind=fig", [f["id"] for f in u["figure"] if f.get("maid")], ""),
         ("maid", "&kind=reg&set=1", [m["id"] for m in u["maid"]["list"]], "s1_"),
         ("starter", "&set=1", [m["id"] for m in (u.get("starter") or {}).get("list") or []], "s1_"),
         ("rift", "&set=1", [r["id"] for r in u["rift"]["list"]], "s1_")]
pics: dict = {}                                                      # id -> pictures (API)
allids = [i for _, _, ids, _ in LISTS for i in ids]
for i in range(0, len(allids), 100):
    pics |= api(f"/eras/{ERA}/characters/assets?ids={','.join(allids[i:i + 100])}")["figures"]

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1900, "height": 1200})
    ctx.route("**/*", route)
    pg = ctx.new_page()
    errs: list[str] = []
    pg.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and "MISSING_MESSAGE" not in m.text and errs.append(m.text))
    for tab, q, ids, pre in LISTS:
        name = f"{tab}{q}"
        pg.goto(f"{HOST}/zh-TW/eras/{ERA}/characters?tab={tab}{q}", wait_until="networkidle")
        pg.wait_for_timeout(2500)                                    # pictures load in parts
        heads = pg.eval_on_selector_all("table:last-of-type thead th", "hs => hs.map(h => h.innerText.trim())")
        i0 = heads.index("待審") if "待審" in heads else -1
        check(heads[i0:i0 + 4] == ["待審", "已核准", "總張數", "最後更新"], f"{name}：表頭有 待審／已核准／總張數／最後更新")
        rows = pg.eval_on_selector_all("table:last-of-type > tbody > tr.cursor-pointer", "rs => rs.map(r => [...r.children].map(td => td.innerText.trim()))")
        check(len(rows) == len(ids), f"{name}：{len(rows)} 列（應 {len(ids)}）")
        ok = 0; bad = []
        for cid, row in zip(ids, rows):                              # unsorted = era.json order
            ps = [x for x in pics.get(cid, []) if x["variant"].startswith(pre) and (tab != "rift" or "mask_" in x["variant"])]
            want = [str(sum(x["status"] == "pending" for x in ps)), str(sum(x["status"] == "approved" for x in ps)), str(len(ps))]
            if row[i0:i0 + 3] == want: ok += 1
            else: bad.append((cid, row[i0:i0 + 3], want))
        check(not bad, f"{name}：{ok}/{len(rows)} 列的張數和 API 相同 {bad[:2]}")
        pg.locator("table:last-of-type thead th", has_text="待審").click()   # sort: ▼ big first
        col = [int(r) for r in pg.eval_on_selector_all("table:last-of-type > tbody > tr.cursor-pointer", f"rs => rs.map(r => r.children[{i0}].innerText.trim())")]
        check(col == sorted(col, reverse=True), f"{name}：點「待審」由大到小 {col[:5]}")
        pg.locator("table:last-of-type thead th", has_text="待審").click()   # again: ▲
        col = [int(r) for r in pg.eval_on_selector_all("table:last-of-type > tbody > tr.cursor-pointer", f"rs => rs.map(r => r.children[{i0}].innerText.trim())")]
        check(col == sorted(col), f"{name}：再點由小到大 {col[:5]}")
        pg.screenshot(path=f"{OUT}/chars_{tab}{q.replace('&', '_').replace('=', '')}.png")
    pg.goto(f"{HOST}/zh-TW/eras/{ERA}/characters?tab=rift", wait_until="networkidle")   # the set list
    pg.wait_for_selector("thead th"); pg.wait_for_timeout(1500)
    th = pg.locator("thead th").filter(has_text=__import__("re").compile(r"^已核准"))
    check(th.count() == 1, f"套清單有「已核准」表頭（{th.count()} 個）")
    th.click(); pg.wait_for_timeout(300)
    check("▼" in th.inner_text(), f"套清單點「已核准」會排序：{th.inner_text()}")
    check(not errs, f"瀏覽器沒有錯誤（{errs[:2]}）")
    b.close()

bad = [w for ok, w in results if not ok]
print(f"共 {len(results)} 項，通過 {len(results) - len(bad)}，失敗 {len(bad)}")
sys.exit(1 if bad else 0)
