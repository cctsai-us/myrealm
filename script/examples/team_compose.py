"""Team picture probe (CC 2026-11-27): stack 4 posed cut-outs (RGBA from the 2.5D pass) by the layout in
pose_edit_probe.json "team". Usage: ... team_compose.py <out.png> <slot1.png> <slot2.png> <slot3.png> <slot4.png>"""
import json, sys                                                     # layout, args
from pathlib import Path                                             # files

from PIL import Image                                                # stacking

T = json.loads(Path("backend/data/templates/render/pose_edit_probe.json").read_text(encoding="utf-8"))["team"]   # layout


def main(out: str, files: list[str]) -> None:
    W, H = T["width"], T["height"]                                   # canvas (as team.webp)
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))                 # transparent: the app draws the background and UI
    base_h = int(H * (1 - T["top"]))                                 # the front maid's shown height
    for s, f in sorted(zip(T["slots"], files), key=lambda t: t[0]["z"]):   # back to front
        im = Image.open(f).convert("RGBA")                           # her cut-out (fixed camera: same scale for every maid)
        im = im.crop((0, 0, im.width, int(im.height * T["crop_top"])))   # keep the top part (cards cover the rest)
        h = int(base_h * s["scale"])                                 # her size
        im = im.resize((int(im.width * h / im.height), h), Image.LANCZOS)
        canvas.alpha_composite(im, (int(W * s["x"] - im.width / 2), H - h - int(H * s.get("lift", 0))))   # centered on x, standing on the bottom, back row lifted
    canvas.save(out)                                                 # RGBA
    print(out, flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:6])
