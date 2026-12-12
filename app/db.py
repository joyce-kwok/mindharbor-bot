from __future__ import annotations

import os
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import aiosqlite


HK_TZ = ZoneInfo("Asia/Hong_Kong")


@dataclass
class UserRecord:
    id: str
    consent_accepted: bool
    memory_mode: str
    style: str
    spent_usd: float
    daily_spent_usd: float
    daily_spent_date: str
    checkin_enabled: bool
    checkin_hour: int
    lang: str = "zh"
    created_at: str = ""


@dataclass
class MemoryItem:
    id: int
    summary: str
    emotion_tag: str
    created_at: str


class Database:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
        self._conn = await aiosqlite.connect(self.db_path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA journal_mode=WAL;")
        await self._conn.execute("PRAGMA foreign_keys=ON;")
        await self._init_schema()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database not connected")
        return self._conn

    async def _init_schema(self) -> None:
        await self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                consent_accepted INTEGER NOT NULL DEFAULT 0,
                memory_mode TEXT NOT NULL DEFAULT 'session',
                style TEXT NOT NULL DEFAULT 'listener',
                spent_usd REAL NOT NULL DEFAULT 0.0,
                daily_spent_usd REAL NOT NULL DEFAULT 0.0,
                daily_spent_date TEXT NOT NULL DEFAULT '',
                checkin_enabled INTEGER NOT NULL DEFAULT 0,
                checkin_hour INTEGER NOT NULL DEFAULT 21,
                lang TEXT NOT NULL DEFAULT 'zh',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS platform_accounts (
                platform TEXT NOT NULL,
                platform_user_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (platform, platform_user_id),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS invite_codes (
                code TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                redeemed_by_user_id TEXT,
                redeemed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS link_codes (
                code TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS journal_memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                summary TEXT NOT NULL,
                emotion_tag TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """
        )
        await self.conn.commit()
        try:
            await self.conn.execute("ALTER TABLE users ADD COLUMN lang TEXT NOT NULL DEFAULT 'zh'")
            await self.conn.commit()
        except Exception:
            pass

    def _now_iso(self) -> str:
        return datetime.now(HK_TZ).isoformat()

    def _today_str(self) -> str:
        return datetime.now(HK_TZ).strftime("%Y-%m-%d")

    async def create_invite_codes(self, count: int = 10) -> list[str]:
        codes: list[str] = []
        now = self._now_iso()
        for _ in range(count):
            code = "MH-" + secrets.token_hex(3).upper()
            await self.conn.execute(
                "INSERT INTO invite_codes (code, created_at) VALUES (?, ?)",
                (code, now),
            )
            codes.append(code)
        await self.conn.commit()
        return codes

    async def get_user_by_id(self, user_id: str) -> UserRecord | None:
        cur = await self.conn.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        row = await cur.fetchone()
        return self._row_to_user(row) if row else None

    async def get_user_by_platform(self, platform: str, platform_user_id: str) -> UserRecord | None:
        cur = await self.conn.execute(
            """
            SELECT u.* FROM users u
            JOIN platform_accounts pa ON pa.user_id = u.id
            WHERE pa.platform = ? AND pa.platform_user_id = ?
            """,
            (platform, str(platform_user_id)),
        )
        row = await cur.fetchone()
        return self._row_to_user(row) if row else None

    def _row_to_user(self, row: aiosqlite.Row) -> UserRecord:
        today = self._today_str()
        daily_spent = float(row["daily_spent_usd"]) if row["daily_spent_date"] == today else 0.0
        return UserRecord(
            id=row["id"],
            consent_accepted=bool(row["consent_accepted"]),
            memory_mode=row["memory_mode"],
            style=row["style"],
            spent_usd=float(row["spent_usd"]),
            daily_spent_usd=daily_spent,
            daily_spent_date=row["daily_spent_date"],
            checkin_enabled=bool(row["checkin_enabled"]),
            checkin_hour=int(row["checkin_hour"]),
            lang=str(row["lang"]) if "lang" in row.keys() and row["lang"] else "zh",
            created_at=str(row["created_at"]),
        )

    async def ensure_admin_user(self, platform: str, platform_user_id: str) -> UserRecord:
        existing = await self.get_user_by_platform(platform, platform_user_id)
        if existing is not None:
            return existing
        user_id = str(uuid.uuid4())
        now = self._now_iso()
        today = self._today_str()
        await self.conn.execute(
            "INSERT INTO users (id, daily_spent_date, created_at) VALUES (?, ?, ?)",
            (user_id, today, now),
        )
        await self.conn.execute(
            "INSERT INTO platform_accounts (platform, platform_user_id, user_id, created_at) VALUES (?, ?, ?, ?)",
            (platform, str(platform_user_id), user_id, now),
        )
        await self.conn.commit()
        user = await self.get_user_by_platform(platform, platform_user_id)
        assert user is not None
        return user

    async def redeem_invite(
        self, platform: str, platform_user_id: str, code: str, max_trial_users: int = 20
    ) -> tuple[bool, str, UserRecord | None]:
        clean_code = code.strip().upper()
        if not clean_code:
            return False, "invalid_code", None

        cur = await self.conn.execute("SELECT * FROM invite_codes WHERE code = ?", (clean_code,))
        inv = await cur.fetchone()
        if not inv:
            return False, "invalid_code", None

        existing = await self.get_user_by_platform(platform, platform_user_id)
        if existing is not None:
            if inv["redeemed_by_user_id"] == existing.id:
                return True, "already_registered", existing
            # If already registered under another account/code, re-verify or relink
            if inv["redeemed_by_user_id"] is not None:
                linked_user = await self.get_user_by_id(inv["redeemed_by_user_id"])
                if linked_user:
                    return True, "linked", linked_user

        cur_cnt = await self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM invite_codes WHERE redeemed_by_user_id IS NOT NULL"
        )
        cnt_row = await cur_cnt.fetchone()
        if cnt_row and int(cnt_row["cnt"]) >= max_trial_users:
            return False, "trial_full", None

        if inv["redeemed_by_user_id"] is not None:
            existing_user_id = str(inv["redeemed_by_user_id"])
            cur_acc = await self.conn.execute(
                "SELECT * FROM platform_accounts WHERE platform = ? AND user_id = ?",
                (platform, existing_user_id),
            )
            acc_row = await cur_acc.fetchone()
            if platform == "web" or not acc_row:
                now = self._now_iso()
                await self.conn.execute(
                    "INSERT OR REPLACE INTO platform_accounts (platform, platform_user_id, user_id, created_at) VALUES (?, ?, ?, ?)",
                    (platform, str(platform_user_id), existing_user_id, now),
                )
                await self.conn.commit()
                user = await self.get_user_by_platform(platform, platform_user_id)
                return True, "linked", user
            return False, "already_used", None

        user_id = str(uuid.uuid4())
        now = self._now_iso()
        today = self._today_str()

        await self.conn.execute(
            "INSERT INTO users (id, daily_spent_date, created_at) VALUES (?, ?, ?)",
            (user_id, today, now),
        )
        await self.conn.execute(
            "INSERT OR REPLACE INTO platform_accounts (platform, platform_user_id, user_id, created_at) VALUES (?, ?, ?, ?)",
            (platform, str(platform_user_id), user_id, now),
        )
        await self.conn.execute(
            "UPDATE invite_codes SET redeemed_by_user_id = ?, redeemed_at = ? WHERE code = ?",
            (user_id, now, clean_code),
        )
        await self.conn.commit()
        user = await self.get_user_by_platform(platform, platform_user_id)
        return True, "redeemed", user

    async def accept_consent(self, user_id: str) -> None:
        await self.conn.execute("UPDATE users SET consent_accepted = 1 WHERE id = ?", (user_id,))
        await self.conn.commit()

    async def set_memory_mode(self, user_id: str, mode: str) -> None:
        await self.conn.execute("UPDATE users SET memory_mode = ? WHERE id = ?", (mode, user_id))
        await self.conn.commit()

    async def set_style(self, user_id: str, style: str) -> None:
        await self.conn.execute("UPDATE users SET style = ? WHERE id = ?", (style, user_id))
        await self.conn.commit()

    async def set_lang(self, user_id: str, lang: str) -> None:
        await self.conn.execute("UPDATE users SET lang = ? WHERE id = ?", (lang, user_id))
        await self.conn.commit()

    async def set_checkin(self, user_id: str, enabled: bool, hour: int | None = None) -> None:
        if hour is not None:
            await self.conn.execute(
                "UPDATE users SET checkin_enabled = ?, checkin_hour = ? WHERE id = ?",
                (1 if enabled else 0, hour, user_id),
            )
        else:
            await self.conn.execute(
                "UPDATE users SET checkin_enabled = ? WHERE id = ?",
                (1 if enabled else 0, user_id),
            )
        await self.conn.commit()

    async def record_usage(self, user_id: str, cost_usd: float) -> None:
        today = self._today_str()
        cur = await self.conn.execute(
            "SELECT spent_usd, daily_spent_usd, daily_spent_date FROM users WHERE id = ?",
            (user_id,),
        )
        row = await cur.fetchone()
        if not row:
            return
        new_total = float(row["spent_usd"]) + cost_usd
        if row["daily_spent_date"] == today:
            new_daily = float(row["daily_spent_usd"]) + cost_usd
        else:
            new_daily = cost_usd
        await self.conn.execute(
            "UPDATE users SET spent_usd = ?, daily_spent_usd = ?, daily_spent_date = ? WHERE id = ?",
            (new_total, new_daily, today, user_id),
        )
        await self.conn.commit()

    async def add_journal_memory(self, user_id: str, summary: str, emotion_tag: str = "") -> None:
        await self.conn.execute(
            "INSERT INTO journal_memories (user_id, summary, emotion_tag, created_at) VALUES (?, ?, ?, ?)",
            (user_id, summary.strip(), emotion_tag.strip(), self._now_iso()),
        )
        await self.conn.commit()

    async def list_journal_memories(self, user_id: str, limit: int = 12) -> list[MemoryItem]:
        cur = await self.conn.execute(
            "SELECT id, summary, emotion_tag, created_at FROM journal_memories WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        )
        rows = await cur.fetchall()
        return [
            MemoryItem(
                id=int(r["id"]),
                summary=r["summary"],
                emotion_tag=r["emotion_tag"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    async def delete_journal_memory(self, user_id: str, memory_id: int) -> bool:
        cur = await self.conn.execute(
            "DELETE FROM journal_memories WHERE id = ? AND user_id = ?",
            (memory_id, user_id),
        )
        await self.conn.commit()
        return cur.rowcount > 0

    async def forget_all_memories(self, user_id: str) -> int:
        # IMPORTANT: Never resets spent_usd or invite_codes!
        cur = await self.conn.execute("DELETE FROM journal_memories WHERE user_id = ?", (user_id,))
        await self.conn.commit()
        return cur.rowcount

    async def create_link_code(self, user_id: str) -> str:
        code = str(secrets.randbelow(900000) + 100000)
        expires = (datetime.now(HK_TZ) + timedelta(minutes=10)).isoformat()
        await self.conn.execute(
            "INSERT OR REPLACE INTO link_codes (code, user_id, expires_at) VALUES (?, ?, ?)",
            (code, user_id, expires),
        )
        await self.conn.commit()
        return code

    async def redeem_link_code(self, platform: str, platform_user_id: str, code: str) -> tuple[bool, str]:
        cur = await self.conn.execute("SELECT user_id, expires_at FROM link_codes WHERE code = ?", (code.strip(),))
        row = await cur.fetchone()
        if not row:
            return False, "invalid_link_code"
        if datetime.fromisoformat(row["expires_at"]) < datetime.now(HK_TZ):
            await self.conn.execute("DELETE FROM link_codes WHERE code = ?", (code.strip(),))
            await self.conn.commit()
            return False, "expired_link_code"

        target_user_id = row["user_id"]
        existing = await self.get_user_by_platform(platform, platform_user_id)
        now = self._now_iso()

        if existing is not None:
            if existing.id == target_user_id:
                return True, "already_linked"
            # Merge spent_usd so linking cannot be used to bypass the $3 cap
            await self.conn.execute(
                "UPDATE users SET spent_usd = spent_usd + ? WHERE id = ?",
                (existing.spent_usd, target_user_id),
            )
            await self.conn.execute(
                "UPDATE journal_memories SET user_id = ? WHERE user_id = ?",
                (target_user_id, existing.id),
            )
            await self.conn.execute(
                "UPDATE platform_accounts SET user_id = ? WHERE platform = ? AND platform_user_id = ?",
                (target_user_id, platform, str(platform_user_id)),
            )
        else:
            await self.conn.execute(
                "INSERT INTO platform_accounts (platform, platform_user_id, user_id, created_at) VALUES (?, ?, ?, ?)",
                (platform, str(platform_user_id), target_user_id, now),
            )

        await self.conn.execute("DELETE FROM link_codes WHERE code = ?", (code.strip(),))
        await self.conn.commit()
        return True, "linked"

    async def get_checkin_targets(self, hour: int) -> list[tuple[str, str, str]]:
        """Return (user_id, platform, platform_user_id) for users due for check-in at `hour`."""
        cur = await self.conn.execute(
            """
            SELECT u.id AS user_id, pa.platform, pa.platform_user_id
            FROM users u
            JOIN platform_accounts pa ON pa.user_id = u.id
            WHERE u.checkin_enabled = 1 AND u.consent_accepted = 1 AND u.checkin_hour = ?
            """,
            (hour,),
        )
        rows = await cur.fetchall()
        return [(r["user_id"], r["platform"], r["platform_user_id"]) for r in rows]
