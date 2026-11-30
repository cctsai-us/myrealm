#!/bin/bash
# wait for round 5, set aside the rejected 01/03 pictures, then redraw 01 and 03 with the stricter prompt
until grep -q '^DONE' /home/cctsai/dev/myrealm/script/scene_cards/gen_bandits5.log; do sleep 3; done
cd /home/cctsai/dev/myrealm/script/scene_cards/bandits && for f in bandit_01_*.png bandit_03_*.png; do [ -e "$f" ] && mv "$f" "rej_$f"; done
cd /home/cctsai/dev/myrealm/backend && python ../script/env_run.py ../envs/.env.dev python /home/cctsai/dev/myrealm/script/scene_cards/gen_bandits6.py /home/cctsai/dev/myrealm/script/scene_cards/bandits bandit_01 bandit_02 bandit_03
