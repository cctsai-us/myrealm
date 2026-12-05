"""Owner 12-04 (doc/IMAGE_GENERATION_FLOW.md): one round of the automatic image work for one era, run by cron every 10 min.
  0. fill: regular maids, non-event maids and rifts up to --target (script/era_gen_values.py; extra people share Events)
  1. review the pictures waiting for review (Claude, headless `claude -p`, Read only) -> 2. approve, or reject (= drawn again)
  3. the era's jobs in the queue  4. every slot not done (never asked, or its newest picture rejected)
  5. send the missing ones: first batch (fronts + both battle poses), then l45 / r45 of every approved front
  6. write the report .json (setting image_round.report_dir/<era>/<YYYYMMDD_HHMM>.json)
python script/env_run.py envs/.env.dev python script/image_round.py <era_id> --target 100
Settings (admin site): image_round, image_round_review_prompt, image_check_rules, era_image_sets. Prints exception types only."""
import argparse                                                      # era id, --target
import fcntl                                                         # one round at a time per era
import json                                                          # API bodies, era.json, the report
import os                                                            # ADMIN_KEY, API URL
import re                                                            # the verdict line
import subprocess                                                    # era_gen_values.py, claude -p
import sys                                                           # exit codes
import tempfile                                                      # the picture copy Claude reads
import time                                                          # timestamps
from pathlib import Path                                             # files

import httpx                                                         # admin API

ROOT = Path(__file__).resolve().parents[1]                           # repo root
DATA = ROOT / "backend" / "data"                                     # era.json, global data (the files the backend draws from)
API_ROOT = os.getenv("MYREALM_API_URL", "http://127.0.0.1:4800").rstrip("/")   # this project's API
API = API_ROOT + "/api/v1/admin"                                     # admin routes
H = {"X-Admin-Key": os.environ.get("ADMIN_KEY", "")}                 # from envs/.env.dev via env_run, never argv
KINDS = ("starter", "rift", "maid")                                  # the kinds filled up to --target
WINDOWS = {"last_60m": 3600_000, "last_12h": 12 * 3600_000, "last_24h": 24 * 3600_000}   # owner 12-04: report windows (ms)


def get(path: str, **params) -> dict:
    """GET one admin route; raise on HTTP errors."""
    r = httpx.get(API + path, params=params, headers=H, timeout=120)   # one call
    r.raise_for_status()                                             # 4xx / 5xx -> exception
    return r.json()                                                  # its JSON


def post(path: str, body: dict) -> dict:
    """POST one admin route with a JSON body; raise on HTTP errors."""
    r = httpx.post(API + path, json=body, headers=H, timeout=300)    # one call
    r.raise_for_status()                                             # 4xx / 5xx -> exception
    return r.json()                                                  # its JSON


def setting(key: str):
    """One admin setting's value."""
    return get(f"/settings/{key}")["value"]                          # GET /settings/{key}


def era_json(era: str) -> dict:
    """The era's repo era.json: the file the backend draws its characters from (era_figure._source)."""
    return json.loads((DATA / "eras" / era / "era.json").read_text(encoding="utf-8"))


def fill(era: str, target: int) -> dict:
    """Step 0: new people up to the target for each kind; returns how many were added per kind."""
    u = era_json(era)["universe"]                                    # before
    before = {k: len((u.get(k) or {}).get("list") or []) for k in KINDS}
    no_suit = any(not (r.get("traits") or {}).get("battle_suit") for r in (u.get("rift") or {}).get("list") or [])   # rifts still without a suit
    no_level = any(not r.get("level") for r in (u.get("rift") or {}).get("list") or [])   # owner 12-05: rifts still without a level
    if all(n >= target for n in before.values()) and not no_suit and not no_level:     # nothing to add or assign: the file is left alone
        return {k: 0 for k in KINDS}
    r = subprocess.run([sys.executable, str(ROOT / "script" / "era_gen_values.py"), str(DATA / "eras" / era / "era.json"),
                        API_ROOT, "-", str(target)], capture_output=True, text=True, timeout=600)   # same env (ADMIN_KEY)
    if r.returncode != 0:                                            # e.g. names.json too short: stop, never invent
        raise RuntimeError("fill: " + (r.stderr or r.stdout).strip()[-300:])
    u = era_json(era)["universe"]                                    # after
    return {k: len((u.get(k) or {}).get("list") or []) - before[k] for k in KINDS}


def roles(era: str) -> dict:
    """Role -> its era.json ids (owner 12-04 order keys): figure_male, figure_maid, starter, rift, maid."""
    u = era_json(era)["universe"]
    figs = u.get("figure") or []                                     # men and figure maids
    return {"figure_male": [f["id"] for f in figs if "maid" not in f],   # men: front + 2 x 45 only
            "figure_maid": [f["id"] for f in figs if "maid" in f],   # her maid version
            **{k: [x["id"] for x in (u.get(k) or {}).get("list") or []] for k in KINDS}}


def slots(role: str, cfg: dict, sets: int, levels: list[int]) -> dict:
    """Set number (None = no set) -> (first-batch slots, side slots) of one character of this role."""
    first = cfg["first"].get(role, cfg["first"]["default"])          # fronts + both battle poses (men: era_front)
    fronts = [s for s in first if s.endswith("_front")]              # each approved front gets its 45-degree shots
    side = lambda pre: [pre + f[: -len("front")] + w for f in fronts for w in cfg["sides"]]   # era_front -> era_l45 ...
    if role.startswith("figure"):                                    # figures: one set, no prefix
        return {None: ([*first], side(""))}
    out = {}
    for k in range(1, sets + 1):                                     # era maids / starters / rifts: s1_ .. sX_
        pres = [f"s{k}_nomask_"] + [f"s{k}_lv{n}_mask_" for n in levels] if role == "rift" else [f"s{k}_"]   # rifts: no mask + Lv.1-5
        out[k] = ([p + s for p in pres for s in first], [x for p in pres for x in side(p)])
    return out


def pictures(era: str, ids: list[str]) -> dict:
    """Character id -> its pictures (newest first by created_at), 100 ids a call."""
    out = {}
    for i in range(0, len(ids), 100):                                # the route takes up to 200 ids
        got = get(f"/eras/{era}/characters/assets", ids=",".join(ids[i:i + 100]))["figures"]
        out |= {c: sorted(p, key=lambda a: a["created_at"], reverse=True) for c, p in got.items()}
    return out


def review(a: dict, cfg: dict, prompt: str, rules: str, work: Path) -> dict:
    """Steps 1-2: Claude looks at one pending picture; >= review_confidence sure it passes -> approve, else reject."""
    r = httpx.get(API_ROOT + a["url"], headers=H, timeout=120, follow_redirects=True)   # the picture (admin file route -> signed media URL)
    r.raise_for_status()
    ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}.get(r.headers.get("content-type", "").split(";")[0], ".png")
    f = work / f"{a['id']}{ext}"                                     # a copy for Claude to Read (the asset itself is untouched)
    f.write_bytes(r.content)
    text = prompt.replace("{path}", str(f)).replace("{variant}", a["variant"] or "").replace("{role}", a["role"]).replace("{rules}", rules)
    try:
        out = subprocess.run([cfg["claude"], "-p", text, "--allowedTools", "Read", "--output-format", "text"],
                             cwd=work, capture_output=True, text=True, timeout=cfg["review_timeout_s"]).stdout
    finally:
        f.unlink(missing_ok=True)                                    # only the copy
    m = re.findall(r"\{[^{}]*\}", out or "")                         # the verdict: the last {...} in the reply
    v = json.loads(m[-1]) if m else {"ok": False, "confidence": 0, "rule": "no_verdict", "note": "沒有審圖結果"}
    ok = bool(v.get("ok")) and int(v.get("confidence") or 0) >= cfg["review_confidence"]   # owner: >= 90% sure -> approve
    note = f"auto {v.get('confidence')}% {v.get('rule') or ''} {v.get('note') or ''}".strip()   # reject needs a note
    post(f"/assets/{a['id']}/{'approve' if ok else 'reject'}", {"note": note})   # rejected slots are drawn again in step 5
    return {"id": a["id"], "variant": a["variant"], "result": "approved" if ok else "rejected", "note": note,
            "at": int(time.time() * 1000)}                           # owner 12-04: when it was reviewed


def counts(pics: list[dict], since: int) -> dict:
    """Generated / reviewed / approved / rejected since this time (ms)."""
    gen = sum(1 for a in pics if a["created_at"] >= since)           # pictures made
    ok = sum(1 for a in pics if a["status"] == "approved" and (a.get("reviewed_at") or 0) >= since)
    bad = sum(1 for a in pics if a["status"] == "rejected" and (a.get("reviewed_at") or 0) >= since)
    return {"generated": gen, "reviewed": ok + bad, "approved": ok, "rejected": bad}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("era")                                           # e.g. honnoji_1582
    ap.add_argument("--target", type=int, required=True)             # owner 12-04: people per kind (e.g. 100)
    a = ap.parse_args()
    cfg = setting("image_round")                                     # order, first, sides, max_send, max_review, ...
    out_dir = Path(cfg["report_dir"]) / a.era                        # this era's reports
    out_dir.mkdir(parents=True, exist_ok=True)
    lock = open(out_dir / ".lock", "w")                              # cron every 10 min: a long round is never doubled
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("busy"); return                                        # the last round is still running
    now = int(time.time() * 1000)
    prev = sorted(out_dir.glob("*.json"))                            # earlier reports, oldest first
    prev_at = json.loads(prev[-1].read_text(encoding="utf-8"))["at"] if prev else None
    era = era_json(a.era)
    errors = []                                                      # this round's problems, in the report
    try:
        added = fill(a.era, a.target)                                # step 0
    except Exception as e:                                           # e.g. names.json too short: the other steps still run
        added = {k: 0 for k in KINDS}; errors.append(str(e)[:300] if isinstance(e, RuntimeError) else f"fill: {type(e).__name__}")
    who = roles(a.era)                                               # role -> ids
    role_of = {c: r for r, ids in who.items() for c in ids}
    pics = pictures(a.era, list(role_of))                            # every picture of every character

    prompt, rules = setting("image_round_review_prompt"), setting("image_check_rules")
    rules = "\n".join(f"- {x['code']}: {x['text']['en']}" for x in rules)   # one rule a line
    pending = sorted((p | {"role": role_of[c]} for c, ps in pics.items() for p in ps if p["status"] == "pending"),
                     key=lambda p: p["created_at"])[: cfg["max_review"]]   # oldest first
    reviews = []
    with tempfile.TemporaryDirectory(dir=out_dir) as work:           # step 1-2
        for p in pending:
            try:
                reviews.append(review(p, cfg, prompt, rules, Path(work)))
            except Exception as e:                                   # one picture failed: the rest go on
                reviews.append({"id": p["id"], "variant": p["variant"], "result": "error", "note": type(e).__name__,
                                "at": int(time.time() * 1000)})
    pics = pictures(a.era, list(role_of))                            # after the reviews

    jobs = get(f"/eras/{a.era}/characters/recent", limit=1)["jobs"]  # step 3: queued / running / failed
    sets = int(setting("era_image_sets").get(a.era, setting("era_image_sets")["default"]))
    levels = sorted({m["level"] for m in json.loads((DATA / "global" / "rift_masks.json").read_text(encoding="utf-8"))["rift_masks"]})
    progress, sent, skipped = {}, 0, {}
    slot_st = {"approved": 0, "pending": 0, "rejected": 0, "none": 0}   # owner 12-05: every slot by its newest picture
    lv_of = {r["id"]: r.get("level") for r in era_json(a.era)["universe"]["rift"]["list"]}   # owner 12-05: each rift's own mask level

    def send(c: str, k, want: list[str]) -> None:                    # step 5: the backend skips queued / need_front
        nonlocal sent
        try:
            r = post(f"/eras/{a.era}/characters/{c}/render", {"slots": want, "set": k})
            sent += r.get("images", 0)
            for s in r["skipped"]:
                skipped[s["code"]] = skipped.get(s["code"], 0) + 1
        except Exception as e:
            errors.append(f"{c}: {type(e).__name__}")

    for role in cfg["order"]:                                        # owner 12-04: men -> figure maids -> starters -> rifts -> maids
        later = []                                                   # owner 12-05: other mask levels, sent after every rift's own level
        p = {"people": len(who[role]), "first": {"need": 0, "done": 0}, "sides": {"need": 0, "done": 0}}
        for c in who[role]:
            newest = {}                                              # slot -> its newest picture
            for x in pics.get(c, []):
                newest.setdefault(x["variant"], x)
            for k, (first, side) in slots(role, cfg, sets, levels).items():
                for part, names in (("first", first), ("sides", side)):   # step 4: what is done
                    p[part]["need"] += len(names)
                    p[part]["done"] += sum(1 for s in names if s in newest and newest[s]["status"] == "approved")
                    for s in names:                                  # owner 12-05: summary counts
                        st = newest[s]["status"] if s in newest else "none"
                        slot_st[st if st in slot_st else "none"] += 1
                fronts_ok = {s for s in first if s in newest and newest[s]["status"] == "approved"}
                want = [s for s in first if s not in newest or newest[s]["status"] == "rejected"]   # never asked / rejected
                want += [s for s in side if (s not in newest or newest[s]["status"] == "rejected")
                         and s.rsplit("_", 1)[0] + "_front" in fronts_ok]   # sides only from their approved front
                if role == "rift":                                   # owner 12-05: no mask + own level first
                    rest = [s for s in want if "_mask_" in s and f"_lv{lv_of.get(c)}_mask_" not in s]
                    want = [s for s in want if s not in rest]
                    if rest:
                        later.append((c, k, rest))
                if not want or sent >= cfg["max_send"]:              # nothing missing, or this round's limit reached
                    continue
                send(c, k, want)
        for c, k, rest in later:                                     # then the other levels, while the limit allows
            if sent < cfg["max_send"]:
                send(c, k, rest)
        p["total"] = {x: p["first"][x] + p["sides"][x] for x in ("need", "done")}
        progress[role] = p
    progress["all"] = {part: {x: sum(progress[r][part][x] for r in cfg["order"]) for x in ("need", "done")}
                       for part in ("first", "sides", "total")}

    flat = [x for ps in pictures(a.era, list(role_of)).values() for x in ps]   # for the windows
    w = cfg["pace_hours"]                                            # owner 12-05: pace over the last pace_hours
    per_h = sum(1 for x in flat if x["created_at"] >= now - w * 3600_000) / w   # pictures drawn per hour
    day = counts(flat, now - 24 * 3600_000)                          # the last 24 h of reviews
    rej = day["rejected"] / day["reviewed"] if day["reviewed"] else 0   # share sent back (drawn again)
    to_draw = slot_st["none"] + slot_st["rejected"]                  # never drawn + to redraw
    summary = {"slots": sum(slot_st.values()), **slot_st, "to_draw": to_draw, "per_hour": round(per_h, 1),
               "reject_rate": round(rej, 3), "eta_hours": round(to_draw / (per_h * (1 - rej)), 1) if per_h and rej < 1 else None,
               "queue": {st: sum(1 for j in jobs if j["state"] == st) for st in ("queued", "running", "failed")}}
    params = {"target": a.target, **{k: cfg[k] for k in ("order", "first", "sides", "max_send", "max_review", "review_confidence",
                                                           "review_timeout_s", "keep_hours", "pace_hours")}, "image_sets": sets}   # owner 12-05: the settings of this round
    report = {"era": a.era, "era_name": era.get("name"), "at": now, "prev_at": prev_at, "target": a.target,
              "summary": summary, "params": params,
              "new_characters": added, "progress": progress,
              "since_last": counts(flat, prev_at or 0), **{k: counts(flat, now - ms) for k, ms in WINDOWS.items()},
              "this_round": {"reviewed": reviews, "sent_images": sent, "skipped": skipped, "errors": errors,
                             "queue": {s: sum(1 for j in jobs if j["state"] == s) for s in ("queued", "running", "failed")}}}
    f = out_dir / time.strftime("%Y%m%d_%H%M.json", time.localtime(now / 1000))
    f.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    keep = now - cfg["keep_hours"] * 3600_000                        # owner 12-04: reports are kept up to keep_hours (24)
    for old in prev:                                                 # this round's file is never removed
        try:
            if json.loads(old.read_text(encoding="utf-8"))["at"] < keep:
                old.unlink()
        except (OSError, ValueError, KeyError):                      # unreadable: left alone
            pass
    print(time.strftime("%H:%M"), "new", sent, "reviewed", len(reviews), "errors", len(errors), "->", f)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:                                           # no secrets in output
        print("error", type(e).__name__, str(e)[:200] if isinstance(e, RuntimeError) else "")
        sys.exit(1)
