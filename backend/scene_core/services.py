from __future__ import annotations

import re
import unicodedata
from typing import Any

from ..shared import make_id, now_iso


class SceneSessionService:
    def __init__(self, sessions: Any) -> None:
        self.sessions = sessions

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        return self.sessions.get(session_id)

    def ensure_session(self, payload: dict[str, Any]) -> dict[str, Any]:
        session_id = str(payload.get("session_id") or payload.get("sessionId") or "").strip()
        if not session_id:
            user_id = str(payload.get("user_id") or payload.get("userId") or "anonymous").strip()
            session_id = f"scene_{user_id}"

        session = self.sessions.get(session_id)
        if session:
            updates = {
                "id": session_id,
                "platform": payload.get("platform", session.get("platform", "web-chat")),
                "userId": payload.get("user_id") or payload.get("userId") or session.get("userId", ""),
                "chatType": payload.get("chat_type") or payload.get("chatType") or session.get("chatType", "private"),
                "providerId": payload.get("providerId") or session.get("providerId") or "deepseek",
                "title": payload.get("title") or session.get("title", ""),
                "metadata": {
                    **session.get("metadata", {}),
                    "lastMessageId": payload.get("message_id") or payload.get("messageId"),
                    "persona": payload.get("persona") or session.get("metadata", {}).get("persona"),
                },
            }
            return self.sessions.upsert(updates)

        return self.sessions.upsert(
            {
                "id": session_id,
                "platform": payload.get("platform", "web-chat"),
                "userId": payload.get("user_id") or payload.get("userId") or "",
                "chatType": payload.get("chat_type") or payload.get("chatType") or "private",
                "providerId": payload.get("providerId") or "deepseek",
                "title": payload.get("title") or "",
                "metadata": {
                    "lastMessageId": payload.get("message_id") or payload.get("messageId"),
                    "persona": payload.get("persona"),
                },
            }
        )

    def append_user_message(self, session_id: str, message: str) -> dict[str, Any]:
        entry = {
            "id": make_id("msg", "user"),
            "role": "user",
            "content": message,
            "createdAt": now_iso(),
            "source": "scene",
        }
        return self.sessions.append_message(session_id, entry)

    def list_sessions(self) -> list[dict[str, Any]]:
        return self.sessions.list()

    def update_metadata(self, session_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        session = self.sessions.get(session_id)
        if not session:
            raise KeyError(f"Session not found: {session_id}")
        metadata = {**session.get("metadata", {}), **patch}
        return self.sessions.upsert(
            {
                "id": session_id,
                "platform": session.get("platform", "web-chat"),
                "userId": session.get("userId", ""),
                "chatType": session.get("chatType", "private"),
                "providerId": session.get("providerId", "deepseek"),
                "title": session.get("title") or session_id,
                "metadata": metadata,
            }
        )

    def request_message_id(self, payload: dict[str, Any]) -> str | None:
        value = str(payload.get("message_id") or payload.get("messageId") or "").strip()
        return value or None

    def lookup_cached_response(
        self,
        session: dict[str, Any],
        request_message_id: str | None,
        request_message: str,
    ) -> dict[str, Any] | None:
        if not request_message_id:
            return None
        metadata = session.get("metadata", {})
        recent_results = metadata.get("recentBridgeResults", [])
        if not isinstance(recent_results, list):
            return None
        for item in recent_results:
            if not isinstance(item, dict):
                continue
            if item.get("messageId") != request_message_id:
                continue
            if item.get("requestMessage") != request_message:
                continue
            cached_response = item.get("response")
            if isinstance(cached_response, dict):
                return cached_response
        return None

    def finalize_response(
        self,
        session_id: str,
        reply_text: str,
        intent: str,
        handled_by: str,
        extra: dict[str, Any] | None = None,
        request_message_id: str | None = None,
        request_message: str | None = None,
    ) -> dict[str, Any]:
        reply = {
            "id": make_id("msg", "assistant"),
            "role": "assistant",
            "content": reply_text,
            "createdAt": now_iso(),
            "source": handled_by,
        }
        self.sessions.append_message(session_id, reply)
        session = self.sessions.get(session_id) or {"id": session_id, "metadata": {}}
        metadata = {**session.get("metadata", {})}
        if request_message_id:
            metadata["recentBridgeResults"] = self._updated_bridge_results(
                metadata.get("recentBridgeResults"),
                request_message_id,
                request_message or "",
                {
                    "ok": True,
                    "session_id": session_id,
                    "intent": intent,
                    "handled_by": handled_by,
                    "reply_text": reply_text,
                    **(extra or {}),
                },
            )
        self.sessions.upsert(
            {
                "id": session_id,
                "platform": session.get("platform", "qq"),
                "userId": session.get("userId", ""),
                "chatType": session.get("chatType", "private"),
                "providerId": extra.get("provider_id") if extra and extra.get("provider_id") else session.get("providerId", "deepseek"),
                "title": session.get("title") or session_id,
                "metadata": metadata,
            }
        )
        response = {
            "ok": True,
            "session_id": session_id,
            "intent": intent,
            "handled_by": handled_by,
            "reply_text": reply_text,
        }
        if extra:
            response.update(extra)
        return response

    def _updated_bridge_results(
        self,
        current: Any,
        request_message_id: str,
        request_message: str,
        response: dict[str, Any],
    ) -> list[dict[str, Any]]:
        items = current if isinstance(current, list) else []
        filtered = [
            item
            for item in items
            if isinstance(item, dict) and item.get("messageId") != request_message_id
        ]
        filtered.insert(
            0,
            {
                "messageId": request_message_id,
                "requestMessage": request_message,
                "response": response,
            },
        )
        return filtered[:20]


class SceneRouter:
    def __init__(self, providers: Any) -> None:
        self.providers = providers

    def route(self, provider_id: str | None, message: str, context: dict[str, Any], capabilities: list[dict[str, Any]], system_prompt: str | None) -> dict[str, Any]:
        return self.providers.route_scene_request(provider_id, message, context, capabilities, system_prompt)

    def chat(self, provider_id: str | None, messages: list[dict[str, str]], system_prompt: str | None) -> dict[str, Any]:
        return self.providers.chat(provider_id, messages, system_prompt)

    def fill_skill_inputs(
        self,
        provider_id: str | None,
        skill_manifest: dict[str, Any],
        message: str,
        context: dict[str, Any],
        hints: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self.providers.fill_skill_inputs(provider_id, skill_manifest, message, context, hints)


class SceneConversationService:
    def __init__(self, sessions: SceneSessionService, kernel: Any, memory: Any) -> None:
        self.sessions = sessions
        self.kernel = kernel
        self.memory = memory

    def handle_payload(self, payload: dict[str, Any], message: str) -> dict[str, Any]:
        session = self.sessions.ensure_session(payload)
        request_message_id = self.sessions.request_message_id(payload)
        cached = self.sessions.lookup_cached_response(session, request_message_id, message)
        if cached:
            return cached

        self.sessions.append_user_message(session["id"], message)
        session = self.sessions.ensure_session(
            {
                **payload,
                "session_id": session["id"],
                "sessionId": session["id"],
            }
        )
        self.memory.record_user_message(session, message)
        result = self.kernel.handle_message(session, message, payload.get("persona"))
        extra: dict[str, Any] = {
            "provider_id": result["provider_id"],
            "mode": result["mode"],
            "token_usage": result.get("token_usage"),
            "used_skill": result.get("used_skill"),
            "context_summary": result.get("context_summary"),
            "analysis_summary": result.get("analysis_summary"),
            "loop": result.get("loop"),
            "planning": result.get("planning"),
            "knowledge": result.get("knowledge"),
        }
        if result.get("captured_intel_id"):
            extra["captured_intel_id"] = result["captured_intel_id"]
        if result.get("missing_skills"):
            extra["missing_skills"] = result["missing_skills"]

        scene_intent = (
            "scene_plan"
            if result.get("mode") == "scene-plan"
            else ("scene_tool" if result.get("mode") == "scene-tool" else ("scene_skill" if result.get("used_skill") else ("missing_skill" if result.get("missing_skills") else "chat")))
        )
        return self.sessions.finalize_response(
            session["id"],
            result["reply_text"],
            scene_intent,
            "scene",
            extra,
            request_message_id=request_message_id,
            request_message=message,
        )


def sanitize_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text or "")
    normalized = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", normalized)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    return normalized.strip()
