#!/usr/bin/env bash
# The test browser / the sim with the dev settings (envs/.env.dev loaded by env_run; secrets never printed).
# e.g. script/e2e/run.sh --tester 58558e --flow sortie  |  script/e2e/run.sh --tester 58558e --manual
#      script/e2e/run.sh sim --players 20 --minutes 60    (owner 12-03: 模擬玩家, headless)
#      script/e2e/run.sh rebuild 20261203-114604-sortie   (report.json + report.html again)
cd "$(dirname "$0")/../../backend" || exit 1                         # env_run paths are relative to backend/
PY=../script/e2e/browser.py                                          # the test browser
if [ "$1" = "sim" ]; then shift; PY=../script/e2e/sim.py; fi         # the sim
if [ "$1" = "rebuild" ]; then exec ~/anaconda3/envs/qt/bin/python ../script/e2e/browser.py "$@"; fi   # files only: no settings
exec python ../script/env_run.py ../envs/.env.dev ~/anaconda3/envs/qt/bin/python "$PY" "$@"   # qt env has Playwright
