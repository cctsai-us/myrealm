#!/usr/bin/env bash
# QA on ai-01 (owner 12-01): copy this working tree there, install, migrate and build. Restarting the services is a
# separate step the owner OKs: ssh ai-01 'systemctl --user enable --now cloudflared-myrealm-qa1 myrealm-api myrealm-admin myrealm-web'.
# Needs envs/.env.qa on ai-01 (never copied from here; secrets stay per machine).
set -euo pipefail
SRC=~/dev/myrealm/                                                   # ai-02 tree, incl. uncommitted work
ssh ai-01 'test -f ~/dev/myrealm/envs/.env.qa' || { echo "ai-01 沒有 envs/.env.qa，先請 yoii 準備"; exit 1; }
rsync -a --delete \
  --exclude envs/ --exclude .git/ --exclude node_modules/ --exclude .next/ --exclude dist/ \
  --exclude __pycache__/ --exclude '*.log' "$SRC" ai-01:~/dev/myrealm/   # envs/ on ai-01 is never touched
ssh ai-01 bash -s <<'REMOTE'
set -euo pipefail
cd ~/dev/myrealm
PY=~/miniconda3/envs/myrealm/bin/python                              # conda env on ai-01 (Python 3.12)
export PATH=~/miniconda3/envs/myrealm/bin:$PATH                      # its Node 24 / npm first (Next 16 needs Node 20+; system Node is 18)
E="python3 script/env_run.py envs/.env.qa"                           # QA settings, loaded only by env_run
$PY -m pip install -q -r backend/requirements.txt                    # same packages as dev
mkdir -p /media/cctsai/ai-01-data/cctsai/myrealm/{pgdata,redis,assets}   # data folders on the 19 TB disk (first run)
$E docker compose -f docker/compose.yaml --profile qa up -d postgres redis   # QA Postgres + its own Redis (PGDATA_DIR, REDIS_DIR from .env.qa)
until docker exec myrealm-postgres-1 pg_isready -q -h 127.0.0.1 -U myrealm; do sleep 1; done   # TCP check: the first-run init server listens on the socket only
(cd backend && python3 ../script/env_run.py ../envs/.env.qa $PY -m alembic upgrade head)   # schema to head
(cd web && npm ci)                                                   # web packages
for app in maid admin; do                                            # each Next.js app on its own (no turbo: it wants a packageManager field)
  (cd web/apps/$app && python3 ../../../script/env_run.py ../../../envs/.env.qa npm run build)   # NEXT_PUBLIC_* from .env.qa
done
(cd game && npm ci)                                                  # the game packages (Expo)
$E $PY game/scripts/build_web.py                                     # the game web build
mkdir -p ~/.config/systemd/user && cp deploy/qa/*.service ~/.config/systemd/user/ && systemctl --user daemon-reload   # units (not started)
echo "QA 已同步、建置完成；重啟服務要老闆同意"
REMOTE
