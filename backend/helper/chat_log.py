"""Each maid's chat with her master as an append-only JSONL file, as Claude Code keeps a session:
backend/data/figures/maids/{maid_id}/chat.jsonl, one event per line, never rewritten. A maid belongs to one player
(player_maid.maid_id is unique), so her folder holds that one pair's history."""
import fcntl                                                         # one writer at a time per file (API + worker)
import json                                                          # one JSON object per line
import os                                                            # fsync, seek from the end
import time                                                          # event time in unix ms
from pathlib import Path                                             # paths
from uuid import UUID                                                # maid ids are uuid7

MAIDS_DIR = Path(__file__).resolve().parents[1] / "data" / "figures" / "maids"   # backend/data/figures/maids (git-ignored)


def path(maid_id: UUID) -> Path:
    """Her chat file (may not exist yet; append() makes the folder)."""
    return MAIDS_DIR / str(maid_id) / "chat.jsonl"                   # one folder per maid


def append(maid_id: UUID, event: dict) -> dict:
    """Add one event at the end, e.g. {"dir":"in","text":"早安","line_message_id":"..."}; returns it with "at"."""
    ev = {"at": int(time.time() * 1000), **event}                    # time first, unless the caller gave one
    line = json.dumps(ev, ensure_ascii=False, separators=(",", ":")) + "\n"   # one line, Chinese kept readable
    p = path(maid_id)                                                # her file
    p.parent.mkdir(parents=True, exist_ok=True)                      # first message: create her folder
    with open(p, "a", encoding="utf-8") as f:                        # append mode: never touches earlier lines
        fcntl.flock(f, fcntl.LOCK_EX)                                # API and worker may write at the same moment
        f.write(line)                                                # the whole line in one write
        f.flush(); os.fsync(f.fileno())                              # on disk before we answer LINE
    return ev                                                        # caller may cache it in Redis


def tail(maid_id: UUID, n: int, block: int = 8192) -> list[dict]:
    """The last n events, oldest first, read backwards from the end: cost depends on n, not on the file's size."""
    p = path(maid_id)                                                # her file
    if not p.exists():                                               # no chat yet
        return []                                                    # nothing to show
    with open(p, "rb") as f:                                         # bytes: seek from the end
        f.seek(0, os.SEEK_END); pos = f.tell(); buf = b""            # start at the end
        while pos > 0 and buf.count(b"\n") <= n:                     # until n full lines (+1 for a partial first)
            step = min(block, pos); pos -= step                      # one block further back
            f.seek(pos); buf = f.read(step) + buf                    # prepend it
    out = []                                                         # parsed events
    for l in buf.split(b"\n")[-(n + 1):]:                            # the last n lines (plus maybe a cut one)
        try:
            out.append(json.loads(l))                                # a whole line
        except ValueError:                                           # empty, cut at the block edge, or torn by a crash
            continue                                                 # skipped, never fails the reply
    return out[-n:]                                                  # oldest first, at most n
