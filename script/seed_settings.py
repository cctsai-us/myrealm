"""Seed editable settings through the admin API (never in code):
python script/env_run.py envs/.env.dev python script/seed_settings.py [base_url]   (default http://localhost:4800)"""
import os
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4800").rstrip("/") + "/api/v1/admin/settings/"
SEED = {
    "maid_chat_system": ((ROOT / "doc/prompts/maid_chat_system.txt").read_text(encoding="utf-8"),
                         "女僕在 LINE 聊天室的系統提示；{maid_name}（主人取的名字）等欄位由程式從玩家選的女僕填入"),
}
h = {"X-Admin-Key": os.environ["ADMIN_KEY"]}
for key, (value, note) in SEED.items():
    try:
        r = httpx.put(BASE + key, json={"value": value, "note": note}, headers=h, timeout=10)
        print(key, r.status_code)
    except httpx.HTTPError as e:
        print(key, "失敗", type(e).__name__)
