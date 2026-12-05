#!/usr/bin/env python3
"""商業區真實道路 (owner 12-05 "I WANT THE REAL MAP"): one area's streets from OpenStreetMap (Overpass), as they are, then
PUT /commerce/{id} with streets + kind_w_m. Only the kinds given; width = OSM `width` when it is a number, else kind_w_m.
Street names (owner 12-05, squares): OSM name tags in 4 languages, a missing one stays "" (never translated); unnamed = null.
Also writes plot_w_m / gap_m (one square's frontage, the gap between buildings) as given.
Usage: script/commerce_osm.py <commerce id> --kind_w primary=24 secondary=18 tertiary=14 residential=8 service=5 --plot_w 14 --gap 2"""
import argparse, json, re, sys, time, urllib.parse, urllib.request   # args, Overpass
sys.path.insert(0, __import__("os").path.dirname(__file__))
from admin_api import api                                            # script/admin.sh from Python

OVERPASS = "https://overpass-api.de/api/interpreter"                 # the public OSM query service
p = argparse.ArgumentParser(); p.add_argument("commerce"); p.add_argument("--kind_w", nargs="+", required=True)
p.add_argument("--plot_w", type=float, required=True); p.add_argument("--gap", type=float, required=True)
a = p.parse_args(); kw = {k: float(v) for k, v in (x.split("=") for x in a.kind_w)}   # kind -> default width
c = api("GET", f"/commerce/{a.commerce}")["commerce"]
poly = " ".join(f"{la} {lo}" for la, lo in c["boundary"])            # Overpass poly filter: "lat lon lat lon …"
q = f'[out:json][timeout:90];way["highway"~"^({"|".join(kw)})$"](poly:"{poly}");out geom;'
for k in range(5):                                                   # the public server is often busy
    try:
        req = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "district-map-tool/1.0"})
        ways = json.load(urllib.request.urlopen(req, timeout=120))["elements"]; break
    except Exception as e: print("overpass", type(e).__name__); time.sleep(10)
else: sys.exit("overpass failed")
num = lambda s: float(m.group()) if s and (m := re.match(r"^\d+(\.\d+)?$", s.strip())) else None   # "12" / "12.5" only


def names(t: dict) -> dict | None:                                   # OSM tags -> 4 languages; a missing language stays "" (never translated)
    if not t.get("name"): return None                                # unnamed: no squares
    return {"en": t.get("name:en", ""), "ja": t.get("name:ja", ""), "zh_tw": t.get("name:zh-Hant") or t.get("name:zh-TW") or t["name"],
            "zh_cn": t.get("name:zh-Hans") or t.get("name:zh-CN") or ""}


streets = [{"osm": w["id"], "name": names(w["tags"]), "kind": w["tags"]["highway"], "w_m": num(w["tags"].get("width")) or kw[w["tags"]["highway"]],
            "pts": [[g["lat"], g["lon"]] for g in w["geometry"]]} for w in ways]
row = {k: v for k, v in c.items() if k not in ("id", "updated_at", "layout")}
out = api("PUT", f"/commerce/{a.commerce}", {**row, "streets": streets, "kind_w_m": kw, "plot_w_m": a.plot_w, "gap_m": a.gap})["commerce"]
print("streets", len(streets), "read back", len(out["streets"]), "same", out["streets"] == streets, "kinds", {k: sum(s["kind"] == k for s in streets) for k in kw},
      "pieces inside", len(out["layout"]["streets"]), "named", sum(bool(s["name"]) for s in streets),
      "plot_w_m", out["plot_w_m"], "gap_m", out["gap_m"])
