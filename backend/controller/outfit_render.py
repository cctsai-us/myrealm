"""Admin renders, queued in Redis and run one by one by worker/render.py through gpu_mgmt; each result is registered
as a pending asset.
- new outfit: Qwen-Image-Edit-2511 redraws a maid's approved full-body picture in a new outfit (text, plus an
  optional uploaded uniform photo); prompt = setting `outfit_render_prompt`, graph templates/render/outfit_edit.json.
- new maids (owner 2026-11-24 "[input]*4 new maids"): add_roll puts 4 maids into the DB per set, then one picture
  each with Anima + our LoRA; prompt = settings `new_maid_prompt` / `new_maid_negative`, graph templates/render/new_maid.json."""
from __future__ import annotations                                   # type hints as text

import json                                                          # queue entries
import uuid                                                          # ids
from pathlib import Path                                             # files

from uuid_utils.compat import uuid7                                  # job ids

from controller import asset, maid, setting                          # pictures, the pool, prompt templates
from core.redis import get_redis                                     # the queue
from helper.errors import AppError                                   # {"code","message"} errors
from provider import personas                                        # seeds, the uniform text

QUEUE = "render:outfit"                                              # Redis list the worker pops from (both kinds)
FAILED = "render:outfit:failed"                                      # jobs that failed (worker writes, page counts)
CURRENT = "render:outfit:current"                                    # the job being drawn now (worker sets, expires by itself)
UPLOADS = "uploads"                                                  # subfolder of ASSET_ROOT for uniform photos
MAX_MAIDS = 50                                                       # one outfit request at most
MAX_SETS = 25                                                        # one new-maid request at most (= 100 maids)
LOOK_KEYS = ("hair_color", "hair_length", "hair_texture", "hair_style", "eye_color", "face", "eye_shape", "skin",
             "accessories")                                          # traits that go into the picture prompt (as the probe)


def _push(job: dict) -> str:                                         # one job onto the queue
    get_redis().rpush(QUEUE, json.dumps(job, ensure_ascii=False))    # the worker takes it
    return job["id"]                                                 # for the reply


def save_upload(data: bytes, filename: str) -> str:                  # an uploaded uniform photo -> its server path
    ext = Path(filename).suffix.lower()                              # .png / .jpg / .webp
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):                # images only
        raise AppError(400, "upload.bad_type", "只接受 png、jpg、webp")
    if not 0 < len(data) <= 15 * 1024 * 1024:                        # not empty, at most 15 MB
        raise AppError(400, "upload.bad_size", "檔案要在 15 MB 以內")
    d = asset.root() / UPLOADS                                       # ASSET_ROOT/uploads
    d.mkdir(parents=True, exist_ok=True)                             # first upload: create it
    p = d / f"{uuid7()}{ext}"                                        # never the caller's file name
    p.write_bytes(data)                                              # saved
    return str(p)                                                    # the id the page sends back


def enqueue(db, maid_ids: list[uuid.UUID], outfit_text: str, ref_path: str | None) -> dict:   # new outfit, one job per maid
    text = (outfit_text or "").strip()                               # the outfit description
    if not text and not ref_path:                                    # nothing to change into
        raise AppError(400, "render.no_outfit", "請填新服裝，或上傳制服照片")
    if not 1 <= len(maid_ids) <= MAX_MAIDS:                          # at least one, not too many
        raise AppError(400, "render.bad_count", f"請勾選 1 到 {MAX_MAIDS} 位女僕")
    if ref_path and (asset.root() / UPLOADS) not in Path(ref_path).resolve().parents:   # only our uploads
        raise AppError(400, "render.bad_ref", "參考照片不是這裡上傳的")
    template = setting.get(db, "outfit_render_prompt")               # e.g. "Dress the woman in image 1 in {outfit}. ..."
    jobs, skipped = [], []                                           # queued, and maids without a picture
    for mid in maid_ids:                                             # each selected maid
        src = next(iter(sorted(asset.approved(db, maid_id=mid), key=lambda a: a.created_at, reverse=True)), None)   # newest approved
        if src is None:                                              # nothing to edit
            skipped.append(str(mid))                                 # reported, not an error
            continue
        jobs.append(_push({"id": str(uuid7()), "kind": "outfit", "maid_id": str(mid), "src": src.path, "ref": ref_path,
                           "prompt": template.format(outfit=text or "the outfit shown in image 2")}))   # one job
    return {"queued": jobs, "skipped": skipped}                      # what happened


def new_maids(db, sets: int) -> dict:                                # sets x 4 new maids: DB first, then a picture each
    if not 1 <= sets <= MAX_SETS:                                    # 1 .. 25 sets
        raise AppError(400, "render.bad_sets", f"組數請填 1 到 {MAX_SETS}")
    prompt, neg = setting.get(db, "new_maid_prompt"), setting.get(db, "new_maid_negative")   # templates from settings
    uniform = personas.gen().load("personas.json")["shared"]["uniform"]["en"]   # the association uniform
    jobs, made = [], []                                              # queued jobs, new maid ids
    for _ in range(sets):                                            # one roll_set per set
        for m in maid.add_roll(db, personas.new_seed()):             # 4 maids, already in game.maid + maid.json
            look = ", ".join(v for v in (m.look.get(k, {}).get("en", "") for k in LOOK_KEYS) if v.strip())   # her traits
            made.append(str(m.id))                                   # reported
            jobs.append(_push({"id": str(uuid7()), "kind": "new_maid", "maid_id": str(m.id), "negative": neg,
                               "prompt": prompt.format(look=look, uniform=uniform)}))   # her picture
    return {"maids": made, "queued": jobs}                           # what happened


def status() -> dict:                                                # what the admin page shows ("產圖中")
    r = get_redis()                                                  # the queue lives here
    queued = r.llen(QUEUE)                                           # waiting for the worker
    running = 1 if r.exists(CURRENT) else 0                          # the worker draws one at a time
    return {"queued": queued, "running": running, "total": queued + running, "failed": r.llen(FAILED)}   # counts only
