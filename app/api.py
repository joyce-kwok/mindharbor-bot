from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
from urllib.parse import parse_qsl

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import STYLE_LABELS, Settings
from app.core import MindHarborCore


def verify_telegram_init_data(init_data: str, bot_token: str) -> str | None:
    """Validate Telegram Mini App initData HMAC-SHA256 and return telegram user_id."""
    if not init_data or not bot_token:
        return None
    parsed = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = parsed.pop("hash", None)
    if not received_hash:
        return None

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    expected_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(received_hash, expected_hash):
        return None

    user_raw = parsed.get("user")
    if not user_raw:
        return None
    try:
        user_obj = json.loads(user_raw)
        uid = user_obj.get("id")
        return str(uid) if uid is not None else None
    except Exception:
        return None


class TextPayload(BaseModel):
    text: str


class ModePayload(BaseModel):
    mode: str


class StylePayload(BaseModel):
    style: str


class LangPayload(BaseModel):
    lang: str


class StartPayload(BaseModel):
    invite_code: str = ""


class WebStartPayload(BaseModel):
    invite_code: str
    session_id: str
    lang: str = "zh"
    style: str | None = None


class WebStylePayload(BaseModel):
    session_id: str
    style: str


class WebChatPayload(BaseModel):
    session_id: str
    text: str
    style: str | None = None
    lang: str | None = None


class WebEndPayload(BaseModel):
    session_id: str


def create_api(settings: Settings, core: MindHarborCore) -> FastAPI:
    api = FastAPI(title="MindHarbor Mini App API", version="1.0.0")
    origins = [o.strip() for o in settings.allowed_origins.split(",") if o.strip()] or ["*"]
    api.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def _require_tg_user(x_telegram_init_data: str | None) -> str:
        uid = verify_telegram_init_data(x_telegram_init_data or "", settings.telegram_bot_token)
        if not uid:
            raise HTTPException(status_code=401, detail="Invalid or missing Telegram initData")
        return uid

    @api.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @api.get("/api/me")
    async def get_me(x_telegram_init_data: str | None = Header(default=None)) -> dict:
        uid = _require_tg_user(x_telegram_init_data)
        user = await core.db.get_user_by_platform("telegram", uid)
        if user is None:
            return {"registered": False, "trial_budget_usd": settings.trial_budget_usd}
        memories = await core.db.list_journal_memories(user.id)
        is_admin = settings.is_admin("telegram", uid)
        used_pct = min(100.0, (user.spent_usd / settings.trial_budget_usd * 100.0)) if settings.trial_budget_usd > 0 else 0.0
        remaining_pct = round(max(0.0, 100.0 - used_pct), 1)
        return {
            "registered": True,
            "consent_accepted": user.consent_accepted,
            "memory_mode": user.memory_mode,
            "style": user.style,
            "lang": user.lang,
            "is_admin": is_admin,
            "remaining_pct": remaining_pct,
            "memories": [
                {"id": m.id, "summary": m.summary, "emotion_tag": m.emotion_tag, "created_at": m.created_at}
                for m in memories
            ],
        }

    @api.post("/api/start")
    async def start(payload: StartPayload, x_telegram_init_data: str | None = Header(default=None)) -> dict:
        uid = _require_tg_user(x_telegram_init_data)
        resp = await core.handle_start("telegram", uid, payload.invite_code)
        return {"text": resp.text, "action": resp.action}

    @api.post("/api/consent")
    async def accept_consent(x_telegram_init_data: str | None = Header(default=None)) -> dict:
        uid = _require_tg_user(x_telegram_init_data)
        resp = await core.handle_accept_consent("telegram", uid)
        return {"text": resp.text}

    @api.post("/api/mode")
    async def set_mode(payload: ModePayload, x_telegram_init_data: str | None = Header(default=None)) -> dict:
        uid = _require_tg_user(x_telegram_init_data)
        resp = await core.handle_set_mode("telegram", uid, payload.mode)
        return {"text": resp.text}

    @api.post("/api/style")
    async def set_style(payload: StylePayload, x_telegram_init_data: str | None = Header(default=None)) -> dict:
        uid = _require_tg_user(x_telegram_init_data)
        resp = await core.handle_set_style("telegram", uid, payload.style)
        return {"text": resp.text}

    @api.post("/api/lang")
    async def set_lang(payload: LangPayload, x_telegram_init_data: str | None = Header(default=None)) -> dict:
        uid = _require_tg_user(x_telegram_init_data)
        resp = await core.handle_set_lang("telegram", uid, payload.lang)
        return {"text": resp.text}

    @api.post("/api/chat")
    async def chat(payload: TextPayload, x_telegram_init_data: str | None = Header(default=None)) -> dict:
        uid = _require_tg_user(x_telegram_init_data)
        resp = await core.handle_chat("telegram", uid, payload.text, is_public=False, channel_scope="dm")
        return {"text": resp.text, "action": resp.action}

    @api.post("/api/burn")
    async def burn(x_telegram_init_data: str | None = Header(default=None)) -> dict:
        uid = _require_tg_user(x_telegram_init_data)
        resp = await core.handle_burn("telegram", uid)
        return {"text": resp.text}

    @api.post("/api/end")
    async def end_session(x_telegram_init_data: str | None = Header(default=None)) -> dict:
        uid = _require_tg_user(x_telegram_init_data)
        resp = await core.handle_end_session("telegram", uid)
        return {"text": resp.text}

    @api.delete("/api/memories/{memory_id}")
    async def delete_memory(memory_id: int, x_telegram_init_data: str | None = Header(default=None)) -> dict:
        uid = _require_tg_user(x_telegram_init_data)
        resp = await core.handle_delete_memory_item("telegram", uid, memory_id)
        return {"text": resp.text}

    @api.post("/api/forget")
    async def forget_all(x_telegram_init_data: str | None = Header(default=None)) -> dict:
        uid = _require_tg_user(x_telegram_init_data)
        resp = await core.handle_forget("telegram", uid)
        return {"text": resp.text}

    @api.post("/api/feedback")
    async def submit_feedback(payload: TextPayload, x_telegram_init_data: str | None = Header(default=None)) -> dict:
        uid = _require_tg_user(x_telegram_init_data)
        resp = await core.handle_feedback("telegram", uid, payload.text)
        if resp.action == "forward_feedback" and settings.telegram_bot_token:
            import httpx
            p = resp.payload
            note = f"📩 MindHarbor 試用回饋 (Mini App)\n• User #{p.get('user_id')} (lang={p.get('lang')})\n• 內容: {p.get('feedback_text')}"
            async with httpx.AsyncClient(timeout=10) as client:
                for aid in [x.strip() for x in settings.admin_telegram_ids.split(",") if x.strip()]:
                    try:
                        await client.post(f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage", json={"chat_id": aid, "text": note})
                    except Exception:
                        pass
        return {"text": resp.text}

    # --- Web UI Live Chat Trial Endpoints ---
    @api.post("/api/web/start")
    async def web_start(payload: WebStartPayload) -> dict:
        code = payload.invite_code.strip().upper()
        sid = payload.session_id.strip()
        if not sid:
            raise HTTPException(status_code=400, detail="Missing session_id")
        if not code:
            raise HTTPException(status_code=400, detail="請先輸入邀請碼。")

        cur = await core.db.conn.execute("SELECT * FROM invite_codes WHERE code = ?", (code,))
        inv = await cur.fetchone()
        if not inv:
            raise HTTPException(status_code=400, detail="呢組邀請碼無效。")

        ok, reason, user = await core.db.redeem_invite("web", sid, code, max_trial_users=settings.max_trial_users)
        if not ok or user is None:
            if reason == "trial_full":
                raise HTTPException(status_code=400, detail=f"試用名額（{settings.max_trial_users}人）已滿。")
            elif reason == "invalid_code":
                raise HTTPException(status_code=400, detail="呢組邀請碼無效。")
            else:
                raise HTTPException(status_code=400, detail="呢組邀請碼已被使用過。")

        await core.db.accept_consent(user.id)
        await core.db.set_memory_mode(user.id, "session")
        effective_lang = payload.lang if payload.lang in ("en", "zh") else user.lang
        if payload.lang in ("en", "zh"):
            await core.db.set_lang(user.id, payload.lang)
        active_style = user.style
        if payload.style:
            clean_style = payload.style.strip().lower()
            if clean_style in STYLE_LABELS:
                await core.db.set_style(user.id, clean_style)
                active_style = clean_style
        greeting = (
            "Hello! I am here listening. Feel free to share whatever is on your mind. (Web trial is in Single Session mode — ending will produce an emotional summary card for you.)"
            if effective_lang == "en"
            else "你好呀，我喺度聽緊。今日有咩事令你覺得辛苦或想傾吓？隨時打字同我講。（網頁版為單次傾訴模式，結束時會為你總結一張專屬情緒小結卡片）。"
        )
        return {"ok": True, "greeting": greeting, "user_id": user.id, "lang": effective_lang, "style": active_style}

    @api.post("/api/web/style")
    async def web_style(payload: WebStylePayload) -> dict:
        sid = payload.session_id.strip()
        style = payload.style.strip().lower()
        if not sid:
            raise HTTPException(status_code=400, detail="Missing session_id")
        if style not in STYLE_LABELS:
            raise HTTPException(status_code=400, detail="Invalid style")
        user = await core.db.get_user_by_platform("web", sid)
        if user is None:
            raise HTTPException(status_code=401, detail="請先驗證邀請碼開始試用。")
        await core.db.set_style(user.id, style)
        return {"ok": True, "style": style}

    @api.post("/api/web/chat")
    async def web_chat(payload: WebChatPayload) -> dict:
        sid = payload.session_id.strip()
        text = payload.text.strip()
        if not sid or not text:
            raise HTTPException(status_code=400, detail="Missing session_id or text")
        user = await core.db.get_user_by_platform("web", sid)
        if user is None:
            raise HTTPException(status_code=401, detail="請先驗證邀請碼開始試用。")
        if user.memory_mode != "session":
            await core.db.set_memory_mode(user.id, "session")
        if payload.style:
            clean_style = payload.style.strip().lower()
            if clean_style in STYLE_LABELS and user.style != clean_style:
                await core.db.set_style(user.id, clean_style)
        if payload.lang in ("en", "zh") and user.lang != payload.lang:
            await core.db.set_lang(user.id, payload.lang)
        resp = await core.handle_chat("web", sid, text, is_public=False, channel_scope="dm")
        return {"text": resp.text}

    @api.post("/api/web/end")
    async def web_end(payload: WebEndPayload) -> dict:
        sid = payload.session_id.strip()
        if not sid:
            raise HTTPException(status_code=400, detail="Missing session_id")
        user = await core.db.get_user_by_platform("web", sid)
        if user is None:
            raise HTTPException(status_code=401, detail="無效對話。")
        resp = await core.handle_end_session("web", sid)
        return {"text": resp.text}

    @api.post("/api/web/feedback")
    async def web_feedback(payload: TextPayload, x_session_id: str | None = Header(default=None)) -> dict:
        sid = (x_session_id or "").strip()
        if not sid:
            sid = "web_guest"
        resp = await core.handle_feedback("web", sid, payload.text)
        if resp.action == "forward_feedback" and settings.telegram_bot_token:
            import httpx
            p = resp.payload or {}
            note = f"📩 MindHarbor 試用回饋 (網頁版)\n• Session: {sid}\n• 內容: {p.get('feedback_text', payload.text)}"
            async with httpx.AsyncClient(timeout=10) as client:
                for aid in [x.strip() for x in settings.admin_telegram_ids.split(",") if x.strip()]:
                    try:
                        await client.post(f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage", json={"chat_id": aid, "text": note})
                    except Exception:
                        pass
        return {"text": resp.text}

    web_dir = Path(__file__).resolve().parent.parent / "web"
    if web_dir.is_dir():
        api.mount("/", StaticFiles(directory=str(web_dir), html=True), name="web")

    return api
