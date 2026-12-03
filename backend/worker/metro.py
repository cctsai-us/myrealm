"""都市提案 worker (owner 12-02): pops metro:propose jobs (controller/metro.propose, rules inside) and, per metro:
Wikidata cities -> its landmarks minus excluded types -> Gemma writes a short 4-language description -> posts the metro to
the admin API (controller/metro.merge), one metro at a time so a long run shows progress and a failure loses one metro only.
python -m worker.metro [--once]"""
import json, logging, os, re, sys, time                              # job, log, env, JSON in the answer, argv, timestamps

import httpx                                                         # admin API
from controller.metro import QUEUE, STATUS, STATUS_TTL_S            # queue + status key (named in one place)
from core.redis import get_redis                                     # the queue
from provider import gpu_mgmt, wikidata                              # Gemma (only through gpu_mgmt), Wikidata

log = logging.getLogger("metro")                                     # journal
WAIT_S = float(os.getenv("METRO_GEMMA_WAIT_S", "600"))               # one Gemma answer took 161 s in the 12-02 probe
API = httpx.Client(base_url=os.getenv("MYREALM_API_URL", "http://127.0.0.1:4800").rstrip("/") + "/api/v1/admin",
                   headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=120)   # this project's API
LANGS = ("zh_tw", "zh_cn", "ja", "en")                               # every text in 4 languages


def describe(rules: dict, city: dict, items: list[dict]) -> dict:
    """Gemma: {landmark id: {zh_tw, zh_cn, ja, en}} — one call per metro. Prompt from metro_rules.desc_prompt with
    {city} and {list}. Any landmark Gemma skips or answers badly keeps an empty description (never filled by code)."""
    lst = json.dumps([{"id": x["id"], "name": x["name"]["en"] or x["name"]["zh_tw"]} for x in items], ensure_ascii=False)   # what Gemma sees
    p = rules["desc_prompt"].replace("{city}", city["name"]["en"]).replace("{list}", lst)   # the owner's prompt, filled in
    out = gpu_mgmt.chat(rules.get("gemma_kind", "gemma3_12b_chat"), [{"role": "user", "content": p}], WAIT_S)   # one answer
    m = re.search(r"\[.*\]", out, re.S)                              # the JSON list inside (Gemma wraps it in ```json)
    got = {}
    for a in json.loads(m.group(0)) if m else []:                    # [{id, desc:{4 langs}}]
        d = a.get("desc") if isinstance(a, dict) else None
        if isinstance(d, dict) and all(isinstance(d.get(k), str) and d[k].strip() for k in LANGS):   # all 4 or nothing
            got[str(a.get("id"))] = {k: d[k].strip() for k in LANGS}
    return got


def say(job: dict, **kw) -> None:
    """Write the run's status for the page; every write renews the 15-min expiry."""
    get_redis().set(STATUS, json.dumps({"job": job["id"], **kw}, ensure_ascii=False), ex=STATUS_TTL_S)


def run(job: dict) -> None:
    """One proposal: every metro in turn."""
    r = job["rules"]                                                 # the rules the owner set when he pressed 提案
    t0 = int(time.time() * 1000)                                     # when this run started
    say(job, state="starting", done=0, total=0, current="", started_at=t0)   # before the city lists
    must = wikidata.cities(0, len(r.get("must_include") or []) or 1, [], r.get("must_include") or [])   # owner's sure cities first
    ranked = wikidata.cities(r["min_population"], r["max_metros"], r["city_types"])   # then the best known
    todo = must + [x for x in ranked if x["id"] not in {m["id"] for m in must}]   # each city once
    for n, c in enumerate(todo):
        say(job, state="running", done=n, total=len(todo), current=c["name"]["en"], started_at=t0)   # before each city
        try:
            items = wikidata.landmarks(c["id"], r["landmarks_per_metro"], r["landmark_types"], r["exclude_types"])
            try:
                desc = describe(r, c, items) if items else {}         # Gemma per metro
            except Exception as e:  # noqa: BLE001 - no description is fine; the landmarks still count
                log.warning("metro %s gemma failed: %s", c["id"], type(e).__name__); desc = {}
            for x in items:
                x["desc"] = desc.get(x["id"], {k: "" for k in LANGS})   # empty = Gemma gave none
            API.post("/metros/merge", json=[{**c, "landmarks": items}]).raise_for_status()   # saved: file + DB
            log.info("metro %s ok: %d landmarks, %d described", c["id"], len(items), len(desc))
        except Exception as e:  # noqa: BLE001 - one bad metro must not stop the others
            log.warning("metro %s failed: %s", c["id"], type(e).__name__)   # type only, never values


def main() -> None:                                                  # the loop (as worker/scene.py)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    once = "--once" in sys.argv                                      # one job then stop
    while True:
        item = get_redis().blpop(QUEUE, timeout=30)                  # wait for a job
        if item:
            try:
                run(json.loads(item[1]))                             # the whole proposal
            except Exception as e:  # noqa: BLE001 - a failed run (Wikidata 504 ...) must not stop the worker
                log.warning("job failed: %s", type(e).__name__)      # type only; press 提案 again
            finally:
                get_redis().delete(STATUS)                           # idle again: 提案 enabled
        if once and item:
            return                                                   # --once: one job


if __name__ == "__main__":
    main()                                                           # python -m worker.metro
