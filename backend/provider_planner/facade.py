from __future__ import annotations

import json
from typing import Any

from ..provider_planner_services import ChatPlanner, PlatformAgentPlanner, SceneRoutePlanner, SkillBuildPlanner, SkillInputPlanner
from .mocks import mock_chat_message, mock_message, mock_scene_route, routing_capability_prompt_items
from .protocols import skill_blueprint_protocol, skill_file_bundle_protocol
from .skill_specs import default_skill_blueprint, default_skill_package_files, default_skill_spec, skill_package_protocol


class ProviderPlanner:
    def __init__(self, catalog: Any, transport: Any) -> None:
        self.catalog = catalog
        self.transport = transport
        self.platform_agents = PlatformAgentPlanner(
            catalog,
            transport,
            mock_message=mock_message,
            build_prompt=self._build_prompt,
        )
        self.chat_planner = ChatPlanner(catalog, transport, mock_chat_message=mock_chat_message)
        self.scene_routes = SceneRoutePlanner(
            catalog,
            transport,
            routing_capability_prompt_items=routing_capability_prompt_items,
            mock_scene_route=mock_scene_route,
        )
        self.skill_inputs = SkillInputPlanner(catalog, transport)
        self.skill_builds = SkillBuildPlanner(
            catalog,
            transport,
            default_skill_spec=default_skill_spec,
            default_skill_blueprint=default_skill_blueprint,
            default_skill_package_files=default_skill_package_files,
            skill_package_protocol=skill_package_protocol,
            skill_blueprint_protocol=skill_blueprint_protocol,
            skill_file_bundle_protocol=skill_file_bundle_protocol,
        )

    def run_agent(
        self,
        provider_id: str | None,
        role: str,
        task: dict[str, Any],
        context: dict[str, Any] | None = None,
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        return self.platform_agents.run_agent(provider_id, role, task, context, debug=debug)

    def chat(self, provider_id: str | None, messages: list[dict[str, str]], system_prompt: str | None = None) -> dict[str, Any]:
        return self.chat_planner.chat(provider_id, messages, system_prompt)

    def route_scene_request(
        self,
        provider_id: str | None,
        message: str,
        context: dict[str, Any],
        available_capabilities: list[dict[str, Any]],
        system_prompt: str | None = None,
    ) -> dict[str, Any]:
        return self.scene_routes.route_scene_request(provider_id, message, context, available_capabilities, system_prompt)

    def fill_skill_inputs(
        self,
        provider_id: str | None,
        skill_manifest: dict[str, Any],
        message: str,
        context: dict[str, Any],
        hints: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self.skill_inputs.fill_skill_inputs(provider_id, skill_manifest, message, context, hints)

    def plan_skill_blueprint(
        self,
        provider_id: str | None,
        task: dict[str, Any],
        context: dict[str, Any],
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        return self.skill_builds.plan_skill_blueprint(provider_id, task, context, debug=debug)

    def materialize_skill_package_files(
        self,
        provider_id: str | None,
        task: dict[str, Any],
        blueprint: dict[str, Any],
        context: dict[str, Any],
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        return self.skill_builds.materialize_skill_package_files(provider_id, task, blueprint, context, debug=debug)

    def plan_skill_build(
        self,
        provider_id: str | None,
        task: dict[str, Any],
        context: dict[str, Any],
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        return self.skill_builds.plan_skill_build(provider_id, task, context, debug=debug)

    def _build_prompt(self, role: str, task: dict[str, Any], context: dict[str, Any]) -> str:
        return "\n".join(
            [
                f"角色: {role}",
                f'任务标题: {task["title"]}',
                f'任务目标: {task["goal"]}',
                f'风险等级: {task["riskLevel"]}',
                f'任务分类: {task.get("category", "general")}',
                f'备注: {task.get("notes") or "无"}',
                f"上下文: {json.dumps(context, ensure_ascii=False)}",
                "请返回简短中文内容，包含：1）当前判断 2）下一步建议。",
            ]
        )
