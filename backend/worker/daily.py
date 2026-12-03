"""Once a day at 00:05 Taiwan time (owner 12-01): POST /admin/maids/daily — wages, unpaid days, maids leaving, classes
that ended, offers that expired. All logic is in controller/maid_life (only through the API).
python -m worker.daily [--once]"""
import logging, os, sys, time                                        # log, env, argv, sleep
from datetime import datetime, timedelta                             # the next run
from zoneinfo import ZoneInfo                                        # Taiwan day

import httpx                                                         # the admin API

log = logging.getLogger("daily")
TZ = ZoneInfo("Asia/Taipei")
API = httpx.Client(base_url=os.getenv("MYREALM_API_URL", "http://127.0.0.1:4800").rstrip("/") + "/api/v1/admin",
                   headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=600)   # this project's API


def run() -> None:
    try:
        log.info("daily %s", API.post("/maids/daily").raise_for_status().json())   # counts only
    except Exception as e:                                           # never print secrets; type only
        log.error("daily failed: %s", type(e).__name__)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    if "--once" in sys.argv:
        return run()
    while True:
        now = datetime.now(TZ)
        nxt = (now + timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
        if now.hour == 0 and now.minute < 5:
            nxt = now.replace(hour=0, minute=5, second=0, microsecond=0)
        time.sleep(max(1.0, (nxt - now).total_seconds()))            # until 00:05
        run()


if __name__ == "__main__":
    main()
