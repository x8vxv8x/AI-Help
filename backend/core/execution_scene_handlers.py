from __future__ import annotations

from typing import Any

from ..memory.structured import summarize_recalled_memories
from ..shared import settings
from .capabilities import CapabilityRequest
from .execution_handler_base import HandlerBase


class SceneCapabilityHandlers(HandlerBase):
    def scene_skill_catalog(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        lines = [
            "场景核当前可用能力：",
            *[
                f'- {item["label"]}: {item.get("description") or "未提供说明"}'
                for item in self.owner.list_scene_capabilities()
                if item["label"] != "general_chat"
            ],
            "基础外部能力现在直接走本机工具执行，不再依赖额外 Docker skill 容器补洞。",
        ]
        return {"reply_text": "\n".join(lines)}

    def scene_context_snapshot(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        context = request.payload["context"]
        return {
            "reply_text": "\n".join(
                [
                    "当前场景上下文：",
                    f'最近用户关注：{context["summary"]}',
                    f'已记录问题次数：{context["issue_count"]}',
                    f'最近使用能力：{context["last_skill"] or "无"}',
                ]
            )
        }

    def scene_task_snapshot(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        tasks = self.owner.repositories.tasks.list()[:5]
        if not tasks:
            return {"reply_text": "当前没有任务。"}
        lines = ["最近任务："]
        for task in tasks:
            lines.append(f'- {task["title"]} | {task["status"]} | {task["preferredProvider"]}')
        return {"reply_text": "\n".join(lines)}

    def scene_approval_snapshot(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        approvals = self.owner.repositories.approvals.list()[:5]
        if not approvals:
            return {"reply_text": "当前没有审批记录。"}
        lines = ["最近审批："]
        for approval in approvals:
            lines.append(f'- {approval["title"]} | {approval["status"]}')
        return {"reply_text": "\n".join(lines)}

    def scene_intel_snapshot(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        intel_items = self.owner.repositories.intel.list()[:5]
        if not intel_items:
            return {"reply_text": "当前没有情报记录。"}
        lines = ["最近情报："]
        for item in intel_items:
            lines.append(f'- {item["title"]} | {item["category"]} | {item["status"]}')
        return {"reply_text": "\n".join(lines)}

    def memory_recall(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        if self.owner.memory is None:
            return {"ok": False, "error": "memory_not_attached", "reply_text": "记忆系统尚未接入执行器。"}
        session = request.payload.get("session")
        if not isinstance(session, dict):
            return {"ok": False, "error": "missing_session", "reply_text": "长期记忆检索需要当前会话信息。"}
        fallback_query = request.context.get("message") if request.context else ""
        query = str(request.payload.get("query") or fallback_query or "").strip()
        if not query:
            return {"ok": False, "error": "missing_query", "reply_text": "长期记忆检索需要 query。"}
        limit = max(1, min(5, int(request.payload.get("limit") or settings.memory_recall_limit)))
        cached_context = request.payload.get("context")
        cached_memories = cached_context.get("recalled_memories") if isinstance(cached_context, dict) else None
        if isinstance(cached_memories, list) and cached_memories:
            return {
                "ok": True,
                "query": query,
                "count": len(cached_memories[:limit]),
                "recalledMemories": cached_memories[:limit],
                "reply_text": summarize_recalled_memories(query, cached_memories[:limit]),
            }
        return self.owner.memory.explicit_recall(session, query, limit)

    def memory_write(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        if self.owner.memory is None:
            return {"ok": False, "error": "memory_not_attached", "reply_text": "记忆系统尚未接入执行器。"}
        session = request.payload.get("session")
        if not isinstance(session, dict):
            return {"ok": False, "error": "missing_session", "reply_text": "长期记忆写入需要当前会话信息。"}
        item = {
            "kind": request.payload.get("kind"),
            "title": request.payload.get("title"),
            "content": request.payload.get("content"),
            "summary": request.payload.get("summary"),
            "confidence": request.payload.get("confidence"),
            "source": request.payload.get("source") or "scene_memory_write_tool",
        }
        if not str(item.get("content") or "").strip():
            return {"ok": False, "error": "missing_content", "reply_text": "长期记忆写入需要 content。"}
        return self.owner.memory.explicit_write(session, item, source=str(item["source"]))

    def scene_skill_execute(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        return self.owner.skill_runtime.execute_skill(request.payload["skill_id"], request.payload["payload"])
