from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .capabilities import CapabilityRegistry, CapabilityRequest
from .profiles import ExecutionProfileRegistry
from .tool_protocol import ToolProtocolRegistry, build_tool_protocol_registry


@dataclass(frozen=True)
class PermissionDecision:
    effect: str
    reason: str
    profile_id: str | None
    constraints: dict[str, Any]


class PermissionEngine:
    def __init__(
        self,
        capabilities: CapabilityRegistry,
        profiles: ExecutionProfileRegistry,
        root_dir: Path,
        runtime_dir: Path,
        data_dir: Path,
        tool_protocol: ToolProtocolRegistry | None = None,
    ) -> None:
        self.capabilities = capabilities
        self.profiles = profiles
        self.root_dir = root_dir.resolve()
        self.runtime_dir = runtime_dir.resolve()
        self.data_dir = data_dir.resolve()
        self.tool_protocol = tool_protocol or build_tool_protocol_registry()
        self._hooks: list[Any] = []

    def register_hook(self, hook) -> None:
        self._hooks.append(hook)

    def decide(self, request: CapabilityRequest) -> PermissionDecision:
        spec = self.capabilities.require(request.capability_id)
        profile_id = request.profile_id or spec.default_profile

        runtime_rule = self._runtime_rule_check(request)
        if runtime_rule:
            return runtime_rule

        if request.actor not in spec.allowed_actors:
            return PermissionDecision("deny", "actor_not_allowed", profile_id, {})

        if spec.approval_required and not request.approved:
            return PermissionDecision("ask", "approval_required", profile_id, {})

        profile = None
        if profile_id:
            profile = self.profiles.get(profile_id)
            if spec.allowed_profiles and profile_id not in spec.allowed_profiles:
                return PermissionDecision("deny", "profile_not_allowed", profile_id, {})
            if spec.id not in profile.allowed_capabilities:
                return PermissionDecision("deny", "capability_not_allowed_for_profile", profile_id, {})

        path_error = self._validate_paths(request.payload)
        if path_error:
            return PermissionDecision("deny", path_error, profile_id, {})

        tool_rule = self._tool_policy_check(request)
        if tool_rule:
            return tool_rule

        hook_rule = self._hook_check(request, profile_id)
        if hook_rule:
            return hook_rule

        return PermissionDecision(
            "allow",
            "allowed",
            profile_id,
            {
                "executionCapabilities": list(profile.execution_capabilities) if profile else [],
                "browserEnabled": bool(profile.browser_enabled) if profile else False,
                "toolLifecycle": self._tool_constraints(request.capability_id),
            },
        )

    def _runtime_rule_check(self, request: CapabilityRequest) -> PermissionDecision | None:
        context = request.context or {}
        rules = context.get("permissionRules") if isinstance(context.get("permissionRules"), dict) else {}
        denied_capabilities = set(rules.get("denyCapabilities") or [])
        if request.capability_id in denied_capabilities:
            return PermissionDecision("deny", "runtime_rule_denied_capability", request.profile_id, {})
        allow_network = rules.get("allowNetwork")
        tool_constraints = self._tool_constraints(request.capability_id)
        if allow_network is False and tool_constraints.get("needsNetwork"):
            return PermissionDecision("deny", "runtime_rule_network_denied", request.profile_id, tool_constraints)
        return None

    def _tool_policy_check(self, request: CapabilityRequest) -> PermissionDecision | None:
        constraints = self._tool_constraints(request.capability_id)
        if not constraints:
            return None
        context = request.context or {}
        if constraints.get("destructive") and context.get("denyDestructive") is True:
            return PermissionDecision("deny", "destructive_action_denied", request.profile_id, constraints)
        return None

    def _hook_check(self, request: CapabilityRequest, profile_id: str | None) -> PermissionDecision | None:
        for hook in self._hooks:
            result = hook(request, self._tool_constraints(request.capability_id))
            if isinstance(result, PermissionDecision):
                return result
            if isinstance(result, dict) and result.get("effect") in {"deny", "ask"}:
                return PermissionDecision(
                    str(result["effect"]),
                    str(result.get("reason") or "permission_hook"),
                    profile_id,
                    dict(result.get("constraints") or {}),
                )
        return None

    def _tool_constraints(self, capability_id: str) -> dict[str, Any]:
        spec = self.tool_protocol.get(capability_id)
        if not spec:
            return {}
        return {
            "riskLevel": spec.risk_level,
            "readOnly": spec.read_only,
            "destructive": spec.destructive,
            "concurrencySafe": spec.concurrency_safe,
            "needsNetwork": spec.needs_network,
            "hostOperations": list(spec.host_operations),
        }

    def _validate_paths(self, payload: dict[str, Any]) -> str | None:
        for key in ("workspace_path", "workspacePath", "package_root", "packageRoot"):
            value = payload.get(key)
            if not value:
                continue
            candidate = Path(str(value)).resolve()
            allowed = (
                candidate == self.runtime_dir
                or self.runtime_dir in candidate.parents
                or candidate == self.root_dir
                or self.root_dir in candidate.parents
            )
            if not allowed:
                return f"{key}_outside_project"
        return None
