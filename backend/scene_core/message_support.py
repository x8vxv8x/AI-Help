from __future__ import annotations

from typing import Any


class SceneRouteNormalizer:
    def __init__(self, capability_executor: Any) -> None:
        self.capability_executor = capability_executor

    def normalize_skill_id(self, skill_id: Any) -> str | None:
        return self.capability_executor.resolve_scene_capability(skill_id)

    def normalize_tool_id(self, tool_id: Any) -> str | None:
        resolved = self.capability_executor.resolve_scene_capability(tool_id)
        if not resolved:
            return None
        capability = self.capability_executor.capabilities.get(resolved)
        if capability and capability.kind == "tool":
            return resolved
        return None

    def normalize_missing_capabilities(self, analysis: dict[str, Any]) -> list[str]:
        explicit = analysis.get("missingCapabilities")
        normalized: list[str] = []
        if isinstance(explicit, list):
            for value in explicit:
                item = str(value).strip()
                if item and item not in normalized:
                    normalized.append(item)
        required = analysis.get("requiredCapabilities")
        if isinstance(required, list):
            for item in required:
                if not isinstance(item, dict) or item.get("available") is not False:
                    continue
                label = str(item.get("label") or "").strip()
                if label and label not in normalized:
                    normalized.append(label)
        return normalized

    def coerce_confidence(self, value: Any) -> float:
        try:
            confidence = float(value)
        except (TypeError, ValueError):
            return 0.0
        return max(0.0, min(1.0, confidence))


class ScenePromptService:
    def build_system_prompt(self, persona: str | None, context: dict[str, Any]) -> str:
        base = (
            "你是 AI-Help 场景核，负责 QQ 对话接入后的实际处理。"
            "请用简洁中文回复，优先解决用户问题；不要暴露内部实现细节。"
            "如果用户是在描述系统缺点、上下文丢失、工具失败或技能异常，请在回答中先承接问题，再给出短建议。"
            f'当前会话上下文摘要：{context["summary"]}。'
            f'当前已记录问题次数：{context["issue_count"]}。'
            "你可以假设平台核会独立处理审批、任务和情报沉淀。"
        )
        knowledge_summary = str(context.get("knowledgeSummary") or "").strip()
        if knowledge_summary:
            base = f"{base}\n按需知识摘要：{knowledge_summary}"
        active_plan = context.get("activePlan")
        if isinstance(active_plan, dict) and active_plan.get("goal"):
            steps = ", ".join(str(item) for item in list(active_plan.get("steps") or [])[:5])
            base = f"{base}\n当前执行计划：目标={active_plan.get('goal')}；步骤={steps or '无'}"
        if not persona:
            return base
        return f"{base}\n外层人格参考：{persona}"
