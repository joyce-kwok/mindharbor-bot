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

from app.config import Settings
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

    web_dir = Path(__file__).resolve().parent.parent / "web"
    if web_dir.is_dir():
        api.mount("/", StaticFiles(directory=str(web_dir), html=True), name="web")

    return api
