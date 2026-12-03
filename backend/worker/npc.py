"""NPC players (owner 12-01): every npc_rules.tick_minutes, POST /admin/npc/tick (each NPC acts by chance, through the
same controllers a person's taps use). Off while npc_rules.on is false. python -m worker.npc [--once]"""
import logging, os, sys, time                                        # log, env, argv, sleep

import httpx                                                         # the admin API

log = logging.getLogger("npc")
API = httpx.Client(base_url=os.getenv("MYREALM_API_URL", "http://127.0.0.1:4800").rstrip("/") + "/api/v1/admin",
                   headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=600)   # this project's API


def tick() -> float:
    """One round; returns the minutes until the next (npc_rules.tick_minutes, 5 when unreadable)."""
    try:
        rr = API.get("/settings/npc_rules").raise_for_status().json()["value"]
        log.info("tick %s", API.post("/npc/tick").raise_for_status().json())
        return float(rr.get("tick_minutes") or 5)
    except Exception as e:                                           # type only
        log.error("tick failed: %s", type(e).__name__)
        return 5.0


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    if "--once" in sys.argv:
        tick(); return
    while True:
        time.sleep(tick() * 60)


if __name__ == "__main__":
    main()
