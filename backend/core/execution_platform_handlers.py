from __future__ import annotations

from pathlib import Path
from typing import Any

from ..shared import settings
from .capabilities import CapabilityRequest
from .execution_handler_base import HandlerBase
from .platform_artifacts import write_experiment_note, write_skill_review


class PlatformCapabilityHandlers(HandlerBase):
    def workspace_create(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        workspace = self.owner.sandbox.create_workspace(request.payload["run_id"], request.payload["task_title"])
        return {"workspacePath": str(workspace)}

    def sandbox_inspect_python_runtime(self, request: CapabilityRequest, decision: Any) -> dict[str, Any]:
        workspace_path = Path(request.payload["workspace_path"])
        completed = self.owner.sandbox.run_command(
            decision.profile_id or settings.platform_default_profile,
            workspace_path,
            self.owner.sandbox.python_command("-c", "import platform; print(platform.python_version())"),
            timeout=15,
        )
        return {"ok": completed["ok"], "actionId": "inspect_python_runtime", "output": completed["stdout"] or completed["stderr"], "driver": "shipyard-neo"}

    def sandbox_write_experiment_note(self, request: CapabilityRequest, decision: Any) -> dict[str, Any]:
        workspace_path = Path(request.payload["workspace_path"])
        return write_experiment_note(workspace_path, request.payload["note"])

    def sandbox_write_skill_review(self, request: CapabilityRequest, decision: Any) -> dict[str, Any]:
        workspace_path = Path(request.payload["workspace_path"])
        return write_skill_review(workspace_path, request.payload["skill"])

    def skill_build_package(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        return self.owner.skill_runtime.build_skill_package(request.payload["spec"], Path(request.payload["workspace_path"]))

    def skill_test_package(self, request: CapabilityRequest, decision: Any) -> dict[str, Any]:
        return self.owner.skill_runtime.test_skill_package(Path(request.payload["package_root"]), decision.profile_id)

    def skill_publish_generated(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        return self.owner.skill_runtime.publish_skill(request.payload["skill_package"])
