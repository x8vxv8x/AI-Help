from __future__ import annotations

from pathlib import Path
from typing import Any

from ..shared import now_iso
from .base import JsonRepository


class SessionRepository(JsonRepository):
    def __init__(self, directory: Path, lock=None) -> None:
        super().__init__(directory, lock)

    def get(self, session_id: str) -> dict[str, Any] | None:
        return self.read(session_id)

    def upsert(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = now_iso()
        session_id = payload["id"]
        current = self.get(session_id)
        if current:
            current.update({key: value for key, value in payload.items() if key != "messages"})
            if payload.get("messages"):
                current["messages"] = payload["messages"]
            current["updatedAt"] = now
            return self.write(session_id, current)

        session = {
            "id": session_id,
            "platform": payload.get("platform", "unknown"),
            "userId": payload.get("userId", ""),
            "chatType": payload.get("chatType", "private"),
            "providerId": payload.get("providerId", "deepseek"),
            "title": payload.get("title", ""),
            "messages": payload.get("messages", []),
            "metadata": payload.get("metadata", {}),
            "createdAt": now,
            "updatedAt": now,
        }
        return self.write(session_id, session)

    def append_message(self, session_id: str, message: dict[str, Any]) -> dict[str, Any]:
        session = self.get(session_id)
        if not session:
            raise KeyError(f"Session not found: {session_id}")
        session.setdefault("messages", []).append(message)
        session["updatedAt"] = now_iso()
        return self.write(session_id, session)

    def list(self) -> list[dict[str, Any]]:
        return self.list_all()
