#!/usr/bin/env bash
# Make QA (ai-01) a copy of dev (owner 12-02): dev database over QA's, then dev media into the QA bucket. Run on ai-02.
# Each machine uses only its own keys: .env.dev stays on ai-02, .env.qa on ai-01. `--media` = step 2 only.
set -euo pipefail                                                    # stop on the first error
cd "$(dirname "$0")/.."                                              # repo root
if [ "${1:-}" != "--media" ]; then
  # 1) DB: dump dev and restore it over QA's database, through ssh, nothing stored on disk
  docker exec myrealm-postgres-1 pg_dump -U myrealm -Fc --no-owner myrealm |
    ssh ai-01 'docker exec -i myrealm-postgres-1 pg_restore -U myrealm -d myrealm --clean --if-exists --no-owner'
  echo "db copied"
fi
# 2) media: ai-02 reads the dev bucket into a tar stream; ai-01 uploads it to the QA bucket with the same keys
rsync -a script/media_copy.py ai-01:dev/myrealm/script/              # the same script on ai-01
python3 script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/media_copy.py out |
  ssh ai-01 'cd ~/dev/myrealm && python3 script/env_run.py envs/.env.qa ~/miniconda3/envs/myrealm/bin/python script/media_copy.py in'
