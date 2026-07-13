from __future__ import annotations

from pathlib import Path
from typing import Any

from ..shared import settings
from .builder import SkillPackageBuilder
from .catalog import PublishedSkillCatalog
from .execution import SkillExecutionService
from .external import ExternalSkillExecutionService, ExternalSkillRegistry
from .native import SkillMetadataLoader, SkillPermissionLoader, SkillProjector
from .runtime_policy import SkillRuntimePolicy


class SkillRuntime:
    def __init__(
        self,
        published_dir: Path | None = None,
        execution: Any | None = None,
        data_dir: Path | None = None,
        scene_runs_dir: Path | None = None,
        scene_profile_id: str | None = None,
        tool_approval_requests: Any | None = None,
    ) -> None:
        if execution is None:
            raise RuntimeError("SkillRuntime requires a local execution service.")
        self.published_dir = published_dir or settings.published_skills_dir
        self.external_dir = settings.external_skills_dir
        self.local_execution = execution
        self.data_dir = data_dir or settings.data_dir
        self.scene_runs_dir = scene_runs_dir or settings.scene_skill_runs_dir
        self.scene_profile_id = scene_profile_id or settings.scene_default_profile
        self.tool_approval_requests = tool_approval_requests

        self.metadata_loader = SkillMetadataLoader()
        self.permission_loader = SkillPermissionLoader()
        self.projector = SkillProjector()
        self.catalog = PublishedSkillCatalog(
            self.published_dir,
            metadata_loader=self.metadata_loader,
            permission_loader=self.permission_loader,
            projector=self.projector,
        )
        self.external_registry = ExternalSkillRegistry(self.external_dir)
        self.external_execution = ExternalSkillExecutionService(
            self.external_registry,
            self.tool_approval_requests,
            self.data_dir / "external_skill_runs",
        )
        self.policy = SkillRuntimePolicy(self.data_dir)
        self.builder = SkillPackageBuilder(
            metadata_loader=self.metadata_loader,
            permission_loader=self.permission_loader,
            projector=self.projector,
        )
        self.execution = SkillExecutionService(
            execution=self.local_execution,
            scene_runs_dir=self.scene_runs_dir,
            scene_profile_id=self.scene_profile_id,
            catalog=self.catalog,
            policy=self.policy,
            tool_approval_requests=self.tool_approval_requests,
        )

    def init(self) -> None:
        self.catalog.init()
        self.external_registry.init()
        self.external_execution.init()
        self.execution.init()

    def list_published_skills(self) -> list[dict[str, Any]]:
        return self.catalog.list_published_skills()

    def list_capability_entries(self) -> list[dict[str, Any]]:
        return [*self.catalog.list_capability_entries(), *self.external_registry.list_capability_entries()]

    def available_capabilities(self) -> list[dict[str, Any]]:
        return [*self.catalog.available_capabilities(), *self.external_registry.available_capabilities()]

    def available_routing_capabilities(self) -> list[dict[str, Any]]:
        return [*self.catalog.available_routing_capabilities(), *self.external_registry.available_capabilities()]

    def resolve_skill(self, label: str) -> dict[str, Any] | None:
        return self.catalog.resolve_skill(label) or self.external_registry.get(label)

    def list_external_skills(self) -> list[dict[str, Any]]:
        return self.external_registry.list_skills()

    def resolve_external_skill(self, skill_id: str) -> dict[str, Any] | None:
        return self.external_registry.get(skill_id)

    def build_skill_package(self, skill_spec: dict[str, Any], workspace_path: Path) -> dict[str, Any]:
        return self.builder.build_skill_package(skill_spec, workspace_path)

    def test_skill_package(self, package_root: Path, profile_id: str | None = None) -> dict[str, Any]:
        return self.execution.test_skill_package(package_root, profile_id)

    def publish_skill(self, skill_package_record: dict[str, Any]) -> dict[str, Any]:
        return self.catalog.publish_skill(skill_package_record)

    def execute_skill(self, label: str, payload: dict[str, Any]) -> dict[str, Any]:
        if self.resolve_external_skill(label):
            request = self.external_execution.request_execution(label, payload, source={"surface": "scene"})
            return {
                "ok": False,
                "state": "needs_approval",
                "error": {
                    "code": "external_skill_approval_required",
                    "message": "外部 skill 需要先由主人批准后才能运行。",
                    "requestId": request["id"],
                },
            }
        return self.execution.execute_skill(label, payload)

    def approve_external_skill_request(self, request_id: str) -> dict[str, Any]:
        return self.external_execution.approve_and_run(request_id)

    def reject_external_skill_request(self, request_id: str) -> dict[str, Any]:
        return self.external_execution.reject(request_id)

    def approve_tool_request(self, request_id: str) -> dict[str, Any]:
        if self.tool_approval_requests is None:
            raise RuntimeError("Tool approval request repository is not configured.")
        request = self.tool_approval_requests.get(request_id)
        if not request:
            raise KeyError(f"Tool approval request not found: {request_id}")
        if request.get("kind") == "external_skill_run":
            return self.external_execution.approve_and_run(request_id)
        if request.get("status") != "pending":
            raise ValueError("Tool approval request has already been handled.")
        return self.tool_approval_requests.update(request_id, {"status": "approved"})

    def reject_tool_request(self, request_id: str) -> dict[str, Any]:
        if self.tool_approval_requests is None:
            raise RuntimeError("Tool approval request repository is not configured.")
        request = self.tool_approval_requests.get(request_id)
        if not request:
            raise KeyError(f"Tool approval request not found: {request_id}")
        if request.get("kind") == "external_skill_run":
            return self.external_execution.reject(request_id)
        if request.get("status") != "pending":
            raise ValueError("Tool approval request has already been handled.")
        return self.tool_approval_requests.update(request_id, {"status": "rejected"})
