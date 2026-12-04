"""Owner 12-03: many 模擬玩家 at once for the economy model. Each is a tester marked sim (plays with setting
sim_settings), in its own process and headless browser, playing flows/<flow>.json (random actions) for --minutes.
Per player, in E2E_DIR/<time>-sim/<player id>/: actions.jsonl (balances after every action) and errors.jsonl (with
screenshots). At the end report.html (errors by kind, actions per player) goes to the Mac.
e.g. script/e2e/run.sh sim --players 20 --minutes 60 --flow random"""
import argparse                                                      # --players, --minutes, --flow
import json                                                          # the player list, the jsonl files
import multiprocessing as mp                                         # one process per player
import random                                                        # each player's own draws
import secrets                                                       # new players' names
import string                                                        # 12 letters
import subprocess                                                    # the report to the Mac
import sys                                                           # exit code
import time                                                          # the run's end
from pathlib import Path                                             # folders

from playwright.sync_api import sync_playwright                      # the browsers

import browser                                                       # admin API, open_game, Run, report
import flows                                                         # run_random

PLAYERS = browser.E2E_DIR / "sim_players.json"                       # owner 12-03: the 模擬玩家 ids, reused run after run


def players(n: int) -> list[str]:
    """n 模擬玩家: the ones made before first, new ones made through the admin API (a player without LINE), each
    ticked tester + sim again (her spin count starts again)."""
    ids = json.loads(PLAYERS.read_text()) if PLAYERS.exists() else []
    a = browser.admin()
    while len(ids) < n:
        name = "sim_" + "".join(secrets.choice(string.ascii_letters) for _ in range(12))   # 12 random letters (owner 11-28)
        r = a.post("/players", json={"display_name": name})
        r.raise_for_status()
        ids.append(r.json()["id"])
        PLAYERS.write_text(json.dumps(ids))                          # kept at once: never made twice
    for pid in ids[:n]:
        a.put(f"/players/{pid}/tester", json={"on": True, "sim": True}).raise_for_status()
    return ids[:n]


def one(pid: str, folder: str, flow: str, until: float) -> None:
    """One 模擬玩家 (its own process): sign in with a tester code, play until `until`, errors recorded."""
    out = Path(folder) / pid[-6:]                                    # her folder
    out.mkdir(parents=True)
    rnd = random.Random()                                            # her own draws
    with sync_playwright() as p:
        ref: list = [None]
        code = browser.admin().post(f"/players/{pid}/tester-login").json()["code"]   # a fresh login code
        b, page = browser.open_game(p, code, ref, headless=True)    # no screen: nobody watches
        run = browser.Run(page, code, out, 0)
        run.quiet, ref[0] = True, run                                # only errors and actions are written

        def home() -> None:                                          # a stuck screen: open the game again
            page.goto(browser.GAME, wait_until="domcontentloaded")
            page.evaluate("() => { window.__e2eMarked = false; }")   # the slot screen is marked again
            page.wait_for_timeout(6000)
        page.wait_for_timeout(6000)                                  # the slot screen up
        try:
            flows.run_random(run, flow, until, rnd, home)
        except Exception as e:                                       # the runner broke: an error too
            run.error("runner", type(e).__name__ + ": " + str(e)[:300])
        b.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--players", type=int, required=True, help="how many 模擬玩家 at once")
    ap.add_argument("--minutes", type=float, required=True, help="how long they play")
    ap.add_argument("--flow", default="random", choices=flows.names(), help="the script with `actions` (flows/<name>.json)")
    a = ap.parse_args()
    folder = browser.E2E_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}-sim"   # owner 12-03: one folder per run
    folder.mkdir(parents=True)
    ids = players(a.players)
    until = time.time() + a.minutes * 60
    ps = [mp.Process(target=one, args=(pid, str(folder), a.flow, until)) for pid in ids]
    for x in ps:
        x.start()
    while any(x.is_alive() for x in ps):                             # a line a minute (the owner watches)
        print(f"{time.strftime('%H:%M')} 模擬中：{sum(x.is_alive() for x in ps)} / {len(ps)} 位還在玩，"
              f"錯誤 {sum(len((d / 'errors.jsonl').read_text().splitlines()) for d in folder.iterdir() if (d / 'errors.jsonl').exists())} 筆", flush=True)
        for x in ps:
            x.join(timeout=60 / len(ps))
    errors, players = browser.sim_gather(folder)                    # all players together
    rep = browser.report(folder, "sim", [], not errors, errors, players, a.minutes)   # report.json (admin tab) + report.html
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes", str(rep), f"ms:~/Downloads/e2e_{folder.name}.html"], check=False)
    print(f"完成：{folder}（錯誤 {len(errors)} 筆；報告已送到 Mac：~/Downloads/e2e_{folder.name}.html）", flush=True)
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
