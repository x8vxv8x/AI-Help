from __future__ import annotations

from typing import Any


class MemoryFacade:
    def __init__(self, bridge: Any, compressor: Any | None = None) -> None:
        self.bridge = bridge
        self.compressor = compressor

    def build_context(self, session: dict[str, Any], latest_user_message: str, persona: str | None = None) -> dict[str, Any]:
        context = self.bridge.build_context(session, latest_user_message)
        if self.compressor:
            return self.compressor.compress_context(context)
        return context

    def record_user_message(self, session: dict[str, Any], message: str) -> None:
        self.bridge.on_user_message(session, message)

    def record_route(self, session: dict[str, Any], route: dict[str, Any], context: dict[str, Any]) -> None:
        self.bridge.on_route_decided(session, route, context)

    def record_tool_result(self, session: dict[str, Any], tool_id: str, result: dict[str, Any], context: dict[str, Any]) -> None:
        self.bridge.on_tool_result(session, tool_id, result, context)

    def record_reply(self, session: dict[str, Any], reply_text: str, details: dict[str, Any] | None = None) -> None:
        self.bridge.on_assistant_reply(session, reply_text, details)

    def issue_state(self, session: dict[str, Any]) -> dict[str, Any]:
        return self.bridge.issue_state(session)

    def record_issue(
        self,
        session: dict[str, Any],
        *,
        issue_type: str,
        fingerprint: str,
        intel_id: str | None,
        missing_skills: list[str] | None = None,
    ) -> None:
        self.bridge.record_issue(
            session,
            issue_type=issue_type,
            fingerprint=fingerprint,
            intel_id=intel_id,
            missing_skills=missing_skills,
        )

    def status(self) -> dict[str, Any]:
        return self.bridge.status()

    def recent_events(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.bridge.recent_events(limit)

    def explicit_recall(self, session: dict[str, Any], query: str, limit: int | None = None) -> dict[str, Any]:
        return self.bridge.explicit_recall(session, query, limit)

    def explicit_write(self, session: dict[str, Any], item: dict[str, Any], *, source: str = "scene_memory_write") -> dict[str, Any]:
        return self.bridge.explicit_write(session, item, source=source)

    def maybe_fallback_write(self, session: dict[str, Any], message: str) -> dict[str, Any] | None:
        return self.bridge.maybe_fallback_write(session, message)

    def trace(self, *, query: str = "", external_id: str | None = None, session_id: str | None = None, limit: int = 8) -> dict[str, Any]:
        return self.bridge.trace(query=query, external_id=external_id, session_id=session_id, limit=limit)

    def force_compact(self, session: dict[str, Any]) -> dict[str, Any]:
        return self.bridge.force_compact(session)
