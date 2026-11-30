# 提案：姿勢管理、多選產圖、JSON 的 media{}（結構，未動）

## 已查證的現況
- 沒有任何 JSON 有 media{}（grep backend/data 全部 *.json）。
- 從 DB 寫出 JSON 副本的只有女僕：helper/maid_files.write_maid() → figures/maids/<id>/maid.json。
- 裂隙成員（game.rift_member）沒有 JSON 副本；figures/rift/bandits/*.json 是定義檔（匯入用），不是 DB 副本。
- 時代人物（game.figure，model/era.py）沒有 JSON 副本；era.json 的 figures{} 是定義檔。
- 圖都在 game.asset：擁有者欄 maid_id、rift_member_id（人物沒有擁有者欄）；有 variant 欄（可放姿勢代碼）。
- Redis 目前只用在產圖佇列（render:outfit）。

## 檔案結構
```
backend/migrations/versions/0019_pose.py      新：game.pose 表；game.asset 加 figure_id（人物的圖）
backend/model/pose.py                         新：Pose + PoseRepo
backend/controller/pose.py                    新：姿勢 CRUD（DB → JSON → Redis）；產圖（多選對象 + 一個姿勢）
backend/router/pose.py                        新：GET/PUT/DELETE /admin/poses[/{code}]、POST /admin/poses/{code}/render
backend/helper/media_files.py                 新：寫出 JSON 副本（姿勢 pose.json；女僕／裂隙成員／人物的 media{}），atomic，同 maid_files
backend/helper/maid_files.py                  改：maid.json 加 media{}
backend/worker/render.py                      改：新 kind "pose"（Qwen-Edit 換姿勢 + 2.5D，同 outfit）；登錄後更新擁有者 JSON 的 media{}
backend/controller/asset.py                   改：登錄／審核後更新擁有者 JSON 的 media{}（DB → JSON → Redis）
backend/data/templates/pose/pose_render.json  新：共用參數定義檔 → 匯入設定 pose_render
backend/data/templates/pose/poses.json        新：起始姿勢定義檔 → 匯入 game.pose
backend/data/figures/poses/<code>/pose.json   程式寫出（DB 副本）
backend/data/figures/rift/members/<id>/member.json  程式寫出（DB 副本 + media{}）
backend/data/figures/eras/<era>/figures/<code>.json 程式寫出（DB 副本 + media{}）
web/apps/admin/src/app/[locale]/poses/page.tsx  新：姿勢列表、新增、編輯、範例圖
web/apps/admin/…/maids、figures、裂隙頁           改：可多選；選一個姿勢；「產圖」按鈕
backend/tests/test_pose.py                    新
```

## 產圖 API
POST /admin/poses/{code}/render
```json
{"player_id": "<選填，預設 super_player_id>",
 "targets": [{"type": "maid", "id": "<uuid>"}, {"type": "rift_member", "id": "<uuid>"}, {"type": "figure", "id": "<uuid>"}]}
```
每個對象：取它最新一張已核准的 full_body 圖 → 排進產圖佇列（kind "pose"）→ worker 產圖 → 登錄 pending asset（variant = 姿勢代碼、擁有者欄）→ 更新它 JSON 的 media{}。沒有已核准圖的對象：回在 skipped，不猜。

## media{}（DB game.asset 的副本，程式寫出，不手改）
```json
"media": {
  "full_body": [{"asset_id": "…", "status": "approved", "path": "…", "s3_key": "…", "created_at": 0}],
  "pose": {"hands_on_hips": [{"asset_id": "…", "status": "pending", "path": "…", "s3_key": "…", "created_at": 0}]}
}
```
寫入順序：DB（asset）→ JSON（擁有者的 media{}）→ Redis（media:<type>:<id>）。

## 要你決定
1. 「figures」指的是時代人物（game.figure）嗎？它們現在沒有擁有者欄，要在 asset 加 figure_id。
2. Redis 沒有資料時，回頭讀 JSON、再讀 DB 補回（上一題還沒回）。

---

# 第 2 版（myrealm_03，2026-11-27 21:10）：老闆 OK 結構，暫不實作

試跑已證實的做法（script/examples/era_pose_probe.py ap25）：參考圖 → DWPose 骨架（AnimaPoseControl，ai-02/3）
→ AnyPose 合併版換姿勢（圖 1 本人、圖 2 骨架，index_timestep_zero，ai-02/1）→ 女僕做她自己的 2.5D 處理；
Rift 只去背（面具例外）。骨架不帶頭髮／臉／衣服，長相不會被參考圖帶走。

## 管理網站操作
1. 女僕或 Rift 列表：勾選多位 → 選姿勢 → 「產圖」。
2. 工作進現有產圖佇列，worker 經 gpu_mgmt 產圖 → 登錄成待審圖片（variant = 姿勢代碼）。
3. 「姿勢」頁：新增／修改姿勢（4 語名稱、上傳參考圖 → 自動轉骨架、存 pose_json、顯示預覽）。

## 檔案結構
```
backend/migrations/versions/0019_pose.py     新：game.pose 表（code、name 4 語、pose_json 骨架、啟用）
backend/model/pose.py                        新：Pose + PoseRepo（只有這裡查 DB）
backend/controller/pose.py                   新：姿勢 CRUD；產圖＝每個對象推一個 "pose" 工作進現有佇列
backend/router/pose.py                       新：GET/PUT/DELETE /admin/poses[/{code}]
                                                  POST /admin/poses/{code}/render  {targets:[{type:"maid"|"rift_member", id}]}
backend/worker/render.py                     改：kind "pose"：骨架（ai-02/3）→ AnyPose（ai-02/1）→ 女僕 2.5D／Rift 只去背 → 登錄待審圖片
backend/data/templates/render/pose_edit.json 新：AnyPose 與骨架流程（從 pose_edit_probe.json 搬過來）
web/apps/admin/src/app/[locale]/poses/       新：姿勢列表、新增、編輯、骨架預覽
web/apps/admin/…/maids、rifts 列表頁          改：勾選框＋姿勢下拉＋「產圖」按鈕
backend/tests/test_pose.py                   新：拋棄式 DB，不呼叫 GPU
doc/admin_managed.md                         改：加「姿勢」
```

## 前提
- 管理網站只能選 DB 裡的女僕／Rift；本能寺的女僕與 Rift 圖還沒進 DB。
- Rift 戴面具圖沒有內嵌流程：去背設定改讀 style_25d.json 的 rmbg。
