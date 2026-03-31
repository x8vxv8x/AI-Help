from __future__ import annotations

from typing import Any


def _clip(value: Any, limit: int = 240) -> str:
    text = str(value or "").strip()
    if len(text) <= limit:
        return text
    return f"{text[: limit - 3]}..."


class MemoryTraceService:
    def __init__(self, repository: Any) -> None:
        self.repository = repository

    def record(self, event_type: str, session_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.repository.create(
            {
                "type": event_type,
                "sessionId": session_id,
                "payload": payload,
            }
        )

    def on_user_message(self, session: dict[str, Any], message: str) -> None:
        self.record(
            "user_message",
            session["id"],
            {
                "userId": session.get("userId"),
                "message": _clip(message, 160),
            },
        )

    def on_context_built(self, session: dict[str, Any], context: dict[str, Any]) -> None:
        self.record(
            "context_built",
            session["id"],
            {
                "summary": context.get("summary"),
                "currentGoal": context.get("current_goal"),
                "recalledCount": len(context.get("recalled_memories") or []),
            },
        )

    def on_recall(self, session: dict[str, Any], query: str, memories: list[dict[str, Any]]) -> None:
        self.record(
            "long_term_recall",
            session["id"],
            {
                "query": _clip(query, 160),
                "count": len(memories),
                "preview": [_clip(item.get("text"), 120) for item in memories[:3] if isinstance(item, dict)],
            },
        )

    def on_long_term_write(self, session: dict[str, Any], item: dict[str, Any], result: Any) -> None:
        self.record(
            "long_term_write",
            session["id"],
            {
                "kind": item.get("kind"),
                "title": item.get("title"),
                "content": _clip(item.get("content"), 180),
                "ok": bool(result),
            },
        )

    def on_route(self, session: dict[str, Any], route: dict[str, Any]) -> None:
        self.record(
            "route",
            session["id"],
            {
                "route": route.get("route"),
                "summary": _clip(route.get("summary"), 160),
                "toolId": route.get("toolId"),
                "skillId": route.get("skillId"),
            },
        )

    def on_tool_result(self, session: dict[str, Any], tool_id: str, result: dict[str, Any]) -> None:
        self.record(
            "tool_result",
            session["id"],
            {
                "toolId": tool_id,
                "ok": result.get("ok"),
                "replyText": _clip(result.get("reply_text") or result.get("content"), 180),
            },
        )

    def on_reply(self, session: dict[str, Any], reply_text: str, details: dict[str, Any] | None) -> None:
        self.record(
            "assistant_reply",
            session["id"],
            {
                "replyText": _clip(reply_text, 180),
                "usedSkill": (details or {}).get("used_skill"),
                "resolved": (details or {}).get("resolved"),
            },
        )

    def on_issue(self, session: dict[str, Any], issue_type: str, intel_id: str | None, missing_skills: list[str] | None = None) -> None:
        self.record(
            "issue",
            session["id"],
            {
                "issueType": issue_type,
                "intelId": intel_id,
                "missingSkills": list(missing_skills or []),
            },
        )

    def recent_events(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.repository.list_recent(limit)
