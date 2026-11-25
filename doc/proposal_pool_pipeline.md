# 提案：女僕池自動補充＋自動產圖＋自動登記（2026-11-23，等老闆說「可以」才寫入）

老闆規則：資料由系統自己產生，不手動匯入。人只在後台核准。

## 流程（背景程式 `worker/pool_keeper.py`，每 60 秒一輪）
1. **補池**：已核准立繪、且可抽的女僕數量 < `pool_target`（設定，後台可改）→ 用現有的 `_store_roll()` 抽一組新女僕（四原型，屬性不重複）。
2. **送產圖**：沒有「待審或已核准的全身立繪」、也沒有進行中產圖工作的女僕 → 依 `render_full_body` 設定（流程範本＋提示詞範本）組成 ComfyUI 流程，送 gpu_mgmt `comfyui_image`（只送出，不等）。
3. **收圖**：查進行中的工作；完成 → 把圖存到 `ASSET_ROOT/maids/<maid_id>/full_body_<job>.png` → `asset.register()` 登記為**待審**；失敗或逾時 → 重試，最多 `render_max_tries` 次，記下原因。
4. **玩家只會抽到有核准立繪的女僕**：`_available()` 多加一個條件。補池時若可抽的女僕不夠，玩家照舊即時抽新女僕（不擋流程），但畫面上沒有立繪 → 見「待決定」。

產圖流程本身（畫風、長相）由 yoii-a0 定，存進 `render_full_body` 設定；換流程不改程式。

## 檔案
| # | 檔案 | 動作 |
|---|---|---|
| 1 | `backend/migrations/versions/0010_render_job.py` | 新增 `game.render_job` 表 |
| 2 | `backend/model/render.py` | 新增 `RenderJob` |
| 3 | `backend/provider/gpu_mgmt.py` | 加 `submit()`、`status()`（不等結果） |
| 4 | `backend/controller/render.py` | 新增：補池、送出、收圖三個步驟 |
| 5 | `backend/worker/pool_keeper.py` | 新增：每 60 秒跑一輪 |
| 6 | `backend/controller/maid.py` | `_available()` 只取有核准立繪的女僕 |
| 7 | `script/seed/settings.json` | 加 `pool_target`、`render_max_tries`、`render_full_body`（經 API 寫入） |
| 8 | `backend/tests/test_render.py` | 新增：假 gpu_mgmt，測補池、送出、收圖、重試、只抽核准 |
| 9 | `~/.config/systemd/user/myrealm-worker.service` | 新增；老闆啟動 |

## 1. `0010_render_job.py`
```python
"""Render jobs: one GPU job per (maid, asset kind) attempt, sent by the pool keeper; the result becomes a pending asset."""
from alembic import op
revision, down_revision, branch_labels, depends_on = "0010", "0009", None, None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE game.render_job (
      id uuid PRIMARY KEY,
      maid_id uuid NOT NULL REFERENCES game.maid(id),                       -- who is drawn
      kind text NOT NULL CHECK (kind IN ('full_body', 'face')),             -- which asset kind it makes
      gpu_job_id uuid,                                                      -- gpu_mgmt's job id (null until sent)
      status text NOT NULL CHECK (status IN ('queued', 'sent', 'done', 'failed')),
      try_no smallint NOT NULL DEFAULT 1,                                   -- attempt number (1..render_max_tries)
      asset_id uuid REFERENCES game.asset(id),                              -- the pending asset it produced
      error text,                                                           -- why it failed (gpu_mgmt's message)
      created_at bigint NOT NULL, updated_at bigint NOT NULL);
    CREATE UNIQUE INDEX uq_render_job_open ON game.render_job (maid_id, kind) WHERE status IN ('queued', 'sent');  -- one open job per maid+kind
    GRANT SELECT, INSERT, UPDATE ON game.render_job TO myrealm_app;
    """)


def downgrade() -> None:
    op.execute("DROP TABLE game.render_job")
```

## 3. `provider/gpu_mgmt.py`（新增兩個函式）
```python
def submit(kind: str, payload: dict) -> str:
    """Send a job and return its id at once (the pool keeper polls it later)."""
    base, key = config.need("GPU_MGMT_URL").rstrip("/"), config.need("GPU_MGMT_KEY")
    r = httpx.post(f"{base}/jobs", json={"kind": kind, "input": payload}, headers={"X-Api-Key": key}, timeout=30)
    r.raise_for_status()                                          # 4xx/5xx: the caller records the error and retries later
    return r.json()["id"]


def status(job_id: str) -> dict:
    """The job now: {"status": queued|assigned|running|done|failed|expired, "output", "error"} (no waiting)."""
    base, key = config.need("GPU_MGMT_URL").rstrip("/"), config.need("GPU_MGMT_KEY")
    r = httpx.get(f"{base}/jobs/{job_id}", headers={"X-Api-Key": key}, timeout=30)
    r.raise_for_status()
    return r.json()
```

## 4. `controller/render.py`
```python
"""Pool keeper steps: top up the pool, send render jobs, collect finished images as pending assets.
Everything tunable is a setting (pool_target, render_max_tries, render_full_body), nothing hard-coded."""
import base64, json, uuid
from pathlib import Path
from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session
from controller import asset, maid, setting
from helper.time import now_ms
from model.asset import Asset
from model.maid import Maid, MaidCandidate, PlayerMaid
from model.render import RenderJob
from provider import gpu_mgmt
from uuid_utils.compat import uuid7

DONE, BAD = {"done"}, {"failed", "expired"}                          # gpu_mgmt end states


def _has_image(kind: str, statuses: tuple):
    """SQL: this maid has an asset of `kind` in one of `statuses`."""
    return exists().where(Asset.maid_id == Maid.id, Asset.kind == kind, Asset.status.in_(statuses))


def top_up(db: Session) -> int:
    """Roll new maids until the free, approved pool reaches pool_target; returns how many maids were added."""
    target = int(setting.get(db, "pool_target", 24))
    free = db.scalar(select(func.count()).select_from(Maid).where(
        ~exists().where(PlayerMaid.maid_id == Maid.id), ~exists().where(MaidCandidate.maid_id == Maid.id, MaidCandidate.open),
        ~_has_image("full_body", ("rejected",)) | _has_image("full_body", ("approved", "pending"))))   # not dead ends
    added = 0
    while free + added < target:
        added += len(maid._store_roll(db))                           # the existing roll: four archetypes, unique traits
    db.commit()
    return added


def send(db: Session) -> int:
    """One render job for each maid with no pending/approved full body and no open job; returns jobs sent."""
    cfg = json.loads(setting.get(db, "render_full_body"))           # {"kind", "workflow", "prompt"}: set by the image owner
    todo = db.scalars(select(Maid).where(~_has_image("full_body", ("pending", "approved")),
                                         ~exists().where(RenderJob.maid_id == Maid.id, RenderJob.kind == "full_body",
                                                         RenderJob.status.in_(("queued", "sent"))))).all()
    for m in todo:
        tries = db.scalar(select(func.count()).select_from(RenderJob).where(RenderJob.maid_id == m.id, RenderJob.kind == "full_body")) or 0
        if tries >= int(setting.get(db, "render_max_tries", 3)):
            continue                                                 # gave up: shown on the admin site as failed
        wf = json.loads(json.dumps(cfg["workflow"]).replace("{{prompt}}", json.dumps(cfg["prompt"].format(**m.look_text()))[1:-1])
                        .replace("{{seed}}", str(m.image_seed + tries)).replace("{{prefix}}", f"maid_{m.id}_{tries + 1}"))
        j = RenderJob(id=uuid7(), maid_id=m.id, kind="full_body", status="queued", try_no=tries + 1,
                      created_at=now_ms(), updated_at=now_ms())
        db.add(j)
        db.commit()                                                  # recorded before sending: never lost
        try:
            j.gpu_job_id, j.status = uuid.UUID(gpu_mgmt.submit(cfg["kind"], {"workflow": wf})), "sent"
        except Exception as e:                                       # gpu_mgmt unreachable or refused: retried next round
            j.status, j.error = "failed", type(e).__name__
        j.updated_at = now_ms()
        db.commit()
    return len(todo)


def collect(db: Session) -> int:
    """Finished jobs: save the image under ASSET_ROOT and register it as a pending asset; returns assets added."""
    added = 0
    for j in db.scalars(select(RenderJob).where(RenderJob.status == "sent")).all():
        s = gpu_mgmt.status(str(j.gpu_job_id))
        if s["status"] in BAD:
            j.status, j.error = "failed", (s.get("error") or s["status"])[:500]
        elif s["status"] in DONE:
            f = s["output"]["files"][0]                              # the workflow's SaveImage output, base64
            path = asset.root() / "maids" / str(j.maid_id) / f"full_body_{j.id}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(base64.b64decode(f["data"]))
            a = asset.register(db, {"kind": "full_body", "maid_id": str(j.maid_id), "path": str(path),
                                    "model": s["output"].get("model", "comfyui"), "seed": None, "prompt": None, "style": None})
            j.status, j.asset_id, added = "done", a.id, added + 1
        j.updated_at = now_ms()
        db.commit()
    return added
```

## 5. `worker/pool_keeper.py`
```python
"""Runs the pool keeper every POOL_KEEPER_S seconds (default 60): top up, send, collect. One process; errors logged."""
import logging, os, time
from core.database import SessionLocal
from controller import render

log = logging.getLogger("pool_keeper")

def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    while True:
        with SessionLocal() as db:
            try:
                log.info("round added=%s sent=%s collected=%s", render.top_up(db), render.send(db), render.collect(db))
            except Exception:                                        # one bad round never stops the keeper
                log.exception("round failed")
        time.sleep(int(os.getenv("POOL_KEEPER_S", "60")))

if __name__ == "__main__":
    main()
```

## 6. `controller/maid.py` `_available()`
```python
    q = (select(Maid).where(Maid.archetype == archetype,
                            ~exists().where(PlayerMaid.maid_id == Maid.id),
                            ~exists().where(MaidCandidate.maid_id == Maid.id, MaidCandidate.open),
                            exists().where(Asset.maid_id == Maid.id, Asset.kind == "full_body", Asset.status == "approved"))  # NEW
```

## 待老闆決定
1. 這份程式可以寫入嗎？
2. `pool_target`（池裡隨時保持幾位已核准、可抽的女僕）：提案 24 位（6 組）。
3. 池不夠時玩家照樣抽到「還沒有核准立繪」的新女僕（畫面顯示產圖中），還是請玩家稍後再來？
4. 產圖流程（`render_full_body`）等 yoii-a0 定好後由它提供；在那之前背景程式只補池、不送產圖。
