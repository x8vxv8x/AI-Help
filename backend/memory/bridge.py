from __future__ import annotations

from typing import Any

from .structured import build_structured_memory_item, summarize_recalled_memories


def _should_recall(message: str) -> bool:
    text = str(message or "").strip().lower()
    return any(
        token in text
        for token in [
            "之前",
            "上次",
            "还记得",
            "记不记得",
            "历史",
            "偏好",
            "长期记忆",
            "以前",
            "昨天",
        ]
    )


def _should_persist_message(message: str) -> bool:
    text = str(message or "").strip()
    return any(token in text for token in ["记住", "以后都", "我的偏好", "我喜欢", "不要再"])


def _should_persist_tool_result(tool_id: str, result: dict[str, Any]) -> bool:
    if result.get("ok") is not True:
        return False
    return tool_id in {"http_fetch", "web_search", "weather_query"}


class MemoryBridge:
    def __init__(self, working_memory: Any, long_term_backend: Any, traces: Any | None = None, *, recall_limit: int = 5) -> None:
        self.working_memory = working_memory
        self.long_term_backend = long_term_backend
        self.traces = traces
        self.recall_limit = recall_limit

    def build_context(self, session: dict[str, Any], latest_user_message: str) -> dict[str, Any]:
        recalled: list[dict[str, Any]] = []
        if self._memory_enabled_for_session(session) and self.long_term_backend.available() and _should_recall(latest_user_message):
            recalled = self.long_term_backend.recall(
                external_id=self._external_id(session),
                session_id=session["id"],
                query=latest_user_message,
                limit=self.recall_limit,
            )
            self.working_memory.record_recalled_memories(session, recalled)
            if self.traces:
                self.traces.on_recall(session, latest_user_message, recalled)
        context = self.working_memory.build_context(session, recalled_memories=recalled)
        if self.traces:
            self.traces.on_context_built(session, context)
        return context

    def on_user_message(self, session: dict[str, Any], message: str) -> None:
        self.working_memory.record_user_message(session, message)
        if self.traces:
            self.traces.on_user_message(session, message)

    def on_route_decided(self, session: dict[str, Any], route: dict[str, Any], context: dict[str, Any]) -> None:
        self.working_memory.record_route(session, route)
        if self.traces:
            self.traces.on_route(session, route)

    def on_tool_result(self, session: dict[str, Any], tool_id: str, result: dict[str, Any], context: dict[str, Any]) -> None:
        self.working_memory.record_tool_result(session, tool_id, result)
        if self.traces:
            self.traces.on_tool_result(session, tool_id, result)
        if self._memory_enabled_for_session(session) and self.long_term_backend.available() and _should_persist_tool_result(tool_id, result):
            item = {
                "kind": "finding",
                "title": f"{tool_id} 结果",
                "content": self.working_memory.build_context(session).get("summary"),
                "source": tool_id,
            }
            write_result = self.long_term_backend.write(
                external_id=self._external_id(session),
                session_id=session["id"],
                item=item,
            )
            if self.traces:
                self.traces.on_long_term_write(session, item, write_result)

    def on_assistant_reply(self, session: dict[str, Any], reply_text: str, details: dict[str, Any] | None = None) -> None:
        self.working_memory.record_reply(session, reply_text, details)
        if self.traces:
            self.traces.on_reply(session, reply_text, details)

    def record_issue(
        self,
        session: dict[str, Any],
        *,
        issue_type: str,
        fingerprint: str,
        intel_id: str | None,
        missing_skills: list[str] | None = None,
    ) -> None:
        self.working_memory.record_issue(
            session,
            issue_type=issue_type,
            fingerprint=fingerprint,
            intel_id=intel_id,
            missing_skills=missing_skills,
        )
        if self.traces:
            self.traces.on_issue(session, issue_type, intel_id, missing_skills)

    def issue_state(self, session: dict[str, Any]) -> dict[str, Any]:
        return self.working_memory.issue_state(session)

    def status(self) -> dict[str, Any]:
        return self.long_term_backend.status()

    def recent_events(self, limit: int = 50) -> list[dict[str, Any]]:
        if not self.traces:
            return []
        return self.traces.recent_events(limit)

    def explicit_recall(self, session: dict[str, Any], query: str, limit: int | None = None) -> dict[str, Any]:
        if not self._memory_enabled_for_session(session):
            return {
                "ok": False,
                "query": query,
                "count": 0,
                "recalledMemories": [],
                "reply_text": "当前会话的长期记忆已关闭。",
            }
        if not self.long_term_backend.available():
            return {
                "ok": False,
                "query": query,
                "count": 0,
                "recalledMemories": [],
                "reply_text": "长期记忆当前不可用，暂时无法回忆历史信息。",
            }
        recalled = self.long_term_backend.recall(
            external_id=self._external_id(session),
            session_id=session["id"],
            query=query,
            limit=limit or self.recall_limit,
        )
        self.working_memory.record_recalled_memories(session, recalled)
        if self.traces:
            self.traces.on_recall(session, query, recalled)
        return {
            "ok": True,
            "query": query,
            "count": len(recalled),
            "recalledMemories": recalled,
            "reply_text": summarize_recalled_memories(query, recalled),
        }

    def explicit_write(self, session: dict[str, Any], item: dict[str, Any], *, source: str = "scene_memory_write") -> dict[str, Any]:
        normalized = build_structured_memory_item(message=str(item.get("content") or ""), context=self.working_memory.build_context(session), item=item, source=source)
        if not self._memory_enabled_for_session(session):
            return {
                "ok": False,
                "item": normalized,
                "reply_text": "当前会话的长期记忆已关闭。",
            }
        if not self.long_term_backend.available():
            return {
                "ok": False,
                "item": normalized,
                "reply_text": "长期记忆当前不可用，暂时无法写入这条记忆。",
            }
        result = self.long_term_backend.write(
            external_id=self._external_id(session),
            session_id=session["id"],
            item=normalized,
        )
        if self.traces:
            self.traces.on_long_term_write(session, normalized, result)
        return {
            "ok": bool(result),
            "item": normalized,
            "reply_text": (f'已写入长期记忆：{normalized["title"]}。' if result else "长期记忆写入失败。"),
        }

    def maybe_fallback_write(self, session: dict[str, Any], message: str) -> dict[str, Any] | None:
        if not self._memory_enabled_for_session(session) or not self.long_term_backend.available() or not _should_persist_message(message):
            return None
        return self.explicit_write(
            session,
            build_structured_memory_item(
                message=message,
                context=self.working_memory.build_context(session),
                source="fallback_rule",
            ),
            source="fallback_rule",
        )

    def trace(self, *, query: str = "", external_id: str | None = None, session_id: str | None = None, limit: int = 8) -> dict[str, Any]:
        backend_trace = getattr(self.long_term_backend, "trace", None)
        if not callable(backend_trace):
            return {
                "ok": False,
                "backend": self.status().get("backend"),
                "query": query,
                "externalId": external_id,
                "sessionId": session_id,
                "limit": limit,
                "reason": "trace_not_supported",
            }
        return backend_trace(query=query, external_id=external_id, session_id=session_id, limit=limit)

    def force_compact(self, session: dict[str, Any]) -> dict[str, Any]:
        compacted = self.working_memory.force_compact(session)
        if self.traces:
            self.traces.on_context_built(session, {"summary": compacted.get("summary"), "messages": [], "issue_count": 0})
        return {
            "ok": True,
            "summary": compacted.get("summary"),
            "openLoops": compacted.get("openLoops"),
            "recentToolResults": compacted.get("recentToolResults"),
        }

    def _external_id(self, session: dict[str, Any]) -> str:
        return str(session.get("userId") or session.get("id") or "anonymous")

    def _memory_enabled_for_session(self, session: dict[str, Any]) -> bool:
        metadata = session.get("metadata") if isinstance(session, dict) else {}
        mode = (metadata or {}).get("memoryMode")
        return mode != "disabled"
