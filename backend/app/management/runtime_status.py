from __future__ import annotations

from typing import Any

from ...core.control_protocol import build_memory_event_view, with_session_state


class RuntimeStatusService:
    def __init__(self, sessions: Any, memory: Any) -> None:
        self.sessions = sessions
        self.memory = memory

    def list_sessions(self) -> list[dict[str, Any]]:
        return [with_session_state(item) for item in self.sessions.list_sessions()]

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        session = self.sessions.get_session(session_id)
        return with_session_state(session) if session else None

    def memory_status(self) -> dict[str, Any]:
        return self.memory.status()

    def recent_memory_events(self, limit: int = 50) -> list[dict[str, Any]]:
        return [build_memory_event_view(item) for item in self.memory.recent_events(limit)]

    def trace_memory(
        self,
        *,
        query: str,
        session_id: str | None = None,
        external_id: str | None = None,
        limit: int = 8,
    ) -> dict[str, Any]:
        resolved_external_id = external_id
        if session_id and not resolved_external_id:
            session = self.sessions.get_session(session_id)
            if session:
                resolved_external_id = str(session.get("userId") or session.get("id") or "").strip() or None
        return self.memory.trace(query=query, external_id=resolved_external_id, session_id=session_id, limit=limit)
