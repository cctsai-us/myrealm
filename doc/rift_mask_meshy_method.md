# Rift 面具：Meshy 建議的做法（老闆 2026-11-28 提供）與我們的對應

## 一、Meshy 原文（老闆貼上，照錄）

在 ComfyUI 中要實現這種「將獨立道具/面具精確換裝到特定角色臉上，且不改變身體、衣服與光影」的需求，目前業界最成熟、成功率最高的標準工作流架構是：

Face Parsing (遮罩擷取) + IC-Light / IP-Adapter (特徵融合) + Detailer/Inpainting (局部重繪邊緣貼合) 或最直接的：PhotoMaker / PulID / LayerDiffusion + Differential Diffusion Inpaint。

以下是 ComfyUI 中最穩健、最乾淨的 4 步節點搭建指南：

### 必備 Custom Nodes（透過 ComfyUI-Manager 安裝）
- comfyui_controlnet_aux（提供 MediaPipe / DWPose / Face Parsing 臉部精確分割）
- ComfyUI-Impact-Pack（提供 Face Detailer / BBox Detector 局部放大修復）
- ComfyUI_IPAdapter_plus（精確抽取面具圖片特徵）
- ComfyUI-Inpaint-Nodes 或原生 VAE Encode (for Inpainting)

### 完整工作流節點管線（Pipeline Architecture）
**第一步：加載雙圖與臉部遮罩（Dual Image Load & Masking）**
- Load Image A（女僕全身圖）：連接至 Face Detailer 或 MediaPipe Face Mesh / Bbox Detector。提取出「女僕臉部五官」的 Mask（遮罩），並使用 Mask Grow/Shrink（擴展 5~10 像素），確保面具邊緣能稍微蓋住鬢角內側。
- Load Image B（白色裂紋面具圖）：作為參考源。若面具背景是黑的，先用 RemBG (Remove Background) 去除黑底，只保留面具本體。

**第二步：特徵注入（IP-Adapter Regional Prompting）**
只靠 Prompt（文字描述）很難讓 AI 完美還原面具左眼那道「金色樹枝裂紋」與「深藍貓瞳」，必須用 IP-Adapter：
- 添加 Apply IPAdapter 節點：Model: ip-adapter-plus_sd15.safetensors 或 ip-adapter-plus_sdxl_vit-h.safetensors；Weight: 0.75 ~ 0.85；Image 輸入：處理後的「面具圖」。
- 使用 IPAdapter Regional Conditioning（區域化 IP-Adapter）：將第一步的 Face Mask 接到 Regional Conditioning 的 Mask 輸入端。目的：限制面具特徵只准出現在臉部區域，身體、和服、腰帶、手部不被污染。

**第三步：局部重繪核心（Inpaint KSampler）**
- VAE Encode (for Inpainting)：Pixels＝女僕全身圖；Mask＝臉部 Mask。
- Positive Prompt：`(white noh theater mask:1.3), covering face, glowing piercing blue cat slit eyes visible through eye slits, golden kintsugi jagged crack over left eye, smooth porcelain ceramic texture, anime cel-shaded, masterpiece, high quality`
- Negative Prompt：`bare face, human skin, human eyes, mouth, nose, photorealistic, bad mask, deformed`
- KSampler：Sampler dpmpp_2m_sde_gpu 或 euler；Scheduler karras；Denoise 0.65 ~ 0.75。（Denoise 1.0 容易變形脫離原本臉型；0.4 原本五官會透出來；0.7 剛好能抹除原本人臉並長出面具。）

**第四步：邊緣融合與細節修復（Blend & Seamless Composite）**
- Image Blend / Alpha Composite：將重繪後的頭部，藉由帶有羽化（Mask Feather 8~12px）的遮罩貼回原始高解析度立繪上。和服、髮帶、手部 100% 保持原本像素。

### 專家級進階密技（Pro Tips）
- **預先粗貼法 Pre-Composite**：先把面具粗略縮小、擺在臉上（邊緣生硬也無所謂），再把這張合成圖做 Img2Img Inpaint（Denoise 0.45 ~ 0.55），AI 會把光影、邊緣接縫、髮絲遮擋自然融入。
- 模型選擇建議：SD1.5（GhostMix / MeinaMix ＋ IP-Adapter-Plus-Anime）或 SDXL / Pony（Animagine XL 3.1 / AutismMix）。

## 二、我們這邊的對應（myrealm_03）

| Meshy 建議 | 我們現有的 | 狀態 |
|---|---|---|
| 臉部遮罩（Bbox Detector） | Impact-Pack＋face_yolov8m＋SAM（ai-02/2，11-27 裝） | 有 |
| 預先粗貼（Pre-Composite） | Insert Anything 照參考圖貼上（形狀精確） | 有 |
| Inpaint 重繪 0.45～0.55＋羽化 8～12px | 我們自己的 2.5D 流程（Anima＋mymaid25d），SetLatentNoiseMask | 有 |
| Positive／Negative（照上面，面具字換成該級 rift_masks.json 原文） | 寫在 backend/data/templates/render/rift_mask_insert.json `meshy` | 本次加 |
| IP-Adapter | 我們的 2.5D 模型（Anima）沒有 IP-Adapter；SD1.5／SDXL 模型不在可商用清單 | 沒有，不裝 |
| IC-Light、PhotoMaker、PulID、LayerDiffusion | 未裝 | 不用 |

## 三、本次試跑（11-28）
- 照「預先粗貼法」：拿 Insert Anything 已貼好面具的 5 張（各級 1 張），用他自己的 2.5D 流程只在面具範圍重繪，denoise 0.5，羽化 10px。
- 提示詞照 Meshy 的寫法：正向＝`({該級面具原文}:1.3), covering face, smooth porcelain ceramic texture, anime cel-shaded, masterpiece, high quality`（前面加我們 LoRA 的觸發字 mymaid25d）；負向＝他原本的負向＋`bare face, human skin, human eyes, mouth, nose, photorealistic, bad mask, deformed`。
- 每張完成立刻傳到 Mac ~/Downloads/。
