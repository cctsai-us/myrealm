"""星表匯入 (owner 12-04 "B"): Yale Bright Star Catalogue (.tdat from NASA HEASARC) -> PUT /api/v1/admin/stars via script/admin.sh.
Usage: python3 script/stars_import.py <heasarc_bsc5p.tdat>. Touches no keys itself; field names come from the file's header."""
import json, subprocess, sys, tempfile                               # rows -> a temp file -> admin.sh
from pathlib import Path                                             # repo paths

src = Path(sys.argv[1]).read_text(encoding="latin-1").splitlines()   # the catalogue as downloaded (plain text)
cols = next(l for l in src if l.startswith("line[1] = ")).split(" = ", 1)[1].split()   # column order, from the file itself
data = src[src.index("<DATA>") + 1: src.index("<END>")]              # the rows between the markers
i = {k: cols.index(k) for k in ("ra", "dec", "vmag", "bv_color")}    # where each field we keep sits
rows = []
for l in data:
    v = l.split("|")                                                 # one star
    ra, dec, mag, bv = (v[i[k]].strip() for k in ("ra", "dec", "vmag", "bv_color"))
    if ra and dec and mag:                                           # a few entries have no position / magnitude: left out
        rows.append({"ra_deg": float(ra), "dec_deg": float(dec), "mag": float(mag), "bv": float(bv) if bv else None})
print("stars read:", len(rows), "of", len(data))
with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
    json.dump(rows, f)                                               # body for the API
root = Path(__file__).resolve().parents[1]
subprocess.run([str(root / "script" / "admin.sh"), "PUT", "/stars", "@" + f.name], check=True)   # through the API
Path(f.name).unlink()                                                # temp file gone
