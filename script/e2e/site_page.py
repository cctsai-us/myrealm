"""E2E: the admin site editor through the real dev domain (Cloudflare Access service token), every control used, every
write read back through the API. Works only on a throwaway site it creates (e2e_<hex>) and deletes at the end, plus
the one picture it uploads (deleted too).
python script/env_run.py envs/.env.dev ~/anaconda3/envs/qt/bin/python -I script/e2e/site_page.py <screenshot_dir>"""
import os                                                            # settings from env_run
import struct                                                        # PNG chunks
import sys                                                           # argv, exit code
import uuid                                                          # throwaway code
import zlib                                                          # PNG data

import httpx                                                         # setup + read-back through the dev domain
from playwright.sync_api import sync_playwright                      # headless Chromium

HOST = "https://mymaid-admin-dev1.yoii.ai"                           # the dev admin domain (never localhost)
API = HOST + "/api/v1/admin"                                         # same-origin admin API behind Access
H = {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"],          # service token: only ever sent to HOST
     "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}
OUT = sys.argv[1]                                                    # where screenshots go
CODE = "e2e_" + uuid.uuid4().hex[:10]                                # our site's code
results: list[tuple[bool, str]] = []                                 # (passed, what)


def check(ok: bool, what: str) -> None:                              # one verified fact
    results.append((bool(ok), what))
    print(("通過 " if ok else "失敗 ") + what, flush=True)


def png(w: int, h: int) -> bytes:                                    # a plain test picture, no library needed
    row = b"\x00" + b"".join(bytes((40 + x * 200 // w, 90, 160)) for x in range(w))   # filter byte + RGB gradient
    raw = row * h                                                    # same row top to bottom
    def chunk(t: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


c = httpx.Client(base_url=API, headers=H, timeout=30)                # read-back client


def site() -> dict:                                                  # the site as stored now
    return c.get(f"/sites/by-id/{sid}").json()


# ---------- setup: our own site with one event (2 repair lines, 1 page, 1 source, 1 risk) ----------
r = c.put(f"/sites/{CODE}", json={
    "era": {"id": "honnoji_1582"}, "no": 900 + int(uuid.uuid4().int % 99), "name": {"zh": "測試地點", "en": "e2e"},
    "events": [{"no": 1, "title": {"zh": "測試事件"}, "repair_lines": [{"zh": "台詞一"}, {"zh": "台詞二"}],
                "sources": [{"title": "來源甲"}], "risks": [{"text": {"zh": "風險甲"}}],
                "pages": [{"kind": "history", "narrative": {"zh": "第一頁"}}]}]})
check(r.status_code == 200, f"建立測試地點 {CODE}（{r.status_code}）")
sid = r.json()["id"]                                                 # our site id
eid = site()["events"][0]["id"]                                      # our event id
figs = [c.post("/figures", json={"name": {"zh": f"測試人物{i}"}}).json() for i in (1, 2)]   # our own 2 figures
check(all(f.get("id") for f in figs), "建立 2 位測試人物")
pic = f"{OUT}/e2e_scene.png"                                         # the file the upload button gets
open(pic, "wb").write(png(600, 1300))
asset_id = None                                                      # the uploaded picture, deleted at the end

try:
    with sync_playwright() as p:
        b = p.chromium.launch()                                      # headless
        ctx = b.new_context(viewport={"width": 1400, "height": 1000}, locale="zh-TW")

        def route(rt):                                               # token headers only for the admin host
            if rt.request.url.startswith(HOST):
                rt.continue_(headers={**rt.request.headers, **H})
            else:
                rt.continue_()
        ctx.route("**/*", route)
        pg = ctx.new_page()
        errs: list[str] = []                                         # browser console errors
        pg.on("console", lambda m: m.type == "error" and errs.append(m.text))

        reloads = [0]                                                # finished GETs of the site (the page's reload)
        pg.on("requestfinished", lambda q: q.method == "GET" and "/api/v1/admin/sites/by-id/" in q.url
              and reloads.__setitem__(0, reloads[0] + 1))

        def write(action, method=("PATCH", "PUT", "POST")) -> int:   # do one control, wait for its write AND reload
            n = reloads[0]                                           # reloads so far
            with pg.expect_response(lambda x: "/api/v1/admin" in x.url and x.request.method in method) as w:
                action()
            st = w.value.status
            for _ in range(100):                                     # a successful write is followed by a reload
                if st >= 300 or reloads[0] > n:                      # refused writes do not reload
                    break
                pg.wait_for_timeout(100)
            pg.wait_for_timeout(300)                                 # React applies the reloaded data
            return st

        # ----- list page -----
        pg.goto(HOST + "/zh-TW/sites?era=honnoji_1582", wait_until="networkidle")
        check(pg.get_by_text("測試地點").count() > 0, "地點列表顯示測試地點")
        pg.screenshot(path=f"{OUT}/01_sites_list.png", full_page=True)

        # ----- site editor -----
        pg.goto(f"{HOST}/zh-TW/sites/{sid}", wait_until="networkidle")
        sec = pg.locator("section").nth(0)                           # the site block
        ev = pg.locator("section").nth(1)                            # the event block
        body = pg.content()
        check("戰鬥服" not in body and "必殺技" not in body and "武器" not in body, "地點頁已沒有武器／戰鬥服／必殺技欄位")
        lab = lambda s, t: s.locator("label").filter(has_text=t).first   # a field by its label

        st = write(lambda: (lab(sec, "名稱").locator("input").nth(0).fill("測試地點改"), pg.keyboard.press("Tab")))
        st2 = write(lambda: (lab(sec, "名稱").locator("input").nth(1).fill("e2e-en"), pg.keyboard.press("Tab")))
        check(st == st2 == 200 and site()["name"] == {"zh": "測試地點改", "en": "e2e-en"}, "名稱（中、英）存檔並讀回")
        for i, (k, v) in enumerate((("from", "1582-06-01"), ("to", "1582-06-02"))):
            write(lambda: (lab(sec, "日期").locator("input").nth(i).fill(v), pg.keyboard.press("Tab")))
        d = site()["date"]
        check(d.get("from") == "1582-06-01" and d.get("to") == "1582-06-02", "日期（起、迄）存檔並讀回")
        for t, k, v in (("摘要", "summary", "摘要測試"), ("過關線索", "clue", "線索測試")):
            write(lambda: (lab(sec, t).locator("input").first.fill(v), pg.keyboard.press("Tab")))
            check(site()[k].get("zh") == v, f"{t} 存檔並讀回")
        write(lambda: (lab(sec, "上一任主人的信").locator("textarea").fill("信的內容\n第二行"), pg.keyboard.press("Tab")))
        check(site()["letter"].get("zh") == "信的內容\n第二行", "上一任主人的信（多行）存檔並讀回")

        st = write(lambda: sec.locator("input[type=file]").first.set_input_files(pic), method=("POST",))
        asset_id = site()["scene"]["id"] if site().get("scene") else None
        if not asset_id:                                             # the upload POST came first; the PATCH follows
            pg.wait_for_timeout(1500)
            asset_id = (site().get("scene") or {}).get("id")
        check(st == 200 and asset_id, "場景插圖上傳並接到地點")
        pg.wait_for_load_state("networkidle")
        frame = sec.locator("div.cursor-move").first                 # the crop frame
        bb = frame.bounding_box()
        pg.mouse.move(bb["x"] + 10, bb["y"] + 10); pg.mouse.down(); pg.mouse.move(bb["x"] + 10, bb["y"] - 30); pg.mouse.up()
        write(lambda: sec.get_by_role("button", name="儲存裁切").click())
        cr = site()["scene_crop"]
        check(cr and cr["w"] > 0 and abs(cr["w"] / cr["h"] - 1290 / 2796) < 0.01, f"場景裁切拖曳後存檔並讀回（{cr}）")

        for t, k, v in (("頭目", "boss", {"name": "測試頭目"}), ("女僕名冊", "maids", {"star5": ["a"]}),
                        ("竊賊", "thieves", {"archetypes_extra": ["b"]})):
            dt = sec.locator("details").filter(has_text=t)
            dt.locator("summary").click()
            dt.locator("textarea").fill("{壞掉")
            dt.get_by_role("button", name="儲存").click()
            check(dt.get_by_text("JSON 格式不正確").count() == 1, f"{t}：錯誤 JSON 會擋下不存")
            dt.locator("textarea").fill(__import__("json").dumps(v, ensure_ascii=False))
            write(lambda: dt.get_by_role("button", name="儲存").click())
            check(site()[k] == v, f"{t} JSON 存檔並讀回")
            pg.locator("section").nth(0).locator("details").filter(has_text=t).locator("summary").click()   # close

        # ----- event fields -----
        e = lambda: site()["events"][0]                              # our event now
        write(lambda: (lab(ev, "Event 名稱").locator("input").fill("事件改名"), pg.keyboard.press("Tab")))
        check(e()["title"].get("zh") == "事件改名", "Event 名稱存檔並讀回")
        write(lambda: lab(ev, "Event 名稱").locator("select").select_option("draft"))
        check(e()["title"].get("status") == "draft", "Event 名稱狀態（草稿）存檔並讀回")
        write(lambda: (lab(ev, "被竄改後的樣子").locator("input").fill("竄改後"), pg.keyboard.press("Tab")))
        write(lambda: lab(ev, "被竄改後的樣子").locator("select").select_option("draft"))
        check(e()["altered"] == {"zh": "竄改後", "status": "draft"}, "被竄改後的樣子（文字＋狀態）存檔並讀回")
        write(lambda: (lab(ev, "日期").locator("input").fill("6/2"), pg.keyboard.press("Tab")))
        check(e()["date"] == "6/2", "事件日期存檔並讀回")
        write(lambda: lab(ev, "偏好屬性").locator("select").select_option("intelligence"))
        check(e()["prefer"] == "intelligence", "偏好屬性存檔並讀回")
        write(lambda: (lab(ev, "任務經費").locator("input").fill("350"), pg.keyboard.press("Tab")))
        check(e()["mission_fee"] == 350, "任務經費存檔並讀回")
        write(lambda: lab(ev, "已查證").locator("input[type=checkbox]").click())   # controlled box: flips after the reload
        check(e()["verified"] is True, "已查證勾選存檔並讀回")

        # ----- pages -----
        boxes = ev.locator("div.mb-2.grid")                          # one per page
        ev.get_by_role("button", name="新增頁面").click()
        check(boxes.count() == 2, "新增頁面：畫面多一頁")
        p2 = boxes.nth(1)
        p2.locator("select").nth(0).select_option("rift")            # kind
        p2.get_by_placeholder("場景檔名").fill("e2e_scene.png")
        p2.locator("select").nth(1).select_option("approved")        # narrative status
        p2.get_by_placeholder("敘述文字").fill("第二頁敘述")
        p2.locator("select").nth(2).select_option(figs[0]["id"])     # add a figure
        p2.locator("select").nth(2).select_option(figs[1]["id"])     # and another
        p2.get_by_placeholder("或貼素材編號").fill(asset_id)
        p2.get_by_role("button", name="使用").click()
        pg.wait_for_load_state("networkidle")
        p2.get_by_role("button", name="儲存裁切").click()             # page crop (kept until 儲存頁面)
        p2.get_by_role("button", name="↑").click()                   # move it to page 1
        boxes.nth(0).get_by_role("button", name="×").nth(1).click()  # drop the second figure again
        write(lambda: ev.get_by_role("button", name="儲存頁面").click())
        ps = e()["pages"]
        check(len(ps) == 2 and ps[0]["kind"] == "rift" and ps[1]["kind"] == "history", "頁面種類＋↑ 移動順序存檔並讀回")
        check(ps[0]["scene"].get("source") == "e2e_scene.png" and ps[0]["narrative"] == {"zh": "第二頁敘述", "status": "approved"},
              "場景檔名、敘述文字、狀態存檔並讀回")
        check(ps[0]["figure_ids"] == [figs[0]["id"]], "加入人物兩位、× 移除一位，存檔讀回剩一位")
        check(ps[0]["scene_asset_id"] == asset_id and ps[0]["scene_crop"], "貼素材編號＋頁面裁切存檔並讀回")
        boxes.nth(1).get_by_role("button", name="↓").count()          # last page: ↓ is disabled
        check(boxes.nth(1).get_by_role("button", name="↓").is_disabled() and boxes.nth(0).get_by_role("button", name="↑").is_disabled(),
              "第一頁的 ↑、最後一頁的 ↓ 不能按")
        boxes.nth(0).get_by_role("button", name="↓").click()          # back down
        boxes.nth(1).get_by_role("button", name="移除").click()       # remove the (now) last page = the new one
        write(lambda: ev.get_by_role("button", name="儲存頁面").click())
        ps = e()["pages"]
        check(len(ps) == 1 and ps[0]["narrative"].get("zh") == "第一頁", "↓ 移動＋移除頁面存檔並讀回")

        ev.get_by_role("button", name="手機預覽").click()
        pg.wait_for_timeout(800)
        pg.screenshot(path=f"{OUT}/03_phone_preview.png")
        pg.mouse.click(100, 500)                                     # click the dark area outside the phone: closes
        check(pg.locator("div.fixed.inset-0").count() == 0, "手機預覽打開截圖，點外面會關閉")

        # ----- coins per level -----
        lv = ev.get_by_text("每一級的修復金幣", exact=True).locator("..")
        n0 = len(e()["repair_costs"])
        lv.get_by_role("button", name="＋").click(); lv.get_by_role("button", name="＋").click()
        ins = lv.locator("input[type=number]")
        ins.nth(n0).fill("120"); ins.nth(n0 + 1).fill("999")
        lv.get_by_role("button", name="×").nth(n0 + 1).click()        # drop the 999
        write(lambda: lv.get_by_role("button", name="儲存").click())
        check(e()["repair_costs"][-1] == 120 and len(e()["repair_costs"]) == n0 + 1, "修復金幣：＋兩級、× 一級、改數字，存檔讀回")

        # ----- sources -----
        so = ev.get_by_text("出處", exact=True).locator("..")
        so.get_by_role("button", name="＋").click()
        so.get_by_placeholder("來源名稱").nth(1).fill("來源乙")
        so.get_by_placeholder("URL").nth(1).fill("https://example.org/b")
        so.get_by_placeholder("說明").nth(1).fill("說明乙")
        so.get_by_role("button", name="×").nth(0).click()             # drop 來源甲
        write(lambda: so.get_by_role("button", name="儲存").click())
        check(e()["sources"] == [{"title": "來源乙", "url": "https://example.org/b", "note": "說明乙"}], "出處：＋、填三欄、×，存檔讀回")

        # ----- risks -----
        rk = ev.get_by_text("風險（女僕要防止的事）", exact=True).locator("..")
        rk.get_by_role("button", name="＋").click()
        rk.get_by_placeholder("一句話描述").nth(1).fill("風險乙")
        rk.locator("select").nth(1).select_option("approved")
        rk.get_by_role("button", name="×").nth(0).click()             # drop 風險甲
        write(lambda: rk.get_by_role("button", name="儲存").click())
        rs = e()["risks"]
        check(len(rs) == 1 and rs[0]["text"] == {"zh": "風險乙", "status": "approved"}, "風險：＋、文字、狀態、×，存檔讀回")

        # ----- repair lines -----
        rl = ev.get_by_text("修好每一級時的女僕台詞", exact=True).locator("..")
        write(lambda: (rl.locator("input").nth(0).fill("台詞一改"), pg.keyboard.press("Tab")))
        write(lambda: rl.locator("select").nth(1).select_option("approved"))
        ls = e()["repair_lines"]
        check(ls[0].get("zh") == "台詞一改" and ls[1].get("status") == "approved", "女僕台詞：文字＋狀態存檔並讀回")

        # ----- live switches -----
        st = write(lambda: ev.get_by_role("button", name="上線", exact=True).click(), method=("POST",))
        msg = pg.locator("div.bg-red-50").first.inner_text() if pg.locator("div.bg-red-50").count() else ""
        check(st == 409 and e()["live"] is False and msg, f"文字未全部核准時，事件不能上線，畫面顯示：{msg}")
        write(lambda: lab(ev, "Event 名稱").locator("select").select_option("approved"))
        write(lambda: lab(ev, "被竄改後的樣子").locator("select").select_option("approved"))
        write(lambda: rl.locator("select").nth(0).select_option("approved"))
        bx = ev.locator("div.mb-2.grid")                             # pages in order
        bx.nth(0).locator("select").nth(1).select_option("approved")  # the history page's narrative
        for kind, text in (("time_place", "時間地點頁"), ("rift", "斷紋頁")):   # the rule: time_place, history.., rift
            ev.get_by_role("button", name="新增頁面").click()
            last = bx.nth(bx.count() - 1)
            last.locator("select").nth(0).select_option(kind)
            last.get_by_placeholder("敘述文字").fill(text)
            last.locator("select").nth(1).select_option("approved")
        first = bx.nth(1)                                            # time_place: move it to the top, give it a picture
        first.get_by_role("button", name="↑").click()
        for i in range(3):                                           # every page needs an approved picture
            if bx.nth(i).locator("img").count() == 0:
                bx.nth(i).get_by_placeholder("或貼素材編號").fill(asset_id)
                bx.nth(i).get_by_role("button", name="使用").click()
                pg.wait_for_timeout(800)
        write(lambda: ev.get_by_role("button", name="儲存頁面").click())
        check([x["kind"] for x in e()["pages"]] == ["time_place", "history", "rift"], "依上線規則排好 3 頁並讀回")
        st = write(lambda: ev.get_by_role("button", name="上線", exact=True).click(), method=("POST",))
        msg = pg.locator("div.bg-red-50").first.inner_text() if pg.locator("div.bg-red-50").count() else ""
        check(st == 200 and e()["live"] is True, f"文字全部核准後，事件上線（{st} {msg}）")
        pg.screenshot(path=f"{OUT}/02_site_editor.png", full_page=True)
        write(lambda: ev.get_by_role("button", name="停用", exact=True).click(), method=("POST",))
        check(e()["live"] is False, "事件停用存檔並讀回")
        st = write(lambda: sec.get_by_role("button", name="上線", exact=True).click(), method=("POST",))
        check(st == 409 and site()["live"] is False, f"沒有已上線事件時，地點不能上線（{st}）")
        errs = [x for x in errs if "status of 409" not in x]          # the two refusals tested above are expected
        check(not errs, f"瀏覽器主控台除了預期的 2 次 409 拒絕外沒有錯誤（{errs[:3]}）")
        b.close()
except Exception as x:                                               # a control not found / timed out: say where
    import traceback
    traceback.print_exc(limit=3)
    check(False, f"中途停下：{type(x).__name__}")
finally:                                                             # always clean up our own data
    s = c.get(f"/sites/by-id/{sid}").json()
    for ev_ in s.get("events", []):
        if ev_["live"]:
            c.post(f"/events/{ev_['id']}/live", json={"live": False})
    if s.get("live"):
        c.post(f"/sites/by-id/{sid}/live", json={"live": False})
    check(c.delete(f"/sites/by-id/{sid}").status_code == 200 and c.get(f"/sites/by-id/{sid}").status_code == 404,
          "測試地點已刪除（讀回 404）")
    for f in figs:                                                   # our test figures
        if f.get("id"):
            check(c.delete(f"/figures/{f['id']}").status_code == 200, f"測試人物 {f['name']['zh']} 已刪除")
    if asset_id:                                                     # uploads are approved at once: reject, then delete
        c.post(f"/assets/{asset_id}/reject", json={})
        check(c.delete(f"/assets/{asset_id}").status_code == 200 and c.get(f"/assets/{asset_id}").status_code == 404,
              "測試上傳的圖已刪除（讀回 404）")
    bad = [w for ok, w in results if not ok]
    print(f"結果：{len(results) - len(bad)} 通過，{len(bad)} 失敗")
    sys.exit(1 if bad else 0)
