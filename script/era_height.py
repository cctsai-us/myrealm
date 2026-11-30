"""Owner 11-27: figures have different heights. Places each transparent figure picture on one shared canvas, scaled by its
own height_cm (era.json figure design.height_cm) against one reference height, feet on the same ground line.
Output: <dir>_h/<same name>. Nothing about any era is written here; the reference is the tallest figure of the era.
python script/era_height.py <era.json> <dir of 2.5D transparent pictures>"""
import json, sys
from pathlib import Path
from PIL import Image

ERA, SRC = Path(sys.argv[1]), Path(sys.argv[2]); OUT = SRC.parent / (SRC.name + "_h"); OUT.mkdir(exist_ok=True)
era = json.loads(ERA.read_text(encoding="utf-8"))
H = {f["id"]: (f.get("design") or {}).get("height_cm") for f in era["universe"]["figure"]}
REF = max(h for h in H.values() if h)                                 # the tallest figure fills the canvas height
for p in sorted(SRC.glob("*.png")):
    fid = p.stem.removeprefix("person_").removeprefix("figure_").removesuffix("_normal").removesuffix("_battle_suit")
    h = H.get(fid)
    im = Image.open(p).convert("RGBA"); W, HH = im.size
    if not h:
        im.save(OUT / p.name); print(p.name, "no height, kept"); continue
    a = im.getchannel("A"); bb = a.getbbox()
    px = a.load(); x0, y0, x1, y1 = bb
    rows = [sum(1 for x in range(x0, x1, 2) if px[x, y] > 128) * 2 for y in range(y0, y1)]
    top = next(i for i, w in enumerate(rows) if w > W * 0.06) + y0     # head top: first wide row (thin spears/staffs skipped)
    body = im.crop((x0, top, x1, y1))                                 # the person, head to feet
    th = int(HH * 0.94 * h / REF)                                     # her/his height on the shared canvas
    body = body.resize((max(1, int(body.width * th / body.height)), th), Image.LANCZOS)
    canvas = Image.new("RGBA", (W, HH), (0, 0, 0, 0))
    canvas.alpha_composite(body, ((W - body.width) // 2, int(HH * 0.97) - th))   # same ground line for everyone
    canvas.save(OUT / p.name); print(p.name, h, "cm")
