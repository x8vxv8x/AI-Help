from __future__ import annotations

from typing import Any

_MESSAGE_LIMIT = 16000
_RESPONSE_LIMIT = 20000


class PlannerTraceError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        trace: dict[str, Any] | None = None,
        meta: dict[str, Any] | None = None,
        stage: str | None = None,
    ) -> None:
        super().__init__(message)
        self.trace = dict(trace or {})
        self.meta = dict(meta or {})
        self.stage = stage


def build_planner_trace(
    *,
    messages: list[dict[str, Any]],
    raw_response: str,
    label: str,
) -> dict[str, Any]:
    return {
        "label": label,
        "messages": [_trace_message(item) for item in messages],
        "rawResponse": _truncate_text(raw_response, _RESPONSE_LIMIT),
        "rawResponseLength": len(raw_response or ""),
        "responseTruncated": len(raw_response or "") > _RESPONSE_LIMIT,
    }


def _trace_message(message: dict[str, Any]) -> dict[str, Any]:
    content = str(message.get("content") or "")
    return {
        "role": str(message.get("role") or "user"),
        "content": _truncate_text(content, _MESSAGE_LIMIT),
        "contentLength": len(content),
        "contentTruncated": len(content) > _MESSAGE_LIMIT,
    }


def _truncate_text(value: str, limit: int) -> str:
    text = str(value or "")
    if len(text) <= limit:
        return text
    return f"{text[:limit]}\n...<truncated>"
