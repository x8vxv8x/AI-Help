from __future__ import annotations

from pathlib import Path
from typing import Any

from ..repositories.base import JsonRepository
from ..shared import make_id, now_iso


class SessionConversationStore:
    def __init__(self, sessions: Any) -> None:
        self.sessions = sessions

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        return self.sessions.get(session_id)

    def recent_messages(self, session_id: str, limit: int) -> list[dict[str, Any]]:
        session = self.get_session(session_id) or {}
        messages = session.get("messages", [])
        if not isinstance(messages, list):
            return []
        return [
            item
            for item in messages[-limit:]
            if isinstance(item, dict) and item.get("role") in {"user", "assistant"}
        ]


class WorkingMemoryRepository(JsonRepository):
    def __init__(self, directory: Path, lock=None) -> None:
        super().__init__(directory, lock)

    def get(self, session_id: str) -> dict[str, Any] | None:
        return self.read(session_id)

    def upsert(self, payload: dict[str, Any]) -> dict[str, Any]:
        session_id = str(payload["id"])
        current = self.get(session_id) or {}
        value = {
            **current,
            **payload,
            "id": session_id,
            "updatedAt": now_iso(),
        }
        if "createdAt" not in value:
            value["createdAt"] = value["updatedAt"]
        return self.write(session_id, value)


class MemoryEventRepository(JsonRepository):
    def __init__(self, directory: Path, lock=None) -> None:
        super().__init__(directory, lock)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        event_id = str(payload.get("id") or make_id("memory", "event"))
        value = {
            "id": event_id,
            "createdAt": now_iso(),
            **payload,
        }
        return self.write(event_id, value)

    def list_recent(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.list_all()[:limit]
