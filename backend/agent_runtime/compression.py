from __future__ import annotations

from typing import Any


class ContextCompressionService:
    def __init__(self, *, max_text_length: int = 1200, max_messages: int = 10, max_events: int = 30) -> None:
        self.max_text_length = max_text_length
        self.max_messages = max_messages
        self.max_events = max_events

    def compress_text(self, value: Any, *, limit: int | None = None) -> str:
        text = str(value or "").strip()
        hard_limit = limit or self.max_text_length
        if len(text) <= hard_limit:
            return text
        head_len = max(40, hard_limit // 2)
        tail_len = max(20, hard_limit // 6)
        if head_len + tail_len >= hard_limit - 24:
            tail_len = max(12, hard_limit // 8)
        head = text[:head_len].rstrip()
        tail = text[-tail_len:].lstrip()
        marker = f"...[truncated {max(0, len(text) - len(head) - len(tail))} chars]..."
        compressed = f"{head}\n{marker}\n{tail}"
        if len(compressed) <= hard_limit:
            return compressed
        fallback_tail_len = max(8, hard_limit // 10)
        fallback_head_len = max(24, hard_limit - fallback_tail_len - 24)
        fallback = f"{text[:fallback_head_len].rstrip()} ... {text[-fallback_tail_len:].lstrip()}"
        return fallback[:hard_limit]

    def compress_messages(self, messages: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
        items = list(messages or [])
        if len(items) <= self.max_messages:
            return [self._compress_message(item) for item in items]
        kept = [self._compress_message(item) for item in items[-self.max_messages :]]
        return [{"role": "system", "content": f"[compressed {len(items) - len(kept)} earlier messages]"}, *kept]

    def compress_events(self, events: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
        items = list(events or [])
        if len(items) <= self.max_events:
            return [self._compress_event(item) for item in items]
        return [self._compress_event(item) for item in items[: self.max_events]]

    def compress_trace(self, trace: dict[str, Any] | None) -> dict[str, Any] | None:
        if not isinstance(trace, dict):
            return trace
        result = dict(trace)
        if isinstance(result.get("messages"), list):
            result["messages"] = self.compress_messages(result["messages"])
        if isinstance(result.get("raw_response"), str):
            result["raw_response"] = self.compress_text(result["raw_response"], limit=600)
        return result

    def compress_run(self, run: dict[str, Any] | None) -> dict[str, Any] | None:
        if not isinstance(run, dict):
            return run
        normalized = dict(run)
        if isinstance(normalized.get("logs"), list):
            normalized["logs"] = self.compress_events(normalized["logs"])
        if isinstance(normalized.get("stages"), list):
            stages: list[dict[str, Any]] = []
            for stage in normalized["stages"][:8]:
                if not isinstance(stage, dict):
                    continue
                item = dict(stage)
                if isinstance(item.get("output"), dict):
                    output = dict(item["output"])
                    if isinstance(output.get("trace"), dict):
                        output["trace"] = self.compress_trace(output["trace"])
                    item["output"] = output
                stages.append(item)
            normalized["stages"] = stages
        return normalized

    def compress_proposal(self, proposal: dict[str, Any] | None) -> dict[str, Any] | None:
        if not isinstance(proposal, dict):
            return proposal
        normalized = dict(proposal)
        normalized["summary"] = self.compress_text(normalized.get("summary"), limit=320)
        if isinstance(normalized.get("artifacts"), list):
            normalized["artifacts"] = normalized["artifacts"][:8]
        return normalized

    def compress_context(self, context: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(context)
        normalized["summary"] = self.compress_text(normalized.get("summary"))
        if isinstance(normalized.get("messages"), list):
            normalized["messages"] = self.compress_messages(normalized["messages"])
        if isinstance(normalized.get("recentEvents"), list):
            normalized["recentEvents"] = self.compress_events(normalized["recentEvents"])
        if isinstance(normalized.get("knowledgeSnippets"), list):
            normalized["knowledgeSnippets"] = [
                {
                    **item,
                    "content": self.compress_text((item or {}).get("content"), limit=280),
                }
                for item in normalized["knowledgeSnippets"][:4]
                if isinstance(item, dict)
            ]
        if isinstance(normalized.get("activePlan"), dict):
            plan = dict(normalized["activePlan"])
            plan["steps"] = list(plan.get("steps") or [])[:6]
            normalized["activePlan"] = plan
        normalized["compression"] = {
            "maxTextLength": self.max_text_length,
            "maxMessages": self.max_messages,
            "maxEvents": self.max_events,
        }
        return normalized

    def _compress_message(self, item: dict[str, Any]) -> dict[str, Any]:
        message = dict(item)
        message["content"] = self.compress_text(message.get("content"))
        return message

    def _compress_event(self, item: dict[str, Any]) -> dict[str, Any]:
        event = dict(item)
        event["message"] = self.compress_text(event.get("message"), limit=240)
        if isinstance(event.get("payload"), dict):
            payload = dict(event["payload"])
            for key, value in list(payload.items()):
                if isinstance(value, str):
                    payload[key] = self.compress_text(value, limit=240)
            event["payload"] = payload
        return event
