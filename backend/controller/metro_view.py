"""Metros 3D params (owner 12-04): get / put one metro's row; every value checked against
templates/estates/metro_view.json. Reads and writes only through MetroViewRepo."""
import re                                                            # #hex colours
import secrets, string                                               # 12-letter ids (owner 11-28)
from controller import metro, schema                                 # 都市管理: which metros are picked; the template (read-only)
from helper.errors import AppError                                   # {"code","message"} errors
from helper.time import now_ms                                       # updated_at
from model.metro_view import MetroViewRepo                           # the only reader / writer of metro_view.json

TEMPLATE = "estates/metro_view.json"                                 # templates/estates/metro_view.json

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")                               # "#hex" in the template


def _one(t: str, v) -> bool:                                         # one type word from the template
    if t == "null": return v is None                                 # str|null
    if t == "str": return isinstance(v, str)
    if t == "bool": return isinstance(v, bool)
    if t == "int": return isinstance(v, int) and not isinstance(v, bool)   # True is not 1 here
    if t == "float": return isinstance(v, (int, float)) and not isinstance(v, bool)   # 35 is a fine float
    if t == "#hex": return isinstance(v, str) and bool(HEX.match(v))
    if t.startswith("["):                                            # "[int,int]": fixed length, each typed
        ts = t[1:-1].split(",")
        return isinstance(v, list) and len(v) == len(ts) and all(_one(a, x) for a, x in zip(ts, v))
    return False                                                     # a word the template never uses


def _walk(spec, v, path: str) -> None:                               # the template's shape, all the way down
    if isinstance(spec, dict):
        if v is None and "<nullable>" in spec: return                # "<nullable>": the whole object may be null
        if not isinstance(v, dict): raise _bad(path, "應該是物件")
        if "<key>" in spec:                                          # free keys (weather.kinds)
            for k, x in v.items(): _walk(spec["<key>"], x, f"{path}.{k}")
            return
        for k, s in spec.items():                                    # every field the template lists
            if k == "<nullable>": continue                           # a note, not a field
            if k not in v: raise _bad(f"{path}.{k}", "缺少這個欄位")
            _walk(s, v[k], f"{path}.{k}")
    elif isinstance(spec, list):                                     # [item]: any length, each like the item
        if not isinstance(v, list): raise _bad(path, "應該是清單")
        for i, x in enumerate(v): _walk(spec[0], x, f"{path}[{i}]")
    elif not any(_one(t, v) for t in spec.split("（")[0].split("|")):   # "str|null（…）": the part before the note
        raise _bad(path, f"型別不對，應該是 {spec.split('（')[0]}")


def _bad(path: str, why: str) -> AppError:
    return AppError(400, "metro_view.bad", f"{path.lstrip('.')}：{why}")   # e.g. area.lod[1].to_m：缺少這個欄位


def _picked(db, metro_id: str) -> dict:                              # only metros 選用 in 都市管理; returns that metro
    m = next((x for x in metro.data(db)["metros"] if x["id"] == metro_id and x.get("picked")), None)
    if m is None:
        raise AppError(400, "metro_view.not_picked", "這個都市沒有在都市管理裡選用")
    return m


def get(db, metro_id: str) -> dict | None:
    """One metro's params; None = not saved yet (the page starts empty)."""
    _picked(db, metro_id)                                            # 400 when not picked
    return MetroViewRepo().get(metro_id)                             # the file, through its Repo


def check(row: dict) -> None:
    """The template's shape, then the rules it cannot say."""
    _walk(schema.get(TEMPLATE)["schema"][0], row, "")                # one row = the list's item
    a = row["area"]; ends = [x["to_m"] for x in a["lod"]]            # layer ends, inside out
    if not ends or ends != sorted(set(ends)) or ends[-1] != a["radius_m"]:
        raise _bad("area.lod", "to_m 要由內往外遞增，最後一層等於 radius_m")
    ids = {b["id"] for b in row["buildings"]}                        # the catalogue
    for i, p in enumerate(row["placements"]):
        if p["building"] not in ids: raise _bad(f"placements[{i}].building", "建築目錄裡沒有這個 id")
    if sum(m["pct"] for m in row["blocks"]["floors_mix"]) != 100:
        raise _bad("blocks.floors_mix", "pct 合計要等於 100")
    if sum(row["tower"]["parts_pct"]) != 100:
        raise _bad("tower.parts_pct", "合計要等於 100")


def put(db, metro_id: str, row: dict) -> dict:
    """Check, stamp, save; returns what the file holds."""
    m = _picked(db, metro_id)                                        # 400 when not picked
    old = MetroViewRepo().get(metro_id)                              # keep its id
    row = {**row, "metro": metro_id, "region": m["country"], "updated_at": now_ms(),   # URL decides the metro; region = 都市管理's country; server time
           "id": old["id"] if old else "".join(secrets.choice(string.ascii_letters) for _ in range(12))}
    check(row)                                                       # 400 with the field's path
    return MetroViewRepo().put(row)                                  # write + read back
