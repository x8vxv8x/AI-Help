from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..shared import now_iso


@dataclass(frozen=True)
class QueryPhase:
    name: str
    status: str
    detail: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "status": self.status, "detail": self.detail}


class PlanningModeService:
    ENTER_TOKENS = ("先计划", "先做个计划", "做个计划", "规划一下", "先别执行", "先分析怎么做")
    EXIT_TOKENS = ("退出计划模式", "结束计划", "关闭计划模式")
    EXECUTE_TOKENS = ("开始执行", "按计划执行", "执行计划", "继续执行")

    def classify(self, message: str) -> str:
        text = str(message or "").strip()
        if any(token in text for token in self.EXIT_TOKENS):
            return "exit"
        if any(token in text for token in self.EXECUTE_TOKENS):
            return "execute"
        if any(token in text for token in self.ENTER_TOKENS):
            return "enter"
        return "none"

    def build_plan(
        self,
        *,
        message: str,
        context: dict[str, Any],
        available_capabilities: list[dict[str, Any]],
        knowledge: list[dict[str, Any]],
    ) -> dict[str, Any]:
        goal = str(context.get("current_goal") or message).strip() or "继续当前场景任务"
        steps = self._steps_for_message(message, available_capabilities)
        return {
            "active": True,
            "goal": goal,
            "steps": steps,
            "knowledgeHints": [item.get("title") for item in knowledge[:3] if item.get("title")],
            "createdAt": now_iso(),
        }

    def plan_reply(self, plan: dict[str, Any]) -> str:
        lines = [f'当前已进入计划模式。目标：{plan.get("goal") or "未提供"}。']
        steps = list(plan.get("steps") or [])
        if steps:
            lines.append("建议执行顺序：")
            for index, step in enumerate(steps, start=1):
                lines.append(f"{index}. {step}")
        hints = [item for item in plan.get("knowledgeHints") or [] if item]
        if hints:
            lines.append(f'已按需载入相关知识：{", ".join(hints)}。')
        lines.append("发送“按计划执行”可以退出计划态并进入执行。")
        return "\n".join(lines)

    def _steps_for_message(self, message: str, available_capabilities: list[dict[str, Any]]) -> list[str]:
        text = str(message or "")
        steps: list[str] = ["确认目标与边界"]
        if any(token in text for token in ["查询", "搜索", "搜", "看一下", "查一下"]):
            steps.append("获取外部信息或上下文")
        if any(item.get("kind") == "tool" for item in available_capabilities):
            steps.append("选择最合适的工具或技能")
        steps.append("整理结果并生成回复")
        return steps


class KnowledgeOnDemandService:
    def __init__(self, root_dir: Path, capability_executor: Any) -> None:
        self.root_dir = root_dir
        self.capability_executor = capability_executor
        self._reference_files = {
            "project": self.root_dir / "docs" / "reference" / "PROJECT_REFERENCE.md",
            "architecture": self.root_dir / "docs" / "reference" / "ARCHITECTURE_CURRENT.md",
            "data_model": self.root_dir / "docs" / "api" / "DATA_AND_EVENT_MODEL.md",
            "extension": self.root_dir / "docs" / "api" / "EXTENSION_GUIDE.md",
        }

    def for_message(self, message: str) -> list[dict[str, Any]]:
        text = str(message or "")
        snippets: list[dict[str, Any]] = []
        if any(token in text for token in ["项目", "架构", "模块", "后端", "前端", "运行时"]):
            snippets.extend(self._load_file_matches("project", text))
            snippets.extend(self._load_file_matches("architecture", text))
        if any(token in text for token in ["记忆", "状态", "事件", "审计", "审批"]):
            snippets.extend(self._load_file_matches("data_model", text))
        if any(token in text for token in ["技能", "skill", "导入", "外部技能"]):
            snippets.extend(self._load_file_matches("extension", text))
        return self._dedupe(snippets)

    def for_route(self, route: dict[str, Any]) -> list[dict[str, Any]]:
        snippets: list[dict[str, Any]] = []
        route_name = str(route.get("route") or "").strip().lower()
        if route_name == "use_tool":
            tool_id = str(route.get("toolId") or "").strip()
            contract = self.capability_executor.tool_protocol.get(tool_id)
            if contract:
                snippets.append(
                    {
                        "source": f"tool:{tool_id}",
                        "title": contract.label,
                        "content": (
                            f'{contract.description}\n'
                            f'默认 profile: {contract.default_profile}\n'
                            f'risk={contract.risk_level} readOnly={contract.read_only} '
                            f'destructive={contract.destructive} needsNetwork={contract.needs_network}'
                        ),
                    }
                )
        if route_name == "use_skill":
            skill_id = str(route.get("skillId") or "").strip()
            manifest = self.capability_executor.skill_runtime.resolve_skill(skill_id)
            if isinstance(manifest, dict):
                snippets.append(
                    {
                        "source": f"skill:{skill_id}",
                        "title": str(manifest.get("title") or manifest.get("label") or skill_id),
                        "content": (
                            f'{manifest.get("purpose") or "未提供用途说明"}\n'
                            f'触发示例: {", ".join(manifest.get("triggerExamples") or []) or "无"}'
                        ),
                    }
                )
        return self._dedupe(snippets)

    def build_payload(self, snippets: list[dict[str, Any]], compressor: Any) -> dict[str, Any]:
        normalized = [
            {
                "source": item.get("source"),
                "title": item.get("title"),
                "content": compressor.compress_text(item.get("content"), limit=280),
            }
            for item in snippets
        ]
        summary = " | ".join(
            f'{item.get("title")}: {str(item.get("content") or "")[:80]}'
            for item in normalized[:3]
        )
        return {
            "knowledgeSnippets": normalized,
            "knowledgeSummary": compressor.compress_text(summary, limit=240) if summary else "",
        }

    def _load_file_matches(self, key: str, message: str) -> list[dict[str, Any]]:
        path = self._reference_files.get(key)
        if not path or not path.exists():
            return []
        keywords = [item for item in self._keywords(message) if item]
        lines = path.read_text(encoding="utf-8").splitlines()
        matches: list[dict[str, Any]] = []
        for index, line in enumerate(lines):
            if not any(keyword in line for keyword in keywords):
                continue
            start = max(0, index - 1)
            end = min(len(lines), index + 3)
            content = "\n".join(item for item in lines[start:end] if item.strip())
            matches.append({"source": str(path.relative_to(self.root_dir)), "title": line.strip("# ").strip(), "content": content})
            if len(matches) >= 2:
                break
        return matches

    def _keywords(self, message: str) -> list[str]:
        values = [token.strip() for token in str(message or "").replace("？", " ").replace("。", " ").split()]
        values.extend([token for token in ["场景", "技能", "记忆", "架构", "运行", "工具", "审批"] if token in str(message or "")])
        return [item for item in values if len(item) >= 2]

    def _dedupe(self, snippets: list[dict[str, Any]]) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in snippets:
            key = f'{item.get("source")}::{item.get("title")}::{item.get("content")}'
            if key in seen:
                continue
            seen.add(key)
            result.append(item)
        return result


class HeadlessQueryEngine:
    def __init__(self, *, compressor: Any, knowledge: KnowledgeOnDemandService, planning: PlanningModeService) -> None:
        self.compressor = compressor
        self.knowledge = knowledge
        self.planning = planning

    def run(
        self,
        *,
        session: dict[str, Any],
        message: str,
        persona: str | None,
        metadata_updater,
        context_builder,
        available_capabilities: list[dict[str, Any]],
        route_runner,
        execution_handler,
    ) -> dict[str, Any]:
        phases: list[QueryPhase] = []
        context = context_builder(session, message, persona)
        phases.append(QueryPhase("context_build", "completed", "built working context"))

        preloaded = self.knowledge.for_message(message)
        context = {**context, **self.knowledge.build_payload(preloaded, self.compressor)}
        phases.append(QueryPhase("knowledge_preload", "completed", f"{len(preloaded)} snippets"))

        planning_state = self._current_plan(session)
        planning_action = self.planning.classify(message)
        if planning_action == "exit":
            metadata_updater(session["id"], {"planningMode": None})
            phases.append(QueryPhase("planning", "completed", "planning mode exited"))
            return self._planning_payload("已退出计划模式。", phases, planning_state=None, knowledge=preloaded)
        if planning_action == "enter":
            plan = self.planning.build_plan(message=message, context=context, available_capabilities=available_capabilities, knowledge=preloaded)
            metadata_updater(session["id"], {"planningMode": plan})
            phases.append(QueryPhase("planning", "completed", "planning mode entered"))
            return self._planning_payload(self.planning.plan_reply(plan), phases, planning_state=plan, knowledge=preloaded)
        if planning_state and planning_action != "execute":
            phases.append(QueryPhase("planning", "completed", "planning mode active"))
            return self._planning_payload(self.planning.plan_reply(planning_state), phases, planning_state=planning_state, knowledge=preloaded)
        if planning_state and planning_action == "execute":
            metadata_updater(session["id"], {"planningMode": None, "lastExecutedPlan": planning_state})
            context["activePlan"] = planning_state
            phases.append(QueryPhase("planning", "completed", "planning mode exited into execution"))

        route_result = route_runner(context)
        route = route_result.get("route", {}) if isinstance(route_result.get("route"), dict) else {}
        phases.append(QueryPhase("route", "completed", str(route.get("route") or "chat")))

        route_knowledge = self.knowledge.for_route(route)
        merged_knowledge = self.knowledge._dedupe([*preloaded, *route_knowledge])
        context = {**context, **self.knowledge.build_payload(merged_knowledge, self.compressor)}
        phases.append(QueryPhase("knowledge_enrich", "completed", f"{len(route_knowledge)} route snippets"))

        result = execution_handler(route_result, route, context)
        payload = dict(result)
        payload["loop"] = {
            "kind": "scene_turn",
            "timestamp": now_iso(),
            "phases": [item.to_dict() for item in phases],
            "knowledgeCount": len(merged_knowledge),
            "planningActive": False,
            "queryEngine": "headless",
        }
        payload["knowledge"] = merged_knowledge
        return payload

    def _current_plan(self, session: dict[str, Any]) -> dict[str, Any] | None:
        metadata = session.get("metadata") or {}
        planning = metadata.get("planningMode")
        return planning if isinstance(planning, dict) and planning.get("active") else None

    def _planning_payload(
        self,
        reply_text: str,
        phases: list[QueryPhase],
        *,
        planning_state: dict[str, Any] | None,
        knowledge: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return {
            "reply_text": reply_text,
            "provider_id": "planning-mode",
            "mode": "scene-plan",
            "planning": planning_state,
            "loop": {
                "kind": "scene_turn",
                "timestamp": now_iso(),
                "phases": [item.to_dict() for item in phases],
                "knowledgeCount": len(knowledge),
                "planningActive": bool(planning_state),
                "queryEngine": "headless",
            },
            "knowledge": knowledge,
            "context_summary": "",
            "analysis_summary": "planning_mode",
        }
