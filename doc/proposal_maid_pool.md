# 女僕先進資料庫，才能分派給主人（提案，待核准）

現況：主人面試時，`controller/maid._pick()` 發現女僕池不夠，就呼叫 `_store_roll()` 當場新抽一組。
女僕在被分派的那一刻才產生，沒有照片、也沒人審過。

改成：
1. 女僕只能透過管理 API `POST /admin/maids/roll` 加入女僕池（由 `script/maids/gen_maids.py` 呼叫）。
2. `_pick()` 只從池裡挑，不再當場新抽；池裡某個人設不夠時回 503 `maid_pool_empty`，不發候選人。

## 1. `backend/controller/maid.py`（修改）

```python
def _maid_from_roll(m: dict, r: dict, seed: int, lines: dict) -> Maid:
    """One rolled maid (gen_personas.roll_set) as a pool row; the same fields _store_roll always wrote."""
    look = m["look"]                                                 # her traits, each an option dict
    return Maid(
        id=uuid7(), archetype=m["archetype"], default_name=m["default_name"], registry_no=m["registry_no"],
        image_seed=m["image_seed"], source_seed=seed, traits_version=int(r["traits_version"]),
        personas_version=int(r["personas_version"]), height_cm=(look.get("height") or {}).get("cm_value"),
        signature_hex=(look.get("signature_color") or {}).get("hex"), rare=m["rare"], look=look, about=m["about"],
        personality=m["personality"],
        profile={"role": m["role"], "age": m["age"], "expression": m["expression"],
                 "profile_card": m["profile_card"], "backstory": m["backstory"],
                 "interview": lines.get(m["archetype"], {})})          # interview lines by persona


def add_roll(db: Session, seed: int, overrides: dict[str, dict[str, str]] | None = None) -> list[Maid]:
    """Roll one set with this seed and add its four maids to the pool. overrides: archetype -> {trait key: option id},
    e.g. {"cand2": {"body_type": "slim"}}, replacing a rolled trait with another option of traits.json."""
    if db.scalars(select(Maid.id).where(Maid.source_seed == seed)).first():   # this seed is already in the pool
        raise AppError(409, "seed_used", "這個種子已經在女僕池裡")
    r = personas.roll_set(seed)                                      # the planning team's generator, as before
    attrs = personas.gen().load("traits.json")["attributes"]         # options by trait key
    lines = personas.interviews()                                    # archetype -> interview lines
    out = []
    for m in r["maids"]:
        for key, oid in ((overrides or {}).get(m["archetype"]) or {}).items():
            opt = next((o for o in attrs.get(key, []) if o["id"] == oid), None)   # must be a real option
            if opt is None:
                raise AppError(422, "bad_override", f"{m['archetype']}.{key}={oid} 不是 traits.json 的選項")
            m["look"][key] = dict(opt)                               # replace the rolled one
        out.append(_maid_from_roll(m, r, seed, lines))
    db.add_all(out)                                                  # four new pool rows
    db.commit()                                                      # one set: all or nothing
    return out
```

`_store_roll()` 刪除。`_pick()` 改成：

```python
    for arc in archetypes:                                           # one maid per persona, from the pool only
        m = next((m for m in _available(db, arc, exclude) if fits(m)), None)
        if m is None:                                                # never roll a maid on the spot
            raise AppError(503, "maid_pool_empty", "女僕池不夠，請先用 gen_maids.py 補人")
        take(m)
    return [picks[a] for a in archetypes]
```

## 2. `backend/router/maid.py`（修改）

```python
class RollIn(BaseModel):
    seed: int = Field(..., ge=1)                                     # roll_set seed; the same seed gives the same four
    overrides: dict[str, dict[str, str]] = {}                        # archetype -> {trait key: option id}


@admin_router.post("/maids/roll")                                    # four maids into the pool (gen_maids.py calls it)
def roll_into_pool(body: RollIn, db: Session = Depends(get_db)) -> list[dict]:
    return [{"id": str(m.id), "archetype": m.archetype, "registry_no": m.registry_no}
            for m in maid.add_roll(db, body.seed, body.overrides)]
```

## 3. 測試（`tests/test_maid.py` 加 3 個）
- `POST /admin/maids/roll` 加入 4 位，讀回資料庫確認欄位；同一個種子再送一次回 409。
- override 用不存在的選項回 422，女僕池沒有多任何一列。
- 女僕池是空的時候，`GET /maid/candidates` 回 503 `maid_pool_empty`，不會產生新女僕。
