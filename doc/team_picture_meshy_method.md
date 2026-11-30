# 4 人隊伍圖：Meshy 建議的做法（老闆 2026-11-28 提供）與我們的對應

## 一、Meshy 原文（老闆貼上，照錄）

在 ComfyUI 中要一次生成「4 位不同外觀的女僕並排站立、且各自具有特定站姿與角度（例如：正面、微側臉、透視站位、高低層次）」，最大的痛點是：
- 角色串味（Bleeding）：第 1 個角色的銀髮會跑到第 2 個角色頭上、和服花紋互相污染。
- 肢體與人體數量崩潰：Prompt 寫 "4 girls"，AI 常常生出 3 個或 5 個，甚至手腳黏在一起。
- 視角與站位無法精確控制：AI 隨機擺放，無法做出像遊戲宣傳立繪那樣「中間主角微正面、兩側向中間微側身、前後有層次」的專業構圖。

要完美解決這個問題，ComfyUI 的業界標準工業級解法是：ControlNet OpenPose / Lineart（骨架站姿控制）＋ Regional Prompting（區域提示詞隔離），或者使用 LayerDiffusion / Canvas 畫布拼圖工作流。

### 核心必備套件（ComfyUI-Manager 安裝）
- ComfyUI-Inspire-Pack 或 ComfyUI_RegionalPrompting（區域隔離渲染）
- comfyui_controlnet_aux（OpenPose / DWPose 人體骨架預處理器）
- ComfyUI-Impact-Pack（人臉與手部修復）

### 方案 A：骨架控制 ＋ 區域語義隔離（Regional Prompting 工作流）
這是一次性直接生成整張圖的最佳方法。

1. 骨架與視角控制（ControlNet DWPose）
   - 骨架圖（Pose Asset）：準備一張 4 個人的 OpenPose 骨架圖（9:16 比例），設定好 4 人的身體姿態與臉部朝向：
     - 角色 1（最左，雪乃）：微側身朝右，手握紅傘骨架。
     - 角色 2（中間偏左，綾）：正面挺立，雙手自然垂於腹前（主角位）。
     - 角色 3（中間偏右，美咲）：微側身朝左，頭部微傾。
     - 角色 4（最右，紫苑）：3/4 側身朝左，手持摺扇。
   - 節點配置：Apply ControlNet (DWPose)，將骨架圖傳給 KSampler，Weight 設為 1.0。這能 100% 鎖死 4 個人的站姿、間距與角度，絕不亂飄。
2. 區域提示詞隔離（Regional Conditioning）
   - 使用 Regional Prompt Simple (Inspire Pack) 或 Attention Mask，將畫面從左到右橫向切成 4 個 Mask 區塊（各佔寬度約 25%~30%，中間重疊 5%）：
   - Global Prompt（全局基底）：`masterpiece, 4 anime maidens standing together, traditional japanese castle background, cherry blossoms falling, dramatic lighting, official game art style`
   - Region 1 (Left 0% ~ 30%)：`1girl, silver hair, red eyes, holding red wagasa umbrella, black and red floral kimono, side angle looking right`
   - Region 2 (Center-Left 20% ~ 55%)：`1girl, dark navy hair, braided side ponytail, green hair clips, mint green kimono, dark teal obi, standing straight facing viewer`
   - Region 3 (Center-Right 45% ~ 80%)：`1girl, light brown hair, floral hairpins, gentle smile, cream white kimono with green trim, looking slightly left`
   - Region 4 (Right 70% ~ 100%)：`1girl, dark purple hair, purple eyes, holding folding paper fan, deep purple kimono, 3/4 angle`
   - 效果：IP-Adapter 或 Prompt 只在對應的區域發揮作用，4 位女僕的髮色、眼睛、衣服顏色完全隔離，絕不串色！

### 方案 B：拼圖分層法（Composite & Stitching 工作流）—— 手遊團隊真正採用的方式
如果您觀察頂級商業手遊，它們的 4 人宣傳圖從來都不是一次生出來的，因為一次生成 4 個人，每張臉分配到的像素太少，細節一定會糊。

工業級流程是：
1. 單人立繪生成（4 次）：用 ComfyUI 分別生成 4 位高解析度（1024×1536）的獨立女僕全身透明圖（搭配 LayerDiffusion 或 RemBG 節點直接去背）。在生成時控制 Prompt 的角度：front view、looking at viewer, slight turn 15 degrees、profile view 等。
2. 在 ComfyUI 內合成（Image Composite Masked）：用一個純背景節點；使用 Image Composite Masked 或 Layer Utility (ComfyUI-Layer-Style) 節點，依照圖層前後順序把 4 個透明圖貼上去：最底層背景；後排角色 1（左）、角色 4（右）；前排角色 2（主角，中間）。
3. 整合成色與打光（Re-lighting & Low Denoise Harmonization）：將拼貼好的整張圖傳入 KSampler。Denoise 設為 0.25 ~ 0.35（非常關鍵！）。效果：AI 會在不改變 4 個人臉型和服裝的前提下，把 4 個人的陰影、邊緣接觸光融為一體，消除「剪貼感」。

### 實戰建議
- 快速出構圖草圖：方案 A（DWPose ＋ Regional Prompting），一鍵出 4 人。
- 正式遊戲內宣傳海報或結算畫面：強烈建議方案 B（單人透明立繪 ＋ 畫布拼貼 ＋ 0.3 Denoise 融光），解析度與細節最高，每個角色都可以單獨抽出來做成遊戲卡牌。

## 二、我們這邊的對應（myrealm_03）

| Meshy 方案 B | 我們現有的（script/examples/team_probe.py） | 狀態 |
|---|---|---|
| 單人透明立繪，各自控制角度 | era_pose_probe.py：骨架參考＋AnyPose 換角度、她自己的 2.5D 處理、去背 | 有 |
| 依前後順序拼貼，後排左右、前排中間 | team_compose.py：pose_edit_probe.json `team` 版面（x、scale、z），戴帽子排後排 | 有 |
| 整張低 denoise 0.25～0.35 融光 | 沒有 | 本次加 |
| 方案 A（Regional Prompting） | Inspire-Pack 未裝；一次生成 4 人每張臉像素太少，Meshy 也建議正式圖用方案 B | 不做 |

## 三、本次試跑（11-28）
- 拿已合成好的兩張隊伍圖（014/015/017/018、019/020/021/023），用我們的 2.5D 流程（Anima＋mymaid25d，取自隊伍中第一位女僕圖內的流程）整張 img2img，denoise 0.3，最後去背。
- 提示詞照 Meshy 的全局基底，拿掉背景字（我們的隊伍圖是透明的，背景由 App 畫）：`mymaid25d, masterpiece, 4 anime maidens standing together, official game art style`，寫在 pose_edit_probe.json `team.blend`。
- 每張完成立刻傳 Mac ~/Downloads/。
