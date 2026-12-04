"""商城 (owner 12-03): items for sale (admin edits) and the 帳務 order list. Logic only: reads and writes via ShopRepo."""
import uuid                                                          # ids
from controller import setting                                       # shop_currencies
from helper.errors import AppError                                   # 4xx
from model.pbl import PblRepo                                        # point kinds (price_kind, gives)
from model.player import PlayerRepo                                  # buyer's nickname on 帳務
from model.shop import ShopItem, ShopRepo

LANGS = ("en", "ja", "zh_tw", "zh_cn")                               # every name in 4 languages (owner rule)
FIELDS = ("name", "description", "image", "prices", "price_kind", "price_amount", "gives", "active", "sort", "note")   # what the admin may set
STATUSES = ("created", "paid", "failed", "refunded")                 # same list as ck_pay_order_status (migration 0051)


def _check(db, d: dict) -> None:
    """400 unless: 4 names; exactly one way to pay; currencies from shop_currencies; kinds are active point kinds; amounts > 0."""
    kinds = lambda k: (x := PblRepo(db).kind(k)) is not None and x.active   # noqa: E731 - an active point kind
    pos = lambda v: isinstance(v, int) and not isinstance(v, bool) and v > 0   # noqa: E731 - a whole number above 0
    cur = {c["code"] for c in (setting.get(db, "shop_currencies", None) or [])}   # TWD / JPY / USD
    if not all(str((d.get("name") or {}).get(lang) or "").strip() for lang in LANGS):
        raise AppError(400, "shop.name", "名稱要有 4 種語言")
    desc = d.get("description")                                      # optional; when given, all 4 languages
    if desc and not all(str(desc.get(lang) or "").strip() for lang in LANGS):
        raise AppError(400, "shop.description", "說明要有 4 種語言，或全部留空")
    if bool(d.get("prices")) == bool(d.get("price_kind")):
        raise AppError(400, "shop.price", "只能選一種付款方式：真錢價格或點數")
    if d.get("prices") and not all(c in cur and pos(v) for c, v in d["prices"].items() if v is not None):
        raise AppError(400, "shop.prices", "幣別要在 shop_currencies 裡，金額是大於 0 的整數")
    if d.get("price_kind") and not (kinds(d["price_kind"]) and pos(d.get("price_amount"))):
        raise AppError(400, "shop.price_kind", "點數種類不存在，或數量不是大於 0 的整數")
    if not d.get("gives") or not all(isinstance(g, dict) and kinds(g.get("kind")) and pos(g.get("amount")) for g in d["gives"]):
        raise AppError(400, "shop.gives", "拿到的東西要是存在的點數種類，數量大於 0")


def view(i: ShopItem) -> dict:
    return {"id": str(i.id), **{f: getattr(i, f) for f in FIELDS}, "updated_at": i.updated_at}   # one row on the page


def items(db) -> list[dict]:
    return [view(i) for i in ShopRepo(db).items()]                  # every item, hidden ones too (admin)


def save(db, data: dict, item_id: uuid.UUID | None = None) -> dict:
    """New item (item_id None) or an edit; only FIELDS are taken; checked before anything is written."""
    r = ShopRepo(db)
    row = r.item(item_id) if item_id else r.add(ShopItem(name={}, gives=[]))   # an edit, or a new row
    if row is None:
        raise AppError(404, "shop.no_item", "沒有這個商品")
    d = {**{f: getattr(row, f) for f in FIELDS}, **{f: data[f] for f in FIELDS if f in data}}   # old values + the change
    d["active"] = True if d["active"] is None else d["active"]       # new item: on sale unless the admin says no
    d["sort"] = d["sort"] if d["sort"] is not None else 0            # new item: list order 0
    _check(db, d)                                                    # 400 before the row changes
    for f in FIELDS:
        setattr(row, f, d[f])                                        # the new values
    r.commit(); r.refresh(row)                                       # write, then read back
    return view(row)


def orders(db, status: str | None, page: int, size: int) -> dict:
    """帳務: newest first, one status or all; with the count of each status and the buyer's nickname."""
    if status and status not in STATUSES:
        raise AppError(400, "shop.status", "沒有這個狀態")
    r, pr = ShopRepo(db), PlayerRepo(db)
    rows = r.orders(status, size, (max(page, 1) - 1) * size)        # one page
    names = {}                                                       # player id -> nickname, read once each
    for o in rows:
        if o.player_id not in names:
            p = pr.get(o.player_id)
            names[o.player_id] = (p.nickname if p else None) or str(o.player_id)[:8]   # no nickname yet: id start
    return {"counts": r.order_counts(),                              # {status: n} for the filter buttons
            "rows": [{"id": str(o.id), "player": names[o.player_id], "player_id": str(o.player_id),
                      "item": o.item_snapshot.get("name") or {}, "currency": o.currency, "amount": o.amount,
                      "status": o.status, "trade_no": o.trade_no, "created_at": o.created_at,
                      "paid_at": o.paid_at, "failed_at": o.failed_at, "refunded_at": o.refunded_at} for o in rows]}
