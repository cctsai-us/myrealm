"""商業區 (owner 12-05): a metro's commercial area — boundary + real OSM streets + landmarks — and its buildings, kept on the
server so they can be built / torn down / leased without a new app. Rows checked against templates/estates/commerce.json
and building.json. Reads and writes only through CommerceRepo / BuildingRepo."""
import math                                                          # metres <-> lat/lon
import secrets, string                                               # 12-letter ids (owner 11-28)

from controller import metro_view, schema                            # the field checker (reused); the templates (read-only)
from helper.errors import AppError                                   # {"code","message"} errors
from helper.time import now_ms                                       # built_at / updated_at
from model.estate_building import BuildingRepo, as_dict as b_dict    # the only reader / writer of game.estate_building
from model.estate_commerce import CommerceRepo, as_dict as c_dict    # the only reader / writer of game.estate_commerce
from model.estate_plot import PlotRepo, as_dict as p_dict          # the only reader / writer of game.estate_plot (squares)
from model.metro_view import MetroViewRepo                           # the metro's center (the scene's origin)

C_TPL, B_TPL, P_TPL = "estates/commerce.json", "estates/building.json", "estates/plot.json"   # the templates
SERVER = ("id", "commerce", "built_at", "updated_at")                # building fields the server fills
GEOM = ("lat", "lon", "rot_deg", "w_m")                             # on squares: from the squares, never from the caller
M_LAT = 110540.0                                                     # metres per degree of latitude (WGS84 mean)
M_LON = 111320.0                                                     # metres per degree of longitude at the equator


def _id() -> str:
    return "".join(secrets.choice(string.ascii_letters) for _ in range(12))


def _check(tpl: str, row, code: str) -> None:                        # the template's shape; 400 naming the field
    try:
        metro_view._walk(schema.get(tpl)["schema"][0], row, "")
    except AppError as e:
        raise AppError(400, code, e.message) from None


def _get(db, cid: str):
    c = CommerceRepo(db).get(cid)
    if c is None: raise AppError(404, "commerce.not_found", "沒有這個商業區")
    return c


def _center(metro: str) -> tuple[float, float]:                     # the scene's origin = Metros center landmark
    v = MetroViewRepo().get(metro)
    if v is None: raise AppError(400, "commerce.no_view", "這個都市的 3D 參數還沒設定")
    return v["center"]["lat"], v["center"]["lon"]


def to_xz(lat0: float, lon0: float, lat: float, lon: float) -> tuple[float, float]:   # metres; x east, z south (three.js)
    return (lon - lon0) * math.cos(math.radians(lat0)) * M_LON, -(lat - lat0) * M_LAT


def to_ll(lat0: float, lon0: float, x: float, z: float) -> tuple[float, float]:     # back to lat/lon
    return lat0 - z / M_LAT, lon0 + x / (math.cos(math.radians(lat0)) * M_LON)


def _inside(poly: list, x: float, z: float) -> bool:                 # ray casting
    hit = False
    for (x1, z1), (x2, z2) in zip(poly, poly[1:] + poly[:1]):
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) * (x2 - x1) / (z2 - z1): hit = not hit
    return hit


def layout(row: dict) -> dict:
    """The area's real streets (OSM, owner 12-05) in metres around the metro center (x east, z south), cut to the boundary:
    a street piece stays when its middle is inside. Each: pts, width, OSM kind."""
    lat0, lon0 = _center(row["metro"])
    poly = [to_xz(lat0, lon0, la, lo) for la, lo in row["boundary"]]
    out = []
    for st in row["streets"]:
        pts = [to_xz(lat0, lon0, la, lo) for la, lo in st["pts"]]; run: list = []
        for a, b in zip(pts, pts[1:]):
            if _inside(poly, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2): run = run or [a]; run.append(b); continue   # piece inside: extend the run
            if len(run) > 1: out.append({"pts": run, "w": st["w_m"], "kind": st["kind"], "name": st.get("name")})   # left the boundary: close the run
            run = []
        if len(run) > 1: out.append({"pts": run, "w": st["w_m"], "kind": st["kind"], "name": st.get("name")})
    return {"streets": out, "boundary": poly}


def _out(c) -> dict:                                                 # a row + its streets, for the admin and the app
    row = c_dict(c); return {**row, "layout": layout(row)}


def of_metro(db, metro: str) -> list[dict]:
    """A metro's commercial areas with streets (no buildings: the app draws these first, then asks for buildings)."""
    return [_out(c) for c in CommerceRepo(db).of_metro(metro)]


def get(db, cid: str) -> dict:
    return _out(_get(db, cid))


def put(db, cid: str | None, row: dict) -> dict:
    """Admin: new (cid None) or replace one area; server sets id and updated_at."""
    old = _get(db, cid) if cid else None
    row = {**row, "id": old.id if old else _id(), "updated_at": now_ms()}
    _check(C_TPL, row, "commerce.bad"); _center(row["metro"])        # 400 naming the field; the metro needs its 3D params
    return _out(CommerceRepo(db).put(row))


def _stamp(cid: str, row: dict, old: dict | None = None) -> dict:    # server fields on one building, then the template check
    t = now_ms(); row = {**(old or {}), **row, "id": (old or {}).get("id") or _id(), "commerce": cid,
                         "built_at": (old or {}).get("built_at") or t, "updated_at": t}
    _check(B_TPL, row, "building.bad"); return row


def buildings(db, cid: str) -> list[dict]:
    _get(db, cid); return [b_dict(b) for b in BuildingRepo(db).of(cid)]


def for_player(db, cid: str) -> list[dict]:
    """The app's list: each building + where it stands in metres around the metro center (x east, z south)."""
    lat0, lon0 = _center(_get(db, cid).metro)
    return [{**b, **dict(zip(("x", "z"), to_xz(lat0, lon0, b["lat"], b["lon"])))} for b in buildings(db, cid)]


def import_all(db, cid: str, rows: list) -> dict:
    """Admin import: the area's whole building list at once (replaces it); 400 naming the field, nothing written then."""
    _get(db, cid)
    if not isinstance(rows, list): raise AppError(400, "building.bad", "應該是清單")
    c = c_dict(_get(db, cid)); plots = PlotRepo(db).of(cid) if any(isinstance(r, dict) and r.get("address") for r in rows) else []
    out, takes, used = [], [], set()                                 # rows; (square ids, building id); squares already given
    for r in rows:
        r = {k: v for k, v in r.items() if k not in SERVER}
        if r.get("address"):                                         # on squares: position / facing / width from them
            sq, n = _split(r["address"]); run = _run(plots, sq, n)
            if used & {p.id for p in run}: raise AppError(400, "building.bad", f"{r['address']}：格子已被另一棟占用")
            used |= {p.id for p in run}; r = {**r, **_geom(c, run, r["d_m"])}
        row = _stamp(cid, r); out.append(row)                        # every row checked before any write
        if row.get("address"): takes.append(([p.id for p in run], row["id"]))
    count = BuildingRepo(db).replace_all(cid, out)                   # old buildings gone: their squares free (FK SET NULL)
    PlotRepo(db).take_many(takes)                                    # one commit
    return {"count": count}


def build(db, cid: str, row: dict) -> dict:
    """蓋一棟."""
    _get(db, cid); return b_dict(BuildingRepo(db).add(_stamp(cid, {k: v for k, v in row.items() if k not in SERVER})))


def change(db, bid: str, fields: dict) -> dict:
    """改一棟 (floors, style, sign, status, lessee …); id / area / built_at stay."""
    repo = BuildingRepo(db); b = repo.get(bid)
    if b is None: raise AppError(404, "building.not_found", "沒有這棟建築")
    row = _stamp(b.commerce, {k: v for k, v in fields.items() if k not in SERVER}, b_dict(b))
    return b_dict(repo.update(b, {k: row[k] for k in row if k not in ("id", "commerce", "built_at")}))


def tear_down(db, bid: str) -> dict:
    """拆一棟."""
    repo = BuildingRepo(db); b = repo.get(bid)
    if b is None: raise AppError(404, "building.not_found", "沒有這棟建築")
    repo.delete(b); return {"deleted": bid}


# ── squares (owner 12-05): numbered squares along named streets; a building takes whole squares, address = square_id_n ──

def _key(name) -> str:                                               # a street's name in square ids (zh_tw, else en; "" = unnamed)
    return (name or {}).get("zh_tw") or (name or {}).get("en") or ""


def _corners(cx: float, cz: float, u: tuple, f: tuple, w: float, d: float) -> list:   # a rectangle: centre, along-street u, front f
    return [(cx + u[0] * a * w / 2 + f[0] * b * d / 2, cz + u[1] * a * w / 2 + f[1] * b * d / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def _overlap(A: list, B: list) -> bool:                              # two rectangles (separating axis test)
    for P in (A, B):
        for k in range(4):
            ex, ez = P[(k + 1) % 4][0] - P[k][0], P[(k + 1) % 4][1] - P[k][1]
            a = [-ez * x + ex * z for x, z in A]; b = [-ez * x + ex * z for x, z in B]
            if max(a) <= min(b) or max(b) <= min(a): return False
    return True


def _seg_d(p: tuple, a: tuple, b: tuple) -> tuple[float, tuple]:     # distance point -> segment, and the nearest point
    dx, dz = b[0] - a[0], b[1] - a[1]; t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / (dx * dx + dz * dz or 1)))
    q = (a[0] + t * dx, a[1] + t * dz); return math.hypot(p[0] - q[0], p[1] - q[1]), q


def _on_street(pts: list, streets: list) -> bool:                    # any point within a street's half width (named or not)
    return any(_seg_d(p, a, b)[0] < s["w"] / 2 for p in pts for s in streets for a, b in zip(s["pts"], s["pts"][1:]))


def _by_name(streets: list) -> list[tuple[str, list]]:               # named pieces grouped; wider streets first (corners go to them)
    g: dict = {}
    for s in streets:
        if _key(s["name"]): g.setdefault(_key(s["name"]), []).append(s)
    return sorted(g.items(), key=lambda kv: -max(s["w"] for s in kv[1]))


def _axis(pieces: list) -> tuple[float, float]:                     # the street's main direction (segments summed, one way)
    ref = None; vx = vz = 0.0
    for s in pieces:
        for a, b in zip(s["pts"], s["pts"][1:]):
            dx, dz = b[0] - a[0], b[1] - a[1]; ref = ref or (dx, dz)
            k = 1 if dx * ref[0] + dz * ref[1] >= 0 else -1; vx += k * dx; vz += k * dz
    n = math.hypot(vx, vz) or 1; return vx / n, vz / n


def _squares(s: dict, side: int, W: float, setback: float, ax: tuple) -> list[dict]:   # one piece of street -> its squares on one side
    pts = s["pts"] if (s["pts"][-1][0] - s["pts"][0][0]) * ax[0] + (s["pts"][-1][1] - s["pts"][0][1]) * ax[1] >= 0 else s["pts"][::-1]   # run along the axis
    out = []
    for (x1, z1), (x2, z2) in zip(pts, pts[1:]):                     # each straight segment
        n = math.hypot(x2 - x1, z2 - z1)
        if n < W: continue                                           # too short for one whole square
        ux, uz = (x2 - x1) / n, (z2 - z1) / n; fx, fz = uz * side, -ux * side   # along it; front = toward the street (commerce_import.py)
        off = s["w"] / 2 + setback                                   # centreline -> the square's street edge
        for i in range(int(n // W)):                                 # whole squares only (a bend's leftover is skipped)
            m = i * W + W / 2; out.append({"x": x1 + ux * m - fx * off, "z": z1 + uz * m - fz * off, "f": (fx, fz), "u": (ux, uz)})
    return out


def build_plots(db, cid: str, setback_m) -> dict:
    """建格子: every named street inside the area, both sides, squares of plot_w_m numbered 1.. up one side and back down the
    other. Kept: inside the boundary, not on any street, not overlapping a square already placed (wider streets go first).
    Replaces the area's squares (buildings stay; re-place them on squares)."""
    c = c_dict(_get(db, cid)); W = c.get("plot_w_m")
    if not W or c.get("gap_m") is None: raise AppError(400, "commerce.no_plot_w", "商業區還沒設定 plot_w_m／gap_m")
    if not isinstance(setback_m, (int, float)) or isinstance(setback_m, bool) or setback_m < 0: raise AppError(400, "commerce.bad", "setback_m：應該是 ≥0 的數字")
    lat0, lon0 = _center(c["metro"]); lay = layout(c); poly = lay["boundary"]
    rows, grid = [], {}                                              # rows; hash cell -> rectangles placed
    for key, pieces in _by_name(lay["streets"]):
        ax = _axis(pieces); no = 0
        for side in (-1, 1):
            sq = sorted((q for s in pieces for q in _squares(s, side, W, setback_m, ax)), key=lambda q: q["x"] * ax[0] + q["z"] * ax[1], reverse=side > 0)   # up one side, back down the other
            for q in sq:
                f, u = q["f"], q["u"]; R = _corners(q["x"] - f[0] * W / 2, q["z"] - f[1] * W / 2, u, f, W - 0.02, W - 0.02)   # W deep behind its street edge (a hair smaller: neighbours touch)
                if not all(_inside(poly, *p) for p in R) or _on_street(R + [(q["x"] - f[0] * W / 2, q["z"] - f[1] * W / 2)], lay["streets"]): continue
                cell = (int(q["x"] // 50), int(q["z"] // 50))
                if any(_overlap(R, B) for i in (-1, 0, 1) for j in (-1, 0, 1) for B in grid.get((cell[0] + i, cell[1] + j), [])): continue
                grid.setdefault(cell, []).append(R); no += 1
                lat, lon = to_ll(lat0, lon0, q["x"], q["z"])
                row = {"id": _id(), "commerce": cid, "square_id": f"{key}{no}", "street": pieces[0]["name"], "no": no, "side": side,
                       "lat": lat, "lon": lon, "rot_deg": round(math.degrees(math.atan2(f[0], -f[1])) % 360, 2), "w_m": W, "building": None}
                _check(P_TPL, row, "plot.bad"); rows.append(row)
    return {"count": PlotRepo(db).replace_all(cid, rows)}


def plots(db, cid: str) -> list[dict]:
    _get(db, cid); return [p_dict(p) for p in PlotRepo(db).of(cid)]


def _split(address: str) -> tuple[str, int]:                         # 市府路12_3 -> ("市府路12", 3)
    sq, _, n = (address or "").rpartition("_")
    if not sq or not n.isdigit() or int(n) < 1: raise AppError(400, "building.bad", f"address：應該是 square_id_格數，例如 市府路12_3")
    return sq, int(n)


def _run(plots: list, square_id: str, n: int) -> list:               # n squares in a row from square_id: same street + side, joined
    first = next((p for p in plots if p.square_id == square_id), None)
    if first is None: raise AppError(404, "plot.not_found", f"沒有這一格：{square_id}")
    by_no = {p.no: p for p in plots if p.street == first.street and p.side == first.side}
    run = [by_no.get(first.no + i) for i in range(n)]
    if None in run: raise AppError(400, "plot.short", f"{square_id} 起同一側沒有連續 {n} 格")
    for a, b in zip(run, run[1:]):                                   # neighbours: one square apart, nearly the same facing
        d = math.hypot((a.lat - b.lat) * M_LAT, (a.lon - b.lon) * M_LON * math.cos(math.radians(a.lat)))
        if abs(d - a.w_m) > 0.1 * a.w_m or abs((a.rot_deg - b.rot_deg + 180) % 360 - 180) > 30:
            raise AppError(400, "plot.corner", f"{a.square_id} 和 {b.square_id} 不相連（轉角或中斷）")
    return run


def _geom(c: dict, run: list, d_m) -> dict:                          # from its squares: front middle, mean facing, width
    if not isinstance(d_m, (int, float)) or d_m <= 0: raise AppError(400, "building.bad", "d_m：應該是 >0 的數字")
    lat0, lon0 = _center(c["metro"]); P = [to_xz(lat0, lon0, p.lat, p.lon) for p in run]
    fx = sum(math.sin(math.radians(p.rot_deg)) for p in run); fz = sum(-math.cos(math.radians(p.rot_deg)) for p in run)   # compass -> x east, z south
    n = math.hypot(fx, fz); fx, fz = fx / n, fz / n
    x = sum(p[0] for p in P) / len(P) - fx * d_m / 2; z = sum(p[1] for p in P) / len(P) - fz * d_m / 2   # centre: half the depth behind the front
    lat, lon = to_ll(lat0, lon0, x, z)
    return {"lat": lat, "lon": lon, "rot_deg": round(math.degrees(math.atan2(fx, -fz)) % 360, 2), "w_m": round(len(run) * c["plot_w_m"] - c["gap_m"], 3)}


def _facing(c: dict, b: dict, street: str) -> dict:                  # check: its facing vs the nearest segment of its own street
    lat0, lon0 = _center(c["metro"]); r = math.radians(b["rot_deg"]); f = (math.sin(r), -math.cos(r))
    x, z = to_xz(lat0, lon0, b["lat"], b["lon"]); front = (x + f[0] * b["d_m"] / 2, z + f[1] * b["d_m"] / 2)
    best = None
    for s in layout(c)["streets"]:
        if _key(s["name"]) != street: continue
        for a, e in zip(s["pts"], s["pts"][1:]):
            d, q = _seg_d(front, a, e)
            if best is None or d < best[0]: best = (d, q, a, e)
    if best is None: return {"ok": False, "why": "找不到這條街"}
    d, q, a, e = best; to = (q[0] - front[0], q[1] - front[1]); n = math.hypot(*to) or 1
    ang = math.degrees(math.acos(max(-1.0, min(1.0, (f[0] * to[0] + f[1] * to[1]) / n))))   # facing vs straight toward the street
    return {"ok": ang <= 5, "angle": round(ang, 1), "to_street_m": round(d, 1), "street_dir": round(math.degrees(math.atan2(e[0] - a[0], -(e[1] - a[1]))) % 360, 1)}


def place(db, cid: str, body: dict) -> dict:
    """放一棟 on squares: {square_id, n, d_m, floors, style, model, sign, status, leasing, lessee}. Whatever stands on those squares is
    torn down; position, facing and width come from the squares (width = plot_w_m × n − gap_m); address = square_id_n."""
    c = c_dict(_get(db, cid))
    if not isinstance(body, dict) or not isinstance(body.get("n"), int) or isinstance(body.get("n"), bool): raise AppError(400, "building.bad", "n：應該是整數格數")
    run = _run(PlotRepo(db).of(cid), body.get("square_id") or "", body["n"])
    for bid in {p.building for p in run if p.building}: tear_down(db, bid)   # its squares free up (FK SET NULL)
    keep = {k: v for k, v in body.items() if k not in SERVER + GEOM + ("square_id", "n")}
    row = _stamp(cid, {**keep, **_geom(c, run, body.get("d_m")), "address": f"{body['square_id']}_{body['n']}"})
    b = b_dict(BuildingRepo(db).add(row)); PlotRepo(db).take([p.id for p in run], b["id"])
    back = b_dict(BuildingRepo(db).get(b["id"]))                     # read back
    return {"building": back, "check": _facing(c, back, _key(run[0].street))}
