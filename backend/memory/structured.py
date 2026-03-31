from __future__ import annotations

from typing import Any


def _trim_text(value: Any, limit: int = 240) -> str:
    text = str(value or "").strip()
    if len(text) <= limit:
        return text
    return f"{text[: limit - 3]}..."


def normalize_memory_kind(value: Any) -> str:
    text = str(value or "").strip().lower()
    if text in {"preference", "project_fact", "decision", "workflow", "finding"}:
        return text
    if any(token in text for token in ["偏好", "preference"]):
        return "preference"
    if any(token in text for token in ["项目", "project", "仓库", "repo"]):
        return "project_fact"
    if any(token in text for token in ["决定", "decision", "采用", "弃用"]):
        return "decision"
    if any(token in text for token in ["流程", "workflow", "步骤"]):
        return "workflow"
    return "finding"


def build_structured_memory_item(
    *,
    message: str = "",
    context: dict[str, Any] | None = None,
    item: dict[str, Any] | None = None,
    source: str = "scene_memory_write",
) -> dict[str, Any]:
    candidate = dict(item or {})
    raw_message = str(message or candidate.get("content") or "").strip()
    content = _trim_text(str(candidate.get("content") or _strip_memory_prefix(raw_message) or raw_message), 280)
    kind = normalize_memory_kind(candidate.get("kind") or _infer_kind(raw_message))
    title = _trim_text(str(candidate.get("title") or _default_title(kind)), 48)
    confidence = _coerce_confidence(candidate.get("confidence"), default=0.85 if kind == "preference" else 0.72)
    summary = _trim_text(str(candidate.get("summary") or _default_summary(kind, content, context)), 180)
    return {
        "kind": kind,
        "title": title,
        "content": content,
        "summary": summary,
        "source": str(candidate.get("source") or source).strip() or source,
        "confidence": confidence,
    }


def summarize_recalled_memories(query: str, memories: list[dict[str, Any]]) -> str:
    if not memories:
        return f"我没有找到和“{query}”相关的长期记忆。"
    first = memories[0] if isinstance(memories[0], dict) else {}
    preview = _trim_text(first.get("text") or first.get("content") or "", 180)
    if not preview:
        return f"我找到了 {len(memories)} 条和“{query}”相关的长期记忆。"
    return f"我找到了 {len(memories)} 条相关长期记忆，其中最相关的是：{preview}"


def _strip_memory_prefix(message: str) -> str:
    text = str(message or "").strip()
    for prefix in ["记住：", "记住:", "请记住：", "请记住:", "以后都", "不要再", "我的偏好是", "我喜欢"]:
        if text.startswith(prefix):
            stripped = text[len(prefix) :].strip()
            if stripped:
                return stripped
    return text


def _infer_kind(message: str) -> str:
    text = str(message or "").strip().lower()
    if any(token in text for token in ["我喜欢", "偏好", "以后都", "不要再", "回答风格", "记住"]):
        return "preference"
    if any(token in text for token in ["项目", "仓库", "代码库", "系统背景", "技术栈"]):
        return "project_fact"
    if any(token in text for token in ["决定", "采用", "弃用", "以后用", "以后不用"]):
        return "decision"
    if any(token in text for token in ["流程", "步骤", "工作流"]):
        return "workflow"
    return "finding"


def _default_title(kind: str) -> str:
    return {
        "preference": "用户长期偏好",
        "project_fact": "项目长期背景",
        "decision": "长期决策",
        "workflow": "稳定工作流",
        "finding": "长期事实",
    }.get(kind, "长期记忆")


def _default_summary(kind: str, content: str, context: dict[str, Any] | None) -> str:
    context_goal = str((context or {}).get("current_goal") or "").strip()
    prefix = {
        "preference": "长期偏好",
        "project_fact": "项目背景",
        "decision": "长期决策",
        "workflow": "稳定流程",
        "finding": "长期信息",
    }.get(kind, "长期记忆")
    if context_goal:
        return f"{prefix}：{content} | 记录时目标：{context_goal}"
    return f"{prefix}：{content}"


def _coerce_confidence(value: Any, *, default: float) -> float:
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        confidence = default
    return max(0.0, min(1.0, confidence))
