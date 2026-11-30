"""Gray mask (owner: black too hard to see): the 2.5D pass keeps turning the crimson edit into a human face. Base = the already approved white nf55 mask (right faceted
old-mask shape, no lips problem); Qwen-Edit (ai-02/0) only recolours it to crimson. Writes black_gray2front_edit.png; the 2.5D pass runs after."""
import sys
from pathlib import Path
from PIL import Image
OUT = Path(sys.argv[1]); src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
sys.argv = ["chain", "bandit", str(OUT)]; exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"
im = Image.open(OUT / "nf55_blank_front_full.png").convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im)
p = ("Change only the colour of this mask to a solid medium-dark slate gray, clearly darker than white (about 45 percent brightness), matte. Keep everything else exactly the same: the same angular faceted shape, the same narrow eye slits with "
     "a faint blue glow, the same thin gold crack from the forehead down through the right eye to the chin, the same thin mouth line. No lips, no new facial details. Plain white background.")
edit(bg.convert("RGB"), p, 1592321, (1024, 1024)).convert("RGB").save(OUT / "black_gray2front_edit.png"); log("gray2 edit ok")
