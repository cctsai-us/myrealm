# 提案：常用模型搬到 NVMe（v0.01，2026-11-27）

## 為什麼
- 所有模型現在都在 19 TB 傳統硬碟（sda，轉速碟）上，讀取時合計只有約 89 MB/s。
- 每換一次模型要 3–5 分鐘；幾張卡同時載入時還要排隊，GPU 閒置大多是在等這一步。
- NVMe（rpool，/）還有 919 GB 可用；常用模型合計約 115 GB。
- 不用花錢，也不必換廠商或模型。

## 範圍：只搬 ai-02 上常用的 14 個檔案（約 115 GB）
| 用途 | 檔案 | 大小 |
|---|---|---|
| 編輯（ai-02/0） | qwen_image_edit_2511_fp8_e4m3fn_scaled_lightning_comfyui_4steps_v1.0 | 20G |
| 多角度（合併版） | qwen_image_edit_2511_fp8_scaled_lightning_4steps_multiple_angles_merged | 20G |
| AnyPose（合併版） | qwen_image_edit_2511_fp8_scaled_lightning_4steps_anypose07_merged | 20G |
| qimage | qwen_image_2512_fp8_e4m3fn | 20G |
| Qwen 文字編碼器 | qwen_2.5_vl_7b_fp8_scaled | 8.8G |
| Qwen／Anima VAE | qwen_image_vae | 0.25G |
| Anima（2.5D） | anima-preview3-base、qwen_3_06b_base | 5.1G |
| Z-Image | z_image_turbo_bf16、qwen_3_4b_fp8_mixed、ae | 18G |
| Z-Image ControlNet | Z-Image-Turbo-Fun-Controlnet-Union | 2.9G |

- 這次不搬：Wan 影片、SDXL checkpoints、LoRA（檔案小）。
- ai-01 是另一台機器，不在這次範圍內。

## 做法
- 只換符號連結，不改任何程式；gpu_mgmt 和 ComfyUI 都不動，也不重啟。
- 原檔留在硬碟上不刪，隨時可以換回去。

```bash
DST=/home/cctsai/comfyui_models_nvme                       # NVMe target dir (rpool)
SRC=/media/cctsai/ai-data-02/cctsai/comfyui_models         # current HDD model root
M=~/dev/ComfyUI/models                                     # ComfyUI model dir with symlinks
mkdir -p "$DST"                                            # create target once
for L in diffusion_models/qwen_image_edit_2511_fp8_e4m3fn_scaled_lightning_comfyui_4steps_v1.0.safetensors \
         text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors ; do   # ...all 14 links in the table
  T=$(readlink -f "$M/$L")                                 # resolve current HDD file
  rsync -a --info=progress2 "$T" "$DST/"                   # copy to NVMe (original kept)
  cmp -n 1073741824 "$T" "$DST/$(basename "$T")"           # verify first 1 GB matches
  [ "$(stat -c%s "$T")" = "$(stat -c%s "$DST/$(basename "$T")")" ] || exit 1  # sizes must match
  ln -sfn "$DST/$(basename "$T")" "$M/$L.new"              # new link beside the old one
  mv -Tf "$M/$L.new" "$M/$L"                               # atomic swap; running loads keep old fd
done
```

- 回退：把連結指回 `$SRC` 底下的原檔，一行指令就好。

## 時間與風險
- 複製約 10–20 分鐘，視硬碟忙碌程度而定。
- 複製期間會跟正在載入的模型搶硬碟讀取，所以我會挑卡片不換模型的時段搬。
- 正在跑的工作不受影響：已開啟的檔案仍讀舊位置，下一次載入才改從 NVMe 讀。
- 這次換符號連結，屬於 CLAUDE.md「大檔案不放 home NVMe」規則的例外，要你明確同意。

## 驗證
- 每個檔案大小相同，前 1 GB 逐位元相同。
- 換完後送一個編輯工作，看 gpu_mgmt 回報的載入時間（目前 3–5 分鐘，預期降到約 15–30 秒）。
