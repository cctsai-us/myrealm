#!/usr/bin/env python3
"""商業區建築匯入 on squares (owner 12-05): reads one area's squares (POST /commerce/{id}/plots/build made them) and its metro's
Metros params through the API; walks every street side in square order and puts a cute-kit building on a run of squares:
squares per building drawn from --squares (owner: 1=70 2=30), a run never goes round a corner / a gap (the server's own
rule), depth from --lot_d, floors from Metros blocks.floors_mix, look from look.styles, leasing (招租中) under 4 floors.
Skipped: squares within --clear_m of the center landmark. Position, facing and width come from the squares on the server
(address = square_id_n). POST /commerce/{id}/buildings/import (replaces the list), then read back.
Usage: script/commerce_import.py <id> --squares 1=70 2=30 --lot_d 12 16 --clear_m 50 [--seed X]"""
import argparse, math, random, sys                                   # args, geometry, draws
from pathlib import Path                                             # backend on the path
from types import SimpleNamespace                                    # API rows -> the server rule's objects

sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from admin_api import api                                            # script/admin.sh from Python
from controller.commerce import _run, to_xz                          # the server's own "n squares in a row" rule; lat/lon -> metres
from helper.errors import AppError                                   # a run that is not allowed

p = argparse.ArgumentParser(); p.add_argument("commerce")
p.add_argument("--squares", nargs="+", required=True); p.add_argument("--lot_d", type=float, nargs=2, required=True)
p.add_argument("--clear_m", type=float, required=True); p.add_argument("--seed")
a = p.parse_args(); rnd = random.Random(a.seed or a.commerce)       # same area = same town
sq_w = [(int(k), float(v)) for k, v in (x.split("=") for x in a.squares)]   # squares -> weight
c = api("GET", f"/commerce/{a.commerce}")["commerce"]; v = api("GET", f"/metros/{c['metro']}/view")["view"]
lat0, lon0 = v["center"]["lat"], v["center"]["lon"]; mix = v["blocks"]["floors_mix"]; styles = len(v["look"]["styles"])
plots = [SimpleNamespace(**q) for q in api("GET", f"/commerce/{a.commerce}/plots")["plots"]]


def pick(table):                                                     # one entry by weight
    u = rnd.uniform(0, sum(w for _, w in table))
    for x, w in table:
        u -= w
        if u < 0: return x
    return table[-1][0]


def floors() -> int:                                                 # a range by its pct, then a floor count in it
    return rnd.randint(*pick([(m["floors"], m["pct"]) for m in mix]))


sides: dict = {}                                                     # (street, side) -> its squares in number order
for q in plots:
    if math.hypot(*to_xz(lat0, lon0, q.lat, q.lon)) >= a.clear_m: sides.setdefault((q.street["zh_tw"], q.side), []).append(q)
rows = []
for key, qs in sides.items():
    qs.sort(key=lambda q: q.no); i = 0
    while i < len(qs):
        n = pick(sq_w)
        while n > 1:                                                 # shrink until the run is allowed (same rule as the server)
            try: _run(qs, qs[i].square_id, n); break
            except AppError: n -= 1
        fl = floors()
        rows.append({"address": f"{qs[i].square_id}_{n}", "lat": 0, "lon": 0, "rot_deg": 0, "w_m": 0,   # geometry: the server fills it from the squares
                     "d_m": round(rnd.uniform(*a.lot_d), 2), "floors": fl, "style": rnd.randrange(styles), "model": None,
                     "sign": None, "status": "vacant", "leasing": fl < 4, "lessee": None})
        i += n                                                       # the next building starts on the next square
print("squares", len(plots), "buildings", len(rows), {n: sum(r["address"].endswith(f"_{n}") for r in rows) for n, _ in sq_w},
      api("POST", f"/commerce/{a.commerce}/buildings/import", rows))
back = api("GET", f"/commerce/{a.commerce}/buildings")["buildings"]   # read back
print("read back", len(back), "floors %", {f"{m['floors'][0]}-{m['floors'][1]}": round(100 * sum(m['floors'][0] <= b['floors'] <= m['floors'][1] for b in back) / max(1, len(back))) for m in mix})
