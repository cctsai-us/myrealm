# 第 2 項：controller/outfit_render.py 的 10 處直接 DB 呼叫（提案，未動）

## A. backend/model/era.py — EraRepo 加 3 個方法（放在現有 event_by_no 之後）
```python
    def site_by_sid(self, era_id: uuid.UUID, sid: str) -> Optional[Site]:
        """The era's site with this 8-letter sid; None when missing."""
        return self.db.scalars(select(Site).where(Site.sid == sid, Site.era_id == era_id)).first()   # sid is unique; era_id keeps it in this era

    def event_by_sid(self, era_id: uuid.UUID, sid: str) -> Optional[Event]:
        """The era's Event with this 8-letter sid; None when missing."""
        return self.db.scalars(select(Event).join(Site, Site.id == Event.site_id)   # an Event knows its era through its site
                               .where(Event.sid == sid, Site.era_id == era_id)).first()   # only this era's Event

    def site_in_era(self, era_id: uuid.UUID, code: str) -> Optional[Site]:
        """The era's site with this code (era.json maids.list "site"); None when missing."""
        return self.db.scalars(select(Site).where(Site.code == code, Site.era_id == era_id)).first()   # code within this era
```

## B. backend/model/maid.py — 加 MaidRepo（檔尾；第 3 項再加 controller/maid.py 要的方法）
```python
from sqlalchemy import select                                        # queries (Repo only)
from sqlalchemy.orm import Session                                   # the request's session


class MaidRepo:
    """Every read and write of game.maid and the tables around her (as EraRepo / PlayerRepo)."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def get(self, maid_id: uuid.UUID) -> Optional[Maid]:
        return self.db.get(Maid, maid_id)                            # None when missing

    def has_event_maid(self, player_id: uuid.UUID, event_id: uuid.UUID) -> bool:
        """This player already has her maid of this Event (uq_maid_player_id_event_id)."""
        return self.db.scalars(select(Maid.id).where(Maid.player_id == player_id,
                                                     Maid.event_id == event_id)).first() is not None   # one per player + Event

    def has_figure_maid(self, player_id: uuid.UUID, era_id: uuid.UUID, famous_code: str) -> bool:
        """This player already has this figure's maid in this era (uq_maid_player_id_era_id_famous_code)."""
        return self.db.scalars(select(Maid.id).where(Maid.player_id == player_id, Maid.era_id == era_id,
                                                     Maid.famous_code == famous_code)).first() is not None   # one per player + era + figure
```

## C. backend/controller/outfit_render.py
import：刪 `from sqlalchemy import select`、`from model.player import Player`；加
```python
from model.era import Era, EraRepo                                   # the era, its sites and Events (reads through EraRepo)
from model.maid import Maid, MaidRepo                                # her traits; reads through MaidRepo
from model.player import PlayerRepo                                  # every era maid belongs to a player
```
| 行 | 現在 | 改成 |
|---|---|---|
| 70 | `db.get(Maid, mid)` | `MaidRepo(db).get(mid)` |
| 108 | `db.scalars(select(Era).where(Era.code == era_code)).first()` | `EraRepo(db).by_code(Era, era_code)`（現有方法） |
| 111 | `db.get(Player, player_id)` | `PlayerRepo(db).get(player_id)`（現有方法） |
| 139 | `db.get(Maid, maid_id)` | `MaidRepo(db).get(maid_id)` |
| 148 | `db.scalars(select(Site)…sid…)` | `EraRepo(db).site_by_sid(era.id, site)` |
| 152 | `db.scalars(select(Event).join(Site…)…)` | `EraRepo(db).event_by_sid(era.id, event)` |
| 160 | `db.scalars(select(Site)…code…)` | `EraRepo(db).site_in_era(era.id, x["site"])` |
| 161 | `db.scalars(select(Event)…no…)` | `EraRepo(db).event_by_no(st.id, x["event_no"])`（現有方法） |
| 166 | `db.scalars(select(Maid.id)…event…) is None` | `not MaidRepo(db).has_event_maid(player_id, ev.id)` |
| 170 | `db.scalars(select(Maid.id)…famous…) is None` | `not MaidRepo(db).has_figure_maid(player_id, era.id, code)` |

## D. 驗證
1. test DB 跑全部測試（test_maid.py 的 era 女僕測試涵蓋 108–170 每一行）。
2. `grep -nE "db\.|select\(" controller/outfit_render.py` 只剩傳 db 給 Repo / setting / asset / maid 的呼叫。
3. dev 網域：`POST /eras/honnoji_1582/maids` 帶錯的 site sid → 404 site.not_found；錯的 player → 404 player.not_found（只讀，不產生女僕）。
