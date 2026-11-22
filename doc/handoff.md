# 交接：My Maid（2026-11-22 13:40，從 yoii session 交接）

## 1. 先讀這些

| 檔案 | 內容 |
|---|---|
| `CLAUDE.md` | 老闆的規則，一定要遵守 |
| `doc/story/story_settings.txt` | 《我的女僕》故事設定全文（原檔 `doc/story/《我的女僕》故事設定.docx`，老闆 2026-11-22 寫的） |
| `doc/proposal_my_maid.md` | 架構提案（第一版，還沒依故事設定修改，老闆也還沒回覆） |
| `doc/comfyui_howto.md` | 怎麼透過 gpu_mgmt 呼叫 ComfyUI（原檔在 `~/dev/gpu_mgmt/doc/comfyui_howto.md`，以那份為準） |
| `script/examples/maid_candidates.py` | 四位候選女僕立繪的產圖腳本（老闆在雲端 session 寫的） |

參考程式：`~/dev/yoii`（同一個老闆的平台）。架構要照它來：
- `backend/` 分 model、controller、router、dependency、provider、worker
- `web/apps/*` 用 Next.js 16 加 next-intl
- LINE LIFF 登入照 `backend/custom/tech0050/controller/liff.py`
- 呼叫 gpu_mgmt 照 `backend/provider/llm/`

## 2. 程式庫狀態
- `~/dev/myrealm` 是 `github.com/cctsai-us/myrealm` 的 clone（私有，用 `gh repo clone` 下載）。原本是空的，沒有任何 commit。
- 現在只有上表那些檔案，加上 `CLAUDE.md`，都還沒 commit。老闆說要 commit 才 commit。

## 3. 還在等老闆決定的事
1. 提案第 7 節：
   - 資料庫：ai-02 docker 新開，還是放進 shared-pg？
   - dev 網址：`mymaid-dev1.yoii.ai` 可以嗎？正式網址和品牌？
   - 收費：ECPay、LINE Pay，還是先不做？
   - 動畫：影片還是 Live2D？
   - 語言：三語還是先做繁中？
2. 我讀完故事設定後列了「提案要改的地方」，老闆還沒回覆：
   - 主要互動在 LINE 官方帳號聊天室：Messaging API webhook、快速回覆、限量推播、依每人作息排程
   - 新增資料表：家務、密令（計時）、線索板、小筆記本、信賴值、章節解鎖、家門資源、同盟、全服事件
   - Gemma 系統提示依「候選人＋{女僕名}＋已發生劇情」切換；台詞 14 天內不重複
   - 角色一致性（帶參考圖）是產圖的第一優先；TTS 要接進 gpu_mgmt
3. 雲端 session 要直接產圖：Cloudflare 服務權杖的步驟已經給老闆（`comfyui_howto.md` 的 7b 節），還不知道老闆做了沒。

## 4. 已經在跑或剛做完的事（都在 ai-02 上）

**gpu_mgmt（`~/dev/gpu_mgmt`，都還沒 commit）**
- 新增 `POST /jobs?send_to=ms`：產完自動 scp 到 `ms:~/Downloads/`。
- 改了：migration 0006、`router/api.py`、`controller/jobs.py`、`provider/comfyui.py`、`tests/test_send_to.py`。
- 測試 31 個全過，已實測成功，live 已經升到 0006。
- `send_to=ms` 只有老闆開發時用，產品用輸出結果裡的 b64 自己存檔。

**ComfyUI**
- 有兩個：`comfyui@0`（:8100）、`comfyui@3`（:8101），用 systemd --user 管理。輸出在 `~/dev/ComfyUI/output/gpu0|gpu3/`。
- 已裝 See-through 外掛（把動漫立繪拆成圖層給 Live2D 用），要重啟 ComfyUI 才會載入，老闆還沒重啟。授權還沒查。
- 模型已搬到 19 TB 硬碟（13:28 完成，逐檔比對一致）。
- **Wan 2.2 I2V 14B（圖轉影片）下載中**：由獨立程序 `move_models.sh` 執行，進度寫在 `/tmp/claude-1000/-home-cctsai-dev-yoii/1d2e8172-2f11-4b17-8bf8-48e549fbaf45/scratchpad/move.log`。
  - 13:40 進度：high、low 兩個主檔都已完成，正在下載 2 個 LoRA。
  - 下載完成會出現 `下載結束 DONE`，確認方式：`ls -L ~/dev/ComfyUI/models/diffusion_models/wan2.2_i2v_*`。

**14B 圖轉影片（已完成）**
- 13:43 下載完成，模型在大硬碟。
- 13:47 用 `~/dev/comfyui_tests/examples/maid_i2v14b.py` 產出 `maid_i2v14b_134416_00001_.mp4`，已傳到老闆 Mac。
  - 規格：480×832，81 格，16 fps。
  - GPU 時間 2 分 51 秒，5B 要 6 分 40 秒。
- 截 9 格看過：
  - 臉、制服、托盤一致，頭髮沒有變形。
  - 表情有變化：笑、瞇眼、眨眼。
  - 身體幾乎不動，解析度比 5B 低。
- 動作順不順，老闆還沒回覆。

**之前的產出**
- 5B 圖轉影片：`maid_i2v_125126_00001_.mp4`，花 6 分 40 秒。臉和衣服一致；第 4 格左右頭髮短暫變形；動作偏小。
- `maid_candidates.py`：老闆要的是雲端 session 自己跑，我被叫停時已經送出約 28 個工作。13:40 時 Mac 的 `~/Downloads` 有 29 張 `cand*`／`lineup_*`。

**配音（TTS）**
- 一個背景 agent 正在裝，老闆已經同意 BreezyVoice（台灣腔）和 Qwen3-TTS 兩個都裝。
- conda env：`tts_breezy`、`tts_qwen3`。
- 程式在 `~/dev/tts/`；模型在 `/media/cctsai/ai-data-02/cctsai/tts_models/`（`~/dev/tts/models` 連過去）。
- 測試只用 CPU，因為 GPU 必須經過 gpu_mgmt，而 gpu_mgmt 還沒有 tts 端點。
- 13:44 安裝完成，兩個測試音檔都已經在老闆 Mac 的 `~/Downloads/`，已經驗證過。測試句子是「歡迎光臨！主人，今天想喝點什麼呢？我們的草莓蛋糕是今日推薦喔。」

  | | BreezyVoice（`tts_breezy`，py3.10） | Qwen3-TTS（`tts_qwen3`，py3.12） |
  |---|---|---|
  | 聲音 | 程式庫附的參考音檔 `data/example.wav` | CustomVoice 內建聲音 Serena |
  | CPU 產生時間 | 10 分 41 秒（幾乎只用到單核心） | 27 秒，另外載入模型 31 秒 |
  | 音檔長度 | 10.7 秒 | 5.6 秒 |
  | Whisper 聽寫 | 「歡迎光臨主人今天想喝點什麼呢…推薦的」 | 「主人」被聽成「只然」，可能是發音不準 |
  | 腔調 | 台灣腔 | 內建聲音沒有台灣腔，只有標準、北京、四川腔 |

  - 執行指令寫在 `~/dev/tts/` 的程式和 log 裡。BreezyVoice 從 `~/dev/tts/breezyvoice` 執行 `single_inference.py`；Qwen 用 `~/dev/tts/qwen3tts_cpu_tts.py`。
  - 模型共 13 GB，都在大硬碟。
  - BreezyVoice 為了在 CPU 上跑改了版本：onnxruntime 1.18.1、ruamel.yaml < 0.18、setuptools < 70。
  - 13:47 測了 Qwen3-TTS Base 的聲音複製：
    - 參考錄音是 BreezyVoice 的台灣腔 `data/example.wav`（附逐字稿）。
    - 輸出 `~/dev/tts/samples/qwen3tts_clone_tw.wav`（6.7 秒），已傳到老闆 Mac。
    - CPU 時間：載入 34 秒，產生 37 秒。
    - Whisper 聽寫：「歡迎光臨主人,今天想喝點什麼呢?我們的草莓蛋糕是今日推薦哦!」，「主人」這次念對了。
    - 腔調要等老闆聽了才知道。
    - 指令和 Base 用法相同：`qwen3tts_cpu_tts.py --model .../Qwen3-TTS-12Hz-1.7B-Base --ref_audio <wav> --ref_text "<逐字稿>" --text ... --out ...`
    - 聽寫：`asr_check.py /media/cctsai/ai-data-02/cctsai/tts_models/whisper <wav>`（用 tts_breezy env 執行）
- 下一步要老闆同意：在 gpu_mgmt 加 tts 端點，讓配音也由 gpu_mgmt 排程。

**還沒解決的小問題**
- gpu_mgmt 重啟時，`up.sh` 會因為舊 API 還在關閉中而沒有啟動新的。我提了 `script/restart.sh`（先停、等真的停了、再起），老闆還沒同意。

## 5. 老闆對這個專案說過的話（2026-11-22）
- 「i want to gen massive amount of images for a mobile game」
- 「what about having the character move, speak」→ 影片和 Live2D 都在考慮；配音要繁中（台灣腔）、日、英，先做中文。
- 「i will handle the authorization」→ 聲音授權由老闆處理。
- 「make sure you use the 15TB HD for these. do not use the smaller HD」→ 大檔一律放 19 TB 硬碟。
- 「no. i want that session to do it」→ 老闆希望雲端 session 能自己呼叫 gpu_mgmt 產圖。
- 「create a new folder under ~/dev for this repo … propose for this new Line MINI app - My Maid. it should include the backend, web-based Line MINI app, and a module to generate images and videos」
