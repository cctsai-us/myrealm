# 提案（第二步：完整程式碼）：用 Breeze TTS 2 訓練林志玲的聲音（2026-11-23，等老闆說「可以」才執行）

老闆選 A：照 Instavar 單一說話者的做法。程式用 minhhoang2705/breeze-tts（Linux 版，已下載到 ~/dev/tts/_dl/breeze-tts，只讀過）。
每個數值的出處：
| 設定 | 值 | 出處 |
|---|---|---|
| LoRA rank / alpha | 8 / 16 | Instavar 報告（新加坡英語單一女聲） |
| 總步數 / 每幾步存一份 | 1000 / 250 | Instavar 報告與其程式 README 範例 |
| 學習率 / 梯度累積 | 2e-4 / 4 | Instavar 程式 README 範例（報告本身沒寫） |
| 每批幾段、排程、warmup、dropout | 2、cosine、0.03、0.05 | minhhoang2705 專案預設檔（Instavar 沒寫） |
| 挑版本 | 留 6 段不訓練，看這 6 段的 loss ＋ 10 句驗收 | Instavar 報告（用不參與訓練的資料挑） |
| 念的時候 | 不給參考聲音 | Instavar 報告 |
留哪 6 段：54 段依檔名排序，每 9 段取 1 段（第 9、18、27、36、45、54 段），固定、可重現。

---
## 1. `/home/cctsai/anaconda3/envs/breeze_train/`【新增 conda 環境】
```bash
~/anaconda3/bin/conda create -y -n breeze_train python=3.12                         # new env, python version the project uses
~/anaconda3/envs/breeze_train/bin/pip install -r ~/dev/tts/_dl/breeze-tts/requirements-train.txt  # exactly the project's list (torch 2.9.1, peft, accelerate ...)
~/anaconda3/envs/breeze_train/bin/pip install openai-whisper opencc-python-reimplemented  # gate only: Whisper CER, trad->simp compare
```

---
## 2. `/home/cctsai/dev/tts/train_breeze.sh`【新增】
```bash
#!/bin/bash
# Breeze TTS 2 LoRA for one speaker on ai-02 card 0 (owner-approved exception to gpu_mgmt), Instavar single-speaker recipe:  # what this is
#   manifests (48 train / 6 held out) -> codec cache -> LoRA 1000 steps, save every 250 -> export -> gate -> report      # the steps
# Usage: bash train_breeze.sh <name> <steps>      probe: bash train_breeze.sh 林志玲 50    full: bash train_breeze.sh 林志玲 1000  # how to run
set -euo pipefail                                                        # stop on any error / unset variable
NAME=$1; STEPS=$2                                                        # speaker, total steps (50 = probe, 1000 = full)
export CUDA_VISIBLE_DEVICES=0                                            # card 0 only
BIG=/media/cctsai/ai-data-02/cctsai                                      # the 19 TB disk
BASE=$BIG/tts_models/Breeze-TTS-2                                        # downloaded base model
CODE=$HOME/dev/tts/_dl/breeze-tts                                        # the community training code
W=$BIG/tts_train/$NAME/breeze                                            # everything of this run
PY=$HOME/anaconda3/envs/breeze_train/bin/python                          # training env
OMNI=$HOME/anaconda3/envs/vllm_omni/bin                                  # serving env (already installed)
VP=$HOME/anaconda3/envs/voice_prep/bin/python                            # likeness scoring env (already installed)
ST=$W/status.txt                                                         # one line per step, for the minute reports
mkdir -p $W/eval                                                         # run folder + eval folder
say() { echo "$(date +%T) $*" | tee -a $ST; }                            # print + log a status line

say "1/5 產生訓練清單（48 段訓練、6 段不訓練）與訓練設定"                    # status
$PY -I - "$BIG/tts_train/$NAME/train_clean.jsonl" "$W" "$CODE/configs/train_p1_lora_12gb.json" <<'EOF'   # same 54 clean clips as the Qwen run
import json, os, sys                                                     # stdlib only
src, w, defaults = sys.argv[1], sys.argv[2], sys.argv[3]                 # input clips, run folder, project default config
rows = sorted((json.loads(l) for l in open(src)), key=lambda r: r["audio"])  # fixed order by file name
def rec(r): return json.dumps({"id": os.path.basename(r["audio"])[:-4],  # unique id = file name without .wav
                               "audio_path": r["audio"], "text": r["text"]}, ensure_ascii=False)  # 24 kHz mono clip + transcript
held = [r for i, r in enumerate(rows, 1) if i % 9 == 0]                  # every 9th clip: 6 held out
train = [r for i, r in enumerate(rows, 1) if i % 9 != 0]                 # the other 48 train
open(f"{w}/manifest.jsonl", "w").write("\n".join(map(rec, train)) + "\n")   # training manifest
open(f"{w}/heldout.jsonl", "w").write("\n".join(map(rec, held)) + "\n")     # held-out manifest (never trained on)
cfg = json.load(open(defaults))                                          # the project's own defaults
cfg.update({"lora_rank": 8, "lora_alpha": 16, "learning_rate": 2e-4,     # Instavar: r8 a16; lr from its README example
            "gradient_accumulation_steps": 4, "save_steps": 250, "eval_steps": 250})  # Instavar README: accum 4, save every 250
json.dump(cfg, open(f"{w}/train_config.json", "w"), indent=1)            # the config this run uses (kept with the run)
print(len(train), "train,", len(held), "held out")                       # counts
EOF

say "2/5 轉編碼（codec cache），訓練與不訓練的都要"                         # status
(cd $CODE && $PY -m breeze_train.codec_cache $BASE $W/manifest.jsonl $W/codec_cache)  # encode the 48 training clips
(cd $CODE && $PY -m breeze_train.codec_cache $BASE $W/heldout.jsonl $W/codec_cache)   # and the 6 held-out clips

say "3/5 LoRA 訓練 $STEPS 步"                                             # status
(cd $CODE && $PY train.py $BASE --config $W/train_config.json \
   --manifest $W/manifest.jsonl --cache-dir $W/codec_cache --output-dir $W/run \
   --eval-manifest heldout=$W/heldout.jsonl --max-steps $STEPS --save-steps $([ $STEPS -lt 250 ] && echo $STEPS || echo 250)) \
   > $W/train.log 2>&1                                                   # held-out loss logged at every save; probe saves once at the end
grep -E '"eval_heldout_loss"' $W/run/train.log | tail -5 | tee -a $ST || true   # held-out loss per checkpoint into the status

say "4/5 每一份合併成完整模型並驗收"                                         # status
DEPLOY=$($OMNI/python -c "import vllm_omni,os;print(os.path.dirname(vllm_omni.__file__))")/deploy/breeze_tts_2.yaml  # Breeze serving config
for CK in $(ls -d $W/run/checkpoint-* | sort -t- -k2 -n); do             # every saved checkpoint, in step order
  S=$(basename $CK | cut -d- -f2)                                        # its step number
  M=$W/run/merged-$S                                                     # merged model folder
  (cd $CODE && $PY -m breeze_train.export $BASE $CK $M --name maid-voice-$S)   # LoRA folded into full weights (name must not say Breeze)
  (cd /tmp && exec $OMNI/vllm serve $M --deploy-config $DEPLOY --omni --host 127.0.0.1 --port 8093 \
     --served-model-name cand > $W/eval/serve-$S.log 2>&1) &              # serve it on card 0
  SP=$!                                                                  # its process id, to stop it after
  until grep -qE "Application startup complete|Traceback" $W/eval/serve-$S.log; do sleep 5; done  # wait until up (or crashed)
  $PY -I $HOME/dev/tts/eval_breeze.py $W/eval $S                         # the 10 test lines x5, Whisper CER
  kill $SP; until [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 0)" -lt 3000 ]; do sleep 3; done  # stop + wait for free memory
  CUDA_VISIBLE_DEVICES= $VP -I $HOME/dev/tts/voice_check.py score $BIG/tts_train/$NAME/purity.json $W/eval/$S/*.wav \
     | tail -1 > $W/eval/$S/likeness.json                                # likeness to her (CPU)
  say "第 $S 步：$(cat $W/eval/$S/summary.txt)；像她 $(cat $W/eval/$S/likeness.json)"   # one result line per checkpoint
done

say "5/5 完成。過關：像她最低 ≥ 0.6、念錯率 ≤ 15%、卡住 0 次，且比未訓練的 Breeze 好（念錯 12.0%、像她平均 0.771）"  # the gate; nothing goes to the Mac before it passes
```

---
## 3. `/home/cctsai/dev/tts/eval_breeze.py`【新增】
```python
"""Gate for one merged Breeze checkpoint: the same 10 test lines x5 (whole text, no splitting), Whisper CER."""  # purpose
import json, os, re, sys, httpx, whisper, opencc                         # HTTP, ASR, trad->simp for fair compare
out, step = sys.argv[1], sys.argv[2]                                     # eval folder, checkpoint step
d = os.path.join(out, step); os.makedirs(d, exist_ok=True)               # this checkpoint's folder
texts = json.load(open(os.path.expanduser("~/dev/tts/eval_lines.json")))  # the 10 fixed lines (copied from the comparison run)
asr = whisper.load_model("large-v3", device="cuda", download_root=os.path.expanduser("~/dev/tts/models/whisper"))  # local Whisper
t2s = opencc.OpenCC("t2s")                                               # compare in one script
def norm(t): return t2s.convert(re.sub(r"[^一-鿿0-9a-zA-Z]", "", t))  # drop punctuation, unify script
def cer(a, b):                                                           # character error rate (edit distance / length)
    a, b = norm(a), norm(b); dp = list(range(len(b) + 1))                # DP row
    for i in range(1, len(a) + 1):                                       # each reference char
        prev, dp[0] = dp[0], i                                           # shift the row
        for j in range(1, len(b) + 1):                                   # each heard char
            prev, dp[j] = dp[j], min(dp[j] + 1, dp[j-1] + 1, prev + (a[i-1] != b[j-1]))  # delete / insert / substitute
    return dp[-1] / max(1, len(a))                                       # normalized
rows = []                                                                # all results
for i, t in enumerate(texts):                                            # each test line
    for k in range(5):                                                   # 5 tries
        r = httpx.post("http://127.0.0.1:8093/v1/audio/speech", timeout=120,  # the candidate server
                       json={"model": "cand", "input": t, "response_format": "wav"})  # no reference audio: the trained voice itself
        f = os.path.join(d, f"{i}_{k}.wav"); open(f, "wb").write(r.content)  # keep the audio
        h = asr.transcribe(f, language="zh", initial_prompt="以下是繁體中文。")["text"]  # what was heard
        rows.append({"i": i, "k": k, "cer": cer(t, h), "text": t, "heard": h})  # one result
json.dump(rows, open(os.path.join(d, "rows.json"), "w"), ensure_ascii=False, indent=1)  # details
c = [r["cer"] for r in rows]                                             # all CERs
open(os.path.join(d, "summary.txt"), "w").write(                         # one-line summary for the status
    f"念錯率 {sum(c)/len(c):.1%}，卡住 {sum(x > 1 for x in c)} 次，超過 15% 的 {sum(x > 0.15 for x in c)}/50")
```

## 4. `/home/cctsai/dev/tts/eval_lines.json`【新增】
上一輪比較用的那 10 句（4 句難念詞 + 6 句先前念壞的 Gemma 回覆），從 scratchpad 的 set.json 的 "texts" 原樣複製，不手改。

---
## 執行順序（老闆說「可以」後）
1. 建環境（第 1 段）。
2. 試跑 `bash train_breeze.sh 林志玲 50`：確認第 0 張卡跑得動、記憶體夠、量每步秒數，回報預估總時間。
3. 正式跑 `bash train_breeze.sh 林志玲 1000`，每分鐘回報；第 250／500／750／1000 步各驗收一次，只有過關的朗讀檔才傳到 Mac。
