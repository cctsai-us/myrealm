"""Scene base photos (owner 11-30): download each page's Commons original listed in <event>/pages.json (bigger than needed:
a Commons thumbnail at least 3840 wide and 2600 tall, owner 12-01), one at a time
(0050tech: 2 s apart, honor Retry-After, 60 s if absent), keep only real JPEG/PNG files at least 2000 px tall."""
import argparse, glob, json, os, time, urllib.error, urllib.parse, urllib.request   # CLI, files, JSON, paths, pacing, HTTP, quoting
from PIL import Image                                                # check each downloaded file

UA = "myrealm-asset-fetch/1.0 (scene base photos; sequential, low rate)"   # says what it is; no personal data
ap = argparse.ArgumentParser(); ap.add_argument("sites")             # e.g. .../mac_sync/eras/honnoji_1582/sites
a = ap.parse_args()


def size(path: str):                                                 # (w, h) of a real JPEG/PNG, else None
    try:
        with Image.open(path) as im:
            return im.size if im.format in ("JPEG", "MPO", "PNG") else None   # MPO = a camera JPEG with an extra picture inside (owner 12-01)
    except Exception:                                                # missing, HTML error page, broken file
        return None


def ok(path: str, w: int, h: int) -> bool:                           # real image, tall enough for 2560 after the 9:16 crop
    s = size(path)
    return bool(s) and s[1] >= 2000                                  # recorded sizes can be off; height is what matters


def todo() -> list:                                                  # pages whose original is not there yet
    out = []
    for j in sorted(glob.glob(os.path.join(a.sites, "*", "*", "pages.json"))):   # every event folder
        d = os.path.dirname(j)
        for p in json.load(open(j))["pages"]:                        # its 3 pages
            f = os.path.join(d, "original", p["file"])               # where the original goes
            if p.get("original_url") and not ok(f, p["width"], p["height"]):
                out.append((f, p))
    return out


for f, p in todo():                                                  # one at a time, in folder order
    os.makedirs(os.path.dirname(f), exist_ok=True)                   # original/ of that event
    url = urllib.parse.quote(p["original_url"], safe=":/%")         # non-ASCII file names (彦根城_...) -> %XX
    W, H = p.get("width") or 0, p.get("height") or 1                 # the original's size (pages.json)
    tw = max(3840, -(-2600 * W // H))                                # thumbnail width that keeps the height >= 2600 (wide photos need more)
    if W > tw and "/wikipedia/commons/" in url:                      # owner 12-01: Commons' cached thumbnail, not the original
        head, name = url.rsplit("/", 1)                              # .../commons/a/ab + File.jpg
        url = head.replace("/wikipedia/commons/", "/wikipedia/commons/thumb/") + f"/{name}/{tw}px-{name}"   # far fewer 429s
    tries = 0                                                        # non-HTTP errors on this file
    while True:                                                      # retry the same file after a 429
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r, open(f + ".part", "wb") as fh:
                fh.write(r.read())                                   # to .part first
            os.replace(f + ".part", f)                               # then the real name
            good = ok(f, p["width"], p["height"])                    # real image, tall enough?
            got = size(f) if os.path.exists(f) else None             # what came back (for BAD)
            print("OK " if good else "BAD", f.split("/sites/")[-1], got, flush=True)
            if not good:
                os.remove(f)                                         # never keep a wrong file
            break
        except urllib.error.HTTPError as e:                          # 429 and friends
            if e.code != 429:                                        # 403 / 404 ...: not worth waiting for
                tries += 1; print("HTTP", e.code, f.split("/sites/")[-1], flush=True)
                if tries >= 3:
                    break
                time.sleep(10); continue
            wait = int(e.headers.get("Retry-After") or 60)           # Commons tells how long
            print("HTTP", e.code, "wait", wait, flush=True); time.sleep(wait)
        except Exception as e:                                       # network hiccup
            tries += 1; print("ERR", type(e).__name__, f.split("/sites/")[-1], flush=True)
            if tries >= 3:                                           # give up on this file, go on with the next
                break
            time.sleep(10)
    time.sleep(2)                                                    # 2 s between requests
print("left", len(todo()), flush=True)                               # what is still missing
