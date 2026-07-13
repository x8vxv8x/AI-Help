from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from ..core.host_file_access import HostFileAccessService
from ..shared import make_id, settings
from ..utils import ensure_dir, read_json, write_json
from .catalog import PublishedSkillCatalog
from .runtime_policy import SkillRuntimePolicy


class SkillExecutionService:
    def __init__(
        self,
        *,
        execution: Any,
        scene_runs_dir: Path,
        scene_profile_id: str,
        catalog: PublishedSkillCatalog,
        policy: SkillRuntimePolicy,
        tool_approval_requests: Any | None = None,
    ) -> None:
        self.execution = execution
        self.scene_runs_dir = scene_runs_dir
        self.scene_profile_id = scene_profile_id
        self.catalog = catalog
        self.policy = policy
        self.host_access = HostFileAccessService(
            root_dir=settings.root_dir,
            local_dir=settings.local_dir,
            requests=tool_approval_requests,
        )

    def init(self) -> None:
        ensure_dir(self.scene_runs_dir)

    def test_skill_package(self, package_root: Path, profile_id: str | None = None) -> dict[str, Any]:
        skill = self.catalog.projector.project(
            package_root,
            self.catalog.metadata_loader.load(package_root),
            self.catalog.permission_loader.load(package_root),
        )
        runtime_env = self.policy.runtime_env()
        runtime_env.update(self.policy.prepare_runtime_env(package_root, skill))
        validation_command = list((skill.get("validationProjection") or {}).get("command") or [])
        if not validation_command:
            return {
                "ok": True,
                "stdout": "",
                "stderr": "",
                "returncode": 0,
                "reportPath": "",
                "report": {"ok": True, "reason": "validation_skipped"},
            }
        completed = self.execution.run_command(
            package_root,
            validation_command,
            env=runtime_env,
            timeout=45,
            profile_id=profile_id or skill.get("executionProfile") or settings.platform_default_profile,
        )
        report_path = package_root / "implementation" / "validation-report.json"
        validation_report = read_json(report_path, {}) if report_path.exists() else {}
        return {
            "ok": completed["ok"],
            "stdout": completed["stdout"],
            "stderr": completed["stderr"],
            "returncode": completed["returncode"],
            "reportPath": str(report_path) if report_path.exists() else "",
            "report": validation_report,
        }

    def execute_skill(self, label: str, payload: dict[str, Any]) -> dict[str, Any]:
        skill = self.catalog.resolve_skill(label)
        if not skill:
            raise KeyError(f"Published skill not found: {label}")

        published_skill_dir = self.catalog.resolve_published_skill_dir(skill)
        run_root = self.scene_runs_dir / make_id("scene_skill", skill["label"])
        if run_root.exists():
            shutil.rmtree(run_root)
        shutil.copytree(published_skill_dir, run_root)
        ensure_dir(run_root / "implementation" / "inputs")
        ensure_dir(run_root / "implementation" / "outputs")

        binding_result = self._prepare_scene_payload(skill, payload, run_root)
        if binding_result["state"] != "ready":
            return {
                "ok": False,
                "state": binding_result["state"],
                "error": {
                    "code": binding_result["code"],
                    "message": binding_result["message"],
                    "bindings": binding_result.get("bindings", []),
                },
            }

        input_path = run_root / "runtime_input.json"
        write_json(input_path, binding_result["payload"])
        runtime_env = self.policy.runtime_env()
        runtime_env.update(self.policy.prepare_runtime_env(run_root, skill))
        runtime_projection = skill.get("runtimeProjection") if isinstance(skill.get("runtimeProjection"), dict) else {}

        completed = self.execution.run_command(
            run_root,
            [*list(runtime_projection.get("entryCommand") or []), "runtime_input.json"],
            env=runtime_env,
            timeout=45,
            profile_id=skill.get("executionProfile") or self.scene_profile_id,
        )
        if not completed["ok"]:
            raise RuntimeError(completed["stderr"] or completed["stdout"] or "Skill execution failed.")
        try:
            result = json.loads(completed["stdout"])
        except json.JSONDecodeError as error:
            raise RuntimeError(f"Skill output is not valid JSON: {completed['stdout']}") from error
        artifacts = self._collect_output_artifacts(run_root, skill)
        if artifacts:
            result["artifacts"] = artifacts
        return result

    def _prepare_scene_payload(self, skill: dict[str, Any], payload: Any, run_root: Path) -> dict[str, Any]:
        rewritten = dict(payload) if isinstance(payload, dict) else {"value": payload}
        rewritten["__skill_id"] = skill.get("label") or skill.get("id")
        bindings: dict[str, Any] = {}
        pending: list[dict[str, Any]] = []
        approvals: list[dict[str, Any]] = []
        host_bindings = (skill.get("permissionProjection") or {}).get("hostBindings", []) if isinstance(skill.get("permissionProjection"), dict) else []
        for binding in host_bindings:
            record = self._resolve_binding(binding, rewritten, run_root)
            name = str(binding.get("name") or binding.get("field") or f"binding_{len(bindings) + 1}")
            bindings[name] = record
            if record.get("state") == "needs_approval":
                approvals.append(record)
            elif record.get("state") != "bound":
                pending.append(record)
        rewritten["__bindings"] = bindings
        if approvals:
            item = approvals[0]
            return {
                "state": "needs_approval",
                "code": "host_file_approval_required",
                "message": item.get("message") or "技能需要先获得宿主机文件访问批准。",
                "bindings": approvals,
                "requestId": item.get("requestId"),
            }
        if pending:
            missing_names = ", ".join(item.get("name", "binding") for item in pending)
            return {
                "state": "needs_binding",
                "code": "needs_binding",
                "message": f"技能需要先绑定输入资源：{missing_names}。",
                "bindings": pending,
            }
        return {"state": "ready", "payload": rewritten}

    def _resolve_binding(self, binding: dict[str, Any], payload: dict[str, Any], run_root: Path) -> dict[str, Any]:
        name = str(binding.get("name") or binding.get("field") or "binding").strip() or "binding"
        primitive = str(binding.get("primitive") or "").strip()
        if primitive == "host_file.bind_readonly":
            return self._bind_host_file(binding, payload, run_root, name)
        return {
            "name": name,
            "primitive": primitive or "unknown",
            "state": "needs_binding",
            "reason": "primitive_not_supported",
            "message": f"平台暂不支持 primitive: {primitive or 'unknown'}",
        }

    def _bind_host_file(self, binding: dict[str, Any], payload: dict[str, Any], run_root: Path, name: str) -> dict[str, Any]:
        field = str(binding.get("field") or "path").strip() or "path"
        raw_value = payload.get(field)
        if not raw_value:
            return {
                "name": name,
                "primitive": "host_file.bind_readonly",
                "state": "needs_binding",
                "reason": "missing_input",
                "message": f"字段 {field} 尚未提供。",
                "field": field,
            }
        access = self.host_access.authorize(
            capability_id="scene.skill.execute",
            operation="bind_host_file_readonly",
            raw_path=str(raw_value),
            payload={"field": field, "binding": binding, "value": raw_value},
            source={"surface": "scene_skill", "skillId": payload.get("__skill_id"), "field": field},
        )
        if access.get("state") == "invalid":
            return {
                "name": name,
                "primitive": "host_file.bind_readonly",
                "state": "needs_binding",
                "reason": str(access.get("code") or "invalid_path"),
                "message": str(access.get("message") or "宿主机路径无效。"),
                "field": field,
                "sourcePath": str(raw_value),
            }
        if access.get("state") == "needs_approval":
            request = access.get("approvalRequest") or {}
            resolved = access.get("resolved")
            requested_path = str(resolved.host_path) if resolved else str(raw_value)
            return {
                "name": name,
                "primitive": "host_file.bind_readonly",
                "state": "needs_approval",
                "reason": "host_file_approval_required",
                "message": f"宿主机路径超出 local/user_files 安全区，需要主人先审核批准：{requested_path}",
                "field": field,
                "sourcePath": requested_path,
                "requestId": request.get("id"),
            }
        host_path = access["resolved"].host_path
        approval_request = access.get("approvalRequest") or {}
        approved_override = approval_request.get("status") == "approved"
        if not approved_override and not self._path_allowed(host_path, binding):
            return {
                "name": name,
                "primitive": "host_file.bind_readonly",
                "state": "needs_binding",
                "reason": "path_not_allowed",
                "message": f"宿主机路径不在允许目录内：{host_path}",
                "field": field,
                "sourcePath": str(host_path),
            }
        if not host_path.exists():
            return {
                "name": name,
                "primitive": "host_file.bind_readonly",
                "state": "needs_binding",
                "reason": "path_not_found",
                "message": f"宿主机路径不存在：{host_path}",
                "field": field,
                "sourcePath": str(host_path),
            }
        if not host_path.is_file():
            return {
                "name": name,
                "primitive": "host_file.bind_readonly",
                "state": "needs_binding",
                "reason": "not_a_file",
                "message": f"宿主机路径不是文件：{host_path}",
                "field": field,
                "sourcePath": str(host_path),
            }

        container_path = str(binding.get("target") or "/workspace/implementation/inputs/requested_file.txt").strip()
        artifact_rel = self._workspace_relative_path(container_path)
        artifact_path = run_root / artifact_rel
        ensure_dir(artifact_path.parent)
        shutil.copy2(host_path, artifact_path)

        metadata = {
            "originalName": host_path.name,
            "originalExtension": host_path.suffix.lower(),
            "sizeBytes": host_path.stat().st_size,
        }
        return {
            "name": name,
            "primitive": "host_file.bind_readonly",
            "state": "bound",
            "field": field,
            "sourcePath": str(host_path),
            "path": str(artifact_path),
            "stagedPath": str(artifact_path),
            "metadata": metadata,
        }

    def _collect_output_artifacts(self, run_root: Path, skill: dict[str, Any]) -> list[dict[str, Any]]:
        collected: list[dict[str, Any]] = []
        runtime_projection = skill.get("runtimeProjection") if isinstance(skill.get("runtimeProjection"), dict) else {}
        for item in runtime_projection.get("outputDescriptors", []):
            raw_path = str(item.get("path") or "").strip()
            if not raw_path:
                continue
            normalized_path = raw_path if raw_path.startswith("/") else f"/{raw_path}"
            container_path = normalized_path if normalized_path.startswith("/workspace/") else f"/workspace{normalized_path}"
            local_path = run_root / self._workspace_relative_path(container_path)
            artifact = {
                "name": item.get("name") or local_path.name,
                "kind": item.get("kind") or "file",
                "path": container_path,
                "exists": local_path.exists(),
            }
            if local_path.exists():
                if artifact["kind"] == "json":
                    artifact["content"] = read_json(local_path, {})
                else:
                    artifact["content"] = local_path.read_text(encoding="utf-8")
            collected.append(artifact)
        return collected

    def _workspace_relative_path(self, container_path: str) -> Path:
        normalized = container_path.strip()
        if not normalized.startswith("/workspace/"):
            raise ValueError(f"Binding path must live under /workspace: {container_path}")
        relative = normalized.removeprefix("/workspace/").strip("/")
        if not relative:
            raise ValueError(f"Binding path cannot target /workspace root: {container_path}")
        return Path(relative)

    def _path_allowed(self, host_path: Path, binding: dict[str, Any]) -> bool:
        policy = str(binding.get("policy") or "user_files").strip() or "user_files"
        if policy != "user_files":
            return False
        allowed_root = (settings.local_dir / "user_files").resolve()
        candidate = host_path.resolve()
        return candidate == allowed_root or allowed_root in candidate.parents
