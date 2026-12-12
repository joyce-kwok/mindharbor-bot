from __future__ import annotations

import asyncio
import time

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, WebAppInfo
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from app.core import CoreResponse, MindHarborCore
from app.grounding import get_grounding_step


def _open_app_markup(miniapp_url: str, lang: str = "zh") -> InlineKeyboardMarkup | None:
    if not miniapp_url:
        return None
    label = "📱 Open MindHarbor App" if lang == "en" else "📱 打開 MindHarbor App"
    sep = "&" if "?" in miniapp_url else "?"
    versioned_url = f"{miniapp_url}{sep}_t={int(time.time())}"
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, web_app=WebAppInfo(url=versioned_url))]])


def _format_telegram_text(resp: CoreResponse, miniapp_url: str = "") -> str:
    if resp.action != "ready":
        return resp.text
    if resp.lang == "en":
        hint = (
            "📱 Tap the button below or send `/app` anytime to open the MindHarbor App."
            if miniapp_url
            else "📱 Send `/app` anytime to open the MindHarbor App."
        )
    else:
        hint = (
            "📱 點下方按鈕，或者隨時輸入 `/app` 就可以打開 MindHarbor App。"
            if miniapp_url
            else "📱 隨時輸入 `/app` 就可以打開 MindHarbor App。"
        )
    return f"{resp.text}\n\n{hint}"


def _build_markup(resp: CoreResponse, miniapp_url: str = "") -> InlineKeyboardMarkup | None:
    if resp.action == "consent":
        return InlineKeyboardMarkup([[InlineKeyboardButton("✅ 我明白並開始使用", callback_data="consent:accept")]])
    if resp.action == "ready":
        return _open_app_markup(miniapp_url, resp.lang)
    if resp.action == "mode_menu":
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("🔥 /vent 樹洞焚化（不留記憶）", callback_data="mode:vent")],
            [InlineKeyboardButton("📝 /session 單次小結後清空", callback_data="mode:session")],
            [InlineKeyboardButton("📓 /journal 長期陪伴記憶", callback_data="mode:journal")],
        ])
    if resp.action == "style_menu":
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("🫂 純粹傾聽樹洞", callback_data="style:listener")],
            [InlineKeyboardButton("🧭 溫柔蘇格拉底提問", callback_data="style:socratic")],
            [InlineKeyboardButton("🛠️ 理性行動派", callback_data="style:action")],
        ])
    if resp.action == "lang_menu":
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("🇭🇰 香港廣東話 / 中文", callback_data="lang:zh")],
            [InlineKeyboardButton("🇬🇧 English", callback_data="lang:en")],
        ])
    if resp.action == "memory_menu" and resp.memories:
        rows = [
            [InlineKeyboardButton(f"🗑️ 刪除 #{m.id} [{m.emotion_tag}]", callback_data=f"delmem:{m.id}")]
            for m in resp.memories[:8]
        ]
        rows.append([InlineKeyboardButton("🧹 全部清空 (/forget)", callback_data="forget:all")])
        return InlineKeyboardMarkup(rows)
    return None


def _ground_menu_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🌬️ 4-7-8 呼吸法", callback_data="ground:breath:0")],
        [InlineKeyboardButton("🌿 5-4-3-2-1 感官著陸", callback_data="ground:54321:0")],
    ])


def _ground_step_markup(flow: str, step_idx: int, is_last: bool) -> InlineKeyboardMarkup:
    if is_last:
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("🔄 再做一輪", callback_data=f"ground:{flow}:0")],
            [InlineKeyboardButton("✅ 完成", callback_data="ground:done:0")],
        ])
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("下一步 ➡️", callback_data=f"ground:{flow}:{step_idx + 1}")],
    ])


def build_telegram_app(token: str, core: MindHarborCore, miniapp_url: str = "") -> Application:
    app = Application.builder().token(token).build()

    async def send_core(update: Update, resp: CoreResponse) -> None:
        if update.effective_message:
            await update.effective_message.reply_text(
                _format_telegram_text(resp, miniapp_url),
                reply_markup=_build_markup(resp, miniapp_url),
                parse_mode="Markdown",
            )

    async def cmd_app(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.effective_message:
            return
        if not miniapp_url:
            await update.effective_message.reply_text("尚未設定 `MINIAPP_URL`，請先喺 `.env` 填入 Vercel HTTPS 網址。")
            return
        kb = _open_app_markup(miniapp_url)
        await update.effective_message.reply_text("點下面按鈕打開 MindHarbor 視覺化樹洞與呼吸練習：", reply_markup=kb)

    async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        code = ctx.args[0] if ctx.args else ""
        resp = await core.handle_start("telegram", str(update.effective_user.id), code)
        await send_core(update, resp)

    async def cmd_mode(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        mode = ctx.args[0].lower() if ctx.args else ""
        resp = await core.handle_set_mode("telegram", str(update.effective_user.id), mode)
        await send_core(update, resp)

    async def cmd_vent(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await send_core(update, await core.handle_set_mode("telegram", str(update.effective_user.id), "vent"))

    async def cmd_session(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await send_core(update, await core.handle_set_mode("telegram", str(update.effective_user.id), "session"))

    async def cmd_journal(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await send_core(update, await core.handle_set_mode("telegram", str(update.effective_user.id), "journal"))

    async def cmd_style(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        style = ctx.args[0].lower() if ctx.args else ""
        await send_core(update, await core.handle_set_style("telegram", str(update.effective_user.id), style))

    async def cmd_lang(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        lang = ctx.args[0].lower() if ctx.args else ""
        await send_core(update, await core.handle_set_lang("telegram", str(update.effective_user.id), lang))

    async def cmd_ground(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if update.effective_message:
            await update.effective_message.reply_text(
                "🫶 **情緒急救箱（免打字、免費）**\n揀一個你想做嘅練習：",
                reply_markup=_ground_menu_markup(),
                parse_mode="Markdown",
            )

    async def cmd_burn(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await send_core(update, await core.handle_burn("telegram", str(update.effective_user.id)))

    async def cmd_end(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await send_core(update, await core.handle_end_session("telegram", str(update.effective_user.id)))

    async def cmd_memory(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await send_core(update, await core.handle_memory_view("telegram", str(update.effective_user.id)))

    async def cmd_forget(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await send_core(update, await core.handle_forget("telegram", str(update.effective_user.id)))

    async def cmd_link(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        code = ctx.args[0] if ctx.args else ""
        await send_core(update, await core.handle_link("telegram", str(update.effective_user.id), code))

    async def cmd_checkin(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        arg = ctx.args[0] if ctx.args else ""
        await send_core(update, await core.handle_checkin("telegram", str(update.effective_user.id), arg))

    async def cmd_usage(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await send_core(update, await core.handle_usage("telegram", str(update.effective_user.id)))

    async def cmd_geninvites(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        arg = ctx.args[0] if ctx.args else ""
        await send_core(update, await core.handle_geninvites("telegram", str(update.effective_user.id), arg))

    async def cmd_feedback(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        arg = " ".join(ctx.args) if ctx.args else ""
        resp = await core.handle_feedback("telegram", str(update.effective_user.id), arg)
        await send_core(update, resp)
        if resp.action == "forward_feedback":
            p = resp.payload
            note = f"📩 MindHarbor 試用回饋\n• 平台: {p.get('platform')} (User #{p.get('user_id')}, lang={p.get('lang')})\n• 內容: {p.get('feedback_text')}"
            for aid in [x.strip() for x in core.settings.admin_telegram_ids.split(",") if x.strip()]:
                try:
                    await ctx.bot.send_message(chat_id=int(aid), text=note)
                except Exception:
                    pass

    async def on_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        q = update.callback_query
        if not q or not q.data:
            return
        await q.answer()
        uid = str(q.from_user.id)
        parts = q.data.split(":")
        kind = parts[0]

        if kind == "consent":
            resp = await core.handle_accept_consent("telegram", uid)
            await q.edit_message_text(
                _format_telegram_text(resp, miniapp_url),
                reply_markup=_build_markup(resp, miniapp_url),
                parse_mode="Markdown",
            )
        elif kind == "mode":
            resp = await core.handle_set_mode("telegram", uid, parts[1])
            await q.edit_message_text(resp.text, parse_mode="Markdown")
        elif kind == "style":
            resp = await core.handle_set_style("telegram", uid, parts[1])
            await q.edit_message_text(resp.text, parse_mode="Markdown")
        elif kind == "lang":
            resp = await core.handle_set_lang("telegram", uid, parts[1])
            await q.edit_message_text(resp.text, parse_mode="Markdown")
        elif kind == "delmem":
            resp = await core.handle_delete_memory_item("telegram", uid, int(parts[1]))
            await q.message.reply_text(resp.text, parse_mode="Markdown")
        elif kind == "forget":
            resp = await core.handle_forget("telegram", uid)
            await q.edit_message_text(resp.text, parse_mode="Markdown")
        elif kind == "ground":
            flow = parts[1]
            if flow == "done":
                await q.edit_message_text("🫂 做得好好，隨時想再傾或者再做練習都得。")
                return
            step_idx = int(parts[2])
            user = await core.db.get_user_by_platform("telegram", uid)
            lang = user.lang if user else "zh"
            text, is_last = get_grounding_step(flow, step_idx, lang=lang)
            await q.edit_message_text(text, reply_markup=_ground_step_markup(flow, step_idx, is_last), parse_mode="Markdown")

    async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.effective_message or not update.effective_message.text:
            return
        is_public = update.effective_chat.type != "private"
        scope = "dm" if not is_public else f"tg_group_{update.effective_chat.id}"

        async def keep_typing() -> None:
            try:
                while True:
                    if update.effective_chat:
                        await update.effective_chat.send_action(ChatAction.TYPING)
                    await asyncio.sleep(4)
            except asyncio.CancelledError:
                pass

        typing_task = asyncio.create_task(keep_typing())
        try:
            resp = await core.handle_chat(
                "telegram",
                str(update.effective_user.id),
                update.effective_message.text,
                is_public=is_public,
                channel_scope=scope,
            )
        finally:
            typing_task.cancel()

        await send_core(update, resp)

    for name, fn in [
        ("start", cmd_start),
        ("app", cmd_app),
        ("mode", cmd_mode),
        ("vent", cmd_vent),
        ("session", cmd_session),
        ("journal", cmd_journal),
        ("style", cmd_style),
        ("lang", cmd_lang),
        ("ground", cmd_ground),
        ("burn", cmd_burn),
        ("end", cmd_end),
        ("memory", cmd_memory),
        ("forget", cmd_forget),
        ("link", cmd_link),
        ("checkin", cmd_checkin),
        ("usage", cmd_usage),
        ("geninvites", cmd_geninvites),
        ("feedback", cmd_feedback),
    ]:
        app.add_handler(CommandHandler(name, fn))

    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    return app
