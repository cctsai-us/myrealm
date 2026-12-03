"""Head-shot maid (owner 12-02): check the photo (YOLO + Gemma), then 1) a new maid through the existing global_maids
(maids.json + DB, her first picture queued) and 2) the job carries the photo, so the worker puts her face + hair on that
first picture (v4 flow). Logic only; no DB access here."""
from pathlib import Path                                             # the photo path

from controller import asset, outfit_render, setting, workflow       # uploads folder, global_maids, prompts, face_detect
from helper import face                                              # YOLO crop + Gemma
from helper.errors import AppError                                   # {"code","message"}

KEYS = ("headshot_look_prompt", "headshot_edit_prompt", "headshot_outfit_prompt", "headshot_pass_prompt",
        "headshot_negative_extra")                                   # settings the worker needs


def make(db, photo_path: str, player_id=None) -> dict:
    p = Path(photo_path)                                             # where the uploads route saved it
    if p.parent != asset.root() / outfit_render.UPLOADS or not p.is_file():   # only our own uploads
        raise AppError(400, "headshot.bad_photo", "照片要先用上傳功能上傳")
    wf = workflow.active(db, "face_detect")                          # YOLO values (wf face_yolo)
    head = face.crop(p.read_bytes(), wf, f"hs_{p.stem}")             # her face, square
    if not head or not face.ok(face.ask(setting.get(db, "headshot_check_prompt"), head)):   # one clear adult woman?
        raise AppError(400, "headshot.refused", "照片要是一位清楚的成年女性")   # no maid is made
    hp = p.with_name(f"{p.stem}_head.png")                           # the crop, next to the photo
    hp.write_bytes(head)
    asset.to_s3(hp)                                                  # owner rule: every asset local + S3
    hs = {"photo": str(p), "head": str(hp), **{k: setting.get(db, k) for k in KEYS}}   # what the worker needs
    return outfit_render.global_maids(db, 1, player_id=player_id, headshot=hs)   # 1) the new maid + her first picture, 2) the head
