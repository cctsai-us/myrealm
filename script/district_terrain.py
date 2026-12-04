"""商業區 terrain + map picture (owner 12-04): cut the DEM around a district's center landmark into a height PNG
(metres = R*256 + G, lossless) and upload it (and the country map picture) as approved media assets; with --metro, also save
the heights into that metro's Metros params (PUT /admin/metros/{metro}/view, owner 12-04) and read them back.
  python3 script/env_run.py envs/.env.dev ~/anaconda3/envs/qt/bin/python script/district_terrain.py \
    --dem <Copernicus tile .tif> --tile-lat 25 --tile-lon 121 --lat <center lat> --lon <center lon> \
    --half-m 3000 --step-m 75 [--map <country map .png>] [--metro Q1867 --landmark Q83101 --view <the other params .json>]"""
import argparse, base64, io, json, math, os         # args, upload body, PNG in memory, params file, metres per pixel, env
import httpx, numpy as np, tifffile                 # admin API, heights, the DEM tile
from PIL import Image                               # PNG writer
ap = argparse.ArgumentParser()                      # every number from the caller: nothing hard-coded
ap.add_argument("--dem", required=True)             # the DEM tile
for k in ("--map", "--metro", "--landmark", "--view"): ap.add_argument(k)   # optional: map picture; the metro, its center, its other params
for k in ("--tile-lat", "--tile-lon", "--lat", "--lon", "--half-m", "--step-m"): ap.add_argument(k, type=float, required=True)
a = ap.parse_args()
H = {"X-Admin-Key": os.environ["ADMIN_KEY"]}        # from envs via env_run.py; never printed
A = "http://127.0.0.1:4800/api/v1/admin"           # the admin API on ai-02
U = A + "/assets/upload"                            # registers + approves (asset.upload)
dem = tifffile.imread(a.dem).astype(float)          # 1 x 1 degree; row 0 = the north edge
R, C = dem.shape                                    # pixels per degree
mlat, mlon = 111000 / R, 111000 * math.cos(math.radians(a.lat)) / C   # metres per pixel
n = int(2 * a.half_m // a.step_m) + 1               # points per side
h = np.zeros((n, n))                                # metres, north -> south, west -> east
for j in range(n):                                  # each row
    for i in range(n):                              # each column: bilinear between 4 DEM pixels
        r = (a.tile_lat + 1 - a.lat) * R + (-a.half_m + j * a.step_m) / mlat
        c = (a.lon - a.tile_lon) * C + (-a.half_m + i * a.step_m) / mlon
        r0, c0, fr, fc = int(r), int(c), r - int(r), c - int(c)
        h[j, i] = (dem[r0, c0] * (1 - fr) * (1 - fc) + dem[r0, c0 + 1] * (1 - fr) * fc
                   + dem[r0 + 1, c0] * fr * (1 - fc) + dem[r0 + 1, c0 + 1] * fr * fc)
m = np.clip(np.round(h), 0, 65535).astype(np.uint16)  # whole metres, sea = 0
png = io.BytesIO(); Image.fromarray(np.stack([m >> 8, m & 255, m * 0], -1).astype(np.uint8)).save(png, "PNG")
def up(name, raw):                                  # one approved media asset -> its id
    r = httpx.post(U, headers=H, json={"kind": "media", "filename": name, "data_b64": base64.b64encode(raw).decode()}, timeout=120)
    r.raise_for_status(); return r.json()["id"]
tid = up("terrain.png", png.getvalue())              # the height PNG, kept as an asset
print("terrain", tid, n, "x", n, "every", a.step_m, "m")
if a.map: print("map", up(os.path.basename(a.map), open(a.map, "rb").read()))   # -> maps.json image
if a.metro:                                         # save into the metro's params, through the API only
    v = json.load(open(a.view, encoding="utf-8"))   # the other params (owner-approved draft)
    v["center"] = {"landmark": a.landmark, "lat": a.lat, "lon": a.lon}   # where the heights are centred
    v["area"].update(radius_m=int(a.half_m), terrain=tid, heights={"n": n, "h": [int(x) for x in m.flatten()]})
    r = httpx.put(f"{A}/metros/{a.metro}/view", headers=H, json=v, timeout=60)   # 400 tells the field when wrong
    if r.status_code != 200: raise SystemExit(f"PUT {r.status_code} {r.text[:300]}")
    back = httpx.get(f"{A}/metros/{a.metro}/view", headers=H, timeout=60).json()["view"]   # read back
    ok = back["area"]["heights"] == v["area"]["heights"] and all(back[k] == v[k] for k in v if k != "area")
    print("view", back["id"], "read back", "OK" if ok else "MISMATCH", "updated_at", back["updated_at"])
