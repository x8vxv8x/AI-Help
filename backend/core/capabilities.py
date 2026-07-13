from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..shared import settings
from .extension_protocol import build_builtin_capability_entry
from .tool_protocol import build_tool_protocol_registry


@dataclass(frozen=True)
class CapabilitySpec:
    id: str
    label: str
    owner: str
    description: str
    kind: str
    routing_description: str = ""
    default_profile: str | None = None
    allowed_profiles: tuple[str, ...] = ()
    allowed_actors: tuple[str, ...] = ("scene", "platform", "system", "webui")
    approval_required: bool = False
    exposed_to_scene: bool = False
    input_schema: dict[str, Any] = field(default_factory=dict)
    risk_level: str = "low"
    read_only: bool = True
    destructive: bool = False
    concurrency_safe: bool = True
    needs_network: bool = False
    observability: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CapabilityRequest:
    actor: str
    capability_id: str
    payload: dict[str, Any]
    profile_id: str | None = None
    context: dict[str, Any] | None = None
    approved: bool = False


class CapabilityRegistry:
    def __init__(self, specs: list[CapabilitySpec], skill_runtime: Any | None = None) -> None:
        self._specs = {spec.id: spec for spec in specs}
        self.skill_runtime = skill_runtime

    def get(self, capability_id: str) -> CapabilitySpec | None:
        return self._specs.get(capability_id)

    def require(self, capability_id: str) -> CapabilitySpec:
        spec = self.get(capability_id)
        if not spec:
            raise KeyError(f"Capability not found: {capability_id}")
        return spec

    def list_specs(self) -> list[CapabilitySpec]:
        return list(self._specs.values())

    def list_public(self) -> list[dict[str, Any]]:
        return [item for item in self._registered_capabilities() if item.get("managementVisible", True)]

    def list_scene_capabilities(self) -> list[dict[str, Any]]:
        capabilities = [
            {
                "id": "general_chat",
                "label": "general_chat",
                "kind": "core",
                "description": "场景核的基础多轮中文对话能力。",
                "routingDescription": "处理不依赖外部工具或技能的普通对话、解释、建议和直接回答。",
                "inputSchema": {},
            }
        ]
        capabilities.extend(
            {
                "id": item["id"],
                "label": item["label"],
                "kind": item["kind"],
                "description": item.get("description", ""),
                "routingDescription": item.get("routingDescription") or item.get("description", ""),
                "inputSchema": item.get("inputSchema", {}),
                "sourceType": item.get("sourceType"),
                "sourceKind": item.get("sourceKind"),
                "canonicalCapability": item.get("canonicalCapability"),
                "lifecycle": item.get("lifecycle", {}),
            }
            for item in self._registered_capabilities()
            if item.get("sceneVisible")
        )

        deduped: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in capabilities:
            label = str(item.get("label") or "").strip()
            if not label or label in seen:
                continue
            seen.add(label)
            deduped.append(item)
        return deduped

    def list_scene_routing_capabilities(self) -> list[dict[str, Any]]:
        capabilities = [
            {
                "id": "general_chat",
                "label": "general_chat",
                "kind": "core",
                "routingDescription": "处理不依赖外部工具或技能的普通对话、解释、建议和直接回答。",
            }
        ]
        capabilities.extend(
            {
                "id": item["id"],
                "label": item["label"],
                "kind": item["kind"],
                "routingDescription": item.get("routingDescription") or item.get("description", ""),
                "inputSchema": item.get("inputSchema", {}),
                "sourceType": item.get("sourceType"),
                "sourceKind": item.get("sourceKind"),
                "canonicalCapability": item.get("canonicalCapability"),
                "lifecycle": item.get("lifecycle", {}),
            }
            for item in self._registered_capabilities()
            if item.get("sceneVisible")
        )

        deduped: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in capabilities:
            label = str(item.get("label") or "").strip()
            if not label or label in seen:
                continue
            seen.add(label)
            deduped.append(item)
        return deduped

    def resolve_scene_capability(self, capability_id: str | None) -> str | None:
        if not capability_id:
            return None
        normalized = str(capability_id).strip()
        if not normalized:
            return None
        spec = self.get(normalized)
        if spec and spec.exposed_to_scene:
            return normalized
        if self.skill_runtime and self.skill_runtime.resolve_skill(normalized):
            return normalized
        return None

    def _registered_capabilities(self) -> list[dict[str, Any]]:
        items = [build_builtin_capability_entry(spec) for spec in self.list_specs()]
        if self.skill_runtime:
            if hasattr(self.skill_runtime, "list_capability_entries"):
                items.extend(self.skill_runtime.list_capability_entries())
            else:
                items.extend(self.skill_runtime.available_capabilities())
        deduped: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in items:
            label = str(item.get("label") or "").strip()
            if not label or label in seen:
                continue
            seen.add(label)
            deduped.append(item)
        return deduped


def build_capability_registry(skill_runtime: Any | None = None) -> CapabilityRegistry:
    common_profiles = (
        settings.platform_default_profile,
        settings.platform_heavy_profile,
        settings.scene_default_profile,
        settings.scene_browser_profile,
    )
    tool_protocol = build_tool_protocol_registry()
    scene_skill_profiles = tuple(
        profile_id
        for profile_id in (settings.scene_default_profile, settings.scene_browser_profile)
        if profile_id
    )
    tool_specs = [
        CapabilitySpec(
            id=tool.id,
            label=tool.label,
            owner="scene_core",
            description=tool.description,
            routing_description=tool.routing_description,
            kind="tool",
            default_profile=tool.default_profile,
            allowed_profiles=tool.allowed_profiles,
            allowed_actors=("scene",),
            exposed_to_scene=tool.scene_exposed,
            input_schema=tool.input_schema,
            risk_level=tool.risk_level,
            read_only=tool.read_only,
            destructive=tool.destructive,
            concurrency_safe=tool.concurrency_safe,
            needs_network=tool.needs_network,
            observability=tool.observability,
        )
        for tool in tool_protocol.list_specs()
    ]
    return CapabilityRegistry(
        [
            CapabilitySpec(
                id="scene_skill_catalog",
                label="场景技能目录",
                owner="scene_core",
                description="查看当前场景核可用能力目录。",
                routing_description="查看当前场景核可用技能和工具目录，适合询问有哪些能力、支持什么技能。",
                kind="skill",
                allowed_actors=("scene",),
                exposed_to_scene=True,
            ),
            CapabilitySpec(
                id="scene_context_snapshot",
                label="场景上下文快照",
                owner="scene_core",
                description="总结当前会话上下文和最近关注点。",
                routing_description="回顾当前会话上下文、最近话题和最近使用能力，适合让系统总结当前对话状态。",
                kind="skill",
                allowed_actors=("scene",),
                exposed_to_scene=True,
            ),
            CapabilitySpec(
                id="scene_tool_result_answer",
                label="工具结果作答",
                owner="scene_core",
                description="针对需要外部信息的问题，先调用信息型工具，再基于工具结果生成最终回答。",
                routing_description="针对需要外部信息支撑的事实问题，先选信息型工具获取结果，再基于结果直接回答用户。",
                kind="skill",
                allowed_actors=("scene",),
                exposed_to_scene=True,
            ),
            CapabilitySpec(
                id="scene_task_snapshot",
                label="场景任务快照",
                owner="scene_core",
                description="在场景对话中查看最近任务列表。",
                routing_description="查看最近任务列表、任务状态和任务概览，适合询问最近任务情况。",
                kind="skill",
                allowed_actors=("scene",),
                exposed_to_scene=True,
            ),
            CapabilitySpec(
                id="scene_approval_snapshot",
                label="场景审批快照",
                owner="scene_core",
                description="在场景对话中查看审批状态。",
                routing_description="查看最近审批状态和待处理审批，适合询问审批进展。",
                kind="skill",
                allowed_actors=("scene",),
                exposed_to_scene=True,
            ),
            CapabilitySpec(
                id="scene_intel_snapshot",
                label="场景情报快照",
                owner="scene_core",
                description="在场景对话中查看最近沉淀的情报。",
                routing_description="查看最近沉淀的情报、问题回流和能力缺口记录。",
                kind="skill",
                allowed_actors=("scene",),
                exposed_to_scene=True,
            ),
            *tool_specs,
            CapabilitySpec(
                id="scene.skill.execute",
                label="场景技能本机执行",
                owner="scene_core",
                description="在本机开发环境中执行已发布技能。",
                kind="generated_skill",
                default_profile=settings.scene_default_profile,
                allowed_profiles=scene_skill_profiles,
                allowed_actors=("scene",),
            ),
            CapabilitySpec(
                id="workspace.create",
                label="创建工作区",
                owner="platform_core",
                description="为一次运行创建独立工作区。",
                kind="runtime",
                allowed_actors=("platform", "system"),
            ),
            CapabilitySpec(
                id="local_execution.inspect_python_runtime",
                label="Python 运行时探针",
                owner="platform_core",
                description="在本机执行环境中探测 Python 运行时版本。",
                kind="execution",
                default_profile=settings.platform_default_profile,
                allowed_profiles=common_profiles,
                allowed_actors=("platform", "system"),
            ),
            CapabilitySpec(
                id="local_execution.write_experiment_note",
                label="写实验记录",
                owner="platform_core",
                description="在工作区内写入实验记录文档。",
                kind="execution",
                default_profile=settings.platform_default_profile,
                allowed_profiles=(settings.platform_default_profile, settings.platform_heavy_profile),
                allowed_actors=("platform", "system"),
            ),
            CapabilitySpec(
                id="local_execution.write_skill_review",
                label="写技能评审材料",
                owner="platform_core",
                description="在工作区内写出 skill 规格 JSON 和评审摘要。",
                kind="execution",
                default_profile=settings.platform_default_profile,
                allowed_profiles=(settings.platform_default_profile, settings.platform_heavy_profile),
                allowed_actors=("platform", "system"),
            ),
            CapabilitySpec(
                id="skill.build_package",
                label="构建技能包",
                owner="platform_core",
                description="根据 SkillSpec 在工作区内生成技能包。",
                kind="skill_build",
                allowed_actors=("platform", "system"),
            ),
            CapabilitySpec(
                id="skill.test_package",
                label="测试技能包",
                owner="platform_core",
                description="在本机执行环境中运行技能包 smoke test。",
                kind="skill_build",
                default_profile=settings.platform_default_profile,
                allowed_profiles=common_profiles,
                allowed_actors=("platform", "system"),
            ),
            CapabilitySpec(
                id="skill.publish_generated",
                label="发布已生成技能",
                owner="platform_core",
                description="把已测试技能发布到场景技能目录。",
                kind="skill_publish",
                allowed_actors=("platform", "system"),
                approval_required=True,
            ),
        ],
        skill_runtime=skill_runtime,
    )
