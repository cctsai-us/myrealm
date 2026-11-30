#!/bin/bash
# owner 11-29 "get poses done": every rigged glb (10 masked + 2 bare bodies) x every pose in rift_3d_poses, through gpu_mgmt;
# one contact sheet per model to the Mac.
RP=/media/cctsai/ai-data-02/cctsai/dl_untrusted/rig_prep; OUT=/media/cctsai/ai-data-02/cctsai/myrealm_probes/rift3d/poses_all
cd ~/dev/myrealm; cp script/rift_3d_render.py $RP/
PY="python script/env_run.py envs/.env.dev $HOME/anaconda3/envs/comfyui/bin/python"
GLBS=$(for id in $(python3 script/models3d.py --list); do python3 script/models3d.py $id || exit 1; done) || exit 1   # every 3D model by id, sha256 checked (models3d.json)
POSES=$(python3 -c "import json;[print(p['name'],p['action'],p['frame'],p['head_yaw'],p['body_yaw']) for p in json.load(open('backend/data/global/facedetailer_ipadapters.json'))['facedetailer_ipadapters'][0]['rift_3d_poses']['poses']]")
for g in $GLBS; do
  m=$(basename $(dirname $g))_$(basename $g .glb)              # e.g. base_female, mask_male_lv3 (the models3d id)
  mkdir -p $OUT/$m
  while read name act fr hy by; do
    [ -f $OUT/$m/${name}_rgba.png ] && continue
    $PY -c "
import sys; sys.path.insert(0, 'backend')
from provider import gpu_mgmt
o = gpu_mgmt.run('pyscript', {'script': '$RP/rift_3d_render.py', 'blender': True, 'args': ['$g', '$OUT/$m', '$name', '$act', '$fr', '832', '1216', '$hy', '0', '0', '$by'], 'out_dir': '$OUT/$m'}, 3600, gpu_id='ai-02/3')
print('POSE $m $name', o.get('job_id'))" 2>&1 | grep -E "^POSE|Error|Traceback" | cut -c1-200
  done <<< "$POSES"
  $HOME/anaconda3/envs/mask3d/bin/python -c "
from PIL import Image, ImageDraw
import sys
names=sys.argv[1].split(); ims=[]
for n in names:
    im=Image.open('$OUT/$m/'+n+'_rgba.png').convert('RGBA'); bg=Image.new('RGBA',im.size,'white'); bg.alpha_composite(im)
    im=bg.convert('RGB').resize((312,456)); ImageDraw.Draw(im).text((6,4),n,fill='black'); ims.append(im)
c=Image.new('RGB',(312*len(ims),456),'white'); [c.paste(im,(i*312,0)) for i,im in enumerate(ims)]; c.save('$OUT/${m}_sheet.png')" "$(echo "$POSES" | cut -d' ' -f1 | tr '\n' ' ')" && scp -q -o BatchMode=yes $OUT/${m}_sheet.png 'ms:~/Downloads/rift3d_grid/poses_'${m}'.png' && echo "SHEET $m"
done
echo POSE_ALL_DONE
