# myrealm dev 圖片素材：S3 + CloudFront 簽名網址 建立步驟（2026-11-22，草稿，老闆同意才建立）

老闆的決定：用新的 dev 專用 bucket（不放 qa、prod 帳號）；用 CloudFront 簽名網址保護（做法 b）。
**帳號由老闆決定**：可選 shared-data，或替 myrealm 開新帳號（AWS Organizations 底下）。下面以 `<帳號>` 表示。

## 1. 要建立的資源（全部加標籤 project=myrealm、env=dev）
| # | 資源 | 名稱／設定 | 地區 |
|---|---|---|---|
| 1 | S3 bucket | `myrealm-s3-dev`；封鎖所有公開存取；預設加密 AES256（SSE-S3）；物件擁有者強制（ACL 停用）；版本控制關閉 | ap-east-2（台北） |
| 2 | ACM 憑證 | `mymaid-media-dev1.yoii.ai`，DNS 驗證（驗證用 CNAME 由 yoii session 加到 Cloudflare） | us-east-1（CloudFront 規定） |
| 3 | CloudFront 公鑰 + Key group | `myrealm-dev-media-key`；私鑰在 ai-02 產生，只寫進 `envs/.env.dev`（不印出） | 全球 |
| 4 | CloudFront OAC | `myrealm-s3-dev-oac`（只讓 CloudFront 讀 bucket） | 全球 |
| 5 | CloudFront distribution | 來源：`myrealm-s3-dev`（OAC）；替代網域 `mymaid-media-dev1.yoii.ai` + 第 2 項憑證；**Restrict viewer access = Yes，Trusted key group = 第 3 項**；只允許 GET/HEAD；HTTPS only；價格等級：PriceClass_200（含亞洲） | 全球 |
| 6 | Bucket policy | 只允許這個 distribution（OAC）`s3:GetObject`；其他一律拒絕 | ap-east-2 |
| 7 | IAM 使用者 | `myrealm-dev-media-uploader`，政策只限 `myrealm-s3-dev/*` 的 PutObject/GetObject/DeleteObject；存取金鑰只寫進 `envs/.env.dev`（不印出） | 全球 |
| 8 | Cloudflare DNS | `mymaid-media-dev1.yoii.ai` CNAME → CloudFront 網址，**DNS only（灰雲）**，由 yoii session 加 | — |

## 2. 寫進 envs/.env.dev 的設定名稱（值由程式寫入，不顯示）
`MEDIA_STORAGE=s3`、`MEDIA_S3_BUCKET`、`MEDIA_S3_REGION`、`MEDIA_S3_ACCESS_KEY_ID`、`MEDIA_S3_SECRET_ACCESS_KEY`、
`MEDIA_PUBLIC_URL=https://mymaid-media-dev1.yoii.ai`、`MEDIA_CF_KEY_PAIR_ID`、`MEDIA_CF_PRIVATE_KEY`（PEM，單行 base64）、`MEDIA_URL_TTL_S=600`

## 3. 程式（建好後另提案，給程式碼看過再改）
- 照抄 yoii `backend/provider/file_store/__init__.py`（LocalStore／S3Store，put/get/delete）。
- 核准的素材上傳到 S3：key `assets/<種類>/<asset_id>.<副檔名>`；DB 記錄存放位置與 sha256。
- `GET /api/v1/assets/{id}/url`（要 LINE 登入）→ 回傳 10 分鐘有效的 CloudFront 簽名網址，前端放進 `<img>`。

## 4. 驗證（建好後當天做）
1. 上傳一張測試圖。2. 直接開 S3 網址 → 403。3. 開 CloudFront 網址不帶簽名 → 403。
4. 帶簽名 → 200 看得到圖。5. 等網址過期 → 403。6. 刪掉測試圖。

## 5. 預估費用（dev 用量很小；以 AWS 公開價格估算，實際以 AWS 帳單為準）
- S3：每 GB 每月約 US$0.025；dev 估 10 GB 以內 → 約 US$0.25／月；請求費用可忽略。
- CloudFront：每月前 1 TB 流量、1,000 萬次請求在 AWS 免費額度內；dev 預期 US$0。
- ACM 公開憑證：免費。IAM：免費。
- 合計：約 **US$1／月以內**。

## 6. 要老闆決定
1. 放哪個帳號：shared-data，還是替 myrealm 開新帳號？
2. 網域 `mymaid-media-dev1.yoii.ai` 可以嗎？
3. 同意後，請先登入該帳號的 AWS SSO（`! aws sso login --profile <profile>`），我才開始建。
