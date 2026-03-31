from __future__ import annotations

import hashlib
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from ..schemas import SceneChatRequest, SceneCommandRequest
from .common import scene_dep


def _device_fingerprint(request: Request) -> str | None:
    value = request.headers.get("X-AI-Help-Device", "").strip()
    return value or None


def _guest_chat_device(request: Request) -> dict[str, Any]:
    fingerprint = _device_fingerprint(request) or (request.client.host if request.client else "guest")
    normalized = str(fingerprint or "guest").strip() or "guest"
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
    return {
        "id": f"guest_{digest}",
        "label": "Guest Chat",
        "deviceFingerprint": normalized,
        "status": "active",
    }


def _scene_session_payload(session_id: str, *, provider_id: str | None, user_id: str) -> dict[str, Any]:
    return {
        "sessionId": session_id,
        "platform": "web-chat",
        "chatType": "private",
        "providerId": provider_id or "deepseek",
        "userId": user_id,
        "title": session_id,
    }


def build_scene_router() -> APIRouter:
    router = APIRouter()

    @router.get("/scene/access/me", response_model=dict[str, Any])
    def me(request: Request, scene=Depends(scene_dep)) -> dict[str, Any]:
        device = _guest_chat_device(request)
        memory_enabled = bool(scene.memory.status().get("enabled")) if hasattr(scene, "memory") else False
        return {
            "authorized": True,
            "bindingRequired": False,
            "device": device,
            "memoryEnabled": memory_enabled,
        }

    @router.post("/scene/chat", response_model=dict[str, Any])
    def scene_chat(
        payload: SceneChatRequest,
        request: Request,
        scene=Depends(scene_dep),
    ) -> dict[str, Any]:
        device = _guest_chat_device(request)
        session_id = payload.sessionId or f"chat_{device['id']}"
        return scene.handle_payload(
            _scene_session_payload(session_id, provider_id=None, user_id=device["id"]),
            payload.message,
        )

    @router.get("/scene/sessions/{session_id}", response_model=dict[str, Any])
    def get_scene_session(
        session_id: str,
        request: Request,
        scene=Depends(scene_dep),
    ) -> dict[str, Any]:
        session = scene.sessions.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Scene session not found")
        return session

    @router.post("/scene/commands", response_model=dict[str, Any])
    def scene_command(
        payload: SceneCommandRequest,
        request: Request,
        scene=Depends(scene_dep),
    ) -> dict[str, Any]:
        device = _guest_chat_device(request)
        session = scene.sessions.ensure_session(_scene_session_payload(payload.sessionId, provider_id=None, user_id=device["id"]))
        command = payload.command.strip()
        lowered = command.lower()
        if lowered == "/memory status":
            status = scene.memory.status()
            mode = (session.get("metadata") or {}).get("memoryMode", "enabled")
            return {
                "ok": True,
                "reply_text": f"长期记忆后端：{status.get('backend')}，当前会话记忆模式：{mode}。",
                "memory": {"backend": status.get("backend"), "enabled": status.get("enabled"), "mode": mode},
            }
        if lowered == "/memory on":
            scene.sessions.update_metadata(session["id"], {"memoryMode": "enabled"})
            return {"ok": True, "reply_text": "当前会话已启用长期记忆。"}
        if lowered == "/memory off":
            scene.sessions.update_metadata(session["id"], {"memoryMode": "disabled"})
            return {"ok": True, "reply_text": "当前会话已关闭长期记忆。"}
        if lowered == "/compress":
            compacted = scene.memory.force_compact(session)
            return {
                "ok": True,
                "reply_text": f"已完成上下文压缩。\n摘要：{compacted.get('summary') or '无'}",
                "compression": compacted,
            }
        if lowered == "/help":
            return {
                "ok": True,
                "reply_text": "\n".join(
                    [
                        "可用命令：",
                        "/memory status",
                        "/memory on",
                        "/memory off",
                        "/compress",
                    ]
                ),
            }
        raise HTTPException(status_code=400, detail="Unsupported scene command")

    return router
