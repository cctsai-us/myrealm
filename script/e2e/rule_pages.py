"""E2E (owner 12-03): the 遊戲 › 規則 pages through the real dev domain — menu + breadcrumbs, 拉霸機 (live odds, totals,
combo add/delete, sort), 角色屬性 (sums, save body), 費用 (era fees, formula grids, bad formula, rewards / raid editors),
對戰 tabs. NOTHING is written: every admin write is caught in the browser and answered with a fake 200 (its body is
checked instead); only the read-only calculators go through: /slot/odds, /fees/preview, /raid/test.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/qt/bin/python -I script/e2e/rule_pages.py <screenshot_dir>"""
import json                                                          # caught bodies
import os                                                            # settings from env_run
import re                                                            # numbers on the page
import sys                                                           # argv, exit code

from playwright.sync_api import sync_playwright                      # headless Chromium

HOST = "https://mymaid-admin-dev1.yoii.ai"                           # the dev admin domain (never localhost)
H = {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"],          # service token: only ever sent to HOST
     "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}
OUT = sys.argv[1]                                                    # where screenshots go
ONLY = sys.argv[2] if len(sys.argv) > 2 else ""                      # "attack": only 費用 › Attack (owner 12-05), then stop
READ_ONLY = ("/api/v1/admin/slot/odds", "/api/v1/admin/fees/preview", "/api/v1/admin/raid/test", "/api/v1/admin/econ-sim/run",
             "/api/v1/admin/player-level/preview")   # POSTs that only calculate
caught: list[tuple[str, str, dict]] = []                             # (method, path, body) of every write the page tried
results: list[tuple[bool, str]] = []                                 # (passed, what)


def check(ok: bool, what: str) -> None:                              # one verified fact
    results.append((bool(ok), what))
    print(("通過 " if ok else "失敗 ") + what, flush=True)


def num(s: str) -> float:                                            # "1,234" / "2.03%" -> 1234 / 2.03
    m = re.search(r"-?[\d,]+(\.\d+)?", s or "")
    return float(m.group(0).replace(",", "")) if m else float("nan")


def route(rt):                                                       # gate EVERY request at the context
    r = rt.request
    if not r.url.startswith(HOST):
        return rt.continue_()
    path = r.url[len(HOST):].split("?")[0]
    if r.method in ("POST", "PUT", "PATCH", "DELETE") and path not in READ_ONLY:
        caught.append((r.method, path, json.loads(r.post_data or "null")))   # never reaches the server
        return rt.fulfill(status=200, content_type="application/json", body="{}")
    rt.continue_(headers={**r.headers, **H})                         # reads + calculators: token for HOST only


def cell_texts(pg, table_sel: str) -> list[list[str]]:              # every row's cells (inputs: their value)
    return pg.eval_on_selector_all(f"{table_sel} tbody tr", """rows => rows.map(r => [...r.children].map(td => {
        const i = td.querySelector('input, select'); return i ? i.value : td.innerText.trim(); }))""")


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1700, "height": 1100})
    ctx.route("**/*", route)
    pg = ctx.new_page()
    errs: list[str] = []                                             # browser console errors
    pg.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and errs.append(m.text))
    miss: list[str] = []                                             # 404s: only settings that are not set may 404
    pg.on("response", lambda r: r.status == 404 and miss.append(r.url[len(HOST):]))

    # ----- 0. 費用 › Attack (owner 12-05): the section on top, X / payout rows / odds total, save body; 出擊獎勵 inside it -----
    pg.goto(HOST + "/zh-TW/game/rules/fees", wait_until="networkidle")
    h2s = pg.locator("main h2").all_inner_texts()
    check(pg.locator("main section").first.locator("select").count() == 1 and pg.get_by_text("先在最上面選時代").count() == 1,
          f"費用頁最上面只有時代選單；沒選時代時規則都不顯示：{h2s[:2]}")   # owner 12-05: every rule by era
    ERA = "honnoji_1582"                                             # the era the checks below edit (writes are blocked)
    pg.locator("main select").first.select_option(ERA); pg.wait_for_load_state("networkidle")
    h2s = pg.locator("main h2").all_inner_texts()
    check(h2s[:2] == ["經費公式", "Attack"] and pg.get_by_text("SIM 用的 Event 經費").count() == 0, f"選了時代：選單下面是經費公式，再來 Attack；沒有 Event 經費表：{h2s[:2]}")
    era_rules = pg.request.get(HOST + f"/api/v1/admin/eras/{ERA}/rules", headers=H).json()   # what the page must show
    want_sl = (era_rules["attack_rules"]["value"] or {}).get("stamina_left") or {"diff_min": [], "x": []}
    pg.wait_for_timeout(1500)                                         # every editor has read its rule
    shown = pg.get_by_text("沿用共用值").count()
    want_sh = sum(1 for v in era_rules.values() if v["shared"])
    check(shown == want_sh, f"「沿用共用值」標示數 = API 沿用共用的規則數：{shown} / {want_sh}")
    att = pg.locator("section", has=pg.locator("h2", has_text="Attack")).first
    check(att.locator("h3", has_text="出擊獎勵").count() == 1, "出擊獎勵在 Attack 區塊裡")
    tb = att.locator("table").first                                  # the payout table (出擊獎勵's table comes after it)
    rows = tb.locator("tbody tr").count() - 1                        # minus the "+ add" row
    want = len((era_rules["attack_rules"]["value"] or {}).get("payout") or [])
    check(rows == want, f"派彩列數 = API：{rows} / {want}")
    att.locator("label", has_text="基數 X").locator("input").fill("1000")
    while tb.locator("tbody tr").count() > 1:                        # start from no rows
        tb.get_by_role("button", name="刪除").first.click()
    for v, pr in zip([3, 5, 10, 15, 20], [0.5, 0.3, 0.1, 0.08, 0.02]):
        tb.get_by_role("button", name="＋ 加一列").click()
        r = tb.locator("tbody tr").nth(tb.locator("tbody tr").count() - 2)
        r.locator("input").nth(0).fill(str(v)); r.locator("input").nth(1).fill(str(pr))
    total = att.locator("div.text-sm", has_text="機率合計").inner_text()
    check("1（" in total.replace(" ", "") or "：1（" in total, f"機率合計顯示 1：{total}")
    caught.clear(); att.get_by_role("button", name="儲存 Attack").click(); pg.wait_for_timeout(800)
    body = caught[0][2]["value"] if caught else {}
    check(len(caught) == 1 and caught[0][1] == f"/api/v1/admin/eras/{ERA}/rules/attack_rules"
          and {k: body.get(k) for k in ("x", "payout", "prob")} == {"x": 1000, "payout": [3, 5, 10, 15, 20], "prob": [0.5, 0.3, 0.1, 0.08, 0.02]}
          and body.get("stamina_left") == want_sl, f"儲存 Attack 送出的內容（被攔下）：{caught}")
    st = att.locator("table").nth(1)                                 # owner 12-05: Attack win / loss, stamina left table
    check(att.get_by_text("Attack 勝負與剩餘體力").count() == 1, "Attack 區有勝負與剩餘體力表")
    n0 = st.locator("tbody tr").count() - 1
    shown_sl = [[st.locator("tbody tr").nth(i).locator("input").nth(j).input_value() for j in (0, 1)] for i in range(n0)]
    check(shown_sl == [[f"{a:g}", f"{x:g}"] for a, x in zip(want_sl["diff_min"], want_sl["x"])], f"剩餘體力表 = API：{shown_sl}")
    pg.screenshot(path=f"{OUT}/fees_attack_loaded.png", full_page=True)   # as loaded, before any typing
    st.get_by_role("button", name="＋ 加一列").click(); st.get_by_role("button", name="＋ 加一列").click()
    for i, (lo, x) in enumerate([("-1000", "0"), ("100", "0.2")]):
        r = st.locator("tbody tr").nth(n0 + i)
        for j, v in enumerate((lo, x)):
            c = r.locator("input").nth(j); c.click(); c.press("Control+a"); c.press("Backspace"); c.type(v)
    caught.clear(); att.get_by_role("button", name="儲存 Attack").click(); pg.wait_for_timeout(800)
    got = (caught[0][2]["value"].get("stamina_left") if caught else None) or {}
    check(got.get("diff_min", [])[-2:] == [-1000, 100] and got.get("x", [])[-2:] == [0, 0.2],
          f"剩餘體力表加兩列並送出（被攔下）：{got}")
    win = att.locator("div", has=pg.locator("span", has_text="勝利")).locator("label", has_text="金幣").locator("input").first   # owner 12-05: must take 0
    win.click(); win.press("Control+a"); win.press("Backspace")
    check(win.input_value() == "", f"勝利金幣可以清空：{win.input_value()!r}")
    win.type("0")
    caught.clear(); att.get_by_role("button", name="儲存", exact=True).click(); pg.wait_for_timeout(800)
    got = caught[0][2]["value"]["win"]["coin_x"] if caught else None
    check(win.input_value() == "0" and got == 0, f"勝利金幣改成 0 並送出（被攔下）：畫面 {win.input_value()!r}、送出 {got!r}")
    bt = att.locator("table").nth(2)                                 # the bags table (owner 12-05: every cell editable)
    n0 = bt.locator("tbody tr").count() - 1
    amt = bt.locator("tbody tr").first.locator("input").nth(0)
    amt.click(); amt.press("Control+a"); amt.press("Backspace"); amt.type("[0,10]")
    w = bt.locator("tbody tr").first.locator("input").nth(1)
    w.click(); w.press("Control+a"); w.press("Backspace"); w.type("3")
    bt.locator("tbody tr").first.locator("select").nth(1).select_option("coin_x")
    bt.get_by_role("button", name="＋ 加一列").click()
    check(bt.locator("tbody tr").count() - 1 == n0 + 1, f"加一列：{n0} → {bt.locator('tbody tr').count() - 1}")
    bt.get_by_role("button", name="刪除").last.click()
    check(bt.locator("tbody tr").count() - 1 == n0, "刪除一列")
    cnt = att.locator("label", has_text="大獎").locator("input").first
    cnt.click(); cnt.press("Control+a"); cnt.type("2")
    caught.clear(); att.get_by_role("button", name="儲存", exact=True).click(); pg.wait_for_timeout(800)
    bb = caught[0][2]["value"]["bundles"] if caught else {}
    big = (bb.get("items") or {}).get("big") or [{}]
    check(big[0] == {"kind": "coin_x", "amount": [0, 10], "weight": 3} and bb.get("tiers", []).count("big") == 2,
          f"包袱表改種類、數量、權重、大獎個數並送出（被攔下）：{big[0]}、tiers {bb.get('tiers')}")
    check(caught and caught[0][1] == f"/api/v1/admin/eras/{ERA}/rules/battle_rewards", f"出擊獎勵存到這個時代：{caught[:1] and caught[0][1]}")
    fs = pg.locator("section", has=pg.locator("h2", has_text="經費公式")).first   # owner 12-05: 經費公式 by era too
    check(fs.locator("label", has_text="Attack").locator("input").input_value() == ((era_rules["activity_rules"]["value"] or {}).get("attack") or {}).get("fee", ""),
          "經費公式 Attack 欄 = 這個時代的規則")
    caught.clear(); fs.get_by_role("button", name="儲存公式").click(); pg.wait_for_timeout(800)
    check(caught and caught[0][1] == f"/api/v1/admin/eras/{ERA}/rules/activity_rules", f"經費公式存到這個時代：{caught[:1] and caught[0][1]}")
    rs = pg.locator("section", has=pg.locator("h2", has_text="Raid")).last
    caught.clear(); rs.get_by_role("button", name="儲存").first.click(); pg.wait_for_timeout(800)
    check(caught and caught[0][1] == f"/api/v1/admin/eras/{ERA}/rules/raid_rules", f"Raid 存到這個時代：{caught[:1] and caught[0][1]}")
    pg.screenshot(path=f"{OUT}/fees_attack.png", full_page=True)
    if ONLY == "attack":
        check(not errs, f"瀏覽器沒有錯誤：{errs[:3]}")
        b.close()
        bad = [w for ok, w in results if not ok]
        print(f"\n{len(results) - len(bad)} / {len(results)} 通過")
        sys.exit(1 if bad else 0)

    # ----- 1. menu group pages + breadcrumbs -----
    pg.goto(HOST + "/zh-TW/game/rules", wait_until="networkidle")
    links = pg.locator("main table a").all_inner_texts()
    check(links == ["拉霸機", "經濟模擬", "角色屬性", "費用", "NPC", "玩家等級"], f"規則頁列出 6 頁：{links}")
    for name, url, crumb in (("拉霸機", "/zh-TW/slot", "MyM8›遊戲›規則›拉霸機"), ("角色屬性", "/zh-TW/game/rules/stats", "MyM8›遊戲›規則›角色屬性"),
                             ("費用", "/zh-TW/game/rules/fees", "MyM8›遊戲›規則›費用")):
        pg.goto(HOST + "/zh-TW/game/rules", wait_until="networkidle")
        pg.locator("main table a", has_text=name).click()
        pg.wait_for_url("**" + url)
        nav = pg.locator("nav[aria-label=breadcrumb]"); nav.wait_for()
        got = nav.inner_text().replace("\n", "").replace(" ", "")
        check(got == crumb, f"點「{name}」→ {url}，麵包屑 {got}")
    pg.goto(HOST + "/zh-TW/game", wait_until="networkidle")
    got = pg.locator("main table a").all_inner_texts()
    check(got == ["遊戲畫面", "SIM", "規則", "商城"], f"遊戲頁列出 遊戲畫面、SIM、規則、商城：{got}")   # owner 12-04

    # ----- 2. 拉霸機: live odds, totals, combo add / delete, sort -----
    pg.goto(HOST + "/zh-TW/slot", wait_until="networkidle")
    sym = "main table >> nth=0"                                      # the symbols table
    pg.locator(sym).locator("tbody tr").first.wait_for()
    rows = cell_texts(pg, "main table:nth-of-type(1)") if False else pg.locator(sym).evaluate("""t => [...t.tBodies[0].rows].map(r =>
        [...r.children].map(td => { const i = td.querySelector('input'); return i ? i.value : td.innerText.trim(); }))""")
    sw = next(i for i, r in enumerate(rows) if r[0] == "sword")
    w = [[float(r[5 + k]) for k in range(3)] for r in rows if r[0]]  # weights of every row (all active on dev)
    tot0 = [sum(x[k] for x in w) for k in range(3)]
    total_row = pg.locator(sym).evaluate("t => [...t.tBodies[1].rows[0].children].map(td => td.innerText.trim())")
    check([num(x) for x in total_row[1:4]] == tot0, f"合計列的權重 = 各輪加總 {tot0}")
    with pg.expect_response(lambda r: r.url.endswith("/slot/odds")):
        pg.locator(sym).locator("tbody").first.locator("tr").nth(sw).locator("input[type=number]").first.fill(str(int(w[sw][0]) + 15))
    pg.wait_for_timeout(300)
    rows2 = pg.locator(sym).evaluate("""t => [...t.tBodies[0].rows].map(r => [...r.children].map(td => { const i = td.querySelector('input'); return i ? i.value : td.innerText.trim(); }))""")
    t1 = tot0[0] + 15
    want = (w[sw][0] + 15) / t1 * w[sw][1] / tot0[1] * w[sw][2] / tot0[2] * 100
    check(abs(num(rows2[sw][11]) - want) < 0.01, f"改劍第 1 輪權重 → 3 連機率 {rows2[sw][11]}（手算 {want:.3f}%）")
    total2 = pg.locator(sym).evaluate("t => [...t.tBodies[1].rows[0].children].map(td => td.innerText.trim())")
    check(num(total2[1]) == t1, f"合計列第 1 輪權重跟著變成 {total2[1]}")
    combo = pg.locator("main table").nth(1)                          # the combo table
    n0 = combo.locator("tbody tr").count()
    combo.locator("tfoot button").click()
    check(combo.locator("tbody tr").count() == n0 + 1, f"組合表「＋ 新增」：{n0} → {n0 + 1} 列")
    combo.locator("tbody tr").last.locator("td").last.locator("button").click()
    check(combo.locator("tbody tr").count() == n0, "組合表「✕」刪掉新的那列")
    opts = combo.locator("tbody tr").first.locator("select").first.locator("option").all_inner_texts()
    check(any("剛好一個" in o for o in opts) and all("%" in o for o in opts), f"組合選單 {len(opts)} 項，每項附機率")
    combo.locator("thead th", has_text="機率").first.click(); combo.locator("thead th", has_text="機率").first.click()   # ▼ then ▲
    ps = [num(x) for x in combo.locator("tbody tr td:nth-child(5)").all_inner_texts()]
    check(ps == sorted(ps), f"點「機率」表頭排序（▲）：{ps[:4]}…")
    side = pg.locator("main table").nth(2).inner_text()
    check("轉中任何獎" in side and "金幣" in side, "組合表右邊的每轉平均表")
    pg.screenshot(path=f"{OUT}/slot.png", full_page=True)

    # ----- 3. 角色屬性: sums + save body -----
    pg.goto(HOST + "/zh-TW/game/rules/stats", wait_until="networkidle")
    st = pg.locator("table", has=pg.locator("caption", has_text="體力"))
    smax = float(st.locator("input").nth(0).input_value() or "nan")
    F = "(M - T) / M * Lv * 60"                                      # owner 12-05: minutes to full (not saved: the PUT is caught)
    st.locator("input").nth(1).fill("(M - T) * Q"); pg.wait_for_timeout(1200)
    check(st.locator(".text-rose-700").count() == 1, "公式用了不存在的變數 Q：下方顯示錯誤")
    st.locator("input").nth(1).fill(F); pg.wait_for_timeout(1200)
    tb = pg.locator("table", has=pg.locator("caption", has_text="回滿需要的時間"))
    rows = [[num(x) for x in r.locator("td").all_inner_texts()[1:]] for r in tb.locator("tbody tr").all()]
    want = [[round(lv * 60 * (10 - k) / 10, 1) for k in range(10)] + [round(100 / lv, 2)] for lv in range(1, len(rows) + 1)]   # T = k x 10 % of M (100): Lv x 60 x (1 - k/10); per hour M / Lv
    check(rows == want and len(rows) == 5, f"回滿時間表 Lv.1-5 × 體力 0-90 + 每小時回復：{rows[0]} … {rows[-1]}")
    sums = pg.locator("table", has=pg.locator("caption", has_text="試算"))
    got = sums.locator("tbody tr").first.locator("td").nth(1).inner_text()
    check(num(got) == 1, f"試算 Lv.1 體力 0 → 滿 = {got} 小時（60 分鐘）")
    F2 = F.replace("60", "90")                                       # a value unlike the stored one, so 儲存 sends it (caught, never stored)
    st.locator("input").nth(1).fill(F2); pg.wait_for_timeout(1200)
    caught.clear(); pg.get_by_role("button", name="儲存").click(); pg.wait_for_timeout(800)
    check(caught == [("PUT", "/api/v1/admin/settings/stamina_regen", {"value": {"full_minutes": F2}})], f"儲存只送改過的那一項：{caught}")
    st.locator("input").nth(1).fill(F); pg.wait_for_timeout(1200)    # back to the stored formula for the screenshot
    one = pg.locator("table", has=pg.locator("caption", has_text="上一次課"))   # owner 12-05: training results by the stored formulas
    r1 = one.locator("tbody tr").first.locator("td").all_inner_texts()
    check(r1 == ["Lv.1", "30,000", "1.5", "10", "15", "20", "25", "30", "20"], f"上一次課 Lv.1：{r1}")
    tot = pg.locator("table", has=pg.locator("caption", has_text="上滿次數")).locator("tfoot tr").all_inner_texts()
    check("1,080,000" in tot[0] and "54" in tot[0] and "33～104" in tot[0] and "3,240,000" in tot[1] and "162" in tot[1], f"上滿合計：{tot}")
    pay = pg.locator("table", has=pg.locator("caption", has_text="薪水試算"))   # owner 12-05: wage / bonus by the stored formulas
    p1 = pay.locator("tbody tr").first.locator("td").all_inner_texts()
    check(p1[:2] == ["Lv.1", "3,000"] and p1[3:] == ["0", "1,000", "2,000", "5,000", "10,000"], f"薪水試算 Lv.1：{p1}")
    p5 = pay.locator("tbody tr").last.locator("td").all_inner_texts()
    check(p5[:2] == ["Lv.5", "15,000"], f"薪水試算 Lv.5：{p5}")
    pg.screenshot(path=f"{OUT}/stats.png", full_page=True)

    # ----- 4. 費用: era fees, grids, bad formula, save body, rewards / raid -----
    pg.goto(HOST + "/zh-TW/game/rules/fees", wait_until="networkidle")
    sel = pg.locator("section", has=pg.locator("h2", has_text="依時代設定")).locator("select")   # ①b fees by era
    with pg.expect_response(lambda r: "/fees/eras/honnoji_1582" in r.url):
        sel.select_option("honnoji_1582")
    evt = pg.locator("section", has=pg.locator("h2", has_text="依時代設定")).locator("table")
    evt.locator("tbody tr").first.wait_for()
    api_evs = pg.request.get(HOST + "/api/v1/admin/fees/eras/honnoji_1582", headers=H).json()
    fees_on_page = sorted(int(x) for x in evt.locator("tbody input").evaluate_all("xs => xs.map(x => x.value)"))
    check(fees_on_page == sorted(e["sim_fee"] if e["sim_fee"] is not None else e["mission_fee"] for e in api_evs),
          f"本能寺 {len(fees_on_page)} 個 Event 的 SIM 經費 = API（沒設＝era.json）")
    first_id = evt.locator("tbody tr").first.locator("td").nth(1).inner_text()
    evt.locator("tbody tr").first.locator("input").fill("12345")
    caught.clear()
    pg.get_by_role("button", name="儲存（1 筆改動）").click(); pg.wait_for_timeout(1200)
    v = caught[0][2]["value"] if caught else {}
    check(len(caught) == 1 and caught[0][:2] == ("PUT", "/api/v1/admin/settings/econ_fee_overrides")
          and list(v) == ["honnoji_1582"] and list(v["honnoji_1582"].values()) == [12345], f"存到 SIM 經費設定，不碰 era.json：{caught}")
    check(not any("/nodes/" in c[1] for c in caught), "沒有送出任何改 era.json 的請求")
    F = float(pg.locator("label", has_text="F").locator("input").input_value())
    with pg.expect_response(lambda r: r.url.endswith("/fees/preview")):
        pg.locator("label", has_text="Event").first.locator("input").fill("F * L")
    pg.wait_for_timeout(300)
    ev = pg.locator("table", has=pg.locator("caption", has_text="Event")).last
    g = [[num(c) for c in r.locator("td").all_inner_texts()[1:]] for r in ev.locator("tbody tr").all()]
    check(all(all(v == F * (i + 1) for v in r) for i, r in enumerate(g)), f"公式 F * L、F={F:g} → 每列 = F × 莊園等級：{[r[0] for r in g]}")
    with pg.expect_response(lambda r: r.url.endswith("/fees/preview")):
        pg.locator("label", has_text="Event").first.locator("input").fill("S + gold")
    pg.wait_for_timeout(300)
    check(pg.locator(".text-rose-700").count() > 0, f"不合法的公式顯示紅字：{pg.locator('.text-rose-700').first.inner_text()[:40]}")
    pg.locator("label", has_text="Event").first.locator("input").fill("F * L")
    caught.clear(); pg.get_by_role("button", name="儲存公式").click(); pg.wait_for_timeout(800)
    check(caught == [("PUT", "/api/v1/admin/settings/activity_rules", {"value": {"event": {"fee": "F * L"}}})], f"儲存公式送出的內容：{caught}")
    with pg.expect_response(lambda r: r.url.endswith("/raid/test")):
        pg.get_by_role("button", name="試算").last.click()
    pg.wait_for_timeout(300)
    took = pg.locator("section div.text-sm", has=pg.locator("b")).last.inner_text()
    check(re.search(r"\d", took) is not None, f"Raid 公式試算有結果：{took}")
    caught.clear()
    for b_ in pg.locator("section", has=pg.locator("h3", has_text="出擊獎勵")).get_by_role("button", name="儲存", exact=True).all():   # owner 12-05: inside Attack
        b_.click()
    pg.wait_for_timeout(800)
    check([c[1] for c in caught] == ["/api/v1/admin/settings/battle_rewards"], f"出擊獎勵的儲存送到 battle_rewards：{[c[1] for c in caught]}")
    pg.screenshot(path=f"{OUT}/fees.png", full_page=True)

    # ----- 4b. NPC: comparison table = the API, save bodies -----
    pg.goto(HOST + "/zh-TW/game/rules/npc", wait_until="networkidle")
    nav = pg.locator("nav[aria-label=breadcrumb]").inner_text().replace("\n", "").replace(" ", "")
    check(nav == "MyM8›遊戲›規則›NPC", f"NPC 頁麵包屑 {nav}")
    api = pg.request.get(HOST + "/api/v1/admin/npc/stats", headers=H).json()
    cmp = pg.locator("table").first; cmp.locator("tbody tr").first.wait_for()
    rows = [r.locator("td").all_inner_texts() for r in cmp.locator("tbody tr").all()]
    want = [(k, lv, x) for k in ("rift", "fig", "starter") for lv, x in api["kinds"][k].items()]
    check(len(rows) == len(want) and all(r[1] == lv and int(r[2]) == x["n"] and r[3].startswith(f"{x['mean']['strength']:.1f} /")
                                         for r, (k, lv, x) in zip(rows, want)), f"比較表 {len(rows)} 列 = API（數量、力量平均）：{rows[0]}")
    pg.locator("select").first.select_option("rule")
    caught.clear(); pg.get_by_role("button", name="儲存").first.click(); pg.wait_for_timeout(800)
    check(caught == [("PUT", "/api/v1/admin/settings/npc_stat_rules", {"value": {"rift": "rule"}})], f"屬性來源的儲存：{caught}")
    pg.locator("label", has_text="比真人早玩幾天").locator("input").fill("7")
    pg.locator("label", has_text="拉霸").locator("input").fill("0.5")
    sec = pg.locator("section").nth(1)
    sec.locator("select").nth(1).select_option("coin")
    sec.locator("label", has_text="領先真人達到就暫停").locator("input").fill("30")
    sec.locator("label", has_text="降到這以下就恢復").locator("input").fill("10")
    caught.clear(); sec.get_by_role("button", name="儲存").click(); pg.wait_for_timeout(800)
    v = caught[0][2]["value"] if caught else {}
    check([c[1] for c in caught] == ["/api/v1/admin/settings/npc_rules"] and v.get("head_start_days") == 7 and v.get("p", {}).get("spin") == 0.5
          and v.get("pause") == {"measure": "coin", "pause_ahead_pct": 30, "resume_ahead_pct": 10}, f"NPC 玩家的儲存：{v}")
    pg.screenshot(path=f"{OUT}/npc.png", full_page=True)

    # ----- 4c. 經濟模擬: NPC players in the run (compute only) -----
    pg.goto(HOST + "/zh-TW/econ-sim", wait_until="networkidle")
    pg.locator("label", has_text="NPC 人數").locator("input").fill("5")
    for lab, v in (("天數", "2"), ("每個情境跑幾次", "1"), ("人數", "10")):   # a small run (the page's own boxes, not saved)
        pg.locator("label", has_text=lab).filter(has_not_text="NPC").first.locator("input").fill(v)
    with pg.expect_request(lambda r: r.url.endswith("/econ-sim/run")) as rq:
        with pg.expect_response(lambda r: r.url.endswith("/econ-sim/run"), timeout=300_000) as rs:
            pg.get_by_role("button", name="執行").click()
    body, out = json.loads(rq.value.post_data), rs.value.json()
    pg.wait_for_timeout(500)
    names = [r["name"]["zh_tw"] for r in out.get("results", [])]
    check(body.get("npcs") == 5 and names[-1:] == ["NPC"], f"送出 npcs=5，結果最後一列是 NPC：{names}")
    check(pg.locator("main table tbody tr", has_text="NPC").count() >= 1, "頁面結果表有 NPC 這一列")
    pg.screenshot(path=f"{OUT}/econ_npc.png", full_page=True)
    # 玩家等級 (owner 12-04): unset on dev -> no levels, named in 沒有值; with a rule the run carries levels / xp_by_code
    lv_set = "player_level_rules" in [r["key"] for r in pg.evaluate("fetch('/api/v1/admin/settings').then(r => r.json())")]
    if lv_set:
        check(all(r.get("levels") for r in out["results"]), "有 player_level_rules：每一列都有每天的等級")
    else:
        check(all(r.get("levels") is None for r in out["results"]) and "player_level_rules" in out.get("unset", []),
              f"沒設 player_level_rules：沒有等級，而且列在「沒有值」：{out.get('unset')}")
    # 寶石包: the column lists 商城 items on sale; adding one and 儲存情境 sends gem_packs (caught, never stored)
    items = [i for i in pg.evaluate("fetch('/api/v1/admin/shop/items').then(r => r.json())") if i.get("active") and i.get("prices")]
    add = pg.get_by_role("button", name="＋ 寶石包")
    sct = pg.locator("main table", has=pg.locator("th", has_text="每天買寶石包"))   # the scenarios table
    check(add.count() == (sct.locator("tbody tr").count() if items else 0),
          f"每個情境都有「＋ 寶石包」（商城上架的寶石包 {len(items)} 個）")
    if items:
        add.first.click()
        row = sct.locator("tbody tr").first
        row.locator("td").nth(-2).locator("input[type=number]").fill("2")
        caught.clear()
        pg.get_by_role("button", name="儲存情境").click()
        pg.wait_for_timeout(500)
        gp = (caught[0][2] or {}).get("value", [{}])[0].get("gem_packs") if caught else None
        cur = list(items[0]["prices"])[0]
        check(caught and caught[0][1] == "/api/v1/admin/settings/econ_scenarios" and gp == [{"item": items[0]["id"], "per_day": 2, "currency": cur}],
              f"儲存情境送出 gem_packs：{gp}")
        pg.screenshot(path=f"{OUT}/econ_packs.png", full_page=True)

    # ----- 5. 對戰: 獎勵 / Raid moved out, 測試 kept -----
    pg.goto(HOST + "/zh-TW/battle", wait_until="networkidle")
    tabs = pg.locator("main button.rounded.px-3").all_inner_texts()
    check("獎勵" not in "".join(tabs) and "測試" in "".join(tabs), f"對戰頁分頁：{tabs}")
    pg.get_by_role("button", name="測試", exact=True).click()
    check(pg.get_by_role("button", name="測試報告").count() == 0, "對戰 › 測試 沒有「測試報告」了（搬到 遊戲 › SIM）")

    # ----- 5b. 規則 › 玩家等級: every code has a row, preview = the formula, 儲存 sends player_level_rules -----
    pg.goto(HOST + "/zh-TW/game/rules/level", wait_until="networkidle")
    codes = pg.evaluate("fetch('/api/v1/admin/player-level/codes').then(r => r.json())")
    every = codes["acts"] + codes["wins"] + codes["sums"] + codes["pay"]
    check(all(pg.get_by_label(c, exact=True).count() == 1 for c in every), f"每個代號一格（{len(every)} 個）")
    check(pg.locator("main").get_by_text("拉霸一次").count() == 1 and pg.locator("main").get_by_text("Event 打贏").count() == 1, "代號有中文名稱")
    pg.get_by_label("spin", exact=True).fill("1"); pg.get_by_label("coin_slot", exact=True).fill("0.01")
    pg.get_by_label("need", exact=True).fill("100 * N * N"); pg.get_by_label("max", exact=True).fill("4")
    with pg.expect_response(lambda r: r.url.endswith("/player-level/preview")) as rs:
        pg.get_by_role("button", name="預覽每一級").click()
    pg.wait_for_timeout(300)
    cells = [c.split("\t") for c in pg.locator("main table").last.locator("tbody tr").all_inner_texts()]
    check([[x.strip() for x in c] for c in cells] == [["1", "100"], ["2", "400"], ["3", "900"], ["4", "1,600"]], f"預覽＝100·N·N：{cells}")
    pg.get_by_label("need", exact=True).fill("N ^ 2")
    pg.get_by_role("button", name="預覽每一級").click(); pg.wait_for_timeout(500)
    check(pg.locator("main").get_by_text("公式只能用").count() >= 1, "不合法的公式：顯示伺服器的原因")
    pg.get_by_label("need", exact=True).fill("100 * N * N")
    caught.clear()
    pg.get_by_role("button", name="儲存", exact=True).click(); pg.wait_for_timeout(500)
    check([c[1] for c in caught] == ["/api/v1/admin/settings/player_level_rules"]
          and caught[0][2] == {"value": {"xp": {"spin": 1, "coin_slot": 0.01}, "need": "100 * N * N", "max": 4}}, f"儲存的內容：{caught[:1]}")
    pg.screenshot(path=f"{OUT}/level.png", full_page=True)
    # 試算一位玩家: the dev player with the most spins; spin / coin_slot = the 玩家 page's slot totals (another query)
    ps = pg.evaluate("fetch('/api/v1/admin/players?limit=200').then(r => r.json())")["players"]
    best = max(((x["id"], pg.evaluate(f"fetch('/api/v1/admin/players/{x['id']}/slot').then(r => r.json())")) for x in ps[:40]),
               key=lambda y: y[1]["spins"])
    pg.get_by_label("player_id", exact=True).fill(best[0])
    with pg.expect_response(lambda r: "/player-level/player/" in r.url) as rs:
        pg.get_by_role("button", name="試算", exact=True).click()
    one = rs.value.json(); pg.wait_for_timeout(300)
    n = {r["code"]: r["n"] for r in one["rows"]}
    check(n["spin"] == best[1]["spins"] and n["coin_slot"] == best[1]["paid"].get("coin", 0),
          f"試算：拉霸 {n['spin']} 次、贏 {n['coin_slot']} 金幣＝玩家頁的拉霸統計 {best[1]['spins']} / {best[1]['paid'].get('coin', 0)}")
    page_n = {r.get_attribute("data-code"): r.locator("td").nth(1).inner_text() for r in pg.locator("tr[data-code]").all()}
    check(all(page_n[k] == f"{int(v):,}" for k, v in n.items() if float(v).is_integer()), "頁面每一列的數量＝API")
    check(pg.get_by_test_id("one-sum").inner_text().startswith("還沒儲存規則") == (not one["rules_set"]), "沒存規則時只列數量")
    pg.screenshot(path=f"{OUT}/level_one.png", full_page=True)

    # ----- 6. 商城 › 帳本: 對帳 (read only), numbers = the API's -----
    with pg.expect_response(lambda r: r.url.endswith("/admin/books/check")) as rs:
        pg.goto(HOST + "/zh-TW/game/merch/books", wait_until="networkidle")
    ck = rs.value.json()
    pg.wait_for_timeout(500)
    check(ck.get("ok") is True and all(k["sum"] == 0 for k in ck["kinds"]), f"對帳全部對得上：ok={ck.get('ok')}")
    coin = next((k for k in ck["kinds"] if k["kind"] == "coin"), None)
    row = pg.locator("main table tbody tr", has_text="coin").first.locator("td").all_inner_texts()
    check(coin is not None and [num(x) for x in row[1:5]] == [coin["bank"], coin["player"], coin["maid"], 0], f"金幣列＝API：{row} / {coin}")
    check(pg.get_by_test_id("books-ok").inner_text() == "全部對得上", "頁面顯示「全部對得上」")
    check(pg.locator("main").get_by_text("帳本").count() >= 1, "麵包屑有「帳本」")
    pg.screenshot(path=f"{OUT}/books.png", full_page=True)

    # ----- 7. 遊戲 › SIM: the list = the API, 檢視 drills down to one report's page, ← 報告清單 back, 刪除 blocked -----
    with pg.expect_response(lambda r: r.url.endswith("/admin/e2e/runs")) as rs:
        pg.goto(HOST + "/zh-TW/game/sim", wait_until="networkidle")
    runs = rs.value.json()
    rows = pg.locator("main table tbody tr")
    check(rows.count() == len(runs), f"SIM 清單 {rows.count()} 列＝API {len(runs)} 筆")
    crumb = pg.locator("nav[aria-label=breadcrumb]").inner_text().replace("\n", "").replace(" ", "")
    check(crumb == "MyM8›遊戲›SIM", f"麵包屑 {crumb}")
    pg.screenshot(path=f"{OUT}/sim_list.png", full_page=True)
    one = next(r for r in runs if r["has_report"] and r["flow"] == "sim")   # a sim run with a report
    with pg.expect_response(lambda r: r.url.endswith(f"/admin/e2e/runs/{one['run']}")) as rs:
        rows.filter(has_text=one["id"]).get_by_role("link", name="檢視").click()
        pg.wait_for_url(f"**/zh-TW/game/sim/{one['run']}")
    rep = rs.value.json()
    pg.wait_for_timeout(500)
    head = pg.locator("main h3").inner_text()
    check(head.startswith(f"#{rep['id']}"), f"點「檢視」→ 該份報告的頁面：{head}")
    prow = pg.locator("main table").last.locator("tbody tr")
    check(prow.count() == len(rep["players"]) and all(prow.nth(i).locator("td").first.inner_text() == p["name"]
          for i, p in enumerate(rep["players"])), f"玩家表＝報告：{[p['name'] for p in rep['players']]}")
    n0 = len(caught)
    pg.get_by_label("分鐘數").fill("60")
    pg.locator("main").get_by_role("button", name="儲存").click()
    pg.wait_for_timeout(500)
    check(caught[n0:] == [("PUT", f"/api/v1/admin/e2e/runs/{one['run']}/minutes", {"minutes": 60})], f"分鐘數送出 60（被攔下）：{caught[n0:]}")
    pg.screenshot(path=f"{OUT}/sim_report.png", full_page=True)
    n0 = len(caught)
    pg.once("dialog", lambda d: d.accept())
    pg.locator("main").get_by_role("button", name="刪除").click()
    pg.wait_for_url("**/zh-TW/game/sim")
    check(caught[n0:] == [("DELETE", f"/api/v1/admin/e2e/runs/{one['run']}", None)], f"刪除被攔下，沒送到伺服器：{caught[n0:]}")
    pg.goto(HOST + f"/zh-TW/game/sim/{one['run']}", wait_until="networkidle")
    pg.get_by_role("link", name="← 報告清單").click()
    pg.wait_for_url("**/zh-TW/game/sim")
    check(True, "「← 報告清單」回到清單")
    check(any(r["run"] == one["run"] for r in pg.evaluate("fetch('/api/v1/admin/e2e/runs').then(r => r.json())")), "該次測試還在（沒被刪）")

    check(not errs, f"瀏覽器沒有其他錯誤：{errs[:3]}")
    unset = sorted({m for m in miss})
    check(all(m.startswith("/api/v1/admin/settings/") for m in unset), f"404 只有還沒設的設定：{unset}")
    b.close()

bad = [w for ok, w in results if not ok]
print(f"\n{len(results) - len(bad)} / {len(results)} 通過")
sys.exit(1 if bad else 0)
