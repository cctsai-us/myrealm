#!/bin/bash
# owner 11-28: Qwen-dressed rift (p0_qwen_a/b) takes 3D poses via AnyPose (image 2 = skeleton from the rig), then the head-keeping 2.5D pass.
R=/media/cctsai/ai-data-02/cctsai/myrealm_probes/rift3d; cd ~/dev/myrealm
PY="python script/env_run.py envs/.env.dev $HOME/anaconda3/envs/comfyui/bin/python"
RIFT=/media/cctsai/ai-data-02/cctsai/myrealm/eras/honnoji_1582/media/rifts/02_sakamoto_2_normal.png
A=$R/anypose_skel; mkdir -p $A
python3 -c "
import json; from PIL import Image
p=json.loads(Image.open('$RIFT').info['prompt'])['5']['inputs']['text']
json.dump([{'file':'%s_to_%s.png'%(a,b),'prompt':p} for a in ('p0_qwen_a','p0_qwen_b') for b in ('p1','p2','p3')], open('$A/prompts.json','w'), ensure_ascii=False, indent=1)"
for person in p0_qwen_a p0_qwen_b; do for P in p1 p2 p3; do
  $PY script/rift_3d_anypose.py $R/qwen/$person.png $R/poses/${P}_openpose.json $A/${person}_to_${P}.png 2>&1 | grep -E "^job|Error|GpuUnavailable" | cut -c1-200
  scp -q -o BatchMode=yes $A/${person}_to_${P}.png "ms:~/Downloads/rift3d_grid/skel_${person}_to_${P}.png" 2>/dev/null
done; done
for den in $(python3 -c "import json;print(' '.join(map(str,json.load(open('backend/data/global/facedetailer_ipadapters.json'))['facedetailer_ipadapters'][0]['rift_3d']['denoise_25d_try'])))"); do
  $PY script/rift_3d_25d.py $A 5 $den 'ms:~/Downloads/rift3d_grid/' 2>&1 | grep -E "^job|Error|GpuUnavailable" | cut -c1-200
done
echo ANYPOSE_SKEL_DONE
