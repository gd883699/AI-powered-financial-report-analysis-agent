import json
import threading
from typing import Any, Protocol

from pydantic import BaseModel, Field

from learning_agent.agent.state import AgentState
from learning_agent.config import Settings


class MemoryMessage(BaseModel):
    role: str
    content: str


class SessionSnapshot(BaseModel):
    chat_history: list[MemoryMessage] = Field(default_factory=list)
    intermediate_reasoning_summary: str = ""


class SessionMemory(Protocol):
    def load(self, session_id: str) -> SessionSnapshot: ...

    def append_turn(
        self,
        session_id: str,
        *,
        user_message: str,
        assistant_message: str,
        intermediate_reasoning_summary: str,
    ) -> None: ...

    def close(self) -> None: ...


class DisabledSessionMemory:
    def load(self, session_id: str) -> SessionSnapshot:
        return SessionSnapshot()

    def append_turn(
        self,
        session_id: str,
        *,
        user_message: str,
        assistant_message: str,
        intermediate_reasoning_summary: str,
    ) -> None:
        return None

    def close(self) -> None:
        return None


class InMemorySessionMemory:
    def __init__(self) -> None:
        self._sessions: dict[str, SessionSnapshot] = {}
        self._lock = threading.Lock()

    def load(self, session_id: str) -> SessionSnapshot:
        with self._lock:
            snapshot = self._sessions.get(session_id)
            if snapshot is None:
                return SessionSnapshot()
            return snapshot.model_copy(deep=True)

    def append_turn(
        self,
        session_id: str,
        *,
        user_message: str,
        assistant_message: str,
        intermediate_reasoning_summary: str,
    ) -> None:
        with self._lock:
            snapshot = self._sessions.get(session_id, SessionSnapshot())
            history = [
                *snapshot.chat_history,
                MemoryMessage(role="user", content=user_message),
                MemoryMessage(role="assistant", content=assistant_message),
            ]
            self._sessions[session_id] = SessionSnapshot(
                chat_history=history,
                intermediate_reasoning_summary=intermediate_reasoning_summary,
            )

    def close(self) -> None:
        return None


class RedisSessionMemory:
    def __init__(self, client: Any, key_prefix: str = "agent") -> None:
        self._client = client
        self._key_prefix = key_prefix

    @classmethod
    def from_settings(cls, settings: Settings) -> "RedisSessionMemory":
        from redis import Redis

        return cls(
            Redis.from_url(settings.redis_url, decode_responses=True),
            key_prefix=settings.session_memory_key_prefix,
        )

    def load(self, session_id: str) -> SessionSnapshot:
        raw = self._client.get(self._key(session_id))
        if raw is None:
            return SessionSnapshot()
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8")
        return SessionSnapshot.model_validate_json(raw)

    def append_turn(
        self,
        session_id: str,
        *,
        user_message: str,
        assistant_message: str,
        intermediate_reasoning_summary: str,
    ) -> None:
        snapshot = self.load(session_id)
        updated = SessionSnapshot(
            chat_history=[
                *snapshot.chat_history,
                MemoryMessage(role="user", content=user_message),
                MemoryMessage(role="assistant", content=assistant_message),
            ],
            intermediate_reasoning_summary=intermediate_reasoning_summary,
        )
        self._client.set(
            self._key(session_id),
            json.dumps(updated.model_dump(), ensure_ascii=False, separators=(",", ":")),
        )

    def close(self) -> None:
        close = getattr(self._client, "close", None)
        if callable(close):
            close()

    def _key(self, session_id: str) -> str:
        return f"{self._key_prefix}:session:{session_id}"


def build_session_memory(settings: Settings) -> SessionMemory:
    if settings.session_memory_mode == "disabled":
        return DisabledSessionMemory()
    if settings.session_memory_mode == "redis":
        return RedisSessionMemory.from_settings(settings)
    return InMemorySessionMemory()


def build_memory_context(snapshot: SessionSnapshot) -> str:
    parts: list[str] = []
    if snapshot.chat_history:
        lines = []
        for message in snapshot.chat_history:
            label = "用户" if message.role == "user" else "助手"
            lines.append(f"{label}：{message.content}")
        parts.append("历史会话上下文：\n" + "\n".join(lines))
    if snapshot.intermediate_reasoning_summary:
        parts.append("上一轮推理摘要：\n" + snapshot.intermediate_reasoning_summary)
    return "\n\n".join(parts)


def build_intermediate_reasoning_summary(state: AgentState) -> str:
    stages = " -> ".join(state.get("stage_trace", [])) or "none"
    tools = ", ".join(state.get("tools_used", [])) or "none"
    verification = state.get("verification_status", "not_required")
    unsupported_claims = state.get("unsupported_claims", [])
    summary = f"stages: {stages}; tools: {tools}; verification: {verification}"
    if unsupported_claims:
        summary += f"; unsupported_claims: {len(unsupported_claims)}"
    return summary
