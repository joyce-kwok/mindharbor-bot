# MindHarbor 心靈樹洞

> 懂香港廣東話（中英夾雜）與英語、把「忘記權」與記憶自主權還給用戶的 AI 情緒陪伴與思緒梳理夥伴。  
> Supports **Telegram Bot**, **Discord Bot**, **Telegram Mini App (`/app`)**, and **Web Single-Session Trial (`trial.html`)**.

> ⚠️ **非醫療聲明與危機求助熱線（Hong Kong 24/7 Support）**  
> MindHarbor 是 AI 情緒陪伴與思緒梳理工具，**並非**註冊心理學家、輔導員或醫療機構，不能提供醫學診斷或治療。如你或身邊人正面對嚴重情緒危機或自傷風險，請立即聯絡專業支援：  
> - **香港撒瑪利亞防止自殺會（24小時）：** `2389 2222`  
> - **The Samaritans HK（24h English/Multilingual）：** `2896 0000`  
> - **生命熱線（24小時）：** `2382 0000`  
> - **醫院管理局精神健康專線（24小時）：** `2466 7350`  
> - **明愛向晴熱線：** `18288`  
> - **緊急救援：** `999`

---

## 三大使用方式對比

所有平台皆**共用同一組邀請碼的試用天數與額度**（每日亦設有合理軟上限），且支援跨平台安全隔離。

| 功能維度 | 1. Discord / Telegram 指令版 | 2. Telegram Mini App (`/app`) | 3. 網頁單次試用 (`trial.html`) |
| :--- | :--- | :--- | :--- |
| **使用門檻** | 需使用 Telegram 或 Discord 帳號 | 於 Telegram 內輸入 `/app` 開啟 | 免安裝 App，任何瀏覽器憑邀請碼即用 |
| **記憶模式** | 完整 3 種（`/vent`、`/session`、`/journal`） | 完整 3 種（頂部按鈕一鍵切換） | 單次小結模式（出卡後清空對話） |
| **對話語氣切換** | `/style` 指令（傾聽／蘇格拉底／行動） | 頂部膠囊按鈕一鍵切換並同步 | 頁內一鍵切換 3 種語氣（傾聽／蘇格拉底／行動） |
| **語言切換** | `/lang` 指令（廣東話 / English） | 頂部按鈕即時切換中／英 | 頂部按鈕即時切換中／英 |
| **情緒小結卡排版** | 支援平台原生 Markdown 渲染 | 前端安全渲染 Markdown 心情小卡 | 前端安全渲染 Markdown 心情小卡 |
| **情緒急救箱** | `/ground` 互動按鈕引導（免費） | 專屬分頁含 4-7-8 呼吸動畫 | 頂部工具箱含 4-7-8 呼吸動畫與熱線 |
| **記憶庫管理** | `/memory` 查閱、`/forget` 一鍵全清 | 視覺化記憶保險箱（單條刪除／全清） | 不留長期記憶庫 |
| **每日主動關懷** | 支援 `/checkin` 定時推播 | 由 Telegram Bot 推播提醒 | 不支援主動推播 |

---

## 核心功能

### 1. 三段式記憶自主權（Memory Control）
- **`/vent` 樹洞焚化**：純發洩倒苦水，暫存對話僅留於記憶體 RAM，輸入 `/burn` 或 `/end` 即徹底清空，不留任何長期摘要。
- **`/session` 單次小結**：結束時輸入 `/end`（或於 App / 網頁點擊出卡），AI 會整理一張溫暖的**情緒小結卡片**（包含核心感受、亮點與溫柔祝福），隨後清空暫存原文。
- **`/journal` 長期陪伴**：閒置 5 分鐘後自動提煉 1 句重點摘要與情緒標籤存入 SQLite（**絕不永久保存完整逐字稿**），可隨時用 `/memory` 查看並逐條刪除，或以 `/forget` 一鍵清空。

### 2. 三種非批判式對話語氣（Conversation Tones）
- **`listener`（🫂 純粹傾聽）**：先以反映式傾聽接住感受與命名情緒，不說教、不急著給建議。
- **`socratic`（🧭 蘇格拉底提問）**：簡短同理後，每次只問 1 個溫柔、具體的小問題，陪用戶自己釐清盲點。
- **`action`（🛠️ 理性行動派）**：認可壓力後，協助把混亂的壓力源拆解成「今天做得到的一小步」。

### 3. 免打字情緒急救箱（Zero-Token Grounding）
- 隨時透過 `/ground` 或網頁／Mini App 介面使用 **4-7-8 呼吸放鬆練習** 與 **5-4-3-2-1 感官著陸法**，**完全免費且不消耗任何試用額度**。

### 4. 安全與隱私防護
- **危機短路熔斷**：偵測高風險自傷關鍵字時，優先觸發安全回應與香港 24 小時求助熱線（不經額度或邀請碼阻擋）。
- **私訊與公開頻道隔離**：公開頻道（如 Discord 群組頻道）絕不讀取或洩漏用戶私人 `/journal` 記憶，也不將公開訊息寫入私人暫存。
- **跨平台合併額度與期限**：預設 30 天試用與總額度／每日軟上限；執行 `/forget` 不會重置已用額度；管理員帳號（`ADMIN_TELEGRAM_IDS` / `ADMIN_DISCORD_IDS`）可設為無上限。

---

## 常用指令一覽（Telegram / Discord）

| 指令 | 說明 |
| :--- | :--- |
| `/start <邀請碼>` | 以親友邀請碼開通帳號並確認非醫療聲明 |
| `/vent` / `/session` / `/journal` 或 `/mode` | 切換記憶模式 |
| `/style` | 切換對話語氣（`listener` / `socratic` / `action`） |
| `/lang` | 切換語言（`zh` 廣東話 / `en` English） |
| `/ground` | 開啟免費情緒急救箱（4-7-8 呼吸／5-4-3-2-1 著陸） |
| `/burn` | 立即焚化當前樹洞暫存對話 |
| `/end` | 結束對話（依模式焚化、生成情緒小結卡或儲存摘要） |
| `/memory` | 查看長期記憶摘要並逐條刪除（限私訊） |
| `/forget` | 一鍵清空所有長期記憶與暫存對話 |
| `/link [配對碼]` | 產生 10 分鐘效期配對碼，同步 Telegram 與 Discord 帳號 |
| `/checkin [0-23 \| off]` | 設定每日香港時間主動問候小時或暫停 |
| `/usage` | 查看剩餘試用額度、今日用量與剩餘天數 |
| `/app` | 開啟 Telegram 視覺化 Mini App（僅 Telegram） |
| `/feedback <內容>` | 傳送試用意見給開發者 |
| `/geninvites [數量]` | `[Admin]` 產生指定數量邀請碼與開戶連結（1–20 組） |

---

## 技術架構與目錄結構

- **後端與 Bot Runtime**：Python 3.12、FastAPI + Uvicorn、[`python-telegram-bot`](https://python-telegram-bot.org/)、[`discord.py`](https://discordpy.readthedocs.io/)、[`google-genai`](https://pypi.org/project/google-genai/)（Vertex AI Gemini）、`aiosqlite`（SQLite WAL）、`apscheduler`
- **前端靜態頁面（Vercel）**：Vanilla HTML / JavaScript + Tailwind CSS CDN（於前端進行 XSS-safe Markdown 渲染）

```text
mindharbor-bot/
├── app/
│   ├── adapters/
│   │   ├── discord_bot.py    # Discord Slash 指令與 DM / 群組訊息適配器
│   │   └── telegram_bot.py   # Telegram 指令、按鈕回調與 Mini App 入口
│   ├── api.py                # FastAPI REST API（Mini App & 網頁試用端點 + 靜態檔案掛載）
│   ├── config.py             # Pydantic 設定、模型定價與中英雙語文案
│   ├── core.py               # 跨平台核心邏輯、額度檢查與危機保護
│   ├── db.py                 # SQLite 資料庫結構、邀請碼兌換與跨平台綁定
│   ├── grounding.py          # 4-7-8 呼吸與 5-4-3-2-1 著陸引導步驟
│   ├── llm.py                # Vertex AI Gemini 對話、心情卡片與摘要產生
│   ├── main.py               # FastAPI + Telegram + Discord + APScheduler 啟動入口
│   ├── memory_buffer.py      # 僅存於 RAM 的短期對話緩衝區
│   └── safety.py             # 危機關鍵字偵測電路斷路器
├── web/
│   ├── index.html            # 邀請碼啟動首頁與三大使用方式對比表
│   ├── trial.html            # 網頁單次傾訴試用版（含語氣選擇與 Markdown 心情卡）
│   ├── app.html              # Telegram Mini App
│   ├── manifest.webmanifest  # PWA 設定
│   └── vercel.json           # Vercel 靜態部署與 /api/* 反向代理規則
├── scripts/
│   ├── deploy_oracle.sh      # Oracle Cloud VM Docker 手動部署與資料庫備份腳本
│   └── gen_invites.py        # CLI 批次產生邀請碼腳本
├── tests/
│   └── test_core.py          # 核心邏輯、預算上限、隔離與語氣切換單元測試
├── .github/workflows/
│   └── deploy-oracle.yml     # 推送至 main 時自動部署後端至 Oracle Cloud
├── .env.example              # 環境變數範本
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

---

## 本機開發與部署指南

### 1. 環境變數設定
複製 `.env.example` 為 `.env` 並填入對應憑證（切勿將 `.env` 或服務帳戶金鑰提交至版本庫）：

```bash
cp .env.example .env
```

主要環境變數說明：
- `TELEGRAM_BOT_TOKEN` / `DISCORD_BOT_TOKEN`：Telegram 與 Discord Bot Token（未填寫的平台會自動跳過啟動）
- `GOOGLE_CLOUD_PROJECT` / `GOOGLE_CLOUD_LOCATION` / `GOOGLE_APPLICATION_CREDENTIALS`：Vertex AI 專案 ID、區域（預設 `global`）與 Service Account JSON 路徑
- `CHAT_MODEL` / `SUMMARY_MODEL`：對話與摘要使用之 Gemini 模型名稱
- `TRIAL_BUDGET_USD` / `DAILY_SOFT_LIMIT_USD` / `TRIAL_DAYS` / `MAX_TRIAL_USERS`：試用總預算、每日軟上限、試用天數與名額上限
- `ADMIN_TELEGRAM_IDS` / `ADMIN_DISCORD_IDS`：逗號分隔的管理員數字 ID（豁免邀請碼與預算限制）
- `MINIAPP_URL`：部署於 Vercel 的 Mini App HTTPS 網址（例如 `https://<your-app>.vercel.app/app`）

### 2. 安裝依賴與本機執行

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 產生測試用邀請碼
python scripts/gen_invites.py 5

# 啟動 FastAPI + Telegram + Discord + 背景排程
python -m app.main
```

執行單元測試：

```bash
python -m unittest discover -s tests -v
```

### 3. Docker 與 Oracle Cloud 後端部署
本機或雲端伺服器可直接透過 Docker Compose 啟動（會自動將 `./data` 與 `./secrets` 掛載進容器）：

```bash
docker compose up -d --build
```

- 首次上傳 `.env` 與 `secrets/vertex-sa.json` 可使用 `./scripts/deploy_oracle.sh`。
- 之後每次推送 `app/**`、`scripts/**`、`Dockerfile`、`docker-compose.yml`、`requirements.txt` 至 `main` 分支，GitHub Actions（[`.github/workflows/deploy-oracle.yml`](.github/workflows/deploy-oracle.yml)）會自動同步程式碼至 Oracle VM 並重建容器。

### 4. Vercel 前端部署
`web/` 目錄已配置 [`web/vercel.json`](web/vercel.json)，可直接於 Vercel 將 Root Directory 設為 `web` 進行靜態部署；`/api/:path*` 請求會自動轉發至後端 FastAPI 伺服器。
