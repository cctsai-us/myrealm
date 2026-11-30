#!/bin/bash
# owner 11-29 "get poses done" (TEST, owner away): rift picture -> 3D mask on (Qwen combine, front render of the right rigged glb)
# -> text pose edits (rift_3d.qwen_pose_generic_try) -> Mac.  Args: list of "<rift png name>:<gender female|male>:<level>"
cd ~/dev/myrealm
R=/media/cctsai/ai-data-02/cctsai/myrealm_probes/rift3d; PA=$R/poses_all; OUT=$R/chain
RIFTS=/media/cctsai/ai-data-02/cctsai/myrealm/eras/honnoji_1582/media/rifts
PY="python script/env_run.py envs/.env.dev $HOME/anaconda3/envs/comfyui/bin/python"
ANG=qwen_image_edit_2511_fp8_scaled_lightning_4steps_multiple_angles_merged.safetensors
for spec in "$@"; do
  IFS=: read rp g L <<< "$spec"; n=${rp%_normal.png}; D=$OUT/$n
  [ -f $D/combine.png ] || $PY script/rift_3d_qwen.py $PA/mask_${g}_lv$L/front_rgba.png $RIFTS/$rp $D combine - qwen_prompt_generic_try 2>&1 | grep -E "^job|rror" | cut -c1-160
  for p in walk kick body34 head45 side; do
    [ -f $D/$p.png ] && continue
    extra=""; src=$D/combine.png; [ $p = side ] && { extra=$ANG; src=$D/body34.png; }   # side view from the 3/4 view (test 11-29: 5/5)
    $PY script/rift_3d_qwen.py - $src $D $p - qwen_pose_generic_try.$p only $extra 2>&1 | grep -E "^job|rror" | cut -c1-160
  done
  $HOME/anaconda3/envs/mask3d/bin/python -c "
from PIL import Image
fs=['$RIFTS/$rp','$PA/mask_${g}_lv$L/front_rgba.png']+['$D/'+p+'.png' for p in ['combine','walk','kick','body34','head45','side']]
ims=[]
for f in fs:
    im=Image.open(f).convert('RGBA'); bg=Image.new('RGBA',im.size,'white'); bg.alpha_composite(im); ims.append(bg.convert('RGB').resize((260,380)))
c=Image.new('RGB',(260*len(ims),380),'white'); [c.paste(im,(i*260,0)) for i,im in enumerate(ims)]; c.save('$OUT/${n}_sheet.png')" && scp -q -o BatchMode=yes $OUT/${n}_sheet.png "ms:~/Downloads/rift3d_grid/chain_${n}_lv$L.png" && echo "SHEET $n"
done
echo CHAIN_DONE
