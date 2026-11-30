#!/bin/bash
# Run the rift_3d grid: render each pose (Blender via gpu_mgmt), then every ControlNet combination (ComfyUI via gpu_mgmt).
R=/media/cctsai/ai-data-02/cctsai/myrealm_probes/rift3d; cd ~/dev/myrealm
GLB=/media/cctsai/ai-data-02/cctsai/dl_untrusted/rigged_check/male_mask_lv5_rigged_fixed.glb
RIFT=/media/cctsai/ai-data-02/cctsai/myrealm/eras/honnoji_1582/media/rifts/02_sakamoto_2_normal.png
G=$(python3 -c "import json;print(json.dumps(json.load(open('backend/data/global/facedetailer_ipadapters.json'))['facedetailer_ipadapters'][0]['rift_3d_grid']))")
i=0
for pose in $(echo "$G" | python3 -c "import json,sys;[print('%s:%s:%s:%s:%s'%tuple(p)) for p in json.load(sys.stdin)['poses']]"); do
  IFS=: read act fr yaw pitch roll <<< "$pose"; P=p$i; i=$((i+1))
  python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python -c "
import sys; sys.path.insert(0, 'backend')
from provider import gpu_mgmt
o = gpu_mgmt.run('pyscript', {'script': '$R/rift_3d_render.py', 'blender': True, 'args': ['$GLB', '$R/poses', '$P', '$act', '$fr', '832', '1216', '$yaw', '$pitch', '$roll'], 'out_dir': '$R/poses'}, 3600, gpu_id='ai-02/3')
print('POSE $P $act $fr yaw $yaw job', o.get('job_id'))" 2>&1 | grep -E "^POSE|Error"
  for cn in $(echo "$G" | python3 -c "import json,sys;print(' '.join(json.load(sys.stdin)['pose_cn']))"); do
   for ps in $(echo "$G" | python3 -c "import json,sys;print(' '.join(map(str,json.load(sys.stdin)['pose_strength'])))"); do
    for pe in $(echo "$G" | python3 -c "import json,sys;print(' '.join(map(str,json.load(sys.stdin)['pose_end'])))"); do
     for dd in $(echo "$G" | python3 -c "import json,sys;print(' '.join('%s:%s'%tuple(x) for x in json.load(sys.stdin)['depth']))"); do
      IFS=: read ds de <<< "$dd"; tag=${cn%%-xinsir*}; tag=${tag%%.safetensors}; tag=${tag/controlnet-/}
      OUT=$R/grid/${P}_${act%%_*}${fr}_yaw${yaw}__${tag}_ps${ps}_pe${pe}_ds${ds}_de${de}.png
      python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python script/rift_3d_comfy.py $R/poses/${P}_maskdepth_0001.png $R/poses/${P}_openpose.json $RIFT 5 $OUT $cn $ps $pe $ds $de 'ms:~/Downloads/rift3d_grid/' 2>&1 | grep -E "^job|Error|GpuUnavailable" | cut -c1-200
     done; done; done; done
done
echo GRID_DONE
