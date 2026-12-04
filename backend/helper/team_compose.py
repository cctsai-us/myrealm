"""Paste cut-out maids (RGBA) by a team layout (data/global/poses/team_layouts.json): no AI, faces unchanged (owner 11-29).
Used by worker/render.py (kind "team") and script/maid_team_compose.py.
Owner 11-29 (outlines around hair and bodies): each cut-out's edge is cleaned before pasting (alpha pulled in by
edge_erode_px, half-transparent edge pixels take the colour of the solid pixels next to them, so no white fringe), and
seams() gives the mask of the joins so the 2.5D pass repaints only the joins, never the approved pictures themselves."""
import io                                                            # bytes in, bytes out

import numpy as np                                                   # edge colour clean-up
from PIL import Image, ImageFilter                                   # pictures, min/max filters


def _clean(im: Image.Image, px: int) -> Image.Image:                 # remove the light fringe of a cut-out
    if px <= 0:                                                      # layout says no clean-up
        return im
    a = im.getchannel("A").filter(ImageFilter.MinFilter(2 * px + 1))   # alpha pulled in by px
    rgba = np.asarray(im, dtype=np.float32)
    solid = (rgba[..., 3] >= 250).astype(np.float32)                 # pixels that are fully her
    k = 2 * px + 5                                                   # look this far for a solid neighbour
    def box(x):                                                      # sum over a k x k square (summed-area table)
        r = k // 2
        c = np.pad(x, ((r + 1, r), (r + 1, r))).cumsum(0).cumsum(1)
        return c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    w = box(solid)                                                   # how many solid neighbours
    rgb = rgba[..., :3].copy()
    for c in range(3):                                               # neighbour colour = mean of solid neighbours
        nb = box(rgba[..., c] * solid)
        edge = (solid == 0) & (w > 1e-3)                             # half-transparent pixels with solid neighbours
        rgb[..., c][edge] = nb[edge] / w[edge]
    out = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    out.putalpha(a)                                                  # the pulled-in alpha
    return out


def _placed(pics: list[bytes], lay: dict):                           # each slot's picture, resized, and where it goes (back to front)
    W, H = lay["width"], lay["height"]
    for i in sorted(range(len(lay["slots"])), key=lambda i: lay["slots"][i]["z"]):   # back to front
        s = lay["slots"][i]                                          # this slot
        im = Image.open(io.BytesIO(pics[i])).convert("RGBA")         # her cut-out
        if lay.get("fit") == "frame":                                # owner 12-04: every character by its own outline (era pictures
            x0, y0, x1, y1 = im.getchannel("A").getbbox()            # leave room by height; non-era maids fill the frame)
            im = im.crop((x0, y0, x1, y1))                           # the figure only
            k = s["h"] * H / im.height                               # figure height = slot height (as a non-era maid's)
            im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)   # resized
            im = _clean(im, int(lay.get("edge_erode_px", 0)))        # no light fringe (owner 11-29)
            foot = s["y"] * H + s["h"] * H / (2 * lay["body_frac"])  # where a non-era maid's feet land in this slot
            yield im, (round(s["x"] * W - im.width / 2), round(foot - im.height))   # feet on that line, centred on x
            continue
        x0, y0, x1, y1 = im.getchannel("A").getbbox()                # each figure fitted by its own outline
        im = im.crop((x0, y0, x1, y0 + round((y1 - y0) * s["crop"])))   # top part of the figure (1.0 = whole)
        k = s["h"] * H / im.height                                   # scale to the slot height
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)   # resized
        im = _clean(im, int(lay.get("edge_erode_px", 0)))            # no light fringe (owner 11-29)
        yield im, (round(s["x"] * W - im.width / 2), round(s["y"] * H - im.height / 2))   # centre on x, y


def paste(pics: list[bytes], lay: dict) -> bytes:                    # slot order = layout order
    canvas = Image.new("RGBA", (lay["width"], lay["height"]), lay["background"])   # background colour from the layout
    for im, xy in _placed(pics, lay):
        canvas.alpha_composite(im, xy)
    out = io.BytesIO()                                               # PNG in memory
    canvas.convert("RGB").save(out, "PNG")                           # flat picture
    return out.getvalue()                                            # PNG bytes


def seams(pics: list[bytes], lay: dict) -> bytes:                    # white = the joins to repaint (each figure's outline band)
    px = int(lay.get("seam_px", 0))                                  # band width from the layout
    mask = Image.new("L", (lay["width"], lay["height"]), 0)          # black = keep as approved
    for im, xy in _placed(pics, lay):
        a = Image.new("L", mask.size, 0); a.paste(im.getchannel("A"), xy)   # her outline on the canvas
        band = Image.fromarray(((np.asarray(a.filter(ImageFilter.MaxFilter(2 * px + 1)), dtype=np.int16)
                                 - np.asarray(a.filter(ImageFilter.MinFilter(2 * px + 1)), dtype=np.int16)) > 32).astype(np.uint8) * 255)
        mask = Image.fromarray(np.maximum(np.asarray(mask), np.asarray(band)))   # union of every outline band
    out = io.BytesIO()
    mask.convert("RGB").save(out, "PNG")                             # LoadImage + ImageToMask(red) in ComfyUI
    return out.getvalue()
