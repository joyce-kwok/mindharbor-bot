from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
import uvicorn

from app.adapters.discord_bot import MindHarborDiscordClient
from app.adapters.telegram_bot import build_telegram_app
from app.api import create_api
from app.config import Settings
from app.core import MindHarborCore
from app.db import Database
from app.llm import VertexLLM
from app.memory_buffer import MemoryBufferStore


logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("mindharbor")
HK_TZ = ZoneInfo("Asia/Hong_Kong")


async def run() -> None:
    settings = Settings()
    db = Database(settings.db_path)
    await db.connect()

    llm = VertexLLM(settings)
    buffers = MemoryBufferStore()
    core = MindHarborCore(settings, db, llm, buffers)

    tg_app = build_telegram_app(settings.telegram_bot_token, core, settings.miniapp_url) if settings.telegram_bot_token else None
    dc_client = MindHarborDiscordClient(core) if settings.discord_bot_token else None
    fastapi_app = create_api(settings, core)
    api_port = int(os.getenv("PORT") or settings.api_port)
    uvi_server = uvicorn.Server(
        uvicorn.Config(fastapi_app, host=settings.api_host, port=api_port, log_level="info")
    )

    async def dispatch_checkins() -> None:
        hour = datetime.now(HK_TZ).hour
        targets = await db.get_checkin_targets(hour)
        for user_id, platform, platform_uid in targets:
            try:
                user = await db.get_user_by_platform(platform, platform_uid)
                if user is None:
                    continue
                if not settings.is_admin(platform, platform_uid):
                    if core.is_trial_expired(user) or user.spent_usd >= settings.trial_budget_usd:
                        continue
                memories = await db.list_journal_memories(user_id, limit=3)
                res = await llm.generate_checkin_message(memories, lang=user.lang)
                await db.record_usage(user_id, res.cost_usd)
                if platform == "telegram" and tg_app is not None:
                    await tg_app.bot.send_message(chat_id=int(platform_uid), text=res.text)
                elif platform == "discord" and dc_client is not None and dc_client.is_ready():
                    user = await dc_client.fetch_user(int(platform_uid))
                    await user.send(res.text)
            except Exception as exc:
                logger.warning("Check-in failed for %s:%s -> %s", platform, platform_uid, exc)

    scheduler = AsyncIOScheduler(timezone=HK_TZ)
    scheduler.add_job(core.flush_idle_buffers, "interval", minutes=5)
    scheduler.add_job(dispatch_checkins, "cron", minute=0)
    scheduler.start()

    tasks: list[asyncio.Task] = [asyncio.create_task(uvi_server.serve())]
    logger.info("FastAPI Mini App API starting on %s:%s", settings.api_host, settings.api_port)
    if tg_app is not None:
        await tg_app.initialize()
        await tg_app.start()
        if tg_app.updater:
            await tg_app.updater.start_polling()
        logger.info("Telegram bot started.")

    if dc_client is not None:
        tasks.append(asyncio.create_task(dc_client.start(settings.discord_bot_token)))
        logger.info("Discord bot starting.")

    try:
        if tasks:
            await asyncio.gather(*tasks)
        else:
            await asyncio.Event().wait()
    finally:
        uvi_server.should_exit = True
        scheduler.shutdown(wait=False)
        if tg_app is not None:
            if tg_app.updater:
                await tg_app.updater.stop()
            await tg_app.stop()
            await tg_app.shutdown()
        if dc_client is not None and not dc_client.is_closed():
            await dc_client.close()
        await db.close()


if __name__ == "__main__":
    asyncio.run(run())
