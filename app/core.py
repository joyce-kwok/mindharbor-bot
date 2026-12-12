from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.config import (
    CRISIS_RESPONSE_TEXT,
    CRISIS_RESPONSE_TEXT_EN,
    DISCLAIMER_TEXT,
    DISCLAIMER_TEXT_EN,
    MODE_LABELS,
    MODE_LABELS_EN,
    STYLE_LABELS,
    STYLE_LABELS_EN,
    Settings,
)
from app.db import Database, MemoryItem, UserRecord
from app.llm import VertexLLM
from app.memory_buffer import MemoryBufferStore
from app.safety import is_crisis_message


@dataclass
class CoreResponse:
    text: str
    action: str | None = None  # "consent" | "ready" | "mode_menu" | "style_menu" | "lang_menu" | "ground_menu" | "memory_menu"
    memories: list[MemoryItem] | None = None
    lang: str = "zh"
    payload: dict | None = None


class MindHarborCore:
    def __init__(self, settings: Settings, db: Database, llm: VertexLLM, buffers: MemoryBufferStore) -> None:
        self.settings = settings
        self.db = db
        self.llm = llm
        self.buffers = buffers

    async def handle_start(self, platform: str, platform_user_id: str, invite_code: str = "") -> CoreResponse:
        is_admin = self.settings.is_admin(platform, platform_user_id)
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if user is None:
            if is_admin:
                user = await self.db.ensure_admin_user(platform, platform_user_id)
            elif not invite_code:
                return CoreResponse(
                    text=(
                        "👋 歡迎來到 **MindHarbor（心靈樹洞試用版）**\n\n"
                        f"目前為親友封閉試用期（限額 {self.settings.max_trial_users} 人），請輸入你的邀請碼開始：\n"
                        "`/start MH-XXXXXX`"
                    )
                )
            else:
                ok, reason, user = await self.db.redeem_invite(
                    platform, platform_user_id, invite_code, max_trial_users=self.settings.max_trial_users
                )
                if not ok or user is None:
                    if reason == "trial_full":
                        msg = f"❌ 目前親友試用名額（{self.settings.max_trial_users} 人）已滿。"
                    elif reason == "invalid_code":
                        msg = "❌ 呢組邀請碼無效。"
                    else:
                        msg = "❌ 呢組邀請碼已經被使用過。"
                    return CoreResponse(text=msg)

        if not user.consent_accepted:
            return CoreResponse(
                text=DISCLAIMER_TEXT_EN if user.lang == "en" else DISCLAIMER_TEXT,
                action="consent",
                lang=user.lang,
            )

        if user.lang == "en":
            return CoreResponse(
                text=(
                    "🫂 I'm here whenever you're ready to talk.\n\n"
                    f"• Memory mode: {MODE_LABELS_EN[user.memory_mode]}\n"
                    f"• Style: {STYLE_LABELS_EN[user.style]}\n\n"
                    "Commands: `/mode` memory mode | `/style` tone | `/lang` language | `/ground` breathing | `/memory` vault | `/usage` quota"
                ),
                action="ready",
                lang="en",
            )
        return CoreResponse(
            text=(
                "🫂 已經準備好啦，隨時可以同我傾計。\n\n"
                f"• 目前記憶模式：{MODE_LABELS[user.memory_mode]}\n"
                f"• 目前對話風格：{STYLE_LABELS[user.style]}\n\n"
                "常用指令：`/mode` 切換記憶模式｜`/style` 切換風格｜`/lang` 切換語言｜`/ground` 情緒急救箱｜`/memory` 查看記憶｜`/usage` 查額度"
            ),
            action="ready",
        )

    async def handle_accept_consent(self, platform: str, platform_user_id: str) -> CoreResponse:
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if user is None:
            return CoreResponse(text="請先輸入 `/start <邀請碼>` 啟用帳號。")
        await self.db.accept_consent(user.id)
        if user.lang == "en":
            return CoreResponse(
                text=(
                    "✅ Confirmed! You can start chatting anytime, or customize with:\n"
                    "• `/mode` — switch `/vent`, `/session`, `/journal`\n"
                    "• `/style` — listener / socratic / practical action\n"
                    "• `/lang` — switch English / 廣東話\n"
                    "• `/ground` — 4-7-8 breathing & 5-4-3-2-1 grounding (free)"
                ),
                action="ready",
                lang="en",
            )
        return CoreResponse(
            text=(
                "✅ 已確認聲明！你可以直接打字同我傾，或者用下面指令調整：\n"
                "• `/mode` — 切換 `/vent`（焚化）、`/session`（單次小結）、`/journal`（長期記憶）\n"
                "• `/style` — 切換 AI 傾聽／提問／行動風格\n"
                "• `/lang` — 切換語言（廣東話 / English）\n"
                "• `/ground` — 打開「情緒急救箱」（4-7-8 呼吸／5-4-3-2-1 著陸，免打字）"
            ),
            action="ready",
        )

    async def handle_set_lang(self, platform: str, platform_user_id: str, lang: str) -> CoreResponse:
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if user is None:
            return CoreResponse(text="Please `/start <invite_code>` first / 請先輸入 `/start <邀請碼>`。")
        if lang not in {"zh", "en"}:
            return CoreResponse(
                text="Choose your language / 請選擇語言：",
                action="lang_menu",
                lang=user.lang,
            )
        await self.db.set_lang(user.id, lang)
        if lang == "en":
            return CoreResponse(text="✅ Language switched to **English**.", lang="en")
        return CoreResponse(text="✅ 已切換為 **香港廣東話（中英夾雜）**。", lang="zh")

    async def handle_set_mode(self, platform: str, platform_user_id: str, mode: str) -> CoreResponse:
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if user is None or not user.consent_accepted:
            return CoreResponse(text="請先完成 `/start <邀請碼>` 與入場確認。")
        if mode not in MODE_LABELS:
            return CoreResponse(text="請選擇記憶模式：", action="mode_menu")
        await self.db.set_memory_mode(user.id, mode)
        return CoreResponse(text=f"✅ 已切換為：{MODE_LABELS[mode]}")

    async def handle_set_style(self, platform: str, platform_user_id: str, style: str) -> CoreResponse:
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if user is None or not user.consent_accepted:
            return CoreResponse(text="請先完成 `/start <邀請碼>` 與入場確認。")
        if style not in STYLE_LABELS:
            return CoreResponse(text="請選擇對話風格：", action="style_menu")
        await self.db.set_style(user.id, style)
        return CoreResponse(text=f"✅ 已切換風格為：{STYLE_LABELS[style]}")

    async def handle_burn(self, platform: str, platform_user_id: str) -> CoreResponse:
        self.buffers.pop_session(platform, platform_user_id, "dm")
        return CoreResponse(text="🔥 樹洞已焚化！剛才嘅暫存對話已經徹底清空，無寫入任何長期記憶。")

    async def handle_end_session(self, platform: str, platform_user_id: str) -> CoreResponse:
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if user is None:
            return CoreResponse(text="請先輸入 `/start <邀請碼>`。")
        buf = self.buffers.pop_session(platform, platform_user_id, "dm")
        if not buf or not buf.turns:
            return CoreResponse(text="目前未有進行中嘅對話需要結束。")

        if buf.mode == "vent":
            return CoreResponse(text="🔥 `/vent` 焚化模式結束，對話已直接銷毀，無留下紀錄。")

        if buf.mode == "session":
            res = await self.llm.summarize_session_card(buf.turns, lang=user.lang)
            await self.db.record_usage(user.id, res.cost_usd)
            header = "📝 **Session Summary Card** (buffer cleared):" if user.lang == "en" else "📝 **單次情緒小結卡片**（暫存對話已清空）："
            return CoreResponse(text=f"{header}\n\n{res.text}", lang=user.lang)

        # journal mode
        summary, tag, cost = await self.llm.extract_journal_entry(buf.turns, lang=user.lang)
        await self.db.record_usage(user.id, cost)
        if summary:
            await self.db.add_journal_memory(user.id, summary, tag)
        prefix = "📓 Saved a short summary (raw chat cleared):" if user.lang == "en" else "📓 已為你記低今次重點摘要（暫存原文已清除）："
        return CoreResponse(text=f"{prefix}\n• [{tag}] {summary}", lang=user.lang)

    async def handle_memory_view(self, platform: str, platform_user_id: str) -> CoreResponse:
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if user is None:
            return CoreResponse(text="請先輸入 `/start <邀請碼>`。")
        memories = await self.db.list_journal_memories(user.id)
        if not memories:
            return CoreResponse(text="📭 目前無任何長期記憶摘要。你可以隨時保持空白，或切換 `/journal` 模式使用。")
        lines = [f"• **#{m.id}** [{m.emotion_tag}] {m.summary}" for m in memories]
        return CoreResponse(
            text="🧠 **我目前記住嘅重點（無儲存逐字原文）：**\n\n" + "\n".join(lines) + "\n\n點下方按鈕可精準刪除單條記憶，或輸入 `/forget` 一鍵全清：",
            action="memory_menu",
            memories=memories,
        )

    async def handle_delete_memory_item(self, platform: str, platform_user_id: str, memory_id: int) -> CoreResponse:
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if user is None:
            return CoreResponse(text="請先輸入 `/start <邀請碼>`。")
        deleted = await self.db.delete_journal_memory(user.id, memory_id)
        return CoreResponse(text=f"🗑️ 已刪除記憶 #{memory_id}。" if deleted else "搵唔到該筆記憶（可能已刪除）。")

    async def handle_forget(self, platform: str, platform_user_id: str) -> CoreResponse:
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if user is None:
            return CoreResponse(text="請先輸入 `/start <邀請碼>`。")
        self.buffers.pop_session(platform, platform_user_id, "dm")
        count = await self.db.forget_all_memories(user.id)
        return CoreResponse(text=f"🧹 已一鍵清空全部長期記憶（共刪除 {count} 筆摘要）及暫存對話。")

    async def handle_link(self, platform: str, platform_user_id: str, code: str = "") -> CoreResponse:
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if not code:
            if user is None:
                return CoreResponse(text="請先用邀請碼啟用其中一個平台，再輸入 `/link` 產生配對碼。")
            link_code = await self.db.create_link_code(user.id)
            return CoreResponse(
                text=f"🔗 請在另一個平台（Telegram 或 Discord）私訊我輸入：\n`/link {link_code}`\n（10 分鐘內有效，綁定後兩邊共用同一份 `/journal` 記憶與試用額度）"
            )
        ok, reason = await self.db.redeem_link_code(platform, platform_user_id, code)
        if ok:
            return CoreResponse(text="✅ 跨平台記憶綁定成功！Telegram 與 Discord 而家共用同一份 `/journal` 脈絡。")
        return CoreResponse(text="❌ 配對碼無效或已過期（超過 10 分鐘）。" if "expired" in reason or "invalid" in reason else "❌ 綁定失敗。")

    async def handle_checkin(self, platform: str, platform_user_id: str, arg: str = "") -> CoreResponse:
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if user is None or not user.consent_accepted:
            return CoreResponse(text="請先完成 `/start <邀請碼>` 與入場確認。")
        arg = arg.strip().lower()
        if arg == "off":
            await self.db.set_checkin(user.id, enabled=False)
            return CoreResponse(text="🔕 已暫停每日 Check-in 問候。")
        if arg == "on":
            await self.db.set_checkin(user.id, enabled=True)
            return CoreResponse(text=f"🔔 已開啟每日 Check-in（每天香港時間 {user.checkin_hour:02d}:00）。")
        if arg.isdigit() and 0 <= int(arg) <= 23:
            hr = int(arg)
            await self.db.set_checkin(user.id, enabled=True, hour=hr)
            return CoreResponse(text=f"🔔 已設定每日 Check-in 為香港時間 **{hr:02d}:00**。")
        status = f"開啟（{user.checkin_hour:02d}:00）" if user.checkin_enabled else "關閉"
        return CoreResponse(
            text=f"目前每日 Check-in 狀態：**{status}**\n• 開啟或改時間：`/checkin 21`（例如晚上 9 點）\n• 暫停：`/checkin off`"
        )

    def is_trial_expired(self, user: UserRecord) -> bool:
        if not user.created_at:
            return False
        try:
            created = datetime.fromisoformat(user.created_at)
            if created.tzinfo is None:
                created = created.replace(tzinfo=ZoneInfo("Asia/Hong_Kong"))
            return datetime.now(ZoneInfo("Asia/Hong_Kong")) >= created + timedelta(days=self.settings.trial_days)
        except Exception:
            return False

    async def handle_feedback(self, platform: str, platform_user_id: str, text: str) -> CoreResponse:
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if user is None or not user.consent_accepted:
            return CoreResponse(text="🔒 只有已開通試用的用戶才可以提交回饋。請先使用 `/start <邀請碼>` 開戶。")
        cleaned = text.strip()
        if not cleaned:
            if user.lang == "en":
                return CoreResponse(text="💬 Please write your feedback after `/feedback`, e.g.:\n`/feedback Love the breathing timer!`")
            return CoreResponse(text="💬 請在 `/feedback` 後面寫上你的意見，例如：\n`/feedback 覺得 4-7-8 呼吸功能好實用！`")
        ack = (
            "🙏 Thank you! Your feedback has been sent directly to the creator."
            if user.lang == "en"
            else "🙏 多謝你！你嘅意見已經直接傳送給製作者，好幫到手！"
        )
        return CoreResponse(
            text=ack,
            action="forward_feedback",
            payload={"feedback_text": cleaned, "platform": platform, "user_id": user.id, "platform_user_id": platform_user_id, "lang": user.lang},
        )

    async def handle_geninvites(self, platform: str, platform_user_id: str, raw_count: str = "") -> CoreResponse:
        if not self.settings.is_admin(platform, platform_user_id):
            return CoreResponse(text="🔒 此指令僅限管理員使用。")
        try:
            count = int(raw_count.strip()) if raw_count.strip() else 5
        except ValueError:
            count = 5
        count = max(1, min(count, 20))
        codes = await self.db.create_invite_codes(count)
        links = "\n".join(f"https://mindharbor-bot-web.vercel.app/?code={c}" for c in codes)
        return CoreResponse(text=f"🎟️ 已產生 **{len(codes)}** 條專屬開戶連結：\n```\n{links}\n```")

    async def handle_usage(self, platform: str, platform_user_id: str) -> CoreResponse:
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if user is None:
            return CoreResponse(text="請先輸入 `/start <邀請碼>`。")
        raw_total_pct = (user.spent_usd / self.settings.trial_budget_usd * 100.0) if self.settings.trial_budget_usd > 0 else 0.0
        raw_daily_pct = (user.daily_spent_usd / self.settings.daily_soft_limit_usd * 100.0) if self.settings.daily_soft_limit_usd > 0 else 0.0
        if self.settings.is_admin(platform, platform_user_id):
            if user.lang == "en":
                return CoreResponse(
                    text=(
                        f"📊 **Admin Unlimited Account**\n"
                        f"• Total used: **{raw_total_pct:.1f}%** of standard quota (Unlimited)\n"
                        f"• Today's usage: **{raw_daily_pct:.1f}%** of daily allowance"
                    ),
                    lang="en",
                )
            return CoreResponse(
                text=(
                    f"📊 **Admin 無限額試用帳號**\n"
                    f"• 累計已用：相當於一般額度 **{raw_total_pct:.1f}%**（無上限）\n"
                    f"• 今日已用：相當於每日額度 **{raw_daily_pct:.1f}%**"
                )
            )
        days_left = self.settings.trial_days
        if user.created_at:
            try:
                created = datetime.fromisoformat(user.created_at)
                if created.tzinfo is None:
                    created = created.replace(tzinfo=ZoneInfo("Asia/Hong_Kong"))
                days_left = max(0, (created + timedelta(days=self.settings.trial_days) - datetime.now(ZoneInfo("Asia/Hong_Kong"))).days)
            except Exception:
                pass
        total_pct = min(100.0, raw_total_pct)
        rem_pct = max(0.0, 100.0 - total_pct)
        daily_pct = min(100.0, raw_daily_pct)
        if user.lang == "en":
            return CoreResponse(
                text=(
                    f"📊 **Trial Usage**\n"
                    f"• Remaining quota: **{rem_pct:.1f}%** (used {total_pct:.1f}%)\n"
                    f"• Today's usage: **{daily_pct:.1f}%** of daily allowance\n"
                    f"• Trial days left: **{days_left} days** ({self.settings.trial_days}-day trial)\n"
                    f"*(Note: `/ground` breathing & grounding tools are always free)*"
                )
            )
        return CoreResponse(
            text=(
                f"📊 **試用額度使用情況**\n"
                f"• 剩餘總額度：**{rem_pct:.1f}%**（已用 {total_pct:.1f}%）\n"
                f"• 今日已用：**{daily_pct:.1f}%**\n"
                f"• 試用剩餘天數：**{days_left} 日**（開戶後 {self.settings.trial_days} 日內有效）\n"
                f"*(註：`/ground` 情緒急救箱完全免費，不會消耗額度)*"
            )
        )

    async def handle_chat(
        self,
        platform: str,
        platform_user_id: str,
        text: str,
        is_public: bool = False,
        channel_scope: str = "dm",
    ) -> CoreResponse:
        # 1. Hard safety circuit breaker FIRST (even before invite/budget checks)
        if is_crisis_message(text):
            existing = await self.db.get_user_by_platform(platform, platform_user_id)
            lang = existing.lang if existing else ("en" if text.isascii() else "zh")
            return CoreResponse(text=CRISIS_RESPONSE_TEXT_EN if lang == "en" else CRISIS_RESPONSE_TEXT, lang=lang)

        is_admin = self.settings.is_admin(platform, platform_user_id)
        user = await self.db.get_user_by_platform(platform, platform_user_id)
        if user is None and is_admin:
            user = await self.db.ensure_admin_user(platform, platform_user_id)
        if user is None:
            return CoreResponse(text="👋 請先私訊我輸入 `/start <邀請碼>` 啟用試用帳號。")
        if not user.consent_accepted:
            return CoreResponse(text=DISCLAIMER_TEXT, action="consent")

        # 2. Hard budget & 30-day expiry guardrails (bypassed for Admin accounts)
        if not is_admin:
            if self.is_trial_expired(user):
                msg = (
                    f"⏳ Your {self.settings.trial_days}-day free trial has ended.\n"
                    "You can still use `/ground` for free breathing tools, `/memory` to view, or `/forget` to wipe all records."
                    if user.lang == "en"
                    else f"⏳ 你嘅 {self.settings.trial_days} 日免費試用期已經結束。\n你仍然可以使用 `/ground` 情緒急救箱、`/memory` 查看或 `/forget` 清空所有紀錄。"
                )
                return CoreResponse(text=msg)
            if user.spent_usd >= self.settings.trial_budget_usd:
                msg = (
                    "💛 You've reached 100% of your free trial quota.\n"
                    "You can still use `/ground` for free breathing tools, `/memory` to view, or `/forget` to wipe all records."
                    if user.lang == "en"
                    else "💛 你嘅免費試用額度已經用完（100%）。\n你仍然可以使用 `/ground` 情緒急救箱、`/memory` 查看或 `/forget` 清空所有紀錄。"
                )
                return CoreResponse(text=msg)
            if user.daily_spent_usd >= self.settings.daily_soft_limit_usd:
                msg = (
                    "🌙 You've reached 100% of today's allowance — it resets automatically tomorrow.\n"
                    "If you're feeling overwhelmed right now, type `/ground` anytime for free breathing & grounding."
                    if user.lang == "en"
                    else "🌙 今日使用額度已達上限，聽日會自動重置。\n如果而家心情好緊張，可以隨時輸入 `/ground` 免費做呼吸練習。"
                )
                return CoreResponse(text=msg)

        # 3. Strict DM vs Public Channel isolation
        memories: list[MemoryItem] = []
        if not is_public and user.memory_mode == "journal":
            memories = await self.db.list_journal_memories(user.id, limit=6)

        recent_turns = self.buffers.get_turns(platform, platform_user_id, channel_scope)
        res = await self.llm.chat_reply(
            user_message=text,
            recent_turns=recent_turns,
            style=user.style,
            journal_memories=memories,
            is_public=is_public,
            lang=user.lang,
        )
        await self.db.record_usage(user.id, res.cost_usd)

        # Store short-term turns in RAM only (never persisted raw)
        if not is_public:
            self.buffers.append_turn(platform, platform_user_id, user.id, user.memory_mode, "user", text, channel_scope)
            self.buffers.append_turn(platform, platform_user_id, user.id, user.memory_mode, "assistant", res.text, channel_scope)

        return CoreResponse(text=res.text)

    async def flush_idle_buffers(self) -> None:
        """Called periodically by APScheduler to flush idle DM buffers per memory mode."""
        idle = self.buffers.pop_idle_sessions(self.settings.idle_flush_minutes)
        for _key, buf in idle:
            if not buf.turns or buf.mode != "journal":
                # vent & session buffers are simply dropped on idle
                continue
            try:
                summary, tag, cost = await self.llm.extract_journal_entry(buf.turns)
                await self.db.record_usage(buf.user_id, cost)
                if summary:
                    await self.db.add_journal_memory(buf.user_id, summary, tag)
            except Exception:
                pass
