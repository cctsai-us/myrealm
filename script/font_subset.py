"""A small font with only the letters of every era and site name (owner 11-29: era/site titles in 隸書, fast to load).
Reads the names through the admin API (every language of each name), keeps those characters (+ extra), writes a TTF
into the player app's assets; the app bundles it (web and native). Run again after adding an era or a site.

  python3 script/env_run.py envs/.env.dev ~/anaconda3/envs/qt/bin/python script/font_subset.py \
      --font <source .ttf> --out game/assets/fonts/AoyagiReishoTitle.ttf --extra "·・"
"""
import argparse
import os

import httpx
from fontTools import subset

ap = argparse.ArgumentParser()
ap.add_argument("--font", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--extra", default="")
a = ap.parse_args()
H = {"X-Admin-Key": os.environ["ADMIN_KEY"]}
U = "http://127.0.0.1:4800/api/v1/admin"
text = set(a.extra)
for path in ("/eras", "/sites"):
    for row in httpx.get(U + path, headers=H, timeout=60).json():
        for v in (row.get("name") or {}).values():                   # every language of the name
            if isinstance(v, str):
                text |= set(v)
opts = subset.Options(); opts.layout_features = ["*"]; opts.name_IDs = ["*"]; opts.notdef_outline = True
opts.drop_tables += ["gasp", "mort", "morx", "kern"]                # old tables some free fonts carry: not needed to draw
font = subset.load_font(a.font, opts)
sub = subset.Subsetter(opts); sub.populate(text="".join(sorted(text))); sub.subset(font)
os.makedirs(os.path.dirname(a.out), exist_ok=True)
subset.save_font(font, a.out, opts)
print(len(text), "characters ->", a.out, os.path.getsize(a.out), "bytes")
