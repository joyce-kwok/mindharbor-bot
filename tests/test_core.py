from __future__ import annotations

import os
import tempfile
import unittest

from urllib.parse import urlencode
import hashlib
import hmac

from app.api import verify_telegram_init_data
from app.config import Settings
from app.core import MindHarborCore
from app.db import Database
from app.grounding import get_grounding_step
from app.llm import LLMResult
from app.memory_buffer import MemoryBufferStore


class FakeLLM:
    def __init__(self, chat_cost: float = 1.0) -> None:
        self.chat_cost = chat_cost
        self.last_style: str | None = None

    async def chat_reply(self, user_message, recent_turns, style, journal_memories, is_public=False, lang="zh"):
        self.last_style = style
        mem_count = len(journal_memories)
        return LLMResult(text=f"reply(public={is_public},mems={mem_count},lang={lang}): {user_message}", cost_usd=self.chat_cost)

    async def summarize_session_card(self, turns, lang="zh"):
        return LLMResult(text=f"summary of {len(turns)} turns", cost_usd=0.05)

    async def extract_journal_entry(self, turns, lang="zh"):
        return "最近工作壓力大", "壓力", 0.05


class MindHarborCoreTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        db_path = os.path.join(self._tmp.name, "test.db")
        self.settings = Settings(db_path=db_path, trial_budget_usd=3.00, daily_soft_limit_usd=5.00)
        self.db = Database(db_path)
        await self.db.connect()
        self.buffers = MemoryBufferStore()
        self.core = MindHarborCore(self.settings, self.db, FakeLLM(), self.buffers)  # type: ignore[arg-type]

    async def asyncTearDown(self) -> None:
        await self.db.close()
        self._tmp.cleanup()

    async def test_invite_and_budget_and_forget_does_not_reset_spent(self) -> None:
        codes = await self.db.create_invite_codes(1)
        code = codes[0]

        # Unregistered user rejected
        r0 = await self.core.handle_chat("telegram", "tg1", "hi")
        self.assertIn("邀請碼", r0.text)

        # Redeem valid invite -> asks for consent
        r1 = await self.core.handle_start("telegram", "tg1", code)
        self.assertEqual(r1.action, "consent")

        # Same code cannot be reused by another account
        r_dup = await self.core.handle_start("telegram", "tg2", code)
        self.assertIn("已經被使用過", r_dup.text)

        await self.core.handle_accept_consent("telegram", "tg1")

        # Switch to journal, chat 3 times ($1.00 each -> hits $3.00 cap)
        await self.core.handle_set_mode("telegram", "tg1", "journal")
        for i in range(3):
            res = await self.core.handle_chat("telegram", "tg1", f"msg {i}")
            self.assertIn("reply(", res.text)

        # 4th message blocked by $3.00 budget
        r_over = await self.core.handle_chat("telegram", "tg1", "msg 4")
        self.assertIn("已經用完", r_over.text)

        # /forget MUST NOT reset spent_usd
        await self.core.handle_forget("telegram", "tg1")
        r_still_over = await self.core.handle_chat("telegram", "tg1", "msg 5")
        self.assertIn("已經用完", r_still_over.text)

    async def test_crisis_short_circuit(self) -> None:
        r = await self.core.handle_chat("discord", "unreg_user", "我好想死，想自殺")
        self.assertIn("2389 2222", r.text)

    async def test_vent_session_journal_and_public_isolation(self) -> None:
        self.core.llm = FakeLLM(chat_cost=0.1)  # type: ignore[assignment]
        codes = await self.db.create_invite_codes(1)
        await self.core.handle_start("discord", "dc1", codes[0])
        await self.core.handle_accept_consent("discord", "dc1")

        # Vent + burn leaves zero DB memory
        await self.core.handle_set_mode("discord", "dc1", "vent")
        await self.core.handle_chat("discord", "dc1", "secret vent")
        await self.core.handle_burn("discord", "dc1")
        self.assertEqual(self.buffers.get_turns("discord", "dc1", "dm"), [])

        # Session produces summary card then clears buffer
        await self.core.handle_set_mode("discord", "dc1", "session")
        await self.core.handle_chat("discord", "dc1", "session msg")
        r_end = await self.core.handle_end_session("discord", "dc1")
        self.assertIn("單次情緒小結卡片", r_end.text)
        self.assertEqual(self.buffers.get_turns("discord", "dc1", "dm"), [])

        # Journal saves summary, and public channel NEVER sees it
        await self.core.handle_set_mode("discord", "dc1", "journal")
        await self.core.handle_chat("discord", "dc1", "work stress")
        await self.core.handle_end_session("discord", "dc1")

        r_dm = await self.core.handle_chat("discord", "dc1", "hello dm", is_public=False)
        self.assertIn("mems=1", r_dm.text)

        r_pub = await self.core.handle_chat("discord", "dc1", "hello channel", is_public=True, channel_scope="dc_chan_99")
        self.assertIn("public=True,mems=0", r_pub.text)

    async def test_cross_platform_link_and_grounding(self) -> None:
        codes = await self.db.create_invite_codes(1)
        await self.core.handle_start("telegram", "tg_a", codes[0])
        await self.core.handle_accept_consent("telegram", "tg_a")
        await self.db.add_journal_memory((await self.db.get_user_by_platform("telegram", "tg_a")).id, "test mem", "開心")

        r_link = await self.core.handle_link("telegram", "tg_a")
        link_code = r_link.text.split("/link ")[1].split("\n")[0].strip().strip("`")

        r_redeem = await self.core.handle_link("discord", "dc_a", link_code)
        self.assertIn("綁定成功", r_redeem.text)

        dc_user = await self.db.get_user_by_platform("discord", "dc_a")
        mems = await self.db.list_journal_memories(dc_user.id)
        self.assertEqual(len(mems), 1)

        text, is_last = get_grounding_step("breath", 3)
        self.assertTrue(is_last)
        self.assertIn("呼氣 8 秒", text)

    def test_telegram_init_data_verification(self) -> None:
        token = "123456:ABC-DEF"
        params = {"auth_date": "1700000000", "query_id": "AAHdF6IQAAAAAN0XohDhrOrc", "user": '{"id":987654321,"first_name":"Hina"}'}
        data_check = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
        secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
        sig = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
        init_data = urlencode({**params, "hash": sig})

        self.assertEqual(verify_telegram_init_data(init_data, token), "987654321")
        self.assertIsNone(verify_telegram_init_data(init_data, "wrong-token"))

    async def test_admin_unlimited_and_max_trial_users_cap(self) -> None:
        self.core.settings = Settings(
            db_path=self.settings.db_path,
            trial_budget_usd=2.00,
            daily_soft_limit_usd=0.25,
            max_trial_users=1,
            admin_telegram_ids="999999",
        )
        # Admin can start without invite code and spend > $2.00
        r_admin = await self.core.handle_start("telegram", "999999")
        self.assertEqual(r_admin.action, "consent")
        await self.core.handle_accept_consent("telegram", "999999")
        for i in range(4):
            res = await self.core.handle_chat("telegram", "999999", f"admin msg {i}")
            self.assertIn("reply(", res.text)
        r_usage = await self.core.handle_usage("telegram", "999999")
        self.assertIn("無上限", r_usage.text)

        # Non-admin users capped at max_trial_users=1
        codes = await self.db.create_invite_codes(2)
        r1 = await self.core.handle_start("telegram", "111", codes[0])
        self.assertEqual(r1.action, "consent")
        r2 = await self.core.handle_start("telegram", "222", codes[1])
        self.assertIn("已滿", r2.text)

    async def test_trial_30_day_expiry(self) -> None:
        codes = await self.db.create_invite_codes(1)
        await self.core.handle_start("telegram", "exp_u", codes[0])
        await self.core.handle_accept_consent("telegram", "exp_u")
        # Backdate created_at by 31 days
        await self.db.conn.execute(
            "UPDATE users SET created_at = '2020-01-01T00:00:00+08:00' WHERE id = (SELECT user_id FROM platform_accounts WHERE platform_user_id = 'exp_u')"
        )
        await self.db.conn.commit()
        r = await self.core.handle_chat("telegram", "exp_u", "hello")
        self.assertIn("試用期已經結束", r.text)

    async def test_english_language_switch(self) -> None:
        codes = await self.db.create_invite_codes(1)
        await self.core.handle_start("telegram", "en_u", codes[0])
        await self.core.handle_set_lang("telegram", "en_u", "en")
        r_consent = await self.core.handle_accept_consent("telegram", "en_u")
        self.assertIn("Confirmed!", r_consent.text)

        text_en, _ = get_grounding_step("breath", 1, lang="en")
        self.assertIn("Inhale slowly", text_en)

        r_crisis = await self.core.handle_chat("telegram", "en_u", "I want to kill myself")
        self.assertIn("2896 0000", r_crisis.text)

    async def test_web_style_switching(self) -> None:
        self.core.llm = FakeLLM(chat_cost=0.1)  # type: ignore[assignment]
        codes = await self.db.create_invite_codes(1)
        ok, _reason, user = await self.db.redeem_invite("web", "web_sess_1", codes[0], max_trial_users=20)
        self.assertTrue(ok)
        assert user is not None
        await self.db.accept_consent(user.id)
        await self.db.set_memory_mode(user.id, "session")

        await self.core.handle_chat("web", "web_sess_1", "msg 1")
        self.assertEqual(self.core.llm.last_style, "listener")

        await self.db.set_style(user.id, "socratic")
        await self.core.handle_chat("web", "web_sess_1", "msg 2")
        self.assertEqual(self.core.llm.last_style, "socratic")

        await self.db.set_style(user.id, "action")
        await self.core.handle_chat("web", "web_sess_1", "msg 3")
        self.assertEqual(self.core.llm.last_style, "action")

