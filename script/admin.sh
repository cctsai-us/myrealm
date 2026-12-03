#!/bin/bash
# Admin API call for the owner (owner 12-03): admin.sh METHOD PATH [JSON | @file]
# e.g. admin.sh POST /eras/sanguo_208/characters/queue-front '{"ids":["apFTzdbKBGaF"]}'
# Keys come from envs/.env.dev through env_run.py; they are never printed or put in argv.
set -euo pipefail                                                    # stop on the first error
M="${1:?method, e.g. GET POST PATCH}"; P="${2:?path, e.g. /eras/sanguo_208/data}"   # method and API path
B="${3:-}"                                                           # optional body: JSON text or @file
cd "$(dirname "$0")/.."                                              # repo root (env_run, envs/)
export M P B                                                         # handed to the inner shell
/usr/bin/python3 script/env_run.py envs/.env.dev bash -c '
  printf "X-Admin-Key: %s\nCF-Access-Client-Id: %s\nCF-Access-Client-Secret: %s\nContent-Type: application/json\n" \
    "$ADMIN_KEY" "$CF_ACCESS_E2E_ID" "$CF_ACCESS_E2E_SECRET" |       # headers on stdin, not argv
  curl -s -H @- -X "$M" "https://mymaid-admin-dev1.yoii.ai/api/v1/admin$P" \
    ${B:+--data-binary "$B"} -w "\nHTTP %{http_code}\n"'             # body only when given; status on the last line
