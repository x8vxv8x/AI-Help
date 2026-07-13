from __future__ import annotations

from typing import Any

from .capabilities import CapabilityRegistry, CapabilityRequest
from .execution_handlers import build_capability_handlers
from .permissions import PermissionEngine
from .profiles import ExecutionProfileRegistry
from .tool_protocol import ToolProtocolRegistry, build_tool_protocol_registry


class CapabilityExecutor:
    def __init__(
        self,
        capabilities: CapabilityRegistry,
        permissions: PermissionEngine,
        profiles: ExecutionProfileRegistry,
        repositories: Any,
        execution: Any,
        skill_runtime: Any,
        tool_protocol: ToolProtocolRegistry | None = None,
    ) -> None:
        self.capabilities = capabilities
        self.permissions = permissions
        self.profiles = profiles
        self.repositories = repositories
        self.execution = execution
        self.skill_runtime = skill_runtime
        self.tool_protocol = tool_protocol or build_tool_protocol_registry()
        self.memory = None
        self._capability_handlers = build_capability_handlers(self)

    def execute(self, request: CapabilityRequest | dict[str, Any]) -> dict[str, Any]:
        if isinstance(request, dict):
            request = CapabilityRequest(**request)
        decision = self.permissions.decide(request)
        if decision.effect != "allow":
            raise PermissionError(f'{request.capability_id}: {decision.reason}')
        capability_handler = self._capability_handlers.get(request.capability_id)
        if not capability_handler:
            raise KeyError(f"Capability handler not found: {request.capability_id}")
        result = capability_handler(request, decision)
        if isinstance(result, dict):
            lifecycle = self.tool_protocol.get(request.capability_id)
            result.setdefault(
                "execution",
                {
                    "capabilityId": request.capability_id,
                    "profileId": decision.profile_id,
                    "permissionReason": decision.reason,
                    "constraints": decision.constraints,
                    "toolLifecycle": lifecycle.to_contract_dict() if lifecycle else None,
                },
            )
        return result

    def list_public_capabilities(self) -> list[dict[str, Any]]:
        return self.capabilities.list_public()

    def list_scene_capabilities(self) -> list[dict[str, Any]]:
        return self.capabilities.list_scene_capabilities()

    def list_scene_routing_capabilities(self) -> list[dict[str, Any]]:
        return self.capabilities.list_scene_routing_capabilities()

    def resolve_scene_capability(self, capability_id: str | None) -> str | None:
        return self.capabilities.resolve_scene_capability(capability_id)

    def list_tool_contracts(self) -> list[dict[str, Any]]:
        return self.tool_protocol.list_contracts()

    def attach_memory(self, memory: Any) -> None:
        self.memory = memory
