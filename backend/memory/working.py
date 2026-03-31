from __future__ import annotations

import re
from typing import Any

from ..shared import now_iso

ENTITY_PATTERN = re.compile(r"https?://[^\s]+|[A-Za-z0-9_./:-]{3,}|\b[\u4e00-\u9fff]{2,16}\b")


def _trim_text(value: Any, limit: int = 240) -> str:
    text = str(value or "").strip()
    if len(text) <= limit:
        return text
    return f"{text[: limit - 3]}..."


def _unique_trimmed(values: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    items: list[str] = []
    for value in values:
        text = _trim_text(value, 120).strip()
        if not text or text in seen:
            continue
        seen.add(text)
        items.append(text)
    return items[:limit]


def _extract_entities(text: str) -> list[str]:
    values: list[str] = []
    for match in ENTITY_PATTERN.findall(str(text or "")):
        token = str(match).strip("，。,.!?()[]{}\"'")
        if len(token) < 2:
            continue
        if token.isdigit():
            continue
        values.append(token)
    return _unique_trimmed(values, 8)


def _summarize_tool_result(tool_id: str, result: dict[str, Any]) -> str:
    if tool_id == "http_fetch":
        return _trim_text(result.get("content") or result.get("reply_text") or result.get("url") or "网页抓取完成。", 180)
    if tool_id == "web_search":
        results = result.get("results") or []
        if isinstance(results, list) and results:
            first = results[0] if isinstance(results[0], dict) else {}
            title = str(first.get("title") or "首条结果").strip()
            snippet = str(first.get("snippet") or "").strip()
            return _trim_text(f"{title} {snippet}".strip(), 180)
        return _trim_text(result.get("reply_text") or result.get("query") or "联网搜索完成。", 180)
    if tool_id == "weather_query":
        return _trim_text(result.get("reply_text") or result.get("weather") or result.get("location") or "天气查询完成。", 180)
    return _trim_text(result.get("reply_text") or result.get("content") or result.get("raw") or f"{tool_id} 执行完成。", 180)


def _infer_goal(message: str) -> str:
    text = _trim_text(message, 120)
    for prefix in ["帮我", "请", "麻烦", "看一下", "分析", "查一下", "搜一下"]:
        if text.startswith(prefix):
            text = text[len(prefix) :].strip()
    return text or "继续当前对话"


def _infer_subgoals(message: str) -> list[str]:
    text = str(message or "").lower()
    if "http://" in text or "https://" in text:
        return ["获取目标网页内容", "基于网页内容回答问题"]
    if "天气" in message:
        return ["查询目标地区天气", "提取并整理天气结论"]
    if any(token in message for token in ["搜索", "搜一下", "查一下最新", "联网"]):
        return ["搜索外部信息", "筛选与用户问题最相关的结果"]
    if any(token in message for token in ["写入", "保存", "写到"]):
        return ["定位目标文件", "执行写入并确认结果"]
    return []


def _message_summary(messages: list[dict[str, Any]]) -> str:
    recent_user = [
        str(item.get("content") or "").strip()
        for item in messages
        if isinstance(item, dict) and item.get("role") == "user"
    ][-3:]
    return " | ".join(filter(None, [_trim_text(item, 80) for item in recent_user])) or "这是一个新场景会话。"


def _compose_summary(state: dict[str, Any], fallback_summary: str) -> str:
    parts: list[str] = []
    goal = str(state.get("currentGoal") or "").strip()
    if goal:
        parts.append(f"当前目标：{goal}")
    tool_results = state.get("recentToolResults") or []
    if isinstance(tool_results, list) and tool_results:
        latest = tool_results[0] if isinstance(tool_results[0], dict) else {}
        summary = str(latest.get("summary") or "").strip()
        if summary:
            parts.append(f"最近工具：{summary}")
    reply_preview = str(state.get("lastReplyPreview") or "").strip()
    if reply_preview:
        parts.append(f"最近回复：{reply_preview}")
    if not parts:
        return fallback_summary
    return " | ".join(parts)[:240]


class LocalWorkingMemoryService:
    def __init__(
        self,
        conversation_store: Any,
        store: Any,
        *,
        max_messages: int = 12,
        max_recent_users: int = 3,
        max_tool_results: int = 3,
    ) -> None:
        self.conversation_store = conversation_store
        self.store = store
        self.max_messages = max_messages
        self.max_recent_users = max_recent_users
        self.max_tool_results = max_tool_results

    def get_or_create(self, session: dict[str, Any]) -> dict[str, Any]:
        session_id = str(session["id"])
        current = self.store.get(session_id)
        if current:
            return current
        created = {
            "id": session_id,
            "sessionId": session_id,
            "userId": session.get("userId", ""),
            "conversationSummary": "这是一个新场景会话。",
            "currentGoal": "",
            "subgoals": [],
            "openLoops": [],
            "activeEntities": [],
            "recentToolResults": [],
            "recalledMemories": [],
            "lastRoute": None,
            "lastSkill": None,
            "lastReplyPreview": "",
            "lastAnalysis": None,
            "issueCount": 0,
            "lastIssueType": None,
            "lastIssueFingerprint": None,
            "lastCapturedIntelId": None,
            "lastMissingSkills": [],
            "createdAt": now_iso(),
            "updatedAt": now_iso(),
        }
        return self.store.upsert(created)

    def build_context(self, session: dict[str, Any], recalled_memories: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        state = self.get_or_create(session)
        messages = self.conversation_store.recent_messages(session["id"], self.max_messages)
        history = [
            {"role": item.get("role"), "content": str(item.get("content") or "")}
            for item in messages
        ]
        recent_user = [item["content"] for item in history if item.get("role") == "user"][-self.max_recent_users :]
        recalled = recalled_memories if recalled_memories is not None else list(state.get("recalledMemories") or [])
        fallback_summary = _message_summary(messages)
        return {
            "messages": history,
            "recent_user_messages": recent_user,
            "working_summary": state.get("conversationSummary") or fallback_summary,
            "current_goal": state.get("currentGoal") or "",
            "subgoals": list(state.get("subgoals") or []),
            "open_loops": list(state.get("openLoops") or []),
            "recent_tool_results": list(state.get("recentToolResults") or []),
            "active_entities": list(state.get("activeEntities") or []),
            "recalled_memories": recalled,
            "summary": _compose_summary(state, fallback_summary),
            "issue_count": int(state.get("issueCount", 0)),
            "last_skill": state.get("lastSkill"),
        }

    def record_user_message(self, session: dict[str, Any], message: str) -> dict[str, Any]:
        state = self.get_or_create(session)
        goal = _infer_goal(message)
        updates = {
            "userId": session.get("userId", ""),
            "currentGoal": goal,
            "subgoals": _infer_subgoals(message),
            "openLoops": _unique_trimmed([goal, *(state.get("openLoops") or [])], 4),
            "activeEntities": _unique_trimmed([*_extract_entities(message), *(state.get("activeEntities") or [])], 8),
            "conversationSummary": _trim_text(f"当前用户目标：{goal}", 240),
        }
        return self._save(session["id"], state, updates)

    def record_route(self, session: dict[str, Any], route: dict[str, Any]) -> dict[str, Any]:
        state = self.get_or_create(session)
        route_name = str(route.get("route") or "chat").strip()
        used_skill = route.get("toolId") if route_name == "use_tool" else route.get("skillId")
        updates = {
            "lastRoute": {
                "route": route_name,
                "summary": _trim_text(route.get("summary") or "", 160),
            },
            "lastSkill": used_skill,
            "lastAnalysis": route,
        }
        return self._save(session["id"], state, updates)

    def record_tool_result(self, session: dict[str, Any], tool_id: str, result: dict[str, Any]) -> dict[str, Any]:
        state = self.get_or_create(session)
        summary = _summarize_tool_result(tool_id, result)
        recent = [
            {
                "toolId": tool_id,
                "summary": summary,
                "ok": result.get("ok"),
                "recordedAt": now_iso(),
            },
            *[
                item
                for item in state.get("recentToolResults", [])
                if isinstance(item, dict) and item.get("toolId") != tool_id
            ],
        ][: self.max_tool_results]
        updates = {
            "recentToolResults": recent,
            "activeEntities": _unique_trimmed([*_extract_entities(summary), *(state.get("activeEntities") or [])], 8),
            "conversationSummary": _trim_text(
                f"{state.get('currentGoal') or '当前任务'} | 最近工具结果：{summary}",
                240,
            ),
        }
        return self._save(session["id"], state, updates)

    def record_reply(self, session: dict[str, Any], reply_text: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
        state = self.get_or_create(session)
        detail_payload = details or {}
        goal = str(state.get("currentGoal") or "").strip()
        open_loops = list(state.get("openLoops") or [])
        if detail_payload.get("resolved") and goal:
            open_loops = [item for item in open_loops if item != goal]
        updates = {
            "lastReplyPreview": _trim_text(reply_text, 160),
            "lastSkill": detail_payload.get("used_skill", state.get("lastSkill")),
            "openLoops": _unique_trimmed(open_loops, 4),
            "conversationSummary": _trim_text(
                " | ".join(
                    filter(
                        None,
                        [
                            f"当前目标：{goal}" if goal else "",
                            f"最近回复：{_trim_text(reply_text, 120)}" if reply_text else "",
                        ],
                    )
                )
                or state.get("conversationSummary")
                or "这是一个新场景会话。",
                240,
            ),
        }
        return self._save(session["id"], state, updates)

    def record_recalled_memories(self, session: dict[str, Any], memories: list[dict[str, Any]]) -> dict[str, Any]:
        state = self.get_or_create(session)
        return self._save(
            session["id"],
            state,
            {
                "recalledMemories": memories[:5],
            },
        )

    def record_issue(
        self,
        session: dict[str, Any],
        *,
        issue_type: str,
        fingerprint: str,
        intel_id: str | None,
        missing_skills: list[str] | None = None,
    ) -> dict[str, Any]:
        state = self.get_or_create(session)
        updates = {
            "issueCount": int(state.get("issueCount", 0)) + 1,
            "lastIssueType": issue_type,
            "lastIssueFingerprint": fingerprint,
            "lastCapturedIntelId": intel_id,
            "lastMissingSkills": list(missing_skills or []),
        }
        return self._save(session["id"], state, updates)

    def issue_state(self, session: dict[str, Any]) -> dict[str, Any]:
        state = self.get_or_create(session)
        return {
            "issueCount": int(state.get("issueCount", 0)),
            "lastIssueType": state.get("lastIssueType"),
            "lastIssueFingerprint": state.get("lastIssueFingerprint"),
            "lastCapturedIntelId": state.get("lastCapturedIntelId"),
            "lastMissingSkills": list(state.get("lastMissingSkills") or []),
        }

    def force_compact(self, session: dict[str, Any]) -> dict[str, Any]:
        state = self.get_or_create(session)
        context = self.build_context(session)
        summary = _trim_text(context.get("summary") or state.get("conversationSummary") or "这是一个已压缩的场景会话。", 240)
        updates = {
            "conversationSummary": summary,
            "recentToolResults": list(state.get("recentToolResults") or [])[:1],
            "openLoops": list(state.get("openLoops") or [])[:2],
        }
        compacted = self._save(session["id"], state, updates)
        return {
            "summary": compacted.get("conversationSummary"),
            "openLoops": compacted.get("openLoops"),
            "recentToolResults": compacted.get("recentToolResults"),
        }

    def _save(self, session_id: str, current: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
        return self.store.upsert(
            {
                **current,
                **updates,
                "id": session_id,
            }
        )
