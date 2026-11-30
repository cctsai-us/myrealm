"""E2E: the admin 系統設定 page through the real dev domain (Cloudflare Access service token), every control used,
every write read back through the API. Works only on a throwaway setting it creates (e2e_<hex>) and deletes at the end.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/qt/bin/python -I script/e2e/settings_page.py <screenshot_dir>"""
import os                                                            # settings from env_run
import sys                                                           # argv, exit code
import uuid                                                          # throwaway key

import httpx                                                         # setup + read-back through the dev domain
from playwright.sync_api import sync_playwright                      # headless Chromium

HOST = "https://mymaid-admin-dev1.yoii.ai"                           # the dev admin domain (never localhost)
API = HOST + "/api/v1/admin"                                         # same-origin admin API behind Access
H = {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"],          # service token: only ever sent to HOST
     "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}
OUT = sys.argv[1]                                                    # where screenshots go
KEY = "e2e_" + uuid.uuid4().hex[:10]                                 # our own setting key
NOTE = "e2e " + uuid.uuid4().hex[:6]                                 # our own note (must survive a save)
LANGS = {"zh-TW": ("儲存", "已儲存", "JSON 格式不對"),                  # page text per locale, as in the locale files
         "zh-CN": ("保存", "已保存", "JSON 格式不对"),
         "ja": ("保存", "を保存しました", "JSON 形式が正しくありません"),
         "en": ("Save", "Saved", "invalid JSON")}
MENU = {"zh-TW": "系統設定", "zh-CN": "系统设置", "ja": "システム設定", "en": "Settings"}   # menu.settings per locale
results: list[tuple[bool, str]] = []                                 # (passed, what)


def check(ok: bool, what: str) -> None:                              # one verified fact
    results.append((bool(ok), what))
    print(("通過 " if ok else "失敗 ") + what, flush=True)


c = httpx.Client(base_url=API, headers=H, timeout=30)                # read-back client
stored = lambda: c.get(f"/settings/{KEY}").json()                    # our setting as the DB holds it

r = c.put(f"/settings/{KEY}", json={"value": {"a": 1}, "note": NOTE})   # setup through the API
s0 = stored()                                                        # read back what was written
check(r.status_code == 200 and s0["value"] == {"a": 1} and s0["note"] == NOTE, f"建立測試設定 {KEY}（讀回）")

try:
    with sync_playwright() as p:
        b = p.chromium.launch()                                      # headless
        ctx = b.new_context(viewport={"width": 1400, "height": 1000})

        def route(rt):                                               # token headers only for the admin host
            if rt.request.url.startswith(HOST):
                rt.continue_(headers={**rt.request.headers, **H})
            else:
                rt.continue_()
        ctx.route("**/*", route)
        pg = ctx.new_page()
        errs: list[str] = []                                         # browser console errors
        pg.on("console", lambda m: m.type == "error" and errs.append(m.text))

        # ----- menu -> page; every key the API has is on the page -----
        pg.goto(HOST + "/zh-TW", wait_until="networkidle")
        pg.locator("nav").get_by_role("link", name="系統設定").click()   # the menu item is a link now
        pg.wait_for_url("**/zh-TW/settings")                         # client-side navigation: wait for the URL
        pg.locator("div.font-mono.text-sm", has_text=KEY).wait_for()  # and for the list to render our key
        check(pg.url.endswith("/zh-TW/settings"), "選單「系統設定」可以點，進到設定頁")
        keys = [s["key"] for s in c.get("/settings").json()]         # what the DB holds
        shown = pg.locator("div.font-mono.text-sm").all_inner_texts()   # the key line of every card
        check(shown == keys, f"頁面列出的 key 和 API 完全一樣（{len(keys)} 筆）")
        card = pg.locator("div.rounded.border").filter(has=pg.locator("div.font-mono.text-sm", has_text=KEY))
        check(card.get_by_text(NOTE).count() == 1, "測試設定的 note 有顯示")
        check(pg.locator("textarea").count() == 0, "一開始所有文字框都收起來")
        pg.screenshot(path=f"{OUT}/settings_01_list.png", full_page=True)

        # ----- +/- toggle: opens and closes only this card's text box -----
        tog = card.locator("button[aria-expanded]")                  # the +/- button of our card
        tog.click()
        check(tog.inner_text() == "−" and card.locator("textarea").count() == 1 and pg.locator("textarea").count() == 1,
              "按 + 只展開這一張的文字框，按鈕變成 −")
        tog.click()
        check(tog.inner_text() == "+" and pg.locator("textarea").count() == 0, "按 − 收起文字框，按鈕變回 +")
        tog.click()                                                  # open again for the edits below

        # ----- broken JSON is refused: nothing sent, value unchanged -----
        puts: list[str] = []                                         # every PUT the page sends
        pg.on("request", lambda q: q.method == "PUT" and puts.append(q.url))
        card.locator("textarea").fill("{壞掉")
        card.get_by_role("button", name="儲存").click()
        pg.wait_for_timeout(500)
        check(pg.get_by_text(f"{KEY} 的 JSON 格式不對").count() == 1 and not puts and stored()["value"] == {"a": 1},
              "錯誤 JSON：顯示錯誤、沒有送出、DB 值不變")

        # ----- a good save: value written, note kept -----
        with pg.expect_response(lambda x: x.request.method == "PUT" and KEY in x.url) as w:
            card.locator("textarea").fill('{"a": 2, "b": [1, 2]}')
            card.get_by_role("button", name="儲存").click()
        pg.wait_for_load_state("networkidle")
        s = stored()
        check(w.value.status == 200 and s["value"] == {"a": 2, "b": [1, 2]}, "儲存：新值寫入並讀回")
        check(s["note"] == NOTE, "儲存後 note 保留（沒有被清掉）")
        check(pg.get_by_text(f"已儲存 {KEY}").count() == 1, "畫面顯示「已儲存」")
        check('"b"' in card.locator("textarea").input_value(), "存完重新載入，文字框是 DB 的新值")
        pg.screenshot(path=f"{OUT}/settings_02_saved.png", full_page=True)

        # ----- 4 languages: menu label, page title, button -----
        for loc, (save, _, _) in LANGS.items():
            pg.goto(f"{HOST}/{loc}/settings", wait_until="networkidle")
            ok = (pg.locator("nav").get_by_role("link", name=MENU[loc]).count() == 1
                  and pg.get_by_label("breadcrumb").get_by_text(MENU[loc]).count() == 1
                  and card.get_by_role("button", name=save).count() == 1)
            check(ok, f"{loc}：選單、標題、儲存按鈕文字正確")
            pg.screenshot(path=f"{OUT}/settings_03_{loc}.png")
        check(not errs, f"瀏覽器主控台沒有錯誤（{errs[:3]}）")
        b.close()
except Exception as x:                                               # a control not found / timed out: say where
    import traceback
    traceback.print_exc(limit=3)
    check(False, f"中途停下：{type(x).__name__}")
finally:                                                             # always remove our own setting
    check(c.delete(f"/settings/{KEY}").status_code == 200 and c.get(f"/settings/{KEY}").status_code == 404,
          "測試設定已刪除（讀回 404）")
    bad = [w for ok, w in results if not ok]
    print(f"結果：{len(results) - len(bad)} 通過，{len(bad)} 失敗")
    sys.exit(1 if bad else 0)
