"""Duel v12w steps 2-3 (coordinator): approved looks ONE PERSON AT A TIME on a weapon-correct composition. Plain Qwen-Image-Edit-2511 on ai-02/0:
edit A changes only the maid (ref = approved maid sprite), pasted back through a feathered left box; edit B on that result changes only the bandit
(ref = approved bandit_01 sprite), pasted back through a feathered right box. Then the 2.5D Anima pass 0.4 + RMBG, anima pinned round-robin
ai-02/2 / ai-01/3 / ai-02/3. Args: out_dir seed comp_png..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, SEED, COMPS = Path(sys.argv[1]), int(sys.argv[2]), [Path(p) for p in sys.argv[3:]]; OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
R = Path("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo")
REFS = {"maid": flat(Image.open(R / "maid_fight_jitte_v2.png")), "bandit": flat(Image.open(R / "b01_naginata_25d_0.55.png"))}   # approved sprites
KEEP = ("Keep everything else in picture 1 exactly the same: the same poses, body angles, positions, sizes, shadows, white background, the other person unchanged, "
        "and the man's naginata unchanged: one long wooden pole with a single curved blade at the far end. No swords, no extra weapons. ")
PROMPT = {"maid": "Change only the woman on the left so she looks exactly like the woman in picture 2: the same face, brown hair in TWO low twin ponytails, one on each side, "
                  "white hachimaki headband, light blue-white kosode tucked up with tasuki cord, orange sash, white shin wraps, sandals with orange straps. Her weapon becomes the jitte from picture 2: SHORT, only about as long as her forearm, an iron rod with a red wrapped grip and one small side hook prong near the grip; she grips it in her raised right hand, her left palm braced against the rod, the naginata pole resting on it. Remove any long pole or second blade from her hands. " + KEEP,
          "bandit": "Change only the masked man on the right so he looks exactly like the man in picture 2: the same smooth flat white full-face mask with narrow slanted blue-glowing eye slits, "
                    "a thin straight mouth line and a thin GOLD crack running from the top of the mask through the right eye, dark indigo headband knotted at the side above the mask, "
                    "short messy jet-black hair, blue-green kosode with the collar closed, white trousers with green knee patches, white shin wraps, straw sandals. " + KEEP}
def box(size, who):   # feathered paste-back region for one person (composition: maid left, bandit right; boundary x~600)
    m = Image.new("L", size, 0); d = ImageDraw.Draw(m); w, h = size
    d.rectangle([0, 380, 590, h] if who == "maid" else [600, 0, w, h], fill=255)
    return m.filter(ImageFilter.GaussianBlur(14))
def edit(im, who, seed):
    g = tpl("outfit_edit")
    g["21"]["inputs"]["image"] = f"wi1_{who}_{seed}.png"; g["22"]["inputs"]["image"] = f"wi2_{who}_{seed}.png"
    g["5"]["inputs"]["prompt"] = PROMPT[who]; g["6"]["inputs"]["prompt"] = ""
    g["7"]["inputs"]["width"], g["7"]["inputs"]["height"] = im.size
    g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "duel12wi"
    ed = run("comfyui_edit", g, "ai-02/0", {f"wi1_{who}_{seed}.png": b64(im), f"wi2_{who}_{seed}.png": b64(REFS[who])}).convert("RGB").resize(im.size)
    return Image.composite(ed, im, box(im.size, who))
def one(a):
    k, cp = a; seed = SEED + k
    try:
        comp = Image.open(cp).convert("RGB"); st = cp.stem
        if (OUT / f"{st}_mb{seed}_25d.png").exists(): return
        MP, BP = OUT / f"{st}_m{seed}.png", OUT / f"{st}_mb{seed}.png"
        m = Image.open(MP).convert("RGB") if MP.exists() else edit(comp, "maid", seed); m.save(MP)
        b = Image.open(BP).convert("RGB") if BP.exists() else edit(m, "bandit", seed + 500); b.save(BP)
        a2 = tpl("new_maid")
        a2["5"]["inputs"]["text"] = ("mymaid25d, 2.5D semi-realistic, realistic lighting and shading, two people fighting, a young woman with brown twin ponytails and white headband "
                                     "in a light blue-white kosode with orange sash blocking with a short iron jitte, a man in a white full-face mask with a gold crack and blue-green kosode "
                                     "leaping with a naginata, full body, white background")
        a2["6"]["inputs"]["text"] = "flat color, lowres, blurry, extra limbs, extra weapons, katana, sword, bare skin, revealing clothes, text, watermark, blonde hair"
        a2["8"]["inputs"]["seed"] = seed + 1; a2["10"]["inputs"]["filename_prefix"] = "duel12wi25"
        a2["20"] = {"class_type": "LoadImage", "inputs": {"image": f"wi25_{seed}.png"}}; a2["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        a2["8"]["inputs"]["latent_image"] = ["21", 0]; a2["8"]["inputs"]["denoise"] = 0.4; del a2["7"]
        a2["30"] = RMBG("9"); a2["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", a2, ("ai-02/2", "ai-01/3")[k % 2], {f"wi25_{seed}.png": b64(b)}).save(OUT / f"{st}_mb{seed}_25d.png"); log(st, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(cp.name, seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, enumerate(COMPS)))
log("DONE")
