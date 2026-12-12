from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    telegram_bot_token: str = ""
    discord_bot_token: str = ""

    google_cloud_project: str = ""
    google_cloud_location: str = "global"
    google_application_credentials: str = ""

    chat_model: str = "gemini-3.5-flash"
    summary_model: str = "gemini-3.1-flash-lite"

    trial_budget_usd: float = 2.70
    daily_soft_limit_usd: float = 0.30
    trial_days: int = 30
    max_trial_users: int = 20

    admin_telegram_ids: str = ""
    admin_discord_ids: str = ""

    db_path: str = "./data/mindharbor.db"
    default_timezone: str = "Asia/Hong_Kong"
    idle_flush_minutes: int = 30

    miniapp_url: str = ""
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    allowed_origins: str = "*"

    def is_admin(self, platform: str, platform_user_id: str) -> bool:
        raw = self.admin_telegram_ids if platform == "telegram" else self.admin_discord_ids
        ids = {x.strip() for x in raw.split(",") if x.strip()}
        return str(platform_user_id) in ids


# Conservative per-1M token pricing (USD) for budget tracking
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gemini-2.5-flash": (0.30, 2.50),
    "gemini-2.5-flash-lite": (0.10, 0.40),
    "gemini-3.8-flash": (0.30, 2.50),
    "gemini-3.5-flash": (0.20, 1.25),
    "gemini-3.5-flash-lite": (0.10, 0.40),
    "gemini-3.1-flash-lite": (0.10, 0.40),
}

DISCLAIMER_TEXT = (
    "👋 歡迎來到 **MindHarbor（心靈樹洞試用版）**\n\n"
    "⚠️ **使用前重要聲明：**\n"
    "• 我是 AI 情緒陪伴與思緒梳理工具，**並非**註冊心理學家、輔導員或醫療機構，不能提供醫學診斷或治療。\n"
    "• 預設支援「香港廣東話口語＋中英夾雜」，亦提供 `/vent`（焚化不留紀錄）、`/session`（單次小結）與 `/journal`（長期記憶，可隨時 `/memory` 查看及刪除）。\n"
    "• 試用期為開戶後 **30 日內**免費試用。\n\n"
    "請按下方按鈕確認明白並開始使用："
)

CRISIS_RESPONSE_TEXT = (
    "🫂 聽到你而家好辛苦，我好關心你嘅安全。\n\n"
    "因為我只係 AI，無辦法提供專業或即時嘅危機支援；如果你而家有傷害自己、輕生嘅念頭，或者覺得好危險，**請即刻聯絡專業人士幫手，你唔需要一個人撐：**\n\n"
    "• **香港撒瑪利亞防止自殺會（24小時）：** `2389 2222`\n"
    "• **生命熱線（24小時）：** `2382 0000`\n"
    "• **醫院管理局精神健康專線（24小時）：** `2466 7350`\n"
    "• **明愛向晴熱線：** `18288`\n"
    "• **即時生命危險請致電：** `999` 或前往最近急症室\n\n"
    "如果你暫時想先平復一下呼吸，可以輸入 `/ground` 打開「情緒急救箱」一齊做深呼吸。"
)

MODE_LABELS = {
    "vent": "🔥 樹洞焚化模式（不留長期記憶）",
    "session": "📝 單次諮商模式（結束出小結後清空）",
    "journal": "📓 長期陪伴模式（提煉摘要，可 /memory 管理）",
}

STYLE_LABELS = {
    "listener": "🫂 純粹傾聽樹洞（接住情緒，不說教）",
    "socratic": "🧭 溫柔蘇格拉底提問（陪你釐清盲點）",
    "action": "🛠️ 理性行動派（拆解壓力源成一小步）",
}

DISCLAIMER_TEXT_EN = (
    "👋 Welcome to **MindHarbor (Beta)**\n\n"
    "⚠️ **Important Notice:**\n"
    "• I am an AI emotional support and reflection companion — **not** a licensed therapist, psychologist, or medical service.\n"
    "• You control your memory with `/vent` (incinerate), `/session` (summary card then wipe), and `/journal` (view/delete anytime via `/memory`).\n"
    "• Trial period: **30-day free trial** from activation.\n\n"
    "Tap below to confirm and start:"
)

CRISIS_RESPONSE_TEXT_EN = (
    "🫂 I hear how much pain you're in right now, and your safety matters.\n\n"
    "Because I am an AI, I cannot provide crisis intervention. If you are having thoughts of self-harm or suicide, **please reach out to a real person who can support you right now:**\n\n"
    "• **The Samaritans Hong Kong (24h English/Multilingual):** `2896 0000`\n"
    "• **Samaritan Befrienders HK (24h):** `2389 2222`\n"
    "• **Suicide Prevention Services (24h):** `2382 0000`\n"
    "• **Emergency Services:** `999` (or your local emergency number)\n\n"
    "If you want a quiet breathing exercise right now, type `/ground`."
)

MODE_LABELS_EN = {
    "vent": "🔥 Vent Mode (no long-term memory)",
    "session": "📝 Session Mode (summary card on /end, then wiped)",
    "journal": "📓 Journal Mode (summaries saved, manage via /memory)",
}

STYLE_LABELS_EN = {
    "listener": "🫂 Pure Listener (empathy first, no unsolicited advice)",
    "socratic": "🧭 Gentle Socratic (1 thoughtful question at a time)",
    "action": "🛠️ Practical Action (break stress into one small step)",
}
