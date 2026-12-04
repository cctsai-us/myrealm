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
    check(pg.locator("main table a").all_inner_texts() == ["規則", "商城"], "遊戲頁列出 規則、商城")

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
    st.locator("input").nth(1).fill("10")                            # 每小時回復 (not saved: the PUT is caught)
    sums = pg.locator("table", has=pg.locator("caption", has_text="試算"))
    got = sums.locator("tbody tr").first.locator("td").nth(1).inner_text()
    check(num(got) == smax / 10, f"體力上限 {smax:g}、每小時回復 10 → 0→滿 {got} 小時")
    caught.clear(); pg.get_by_role("button", name="儲存").click(); pg.wait_for_timeout(800)
    check(caught == [("PUT", "/api/v1/admin/settings/stamina_regen_per_hour", {"value": 10})], f"儲存只送改過的那一項：{caught}")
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
    for b_ in pg.locator("section", has=pg.locator("h2", has_text="出擊獎勵")).get_by_role("button", name="儲存").all():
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

    check(not errs, f"瀏覽器沒有其他錯誤：{errs[:3]}")
    unset = sorted({m for m in miss})
    check(all(m.startswith("/api/v1/admin/settings/") for m in unset), f"404 只有還沒設的設定：{unset}")
    b.close()

bad = [w for ok, w in results if not ok]
print(f"\n{len(results) - len(bad)} / {len(results)} 通過")
sys.exit(1 if bad else 0)
