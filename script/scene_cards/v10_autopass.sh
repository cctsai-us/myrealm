#!/bin/bash
# Each finished merged-AnyPose MAID figure -> 2.5D pass on ai-02/2 at once (weapon is redrawn by code later, so nothing kept).
D=/media/cctsai/ai-data-02/cctsai/myrealm/duel_v10; T=/home/cctsai/dev/myrealm/script/scene_cards
cd /home/cctsai/dev/myrealm/backend
end=$((SECONDS+2400))
while [ $SECONDS -lt $end ]; do
  for f in $D/ap_maid_ref_maid_s16250*_s1630*_mg.png; do
    [ -f "$f" ] || continue; done_flag="$f.passq"; [ -f "$done_flag" ] && continue; touch "$done_flag"
    KEEP="0,0,1,1" nohup python ../script/env_run.py ../envs/.env.dev python -u $T/v10_pass1.py "$f" maid 0.55 1632001 > "$T/v10_ap_$(basename $f .png).log" 2>&1 &
    echo "$(date +%T) pass sent $(basename $f)"
  done
  sleep 10
done
