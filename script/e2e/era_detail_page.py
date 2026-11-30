"""E2E (read only): admin 時代 -> 地點 -> Event pages through the real dev domain (Access service token). Every site and every
Event of the era is opened by clicking; names, counts, statuses and narratives are checked against GET /eras/{code}/data.
No write is sent (any PATCH/PUT/POST = fail). python script/env_run.py envs/.env.dev ~/anaconda3/envs/qt/bin/python -I
script/e2e/era_detail_page.py <era_code> <screenshot_dir>"""
import os, sys                                                       # settings from env_run; argv, exit code
import httpx                                                         # the API copy to compare against
from playwright.sync_api import sync_playwright                      # headless Chromium

HOST = "https://mymaid-admin-dev1.yoii.ai"                           # dev admin domain (never localhost)
H = {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"], "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}   # only to HOST
CODE, OUT = sys.argv[1], sys.argv[2]                                 # era code; screenshot folder
results: list[tuple[bool, str]] = []                                 # (passed, what)
def check(ok, what): results.append((bool(ok), what)); print(("通過 " if ok else "失敗 ") + what, flush=True)   # one verified fact
d = httpx.get(f"{HOST}/api/v1/admin/eras/{CODE}/data", headers=H, timeout=60).raise_for_status().json()   # the truth
st = lambda ps, s: sum((p.get("status") or "pending") == s for p in ps)   # pages in one status
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1500, "height": 1100})   # headless browser
    ctx.route("**/*", lambda rt: rt.continue_(headers={**rt.request.headers, **H}) if rt.request.url.startswith(HOST) else rt.continue_())
    pg = ctx.new_page(); errs, writes = [], []                       # console errors; any write request
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    pg.on("request", lambda q: q.method in ("PATCH", "PUT", "POST", "DELETE") and "/api/" in q.url and writes.append(q.url))   # API writes only
    pg.goto(f"{HOST}/zh-TW/eras/{CODE}", wait_until="networkidle")   # 時代 page
    rows = pg.locator("tbody tr")                                    # one row per site
    check(rows.count() == len(d["sites"]), f"時代頁列出 {len(d['sites'])} 個地點")
    for i, s in enumerate(d["sites"]):                               # every site, in order
        ps = [q for e in s["events"] for q in e["pages"]]            # its pages
        cells = rows.nth(i).locator("td").all_inner_texts()          # name, events, pending, approved, rejected
        check(cells == [s["name"]["zh_tw"], str(len(s["events"])), *[str(st(ps, k)) for k in ("pending", "approved", "rejected")]],
              f"{s['name']['zh_tw']}：名稱、Event 數、三種狀態頁數和 API 相同")
    pg.screenshot(path=f"{OUT}/era_01.png", full_page=True)
    for s in d["sites"]:                                             # drill into every site
        pg.goto(f"{HOST}/zh-TW/eras/{CODE}", wait_until="networkidle"); pg.get_by_role("link", name=s["name"]["zh_tw"]).click()
        pg.wait_for_url(f"**/eras/{CODE}/{s['id']}"); pg.wait_for_load_state("networkidle")   # client-side navigation
        check(pg.locator("input").first.input_value() == s["name"]["zh_tw"], f"{s['name']['zh_tw']}：地點頁名稱欄 = API")
        links = pg.locator("tbody tr td:first-child a").all_inner_texts()   # Event links
        check(links == [e["title"]["zh_tw"] for e in s["events"]], f"{s['name']['zh_tw']}：Event 清單 = API")
        for e in s["events"]:                                        # drill into every Event
            pg.get_by_role("link", name=e["title"]["zh_tw"], exact=True).click()
            pg.wait_for_url(f"**/{s['id']}/{e['id']}"); pg.wait_for_load_state("networkidle")
            secs = pg.locator("div.grid > section"); secs.first.wait_for()   # one section per page; wait until drawn
            nar = [secs.nth(k).locator("textarea").first.input_value() for k in range(secs.count())]   # zh_tw narrative
            ok = secs.count() == len(e["pages"]) and nar == [(q["narrative"].get("zh_tw") or "") for q in e["pages"]]
            nopic = sum(not (q.get("scene") or {}).get("asset_id") for q in e["pages"])   # pages without a picture
            check(ok and pg.get_by_text("還沒有圖").count() == nopic, f"{e['title']['zh_tw']}：{len(e['pages'])} 頁、敘述、沒圖的頁數 = API")
            imgs = secs.locator("button img")                        # page thumbnails (owner 11-29: check they really show)
            pg.wait_for_function("() => [...document.querySelectorAll('section button img')].every(i => i.complete)", timeout=60000)
            shown = sum(imgs.nth(k).evaluate("i => i.naturalWidth > 0") for k in range(imgs.count()))
            check(shown == len(e["pages"]) - nopic, f"{e['title']['zh_tw']}：縮圖真的顯示 {shown}/{len(e['pages']) - nopic}")
            pg.screenshot(path=f"{OUT}/event_{s['id']}_{e['id']}.png", full_page=True); pg.go_back(); pg.wait_for_load_state("networkidle")
    for loc, word in (("zh-CN", "时代"), ("ja", "時代"), ("en", "Eras")):   # other languages: breadcrumb label
        pg.goto(f"{HOST}/{loc}/eras/{CODE}", wait_until="networkidle")
        check(pg.get_by_label("breadcrumb").get_by_text(word, exact=True).count() == 1, f"{loc}：麵包屑「{word}」")
    check(not writes, f"沒有送出任何寫入（{writes[:3]}）"); check(not errs, f"瀏覽器主控台沒有錯誤（{errs[:3]}）")
    b.close()
bad = [w for ok, w in results if not ok]; print(f"共 {len(results)} 項，失敗 {len(bad)}"); sys.exit(1 if bad else 0)   # summary
