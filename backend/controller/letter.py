"""The slot's envelope (owner 11-29): open a letter, then go to its scene. A random scene (owner 11-29: "pick a random
scene"): one event of a site that has a letter, with approved pages that have a picture. Letter, names and pages
come from each era's era.json (sites[].letter, events[].pages[]) read through the era controller. Owner 12-04: the
envelope opens an inbox (game.player_letter: sent ts, click ts per player per letter)."""
import random                                                        # the random scene
import uuid                                                          # letter ids from the URL

from controller import era, scene, setting                           # era.json of every era; the scene (controller/scene.py); settings
from helper.errors import AppError                                   # nothing to show
from helper.time import now_ms                                       # click ts
from model.player_letter import PlayerLetterRepo                     # the envelope's inbox (0063)


def _picks(db) -> list[tuple]:
    """Every published event: (era code, era.json, site, event). Only status "published" (08, owner 11-30: it has its
    own letter and every page and picture is approved)."""
    out = []                                                         # (era code, era.json, site, event)
    for e in era.eras(db):
        d = era.get_data(db, e["code"]) or {}
        for s in d.get("sites") or []:
            for ev in s.get("events") or []:
                if ev.get("status") == "published":
                    out.append((e["code"], d, s, ev))
    return out


def published(db) -> list[tuple]:
    """Every published event (era code, era.json, site, event): Attack picks one at random (owner 12-05)."""
    return _picks(db)


def letter(db, p) -> dict:
    """A random published event's letter and scene (the home alerts' scene). Events the player finished: later
    (owner 11-30: with the battles)."""
    picks = _picks(db)
    if not picks:
        raise AppError(404, "letter.none", "還沒有信")
    return scene.view(db, p, *random.choice(picks))


def _subject(ev: dict) -> dict:
    """The letter's subject in each language: its first line (e.g. 「急！救救我們！」)."""
    return {lg: (t or "").split("\n", 1)[0].strip() for lg, t in (ev.get("letter") or {}).items()}


def inbox(db, p, page: int = 0) -> dict:
    """Owner 12-04: the envelope's list, newest first, letter_rules.inbox_rows per page (owner 12-05: << >> pages);
    unread (never opened) = bold. A player with no letters yet is sent letter_rules.start_events random published events
    first (sent ts = now). {letters, page, pages, rows, unread, poll_s}."""
    rules, r = setting.get(db, "letter_rules"), PlayerLetterRepo(db)
    if r.count(p.id) == 0:                                           # first look: the starting letters
        picks = _picks(db)
        for code, _d, _s, ev in random.sample(picks, min(len(picks), int(rules["start_events"]))):
            r.add(p.id, "event", code, ev["id"])                     # sent now
        r.commit()
    n = int(rules["inbox_rows"])                                     # rows per page (the pop-up's size)
    pages = max(1, -(-r.count(p.id) // n))                           # at least one (empty) page
    page = max(0, min(int(page), pages - 1))                         # past the end: the last page
    evs = {(c, ev.get("id")): ev for c, _d, _s, ev in _picks(db)}    # published events by (era, id)
    rows = []
    for x in r.list(p.id, n, page * n):
        ev = evs.get((x.era_code, x.event_id))
        rows.append({"id": str(x.id), "kind": x.kind, "subject": _subject(ev) if ev else {}, "unread": x.clicked_at is None, "sent_at": x.sent_at})   # no longer published: empty subject
    return {"letters": rows, "page": page, "pages": pages, "rows": n, "unread": r.unread(p.id),   # unread: all pages (the envelope's red dot)
            "poll_s": rules.get("poll_seconds")}                     # owner 12-05: the game asks again every 30 s (letter_rules)


def open_letter(db, p, letter_id: str) -> dict:
    """Owner 12-04: open one of the player's letters: the first open stores the click ts; then its letter and scene."""
    try:
        lid = uuid.UUID(letter_id)
    except ValueError:
        raise AppError(404, "letter.not_found", "沒有這封信")
    r = PlayerLetterRepo(db)
    x = r.get(p.id, lid)
    if x is None:
        raise AppError(404, "letter.not_found", "沒有這封信")
    hit = next(((c, d, s, ev) for c, d, s, ev in _picks(db) if c == x.era_code and ev.get("id") == x.event_id), None)
    if hit is None:
        raise AppError(404, "letter.gone", "這封信已經不在了")
    r.click(x, now_ms())                                             # click ts (first open only)
    r.commit()
    newer, older = r.neighbor(x, True), r.neighbor(x, False)         # owner 12-05: << >> on the letter
    return {**scene.view(db, p, *hit), "id": str(x.id), "prev_id": str(newer.id) if newer else None, "next_id": str(older.id) if older else None}
