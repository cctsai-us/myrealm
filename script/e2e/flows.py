"""The flow runner (owner 12-03): runs a flow script, script/e2e/flows/<name>.json, step by step. No flow lives here:
the steps (tap / read / wait, and what to expect on screen) are all in the script. Positions come from the game's own
screen data (/api/v1/screens/<code>, boxes in % of the 9:16 stage), values from the APIs the game uses.
Every `expect` compares what the server gave with what the page drew, so a FAIL says which side is wrong."""
import json                                                          # the flow scripts
import re                                                            # path parts like rewards[kind=sortie]
import random                                                        # repeat: [min, max] taps
import time                                                          # wait_until, closed
from pathlib import Path                                             # the scripts folder

import httpx                                                         # the public screen data

DIR = Path(__file__).parent / "flows"                                # owner 12-03: scripts in the repo, one .json per flow
SCREENS = "https://mymaid-dev1.yoii.ai/api/v1/screens/{}"            # a screen's boxes (x, y, w, h in % of its 9:16 stage)
LANG = "zh_tw"                                                       # the game page is /zh-TW/: texts are checked in zh_tw
_cache: dict[str, dict] = {}                                         # screen code -> its boxes


def names() -> list[str]:
    """The flows there are: one per script file."""
    return sorted(p.stem for p in DIR.glob("*.json"))


def _boxes(code: str) -> dict:
    """The screen's boxes by id, read once per run from the same API the game reads."""
    if code not in _cache:
        from browser import cf                                       # the Cloudflare Access headers
        _cache[code] = {b["id"]: b for b in httpx.get(SCREENS.format(code), headers=cf(), timeout=30).json()["boxes"]}
    return _cache[code]


def _stages(run) -> list[list]:
    """Every 9:16 (or taller, "fill") stage on the page now [x, y, w, h, seen_at_start] (ScreenView draws each screen
    in one), in page order. The first call marks the ones there at the start (the slot screen, the top bar)."""
    return run.page.evaluate("""() => { const all = [...document.querySelectorAll('div')].filter(d => { const s = getComputedStyle(d),
      r = d.getBoundingClientRect(); return s.overflow === 'hidden' && r.width > window.innerWidth * 0.9 && r.height / r.width > 16 / 9 - 0.01; });
      if (!window.__e2eMarked) { all.forEach(d => d.dataset.e2eBase = '1'); window.__e2eMarked = true; }
      return all.map(d => { const r = d.getBoundingClientRect(); return [r.x, r.y, r.width, r.height, d.dataset.e2eBase === '1']; }); }""")


def _new(run) -> list[list]:
    """The screens opened after the start (出擊準備, 對戰 …), page order."""
    return [s for s in _stages(run) if not s[4]]


def rect(run, step: dict) -> list[float]:
    """Where a step's box is on the page [x, y, w, h]. stage: main = the slot screen, top = the shared top bar,
    new (default for every other screen) = the newest screen opened over them."""
    b, st = _boxes(step["screen"])[step["box"]], _stages(run)
    stage = step.get("stage") or ("main" if step["screen"] == "home" else "new")
    nine = [s for s in st if s[4] and abs(s[3] / s[2] - 16 / 9) < 0.01]   # the slot screen, then the top bar
    x0, y0, w, h = ({"main": nine[0], "top": nine[-1]}.get(stage) or [s for s in st if not s[4]][-1])[:4]
    return [x0 + b["x"] / 100 * w, y0 + b["y"] / 100 * h, b["w"] / 100 * w, b["h"] / 100 * h]


def val(run, expr):
    """A value from the script: a number / list as it is, or a path into what earlier steps read, e.g.
    "b.battle.me.pose" or "s.rewards[kind=sortie].amount" (a filter gives a list; numbers in a list are summed by
    the expects that want one number). A text in 4 languages gives its zh_tw."""
    if not isinstance(expr, str):
        return expr                                                  # a literal from the script (-1, true …)
    head, *parts = expr.split(".")
    if head not in run.vars:
        return expr                                                  # not a path: a plain word (a symbol id …)
    v = run.vars[head]
    for p in parts:
        m = re.fullmatch(r"(\w+)\[(\w+)=([^\]]+)\]", p)             # rewards[kind=sortie]
        key = m.group(1) if m else p
        v = [x.get(key) if isinstance(x, dict) else None for x in v] if isinstance(v, list) else (v or {}).get(key)
        if m and isinstance(v, list):
            v = [x for x in v if isinstance(x, dict) and str(x.get(m.group(2))) == m.group(3)]
    if isinstance(v, dict) and LANG in v:
        v = v[LANG]                                                  # a 4-language text: what the zh-TW page shows
    return v


def _drawn(run, r: list[float]) -> dict:
    """What the page drew inside a rect: its texts and its pictures (img src or CSS background), visible ones only."""
    return run.page.evaluate("""([x, y, w, h]) => { const inside = (e) => { const r = e.getBoundingClientRect(), cx = r.x + r.width / 2,
        cy = r.y + r.height / 2, s = getComputedStyle(e); return r.width > 2 && r.height > 2 && cx >= x && cx <= x + w && cy >= y && cy <= y + h
        && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0.05; };
      const els = [...document.querySelectorAll('body *')].filter(inside);
      const texts = els.filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())).map(e => e.textContent.trim());
      const pics = els.map(e => e.tagName === 'IMG' ? (e.complete && e.naturalWidth > 0 ? e.src : '') :
        ((getComputedStyle(e).backgroundImage.match(/url\\("?([^")]+)"?\\)/) || [])[1] || '')).filter(Boolean);
      return { texts, pics }; }""", r)


def _same_pic(src: str, want: str) -> bool:
    """A drawn picture is the wanted one: same asset id (the last part of /api/v1/assets/<id>)."""
    return bool(want) and want.rstrip("/").split("/")[-1].split("?")[0] in src


def _bad(run, step, why: str, r=None) -> None:
    """A FAIL with the box framed in red on its screenshot."""
    run.check(_label(step), False, why, frame=r)


def _label(step: dict) -> str:
    """A step's name in the report, made from the step itself (no names typed in the script)."""
    where = f"{step['screen']}.{step['box']}" if "box" in step else step.get("screen") or step.get("api") or step.get("a") or step.get("ms") or step.get("at") or ""
    return f"{'expect ' + step['expect'] if 'expect' in step else step['do']} {where}".strip()


def _do(run, s: dict) -> None:
    """One action step."""
    d, page = s["do"], run.page
    if d == "wait":
        page.wait_for_timeout(int(s["ms"]))
    elif d == "wait_until":                                          # e.g. the fight clock's end
        end = float(val(run, s["at"])) + int(s.get("plus_ms", 0))
        while time.time() * 1000 < end:
            page.wait_for_timeout(500)
    elif d == "read":                                                # "admin:/…" = the admin API, else the player API
        run.vars[s["as"]] = run.admin_api(s["api"][6:]) if s["api"].startswith("admin:") else run.api(s["api"])
    elif d in ("tap", "tap_each"):
        r = [s["page_at"][0] / 100 * page.viewport_size["width"], s["page_at"][1] / 100 * page.viewport_size["height"], 0, 0] if "page_at" in s else rect(run, s)   # page_at: [x%, y%] of the page, for parts drawn without a screen box (the inbox's rows)
        n = int(val(run, s.get("count", 1)) or 0) if d == "tap_each" else 1
        if s.get("repeat"):                                          # owner 12-03: a person taps a random number of times, e.g. [0, 4]
            n = random.randint(*s["repeat"])
        for i in range(n):                                           # tap_each: n taps spread across the box
            x, y = r[0] + r[2] * (i + 0.5) / max(1, n), r[1] + r[3] / 2
            before = page.screenshot()                               # to see whether the tap changed anything
            if s.get("capture"):                                     # keep the server's answer to this tap
                with page.expect_response(lambda q: s["capture"] in q.url and q.request.method == "POST", timeout=15000) as resp:
                    page.mouse.click(x, y)
                run.vars[s["as"]] = resp.value.json()
            else:
                page.mouse.click(x, y)
            page.wait_for_timeout(int(s.get("then_ms", 1500)))      # the page reacts
            if page.screenshot() == before:                          # owner 12-03: a tap that did nothing is recorded
                run.error("no_change", f"{_label(s)}：點了畫面沒有任何變化", [x, y, 4, 4])
    else:
        raise ValueError(f"unknown do: {d}")
    run.check(_label(s), True)                                       # actions are listed too (with their screenshot)


def _expect(run, s: dict) -> None:
    """One check: what the server gave vs what the page drew."""
    e = s["expect"]
    if e in ("text", "image", "image_count"):
        r = rect(run, s)
        got = _drawn(run, r)
        want = [val(run, x) for x in s["is"]] if isinstance(s.get("is"), list) else val(run, s.get("is"))   # a list: each part must show
        if e == "text":
            parts = want if isinstance(want, list) else [want]
            if any(p in (None, "", {}) for p in parts):
                return _bad(run, s, f"後端沒資料（{s.get('is')} = {want!r}）", r)
            miss = [p for p in parts if not any(str(p) in t for t in got["texts"])]
            return _bad(run, s, f"畫面沒顯示 {miss}；格子裡的字：{got['texts'][:6]}", r) if miss else run.check(_label(s), True, str(parts))
        if e == "image":
            if not want:
                return _bad(run, s, f"後端沒資料（{s.get('is')} = {want!r}）", r)
            ok = any(_same_pic(p, want) for p in got["pics"])
            return run.check(_label(s), True, want) if ok else _bad(run, s, f"畫面沒畫出 {want}；格子裡的圖：{len(got['pics'])} 張", r)
        pic = _boxes(s["screen"])[s["picture_of"]].get("image") or ""   # e.g. the screen's bundle_open picture
        n, need = sum(_same_pic(p, pic) for p in got["pics"]), int(val(run, s["count"]) or 0)
        return run.check(_label(s), True, f"{n} / {need}") if n >= need else _bad(run, s, f"{s['picture_of']} 只畫了 {n} / {need}", r)
    if e == "closed":                                                # the screen opened over the slot goes away
        t0 = time.time()
        while time.time() - t0 < int(s["within_ms"]) / 1000:
            if not _new(run):
                return run.check(_label(s), True, f"{round(time.time() - t0, 1)} 秒")
            run.page.wait_for_timeout(300)
        return _bad(run, s, f"{s['within_ms']} ms 內沒有關掉")
    if e == "same":
        a, b = val(run, s["a"]), val(run, s["b"])
        a, b = (a[0] if isinstance(a, list) and len(a) == 1 and isinstance(a[0], list) else a), (b[0] if isinstance(b, list) and len(b) == 1 and isinstance(b[0], list) else b)
        return run.check(_label(s), a == b, f"{a} vs {b}")
    if e == "number":                                                # a - minus == is (lists summed)
        num = lambda v: sum(x or 0 for x in v) if isinstance(v, list) else (v or 0)
        a, m, want = num(val(run, s["a"])), num(val(run, s.get("minus", 0))), num(val(run, s["is"]))
        return run.check(_label(s), a - m == want, f"{m} → {a}（應變 {want}，實際 {a - m}）")
    raise ValueError(f"unknown expect: {e}")


def _steps(run, steps: list[dict]) -> None:
    """Run steps in order; a step that cannot run is a FAIL and the rest are skipped."""
    for s in steps:
        try:
            _expect(run, s) if "expect" in s else _do(run, s)
        except Exception as e:
            run.check(_label(s), False, type(e).__name__ + ": " + str(e)[:200])
            return


def run_flow(run, name: str) -> None:
    """Run every step of flows/<name>.json in order."""
    _steps(run, json.loads((DIR / f"{name}.json").read_text())["steps"])


def run_random(run, name: str, until: float, rnd, home) -> None:
    """Owner 12-03: play like a person until `until` (unix s). flows/<name>.json lists `actions`, each with a weight,
    what it needs (balances, e.g. {"sortie": 1}) and its steps (or "flow": another script); the next action is drawn
    by weight among those she can do now, then a pause drawn from `pause_ms`. After every action her balances are
    recorded (the economy data); a screen left open is recorded as stuck and the game is opened again (home())."""
    sc = json.loads((DIR / f"{name}.json").read_text())
    while time.time() < until:
        bal = run.api("/slot")["balances"]                           # what she has now
        can = [a for a in sc["actions"] if all(int(bal.get(k) or 0) >= int(v) for k, v in (a.get("needs") or {}).items())]
        if not can:                                                  # nothing she can do: wait like a person would
            run.page.wait_for_timeout(int(sc["idle_ms"]))
            continue
        a = rnd.choices(can, weights=[float(x["weight"]) for x in can])[0]
        t0 = time.time()
        _steps(run, a.get("steps") or json.loads((DIR / f"{a['flow']}.json").read_text())["steps"])
        run.action(a["id"], round(time.time() - t0, 1))              # actions.jsonl: time, action, balances after
        if _new(run):                                                # a screen still open over the slot
            run.error("stuck", f"{a['id']} 做完畫面沒有回到拉霸")
            home()                                                   # open the game again
        run.page.wait_for_timeout(int(rnd.uniform(*sc["pause_ms"])))
