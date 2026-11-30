"""Each maid's folder backend/data/figures/maids/<maid_id>/: maid.json (a copy of her game.maid row, written by the program,
never by hand; the DB is the source), notes.json, chat.jsonl (helper/chat_log). load() reads every *.json at once."""
import json                                                          # JSON files
import os                                                            # atomic replace
import shutil                                                        # remove a folder tree
from pathlib import Path                                             # paths
from uuid import UUID                                                # maid ids are uuid7

from helper.chat_log import MAIDS_DIR                                # same root as the chat log

COLUMNS = ("id", "archetype", "default_name", "registry_no", "image_seed", "source_seed", "traits_version",
           "personas_version", "height_cm", "signature_hex", "rare", "look", "about", "personality", "profile",
           "kind", "era_id", "famous_code", "event_id", "player_id", "site_id", "status", "image_asset_id", "image_url",   # 0016
           "created_at", "updated_at")                               # every game.maid column


def write_maid(m) -> Path:
    """Write (or rewrite) her maid.json from the DB row; atomic, so a reader never sees half a file."""
    d = MAIDS_DIR / str(m.id)                                        # her folder
    d.mkdir(parents=True, exist_ok=True)                             # first time: create it
    data = {c: (str(v) if isinstance(v := getattr(m, c), UUID) else v) for c in COLUMNS}   # uuid -> text
    tmp = d / "maid.json.tmp"                                        # write beside, then swap
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, d / "maid.json")                                 # atomic on the same disk
    return d / "maid.json"


def load(maid_id: UUID) -> dict:
    """Every *.json in her folder, keyed by file name without .json: {"maid": {...}, "notes": {...}}."""
    d = MAIDS_DIR / str(maid_id)                                     # her folder
    return {p.stem: json.loads(p.read_text(encoding="utf-8"))        # one entry per file
            for p in sorted(d.glob("*.json"))} if d.is_dir() else {}  # no folder yet: nothing


def remove(maid_id: UUID) -> None:
    """Delete her folder (maid.json, notes, chat log) after her row is gone; missing folder: nothing to do."""
    shutil.rmtree(MAIDS_DIR / str(maid_id), ignore_errors=True)      # only under MAIDS_DIR, by her uuid
