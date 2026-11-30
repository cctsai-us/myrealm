#!/bin/bash
# owner 11-28 "try diff combos": 3 poses x 2 Qwen seeds, then the 2.5D pass at each denoise in rift_3d.denoise_25d_try.
R=/media/cctsai/ai-data-02/cctsai/myrealm_probes/rift3d; cd ~/dev/myrealm
GLB=/media/cctsai/ai-data-02/cctsai/dl_untrusted/rigged_check/male_mask_lv5_rigged_fixed.glb
RIFT=/media/cctsai/ai-data-02/cctsai/myrealm/eras/honnoji_1582/media/rifts/02_sakamoto_2_normal.png
PY="python script/env_run.py envs/.env.dev $HOME/anaconda3/envs/comfyui/bin/python"
cp script/rift_3d_render.py $R/
for spec in "p1:Walking_Armature:12:0" "p2:Walking_Armature:12:25"; do
  IFS=: read P act fr yaw <<< "$spec"
  $PY -c "
import sys; sys.path.insert(0, 'backend')
from provider import gpu_mgmt
o = gpu_mgmt.run('pyscript', {'script': '$R/rift_3d_render.py', 'blender': True, 'args': ['$GLB', '$R/poses', '$P', '$act', '$fr', '832', '1216', '$yaw', '0', '0'], 'out_dir': '$R/poses'}, 3600, gpu_id='ai-02/3')
print('POSE $P', o.get('job_id'))" 2>&1 | grep -E "^POSE|Error"
done
for P in p0 p1 p2; do for s in a b; do
  $PY script/rift_3d_qwen.py $R/poses/${P}_rgba.png $RIFT $R/qwen ${P}_qwen_$s 2>&1 | grep -E "^job|Error|GpuUnavailable" | cut -c1-200
  scp -q -o BatchMode=yes $R/qwen/${P}_qwen_$s.png 'ms:~/Downloads/rift3d_grid/' 2>/dev/null
done; done
for den in $(python3 -c "import json;print(' '.join(map(str,json.load(open('backend/data/global/facedetailer_ipadapters.json'))['facedetailer_ipadapters'][0]['rift_3d']['denoise_25d_try'])))"); do
  $PY script/era_25d.py $R/qwen http://localhost:4800 $den 2>&1 | grep -E "^job|失敗|Error" | cut -c1-200
  for f in $R/qwen_25d_d$den/*.png; do scp -q -o BatchMode=yes "$f" "ms:~/Downloads/rift3d_grid/25d_d${den}_$(basename $f)" 2>/dev/null; done
done
echo QWEN_TRY_DONE
