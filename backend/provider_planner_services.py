from __future__ import annotations

import json
import time
from typing import Any, Callable

from .provider_planner.skill_build_prompts import build_skill_blueprint_prompt, build_skill_file_materialization_prompt
from .provider_planner.trace import PlannerTraceError, build_planner_trace
from .provider_skill_inputs import build_skill_input_payload, schema_properties


class _ProviderPlannerSupport:
    def __init__(self, catalog: Any, transport: Any) -> None:
        self.catalog = catalog
        self.transport = transport

    def ensure_live_provider(self, provider: dict[str, Any]) -> None:
        if not self.catalog.is_configured(provider):
            raise RuntimeError(f'Provider "{provider["label"]}" 缺少必要配置，无法运行。')
        if provider["type"] not in {"openai-compatible", "openai"}:
            raise RuntimeError(f'Provider "{provider["label"]}" 暂未实现该类型调用。')


class PlatformAgentPlanner(_ProviderPlannerSupport):
    def __init__(
        self,
        catalog: Any,
        transport: Any,
        *,
        mock_message: Callable[[str, dict[str, Any]], str],
        build_prompt: Callable[[str, dict[str, Any], dict[str, Any]], str],
    ) -> None:
        super().__init__(catalog, transport)
        self.mock_message = mock_message
        self.build_prompt = build_prompt

    def run_agent(
        self,
        provider_id: str | None,
        role: str,
        task: dict[str, Any],
        context: dict[str, Any] | None = None,
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        provider = self.catalog.get_provider(provider_id)
        context_payload = context or {}
        if provider["type"] == "mock":
            trace = None
            if debug:
                prompt = self.build_prompt(role, task, context_payload)
                trace = build_planner_trace(
                    messages=[
                        {"role": "system", "content": "You are a precise system agent. Reply in concise Chinese with one operational summary and one recommendation."},
                        {"role": "user", "content": prompt},
                    ],
                    raw_response=self.mock_message(role, task),
                    label=role,
                )
            return {
                "providerId": provider["id"],
                "mode": "mock",
                "model": provider["model"],
                "role": role,
                "content": self.mock_message(role, task),
                "meta": {
                    "configured": True,
                    "reason": "mock-provider",
                    "contextSummary": sorted(context_payload.keys()),
                    "baseUrl": provider.get("baseUrl"),
                    **({"trace": trace} if trace else {}),
                },
            }

        self.ensure_live_provider(provider)
        started = time.time()
        prompt = self.build_prompt(role, task, context_payload)
        request_messages = [
            {"role": "system", "content": "You are a precise system agent. Reply in concise Chinese with one operational summary and one recommendation."},
            {"role": "user", "content": prompt},
        ]
        body = self.transport.chat_completion(provider, request_messages)
        content = self.transport.extract_content(body) or self.mock_message(role, task)
        trace = build_planner_trace(messages=request_messages, raw_response=content, label=role) if debug else None
        return {
            "providerId": provider["id"],
            "mode": "live",
            "model": provider["model"],
            "role": role,
            "content": content,
            "meta": {
                "configured": True,
                "baseUrl": provider["baseUrl"],
                "latencyMs": int((time.time() - started) * 1000),
                "tokenUsage": body.get("usage"),
                "contextSummary": sorted(context_payload.keys()),
                **({"trace": trace} if trace else {}),
            },
        }


class ChatPlanner(_ProviderPlannerSupport):
    def __init__(self, catalog: Any, transport: Any, *, mock_chat_message: Callable[[str], str]) -> None:
        super().__init__(catalog, transport)
        self.mock_chat_message = mock_chat_message

    def chat(self, provider_id: str | None, messages: list[dict[str, str]], system_prompt: str | None = None) -> dict[str, Any]:
        provider = self.catalog.get_provider(provider_id)
        if provider["type"] == "mock":
            last_user_message = next((item["content"] for item in reversed(messages) if item.get("role") == "user"), "")
            return {
                "providerId": provider["id"],
                "mode": "mock",
                "model": provider["model"],
                "content": self.mock_chat_message(last_user_message),
                "meta": {
                    "configured": True,
                    "reason": "mock-provider",
                    "messageCount": len(messages),
                    "baseUrl": provider.get("baseUrl"),
                },
            }

        self.ensure_live_provider(provider)
        request_messages = list(messages)
        if system_prompt:
            request_messages = [{"role": "system", "content": system_prompt}, *request_messages]

        started = time.time()
        body = self.transport.chat_completion(provider, request_messages)
        return {
            "providerId": provider["id"],
            "mode": "live",
            "model": provider["model"],
            "content": self.transport.extract_content(body),
            "meta": {
                "configured": True,
                "baseUrl": provider["baseUrl"],
                "latencyMs": int((time.time() - started) * 1000),
                "tokenUsage": body.get("usage"),
                "messageCount": len(request_messages),
            },
        }


class SceneRoutePlanner(_ProviderPlannerSupport):
    def __init__(
        self,
        catalog: Any,
        transport: Any,
        *,
        routing_capability_prompt_items: Callable[[list[dict[str, Any]]], list[dict[str, Any]]],
        mock_scene_route: Callable[[str, list[dict[str, Any]]], dict[str, Any]],
    ) -> None:
        super().__init__(catalog, transport)
        self.routing_capability_prompt_items = routing_capability_prompt_items
        self.mock_scene_route = mock_scene_route

    def route_scene_request(
        self,
        provider_id: str | None,
        message: str,
        context: dict[str, Any],
        available_capabilities: list[dict[str, Any]],
        system_prompt: str | None = None,
    ) -> dict[str, Any]:
        provider = self.catalog.get_provider(provider_id)
        routing_capabilities = self.routing_capability_prompt_items(available_capabilities)
        if provider["type"] == "mock":
            return {
                "providerId": provider["id"],
                "mode": "mock",
                "model": provider["model"],
                "route": self.mock_scene_route(message, routing_capabilities),
                "meta": {"configured": True, "reason": "mock-provider", "baseUrl": provider.get("baseUrl")},
            }

        self.ensure_live_provider(provider)
        prompt = "\n".join(
            [
                "你是 AI-Help 的场景路由器。",
                "请在 direct_answer / use_tool / use_skill / missing_skill / chat 五条回路中严格选择一条。",
                "规则：",
                "1. 通用知识问答、编程概念解释、语言基础、术语说明、经验建议，优先选择 direct_answer。",
                "2. 如果 available capabilities 中已经有 tool 能直接完成，就优先选择 use_tool。",
                "2.1 当用户表达稳定偏好、长期项目背景、明确约束或长期决策时，优先考虑 memory_write。",
                "2.2 当用户在问之前说过什么、长期偏好、历史决策、长期项目背景时，优先考虑 memory_recall。",
                "2.3 memory_write 的 toolArguments 必须是结构化摘要，不要把整段原始对话原样复制进去。",
                "3. 只有当 available capabilities 中已经存在可用 skill，且它比 tool 更合适时，才选择 use_skill。",
                "3.1 如果用户是在询问需要外部信息支撑的事实问题，而 available capabilities 中存在 scene_tool_result_answer 这类可先调用信息工具、再基于结果回答的 skill，优先选择 use_skill。",
                "3.2 scene_tool_result_answer 只适用于信息获取与回答，不适用于签到、点击、写文件、打开软件等动作执行请求。",
                "4. 只有当请求确实依赖联网最新信息、本地文件、桌面软件、浏览器控制、代码执行、真实环境状态、跨会话记忆或外部系统操作，但当前 tool/skill 都不具备时，才选择 missing_skill。",
                "5. 不能因为问题属于某个领域，就虚构 programming_knowledge_base、knowledge_base、qa_skill 之类的缺口。",
                "6. 普通寒暄、开放式聊天、模糊表达，但又不需要外部能力时，选择 chat。",
                "如果选择 direct_answer，请直接给出中文答案，并给出 confidence。",
                "如果选择 use_tool，请填写 toolId，且必须来自 available capabilities；尽量补全 toolArguments。",
                "如果 toolId=memory_write，请至少提供 content，并尽量提供 kind/title/summary/confidence。",
                "如果 toolId=memory_recall，请提供 query，必要时补 limit。",
                "如果选择 missing_skill，请填写 missingCapabilities、gapTitle、gapSummary。",
                "如果选择 use_skill，请填写 skillId，且必须来自 available capabilities。",
                "请只输出 JSON。",
                'JSON schema: {"route":"direct_answer|use_tool|use_skill|missing_skill|chat","summary":"string","confidence":0.0,"answer":"string","toolId":"string|null","toolArguments":{},"skillId":"string|null","requiredCapabilities":[{"label":"string","kind":"string","reason":"string","available":true}],"missingCapabilities":["string"],"shouldRecordGap":false,"gapTitle":"string|null","gapSummary":"string|null"}',
                f"available capabilities: {json.dumps(routing_capabilities, ensure_ascii=False)}",
                f"当前上下文: {json.dumps(context, ensure_ascii=False)}",
                f"额外风格约束: {system_prompt or '无'}",
                f"用户消息: {message}",
            ]
        )
        body = self.transport.chat_completion(
            provider,
            [
                {"role": "system", "content": "You are a strict JSON planner. Return valid JSON only."},
                {"role": "user", "content": prompt},
            ],
        )
        return {
            "providerId": provider["id"],
            "mode": "live",
            "model": provider["model"],
            "route": self.transport.extract_json_object(
                self.transport.extract_content(body),
                "Scene route returned empty content.",
                "Scene route did not return valid JSON.",
            ),
            "meta": {"configured": True, "baseUrl": provider["baseUrl"], "tokenUsage": body.get("usage")},
        }


class SkillInputPlanner(_ProviderPlannerSupport):
    def fill_skill_inputs(
        self,
        provider_id: str | None,
        skill_manifest: dict[str, Any],
        message: str,
        context: dict[str, Any],
        hints: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        provider = self.catalog.get_provider(provider_id)
        hints_payload = dict(hints or {})
        base_payload = build_skill_input_payload(skill_manifest, {}, message, context, hints_payload)
        if provider["type"] == "mock":
            return {
                "providerId": provider["id"],
                "mode": "mock",
                "model": provider["model"],
                "inputs": base_payload,
                "meta": {"configured": True, "reason": "mock-provider", "baseUrl": provider.get("baseUrl")},
            }

        self.ensure_live_provider(provider)
        input_schema = skill_manifest.get("inputSchema", {})
        if not schema_properties(input_schema):
            return {
                "providerId": provider["id"],
                "mode": "live",
                "model": provider["model"],
                "inputs": {},
                "meta": {"configured": True, "baseUrl": provider["baseUrl"], "tokenUsage": None},
            }

        prompt = "\n".join(
            [
                "你是 AI-Help 的 skill 输入参数填充器。",
                "请根据用户消息、场景上下文、skill purpose 和 inputSchema，输出一个 JSON object。",
                "只填充 inputSchema.properties 中出现的字段，不要输出解释，不要输出 markdown。",
                "如果某个字段无法可靠推断，就直接省略，不要编造。",
                "对于宿主机路径、文件路径、外部资源标识，只有当用户消息里明确出现时才可填写。",
                "优先复用用户原话中的原始值；不要把整个消息无脑灌进所有字段。",
                f'skill label: {skill_manifest.get("label")}',
                f'skill title: {skill_manifest.get("title")}',
                f'skill purpose: {skill_manifest.get("purpose")}',
                f'optionalParameters: {json.dumps(skill_manifest.get("optionalParameters", []), ensure_ascii=False)}',
                f'inputSchema: {json.dumps(input_schema, ensure_ascii=False)}',
                f'hints: {json.dumps(hints_payload, ensure_ascii=False)}',
                f'context: {json.dumps(context, ensure_ascii=False)}',
                f'user message: {message}',
            ]
        )
        body = self.transport.chat_completion(
            provider,
            [
                {"role": "system", "content": "You are a strict JSON planner. Return a JSON object only."},
                {"role": "user", "content": prompt},
            ],
        )
        candidate = self.transport.extract_json_object(
            self.transport.extract_content(body),
            "Skill input filler returned empty content.",
            "Skill input filler did not return valid JSON.",
        )
        payload = build_skill_input_payload(skill_manifest, candidate, message, context, hints_payload) or base_payload
        return {
            "providerId": provider["id"],
            "mode": "live",
            "model": provider["model"],
            "inputs": payload,
            "meta": {"configured": True, "baseUrl": provider["baseUrl"], "tokenUsage": body.get("usage")},
        }


class SkillBuildPlanner(_ProviderPlannerSupport):
    def __init__(
        self,
        catalog: Any,
        transport: Any,
        *,
        default_skill_spec: Callable[[dict[str, Any]], dict[str, Any]],
        default_skill_blueprint: Callable[[dict[str, Any]], dict[str, Any]],
        default_skill_package_files: Callable[[dict[str, Any]], list[dict[str, str]]],
        skill_package_protocol: Callable[[], dict[str, Any]],
        skill_blueprint_protocol: Callable[[], dict[str, Any]],
        skill_file_bundle_protocol: Callable[[], dict[str, Any]],
    ) -> None:
        super().__init__(catalog, transport)
        self.default_skill_spec = default_skill_spec
        self.default_skill_blueprint = default_skill_blueprint
        self.default_skill_package_files = default_skill_package_files
        self.skill_package_protocol = skill_package_protocol
        self.skill_blueprint_protocol = skill_blueprint_protocol
        self.skill_file_bundle_protocol = skill_file_bundle_protocol

    def plan_skill_blueprint(
        self,
        provider_id: str | None,
        task: dict[str, Any],
        context: dict[str, Any],
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        provider = self.catalog.get_provider(provider_id)
        if provider["type"] == "mock":
            trace = None
            if debug:
                prompt = build_skill_blueprint_prompt(task, context, self.skill_blueprint_protocol())
                trace = build_planner_trace(
                    messages=[
                        {"role": "system", "content": "You are a strict JSON planner. Return valid JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                    raw_response=json.dumps(self.default_skill_blueprint(task), ensure_ascii=False),
                    label="skill_blueprint",
                )
            return {
                "providerId": provider["id"],
                "mode": "mock",
                "model": provider["model"],
                "blueprint": self.default_skill_blueprint(task),
                "meta": {
                    "configured": True,
                    "reason": "mock-provider",
                    "baseUrl": provider.get("baseUrl"),
                    **({"trace": trace} if trace else {}),
                },
            }

        self.ensure_live_provider(provider)
        prompt = build_skill_blueprint_prompt(task, context, self.skill_blueprint_protocol())
        request_messages = [
            {"role": "system", "content": "You are a strict JSON planner. Return valid JSON only."},
            {"role": "user", "content": prompt},
        ]
        body = self.transport.chat_completion(provider, request_messages)
        raw_content = self.transport.extract_content(body)
        trace = build_planner_trace(messages=request_messages, raw_response=raw_content, label="skill_blueprint") if debug else None
        meta = {"configured": True, "baseUrl": provider["baseUrl"], "tokenUsage": body.get("usage")}
        if trace:
            meta["trace"] = trace
        try:
            blueprint = self.transport.extract_json_object(
                raw_content,
                "Skill blueprint planner returned empty content.",
                "Skill blueprint planner did not return valid JSON.",
            )
        except RuntimeError as error:
            raise PlannerTraceError(str(error), trace=trace, meta=meta, stage="skill_blueprint") from error
        return {
            "providerId": provider["id"],
            "mode": "live",
            "model": provider["model"],
            "blueprint": blueprint,
            "meta": meta,
        }

    def materialize_skill_package_files(
        self,
        provider_id: str | None,
        task: dict[str, Any],
        blueprint: dict[str, Any],
        context: dict[str, Any],
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        provider = self.catalog.get_provider(provider_id)
        if provider["type"] == "mock":
            implementation_files = self.default_skill_package_files(task)
            trace = None
            if debug:
                prompt = build_skill_file_materialization_prompt(task, context, blueprint, self.skill_file_bundle_protocol())
                trace = build_planner_trace(
                    messages=[
                        {"role": "system", "content": "You are a strict JSON planner. Return valid JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                    raw_response=json.dumps({"implementationFiles": implementation_files}, ensure_ascii=False),
                    label="skill_files",
                )
            return {
                "providerId": provider["id"],
                "mode": "mock",
                "model": provider["model"],
                "implementationFiles": implementation_files,
                "meta": {
                    "configured": True,
                    "reason": "mock-provider",
                    "baseUrl": provider.get("baseUrl"),
                    **({"trace": trace} if trace else {}),
                },
            }

        self.ensure_live_provider(provider)
        prompt = build_skill_file_materialization_prompt(task, context, blueprint, self.skill_file_bundle_protocol())
        request_messages = [
            {"role": "system", "content": "You are a strict JSON planner. Return valid JSON only."},
            {"role": "user", "content": prompt},
        ]
        body = self.transport.chat_completion(provider, request_messages)
        raw_content = self.transport.extract_content(body)
        trace = build_planner_trace(messages=request_messages, raw_response=raw_content, label="skill_files") if debug else None
        meta = {"configured": True, "baseUrl": provider["baseUrl"], "tokenUsage": body.get("usage")}
        if trace:
            meta["trace"] = trace
        try:
            bundle = self.transport.extract_json_object(
                raw_content,
                "Skill file materializer returned empty content.",
                "Skill file materializer did not return valid JSON.",
            )
            implementation_files = bundle.get("implementationFiles")
            if not isinstance(implementation_files, list):
                raise RuntimeError("Skill file materializer returned invalid implementationFiles.")
        except RuntimeError as error:
            raise PlannerTraceError(str(error), trace=trace, meta=meta, stage="skill_files") from error
        return {
            "providerId": provider["id"],
            "mode": "live",
            "model": provider["model"],
            "implementationFiles": implementation_files,
            "meta": meta,
        }

    def plan_skill_build(
        self,
        provider_id: str | None,
        task: dict[str, Any],
        context: dict[str, Any],
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        blueprint_plan = self.plan_skill_blueprint(provider_id, task, context, debug=debug)
        blueprint = blueprint_plan["blueprint"]
        if not blueprint.get("buildable", True):
            return {
                "providerId": blueprint_plan["providerId"],
                "mode": blueprint_plan["mode"],
                "model": blueprint_plan["model"],
                "spec": {**blueprint, "implementation": {**dict(blueprint.get("implementation") or {}), "files": []}},
                "meta": blueprint_plan.get("meta", {}),
            }
        file_plan = self.materialize_skill_package_files(provider_id, task, blueprint, context, debug=debug)
        implementation = blueprint.get("implementation") if isinstance(blueprint.get("implementation"), dict) else {}
        return {
            "providerId": file_plan["providerId"],
            "mode": file_plan["mode"],
            "model": file_plan["model"],
            "spec": {**blueprint, "implementation": {**implementation, "files": file_plan["implementationFiles"]}},
            "meta": {
                "configured": file_plan.get("meta", {}).get("configured", True),
                "baseUrl": file_plan.get("meta", {}).get("baseUrl"),
                "blueprint": blueprint_plan.get("meta", {}),
                "files": file_plan.get("meta", {}),
            },
        }
