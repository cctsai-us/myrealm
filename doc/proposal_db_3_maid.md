# 第 3 項：controller/maid.py 的 54 處直接 DB 呼叫（提案，未動）

原則：交易範圍、鎖、錯誤碼、回傳完全不變。controller 不再 import sqlalchemy（select / insert / case / exists / func / IntegrityError / Session 型別改由 model 提供）。
IntegrityError 改成現有的 `model.era.Clash`（controller/era.py 已經這樣用）：Repo 先 rollback 再 raise Clash。

## A. backend/model/maid.py — MaidRepo 加的方法（接在第 2 項的 get / has_event_maid / has_figure_maid 之後）
import 加：
```python
from sqlalchemy import case, exists, func                            # pool state, free maids, random order, word match
from sqlalchemy.dialects.postgresql import insert                    # upserts
from sqlalchemy.exc import IntegrityError                            # unique clashes -> Clash
from model.era import Clash                                          # the one clash error the controllers already catch
```
```python
    # ---------- writes inside one transaction (the controller decides when it ends) ----------
    def add(self, *rows) -> None:
        self.db.add_all(rows)                                        # staged, not committed

    def flush(self) -> None:
        """Send staged rows now; Clash("duplicate") after a rollback when a unique index refuses."""
        try:
            self.db.flush()                                          # ids / indexes checked here
        except IntegrityError as e:
            self.db.rollback()                                       # session usable again
            raise Clash("duplicate") from e                          # same player twice / maid offered twice

    def commit(self) -> None:
        """End the transaction; Clash(<DB error type>) after a rollback when the DB refuses."""
        try:
            self.db.commit()                                         # all or nothing
        except IntegrityError as e:
            self.db.rollback()                                       # session usable again
            raise Clash(type(e.orig).__name__) from e                # put_outfit shows this type (as today)

    def refresh(self, row) -> None:
        self.db.refresh(row)                                         # timestamps from the DB

    def remove(self, row) -> None:
        self.db.delete(row)                                          # e.g. a word
        self.db.commit()                                             # gone

    # ---------- the pool ----------
    def seed_used(self, seed: int) -> bool:
        return self.db.scalars(select(Maid.id).where(Maid.source_seed == seed)).first() is not None   # seed in the pool?

    def available(self, archetype: str, exclude: list[uuid.UUID], limit: int) -> list[Maid]:
        """Free maids of an archetype (nobody has her, nobody is offered her), random, locked; others skip them."""
        q = (select(Maid).where(Maid.archetype == archetype,
                                ~exists().where(PlayerMaid.maid_id == Maid.id),                        # not taken
                                ~exists().where(MaidCandidate.maid_id == Maid.id, MaidCandidate.open))  # not offered
             .order_by(func.random()).limit(limit).with_for_update(skip_locked=True, of=Maid))       # random, locked
        if exclude:
            q = q.where(Maid.id.not_in(exclude))                     # not the four just replaced
        return list(self.db.scalars(q))

    def pool(self, state: str | None, limit: int) -> list[tuple[Maid, str]]:
        """Admin: maids with available / offered / taken, newest first."""
        taken = exists().where(PlayerMaid.maid_id == Maid.id)        # someone chose her
        offered = exists().where(MaidCandidate.maid_id == Maid.id, MaidCandidate.open)   # in an open set
        st = case((taken, "taken"), (offered, "offered"), else_="available").label("state")
        q = select(Maid, st).order_by(Maid.created_at.desc()).limit(limit)   # newest first
        return [(m, s) for m, s in self.db.execute(q.where(st == state) if state else q)]

    # ---------- candidate sets ----------
    def candidate(self, candidate_id: uuid.UUID) -> Optional[MaidCandidate]:
        return self.db.get(MaidCandidate, candidate_id)              # None when missing

    def candidate_set(self, set_id: uuid.UUID) -> Optional[MaidCandidateSet]:
        return self.db.get(MaidCandidateSet, set_id)                 # None when missing

    def latest_set(self, player_id: uuid.UUID) -> Optional[MaidCandidateSet]:
        return self.db.scalars(select(MaidCandidateSet).where(MaidCandidateSet.player_id == player_id)
                               .order_by(MaidCandidateSet.roll_no.desc())).first()   # highest roll_no

    def set_rows(self, set_id: uuid.UUID) -> list[tuple[MaidCandidate, Maid]]:
        return list(self.db.execute(select(MaidCandidate, Maid).join(Maid, Maid.id == MaidCandidate.maid_id)
                                    .where(MaidCandidate.set_id == set_id).order_by(MaidCandidate.slot)).all())   # slot order

    def set_maid_ids(self, set_id: uuid.UUID) -> list[uuid.UUID]:
        return list(self.db.scalars(select(MaidCandidate.maid_id).where(MaidCandidate.set_id == set_id)))   # the set's 4

    def open_candidates(self, set_id: uuid.UUID) -> list[MaidCandidate]:
        return list(self.db.scalars(select(MaidCandidate).where(MaidCandidate.set_id == set_id, MaidCandidate.open)))

    # ---------- the chosen maid ----------
    def player_maid(self, player_maid_id: uuid.UUID, lock: bool = False) -> Optional[PlayerMaid]:
        q = select(PlayerMaid).where(PlayerMaid.id == player_maid_id)   # one chosen maid
        return self.db.scalars(q.with_for_update() if lock else q).first()   # lock: trust changes never lose one

    def active(self, player_id: uuid.UUID) -> Optional[PlayerMaid]:
        return self.db.scalars(select(PlayerMaid).where(PlayerMaid.player_id == player_id, PlayerMaid.is_active)).first()

    def chosen_ids(self, player_id: uuid.UUID) -> set[uuid.UUID]:
        return set(self.db.scalars(select(PlayerMaid.maid_id).where(PlayerMaid.player_id == player_id)))   # ever chosen

    def trust_history(self, player_maid_id: uuid.UUID, limit: int) -> list[MaidTrustEvent]:
        return list(self.db.scalars(select(MaidTrustEvent).where(MaidTrustEvent.player_maid_id == player_maid_id)
                                    .order_by(MaidTrustEvent.at.desc(), MaidTrustEvent.id.desc()).limit(limit)))   # newest first

    # ---------- outfits ----------
    def outfit(self, code: str) -> Optional[Outfit]:
        return self.db.scalars(select(Outfit).where(Outfit.code == code)).first()   # None when missing

    def upsert_outfit(self, code: str, vals: dict, now: int) -> Outfit:
        """Create or edit an outfit by code; Clash(<DB error type>) on bad data."""
        stmt = insert(Outfit).values(id=uuid7(), code=code, **vals)  # new
        self.db.execute(stmt.on_conflict_do_update(index_elements=[Outfit.code], set_={**vals, "updated_at": now}))   # or edit
        self.commit()                                                # Clash on bad code / missing name
        return self.outfit(code)                                     # what the DB holds

    def outfits_of(self, player_maid_id: uuid.UUID) -> list[tuple[Outfit, MaidOutfit]]:
        return list(self.db.execute(select(Outfit, MaidOutfit).join(MaidOutfit, MaidOutfit.outfit_id == Outfit.id)
                                    .where(MaidOutfit.player_maid_id == player_maid_id)
                                    .order_by(Outfit.sort, Outfit.code)).all())   # her unlocked outfits

    def owned(self, player_maid_id: uuid.UUID, outfit_id: uuid.UUID) -> Optional[MaidOutfit]:
        return self.db.get(MaidOutfit, (player_maid_id, outfit_id))  # None: still locked

    def grant(self, player_maid_id: uuid.UUID, outfit_id: uuid.UUID) -> None:
        self.db.execute(insert(MaidOutfit).values(player_maid_id=player_maid_id, outfit_id=outfit_id)
                        .on_conflict_do_nothing(index_elements=[MaidOutfit.player_maid_id, MaidOutfit.outfit_id]))   # idempotent

    def wear(self, player_maid_id: uuid.UUID, outfit_id: uuid.UUID) -> None:
        """Only this outfit worn: take the others off first (one-worn index), then put it on; not committed."""
        for mo in self.db.scalars(select(MaidOutfit).where(MaidOutfit.player_maid_id == player_maid_id, MaidOutfit.worn)):
            mo.worn = False                                          # off
        self.db.flush()                                              # free the one-worn index first
        self.owned(player_maid_id, outfit_id).worn = True            # on

    # ---------- word list ----------
    def words(self) -> list[WordBlock]:
        return list(self.db.scalars(select(WordBlock).order_by(WordBlock.word)))   # a-z

    def word(self, word: str) -> Optional[WordBlock]:
        return self.db.scalars(select(WordBlock).where(WordBlock.word == word)).first()   # normalized word

    def blocked_word(self, norm: str) -> Optional[str]:
        return self.db.scalars(select(WordBlock.word).where(WordBlock.active,
                                                            func.strpos(norm, WordBlock.word) > 0)).first()   # a blocked word inside the name

    def upsert_words(self, words: list[str], note: Optional[str], now: int) -> None:
        for w in words:                                              # normalized, unique
            self.db.execute(insert(WordBlock).values(id=uuid7(), word=w, note=note, active=True)
                            .on_conflict_do_update(index_elements=[WordBlock.word],
                                                   set_={"note": note, "active": True, "updated_at": now}))
        self.db.commit()                                             # all at once
```
（model/maid.py 另加 `from uuid_utils.compat import uuid7`，upsert 要 id。）

## B. backend/controller/maid.py — 每處改成（r = MaidRepo(db)）
| 行 | 函式 | 改成 |
|---|---|---|
| 37 | _latest_set | `return MaidRepo(db).latest_set(player_id)` |
| 45 | _store_roll | `if not MaidRepo(db).seed_used(seed):` |
| 50 51 | _store_roll | `r.add(*out.values()); r.flush()` |
| 77 | add_roll | `if MaidRepo(db).seed_used(seed):` |
| 100 101 103 | add_roll | `r.add(*out); r.commit()`；迴圈裡 `r.refresh(row)` |
| 110–116 | _available | `return MaidRepo(db).available(archetype, exclude, POOL_SCAN)` |
| 163 164 166 168 171 | _offer | `r.add(s); r.flush()`；`r.add(MaidCandidate(...))`；`r.commit()`；`except Clash: return False`（rollback 已在 Repo） |
| 178 180 | _close | `for c in r.open_candidates(s.id): c.open = False`；`r.flush()` |
| 193 | candidates | `rows = r.set_rows(s.id)` |
| 195 | candidates | `chosen = r.chosen_ids(p.id)` |
| 213 | reroll | `old = r.set_maid_ids(s.id)` |
| 215 | reroll | `s = r.candidate_set(s.id)` |
| 244 249 | pool | `for m, state_ in MaidRepo(db).pool(state, min(max(limit, 1), 1000))` |
| 265 | check_name | `hit = MaidRepo(db).blocked_word(norm)` |
| 275 278 | choose | `c = r.candidate(candidate_id)`；`s = r.candidate_set(c.set_id)` |
| 283 286 288 | choose | `r.add(pm)`；`r.commit()`；`except Clash as e: raise AppError(409, …) from e` |
| 296 | active | `return MaidRepo(db).active(player_id)` |
| 307 321 393 | view / chat_persona / grant_outfit | `m = MaidRepo(db).get(pm.maid_id)` |
| 308 | view | `rows = MaidRepo(db).outfits_of(pm.id)` |
| 327 | get_player_maid | `pm = MaidRepo(db).player_maid(player_maid_id)` |
| 337 341 342 | adjust_trust | `pm = r.player_maid(player_maid_id, lock=True)`；`r.add(MaidTrustEvent(...))`；`r.commit()` |
| 347 | trust_history | `rows = MaidRepo(db).trust_history(player_maid_id, limit)` |
| 359–367 | put_outfit | `try: return MaidRepo(db).upsert_outfit(code, vals, now_ms())`；`except Clash as e: raise AppError(400, "outfit.bad", f"服裝資料錯誤：{e.what}") from e` |
| 376 | _outfit | `o = MaidRepo(db).outfit(code)` |
| 383 385 386 | _wear | `MaidRepo(db).wear(pm_id, outfit_id)` |
| 396 400 | grant_outfit | `r.grant(pm.id, o.id)`；`r.commit()` |
| 408 411 | wear | `if r.owned(pm.id, o.id) is None:`；`r.commit()` |
| 419 | words | `for w in MaidRepo(db).words()` |
| 429 432 | add_words | `MaidRepo(db).upsert_words(norm, note, now_ms())` |
| 437 440 441 | delete_word | `w = r.word(normalize(word))`；`r.remove(w)` |
import：刪第 9–12 行（sqlalchemy 四行），`Session` 型別改 `from sqlalchemy.orm import Session` → 留在型別註解用的話改成 `"Session"` 字串註解（不 import sqlalchemy）；加 `from model.era import Clash`、`MaidRepo`。

## C. 驗證
1. test DB 跑全部測試（test_maid.py 覆蓋候選、重抽、締約、信任、服裝、禁字；並發 Clash 路徑有 test）。
2. `grep -nE "db\.|select\(|insert\(|sqlalchemy" controller/maid.py` = 0（只剩傳 db 給別的 controller / Repo）。
3. dev 網域只讀：`GET /admin/maids?limit=5`、`GET /admin/outfits`、`GET /admin/words`、`GET /admin/maids/{id}/trust` 回 200，內容與改前逐欄相同（改前先存一份）。
