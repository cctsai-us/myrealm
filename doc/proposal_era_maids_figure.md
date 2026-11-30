# 提案：POST /admin/eras/{code}/maids 加 figure（一次只建一位人物女僕）（未動）

## 1. backend/router/maid.py — EraMaidsIn 加一欄，呼叫多傳一個
```python
    figure: str | None = Field(None, min_length=1, max_length=64)   # era.json figures key: only this figure's maid
...
    return outfit_render.era_maids(db, code, body.player_id, body.site, body.event, body.maid_id, body.figure)   # + figure
```

## 2. backend/controller/outfit_render.py — era_maids()
簽名：
```python
def era_maids(db, era_code: str, player_id: uuid.UUID | None, site: str | None = None, event: str | None = None,
              maid_id: uuid.UUID | None = None, figure: str | None = None) -> dict:   # figure: one figure maid only
```
範圍檢查（現有那行改成 4 個）：
```python
    if sum(x is not None for x in (site, event, maid_id, figure)) > 1:   # one scope at a time
        raise AppError(400, "era.scope", "site、event、maid_id、figure 只能帶其中一個")
```
event 檢查之後加：
```python
    if figure is not None and not (isinstance((e.get("figures") or {}).get(figure), dict)
                                   and e["figures"][figure].get("maid")):   # must be a figure with a maid template
        raise AppError(404, "figure.not_found", "這個時代沒有這位人物女僕")
```
一般女僕迴圈：帶 figure 時不建一般女僕
```python
    for x in [] if figure else (e.get("maids") or {}).get("list") or []:   # one per Event; none when one figure is asked
```
人物女僕迴圈：帶 figure 時只留那一位
```python
        for code, f in (e.get("figures") or {}).items():
            if figure is not None and code != figure:                # one figure asked: only her
                continue
            if isinstance(f, dict) and f.get("maid") and not MaidRepo(db).has_figure_maid(player_id, era.id, code):   # unchanged
                todo.append((f["maid"], None, None, code))
```
其餘不變：已經有她 → maids []；她在 outfit.figures 沒有 en → skipped_no_outfit=[她]（不猜衣服）。

## 3. 測試（backend/tests/test_maid.py，用現有 era_tpl）
```python
def test_era_maids_by_figure(era_tpl):
    code, q, pid, post = era_tpl
    r = post(figure="oichi_t")                                       # one figure maid
    assert r.status_code == 200, r.text
    with SessionLocal() as db:
        ms = [db.get(Maid, uuid.UUID(i)) for i in r.json()["maids"]]
        assert [(m.famous_code, m.site_id, m.event_id, m.player_id) for m in ms] == [("oichi_t", None, None, pid)]   # only her
    assert len(q) == 1                                               # one picture queued
    assert post(figure="oichi_t").json()["maids"] == []              # this player has her: nothing new
    for bad in ("nobu_t", "no_such"):                                # no maid template / no such figure
        r = post(figure=bad)
        assert (r.status_code, r.json()["detail"]["code"]) == (404, "figure.not_found")
    st, evs = _place(code)
    r = post(figure="oichi_t", event=evs[0].sid)                     # two scopes
    assert (r.status_code, r.json()["detail"]["code"]) == (400, "era.scope")
```

## 4. 指令（改完後，2 位人物女僕各呼叫一次）
body：`{"figure": "nene"}`、`{"figure": "yamauchi_chiyo"}`（era.json figures 的 key）；不帶 player_id = cctsai_super。

## 5. 驗證
全部測試在 test DB 通過；dev 網域帶 `{"figure": "no_such"}` → 404 figure.not_found（不產生女僕）。
