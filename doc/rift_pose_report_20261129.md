# rift 面具＋姿勢：11-29 夜間報告（myrealm_07）

老闆 11-29 00:2x 的交代：「1) get l5 mask done. 2) get poses done. i will check in 6h」

## 1. Lv.5 面具（完成）
- 換成老闆指定的 `3dmodel/Meshy_AI_mask_lv5_hannya_oni_20261128_image-to-3d-texture (1).glb`（紅嘴、金獠牙、角）。
- 大小與位置照老闆手調的 Lv.1～4 平均值算出來（不寫死）：寬度、左右中心、下巴高度、貼臉深度。
  老闆的 4 個面具非常一致：女 寬 0.157～0.161 m、下巴 1.36 m；男 寬 0.166～0.178 m、下巴 1.50 m。
- 程式：`script/rift_swap_mask.py`（換網格）、`script/rift_fit_like_owner.py`（照老闆的調整算大小位置）。
- 檔案：Mac `~/Downloads/mym8_rigged/{female,male}_mask_lv5_rigged.glb`（00:28）。
- 檢查圖：`rift3d_grid/lv5_fit_check.png`、`rift3d_grid/lv3_lv4_lv5_side.png`。
- 注意：般若本身很厚（深度是 Lv.3 的 2 倍），側面看會比 Lv.3 凸出；後緣和老闆的 Lv.3/4 一樣貼臉。要往後推請說。

## 2. 3D 姿勢（完成）
- 12 個模型（男女 × Lv.1～5 ＋ 男女素體）× 9 個姿勢，經 gpu_mgmt 渲染。
- 姿勢清單在 `backend/data/global/facedetailer_ipadapters.json` → `rift_3d_poses`：
  front、head45l/r（頭轉 45°）、body45l/r（身體轉 45°）、walk、walk_body45、run、run_knee。
- 走路／跑步的格數不手選：STRIDE = 兩腳距離最大的那格、KNEE = 膝蓋最高的那格（`script/rift_3d_render.py`）。
- 身體歪：新增 `STRAIGHT`，從骨架關節算出把髖、肩擺平、頭擺正。
- 每個模型一張總表：Mac `~/Downloads/rift3d_grid/poses_<模型>.png`；原圖在 `/media/cctsai/ai-data-02/cctsai/myrealm_probes/rift3d/poses_all/`。
- **沒有踢腿動作**：所有 glb（含 3dmodel/ 和 Meshy_models_* 下載）都只有 Running、Walking。要 3D 踢腿需要老闆從 Meshy／Mixamo 下載踢腿動作。

## 3. 把姿勢套到穿衣服的 rift（找到可行的路）
### 不行的（都用 Qwen-Edit-2511 Lightning）
| 做法 | 結果 |
|---|---|
| 3D 姿勢圖當第 1 張、rift 當第 2 張（原本做法） | 永遠照 rift 原圖站著 |
| 以 3D 圖為起點 denoise 0.8／0.9／0.95 | 0.8～0.9 還是 3D 素體；0.95 又變回站姿 |
| 對調（rift 第 1 張、3D 第 2 張） | 站姿，腿變紅 |
| OpenPose 骨架圖 | 站姿，面具變口罩 |
| 身體轉 45°、跑步抬膝這種差很多的 3D 姿勢 | 一樣站著 |

### 可行的：只給 rift 圖，用文字說姿勢
- 走路、高踢腿、轉頭、身體三分之四側面：一般 2511 Lightning（ai-02/0）。
- 正側面：硬碟上已有的 `qwen_image_edit_2511_fp8_scaled_lightning_4steps_multiple_angles_merged`，用它自己的觸發字。
- 戴著面具的 rift（先用 3D 正面面具圖合成）也能改姿勢，面具、衣服、斗笠、竹簍都保留；面具細節（角）會變淡。
- 圖：`rift3d_grid/qwen_text_pose_test.png`（沒面具）、`qwen_text_pose_masked.png`（有面具）、`qwen_turn_test.png`（轉身）。

### 流程（測試中）
1. 3D 正面渲染（對應性別與等級的 rigged glb）＋ rift 原圖 → Qwen 合成 → 戴面具的 rift
2. 戴面具的 rift ＋ 姿勢文字 → 各姿勢
3. （之後）2.5D 處理（`script/rift_3d_25d.py`，head_keep 不重畫頭）
- 程式：`script/rift_pose_chain.sh`；5 個樣本（男女、Lv.1～5）：Mac `rift3d_grid/chain_<rift>_lv<N>.png`。
  樣本：01_azuchi_1（女 Lv.1）、05_shimogyo_5（男 Lv.2）、03_kameyama_5（女 Lv.3）、10_yamazaki_2（女 Lv.5）、07_nijo_4（男 Lv.4）。
  性別取自 rift 圖內嵌 prompt 開頭（1girl／1man）；面具等級是我為了測試分配的（era.json 沒有等級）。

### 5 個樣本的結果
| 步驟 | 成功 | 說明 |
|---|---|---|
| 合成（戴 3D 面具） | 人 5/5；背景 2/5 | 3 張背景有棋盤格或放大的拼貼，人和面具是對的 |
| 走路、高踢腿、側身 45°、轉頭 | 20/20 | 背景乾淨，面具、服裝、道具都在 |
| 正側面（從正面轉 90°） | 1/5 | 會把整張圖轉成躺著，或帶到壞背景 |
| 正側面（從側身 45° 那張轉，用「側面視角」觸發字） | **5/5** | 已改進 chain 腳本 |
- 比較圖：`rift3d_grid/chain_side_fix_test.png`（每個樣本 3 張：舊寫法／側面視角／從側身轉）。
- 2.5D 處理（0.55，head_keep，含去背），30 張（每個樣本 6 張：合成、走路、踢腿、側身、轉頭、正側面）：
  Mac `rift3d_grid/25dk_chain_<rift>.png`（每對左＝處理前、右＝處理後）。
  - 26/30 面具不變；4 張面具被重畫（azuchi 踢腿、kameyama 轉頭與正側面、yamazaki 轉頭的角變紅）。
    推測：頭歪或側臉時 FaceSegment 抓不到臉，head_keep 沒保護到頭。
  - 去背能清掉棋盤格（nijo），但清不掉「放大的人／傘」那種拼貼（shimogyo、kameyama 的合成圖），因為它被當成前景。
  - 原圖 → 處理後的檔案：`/media/cctsai/ai-data-02/cctsai/myrealm_probes/rift3d/chain/<rift>_25dkeep_d0.55/`。

## 下一步（等老闆決定才做）
- 合成背景壞掉：改用 3D 正面圖時多跑幾個 seed，或合成後先裁成人物範圍。
- 2.5D 頭部保護：側臉、歪頭時改用面具的位置（3D 已知）當保護區，而不是臉部偵測。
- 量產前：era.json 要有每個 rift 的面具等級，以及 id 對應的圖檔。

## 要老闆決定
1. 姿勢文字和通用合成文字是我寫的測試字（json 裡標了 TEST ONLY），要不要用、怎麼改。
2. 正側面要不要用 multiple_angles 合併模型（已在硬碟上，授權請老闆確認）。
3. 3D 踢腿要不要下載動作；或姿勢全部走文字，3D 只負責面具。
4. rift 清單（era.json）沒有面具等級，也沒對應圖檔；量產前要先有這個資料。
