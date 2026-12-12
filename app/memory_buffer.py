from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


HK_TZ = ZoneInfo("Asia/Hong_Kong")


@dataclass
class Turn:
    role: str  # "user" | "assistant"
    text: str


@dataclass
class SessionBuffer:
    user_id: str
    mode: str
    turns: list[Turn] = field(default_factory=list)
    last_active: datetime = field(default_factory=lambda: datetime.now(HK_TZ))


class MemoryBufferStore:
    """Ephemeral in-memory buffer for recent 10-15 turns. Never persisted as raw text."""

    def __init__(self, max_turns: int = 14) -> None:
        self.max_turns = max_turns
        self._sessions: dict[str, SessionBuffer] = {}

    def _key(self, platform: str, platform_user_id: str, channel_scope: str = "dm") -> str:
        return f"{platform}:{platform_user_id}:{channel_scope}"

    def append_turn(
        self,
        platform: str,
        platform_user_id: str,
        user_id: str,
        mode: str,
        role: str,
        text: str,
        channel_scope: str = "dm",
    ) -> None:
        k = self._key(platform, platform_user_id, channel_scope)
        buf = self._sessions.get(k)
        if buf is None:
            buf = SessionBuffer(user_id=user_id, mode=mode)
            self._sessions[k] = buf
        buf.mode = mode
        buf.last_active = datetime.now(HK_TZ)
        buf.turns.append(Turn(role=role, text=text))
        if len(buf.turns) > self.max_turns * 2:
            buf.turns = buf.turns[-(self.max_turns * 2) :]

    def get_turns(self, platform: str, platform_user_id: str, channel_scope: str = "dm") -> list[Turn]:
        buf = self._sessions.get(self._key(platform, platform_user_id, channel_scope))
        return list(buf.turns) if buf else []

    def pop_session(self, platform: str, platform_user_id: str, channel_scope: str = "dm") -> SessionBuffer | None:
        return self._sessions.pop(self._key(platform, platform_user_id, channel_scope), None)

    def pop_idle_sessions(self, idle_minutes: int) -> list[tuple[str, SessionBuffer]]:
        cutoff = datetime.now(HK_TZ) - timedelta(minutes=idle_minutes)
        idle_keys = [k for k, buf in self._sessions.items() if buf.last_active < cutoff]
        return [(k, self._sessions.pop(k)) for k in idle_keys]
