#!/bin/bash
# owner 11-28: build the 10 rigged body+mask glbs (male/female x Lv1-5), then check renders through gpu_mgmt (Blender, ai-02/3).
P=/media/cctsai/ai-data-02/cctsai/dl_untrusted/rig_prep; cd ~/dev/myrealm
B=/media/cctsai/ai-data-02/cctsai/blender/blender-3.0.1-linux-x64/blender
PY="python script/env_run.py envs/.env.dev $HOME/anaconda3/envs/comfyui/bin/python"
FEM=$P/Meshy_AI_Anime_Female_Basemesh_10k_Rigged_20261129_animated_mixamo_All_animation.glb
cp script/rift_3d_render.py $P/
for sex in ${SEXES:-male female}; do for n in 1 2 3 4 5; do
  RIG=$P/body_male.glb; [ $sex = female ] && RIG=$FEM
  CUDA_VISIBLE_DEVICES="" timeout 900 $B -b -P script/rift_rig_masks.py -- $RIG $P/output/body_${sex}_mask_lv$n.glb $P/rigged/${sex}_mask_lv$n.glb 2>&1 | grep -E "\[rig\]|Error" | sed "s/^/${sex} lv$n /"
done; done
ACT=$(echo); for g in $P/rigged/*.glb; do b=$(basename $g .glb)
  for spec in "rest:REST:0:0:0" "walk_head45:Walking_Armature:12:45:0" "body45:REST:0:0:45" "run5:Running_Armature:5:0:0"; do
    IFS=: read tag act fr hy by <<< "$spec"
    $PY -c "
import sys; sys.path.insert(0, 'backend')
from provider import gpu_mgmt
o = gpu_mgmt.run('pyscript', {'script': '$P/rift_3d_render.py', 'blender': True, 'args': ['$g', '$P/check', '${b}_$tag', '$act', '$fr', '832', '1216', '$hy', '0', '0', '$by'], 'out_dir': '$P/check'}, 3600, gpu_id='ai-02/3')
print('CHECK ${b}_$tag', o.get('job_id'))" 2>&1 | grep -E "^CHECK|Error" | cut -c1-200
    scp -q -o BatchMode=yes $P/check/${b}_${tag}_rgba.png "ms:~/Downloads/rift3d_grid/rig_${b}_${tag}.png" 2>/dev/null
  done; done
echo RIG_ALL_DONE
