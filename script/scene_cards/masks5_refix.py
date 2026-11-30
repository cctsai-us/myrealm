"""Fix two front edits that failed review: black (human-like nose/lips and wide white eyes instead of narrow blue-glow slits) and crimson (a skin-coloured
fragment at the right edge). Base = the completed blank front edit (whole mask, approved old-mask shape). Qwen-Edit ai-02/0. Writes <id>_front_edit_v2.png."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
OUT = Path(sys.argv[1]); src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
sys.argv = ["chain", "bandit", str(OUT)]; exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"
base = Image.open(OUT / "blank_front_edit.png").convert("RGB")
COL = {"black": "plain glossy black", "crimson": "plain crimson red"}
def one(a):
    i, lid = a
    try:
        p = (f"Keep this exact mask: the same angular faceted shape, size and front angle, the same upward-slanted NARROW eye slits with a faint blue glow inside, "
             f"the same thin gold crack from the forehead down through the right eye, the same thin straight mouth line. Only change its colour to {COL[lid]}. "
             "No nose bridge, no lips, no human face details, nothing else at the edges. Plain white background.")
        edit(base, p, 1592100 + i, (1024, 1024)).convert("RGB").save(OUT / f"{lid}_front_edit_v2.png"); log(lid, "edit v2 ok")
    except Exception as e:  # noqa: BLE001
        log(lid, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, [(0, "black"), (1, "crimson")]))
log("DONE")
