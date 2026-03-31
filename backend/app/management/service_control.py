from __future__ import annotations

import shutil
from pathlib import Path

from ...core.control_protocol import build_action_descriptor, build_action_result
from ...shared import settings


class ServiceControlService:
    def __init__(self, sandbox: object) -> None:
        self.sandbox = sandbox

    def list_services(self, memory_status: dict[str, object] | None = None) -> list[dict[str, object]]:
        memory_status = memory_status or {}
        profiles = self.list_profiles()
        return [
            {
                "id": "backend_api",
                "label": "AI-Help 后端",
                "kind": "http_api",
                "status": "running",
                "healthy": True,
                "controlMode": "self_hosted",
                "supportedActions": ["start"],
                "scripts": {"start": "start-backend.ps1"},
            },
            {
                "id": "local_execution",
                "label": "本机执行",
                "kind": "execution",
                "status": "ready",
                "healthy": True,
                "driver": "local-subprocess",
                "availableProfiles": [item["id"] for item in profiles],
                "supportedActions": [],
            },
            {
                "id": "runtime_storage",
                "label": "运行目录",
                "kind": "runtime_storage",
                "status": "ready",
                "healthy": True,
                "supportedActions": ["cleanup"],
                "scripts": {"cleanup": "clean-runtime.ps1"},
            },
        ]

    def get_service(self, service_id: str, memory_status: dict[str, object] | None = None) -> dict[str, object] | None:
        return next((item for item in self.list_services(memory_status) if item.get("id") == service_id), None)

    def list_service_actions(self, service_id: str, memory_status: dict[str, object] | None = None) -> list[dict[str, object]]:
        service = self.get_service(service_id, memory_status)
        if not service:
            return []
        if service_id == "backend_api":
            return [
                build_action_descriptor(
                    action_id="service.start",
                    label="启动后端",
                    description="请求宿主机控制器启动 AI-Help 后端服务。",
                    target_type="service",
                    target_id=service_id,
                    execution_mode="host_bridge",
                    metadata={"script": "start-backend.ps1", "shell": "powershell"},
                ),
            ]
        if service_id == "runtime_storage":
            return [
                build_action_descriptor(
                    action_id="service.cleanup",
                    label="清理运行目录",
                    description="清理运行态数据、工作区和工具执行目录。",
                    target_type="service",
                    target_id=service_id,
                    execution_mode="backend",
                    risk_level="medium",
                    requires_confirmation=True,
                    confirmation_text="此操作会清空运行态目录，确认继续吗？",
                    input_schema={
                        "type": "object",
                        "properties": {
                            "mode": {
                                "type": "string",
                                "enum": ["runtime", "runtime_with_debug", "runtime_with_provider_settings"],
                                "default": "runtime",
                            }
                        },
                    },
                    metadata={"script": "clean-runtime.ps1", "shell": "powershell"},
                ),
            ]
        return []

    def execute_service_action(
        self,
        service_id: str,
        action_id: str,
        payload: dict[str, object] | None = None,
    ) -> dict[str, object]:
        payload = payload or {}
        memory_status = payload.get("memoryStatus") if isinstance(payload.get("memoryStatus"), dict) else None
        service = self.get_service(service_id, memory_status)
        if not service:
            raise KeyError(f"Service not found: {service_id}")
        if service_id == "runtime_storage" and action_id == "service.cleanup":
            mode = str(payload.get("mode") or "runtime")
            cleaned = self._cleanup_runtime(mode)
            service = self.get_service(service_id, memory_status)
            return build_action_result(
                action=action_id,
                entity_type="service",
                entity_id=service_id,
                message="运行目录清理完成。",
                entity=service,
                data={
                    "mode": mode,
                    "executionMode": "backend",
                    "cleanup": cleaned,
                    "audit": {
                        "kind": "service_action",
                        "serviceId": service_id,
                        "actionId": action_id,
                    },
                },
            )
        if action_id == "service.start":
            descriptor = next((item for item in self.list_service_actions(service_id, memory_status) if item.get("actionId") == action_id), None)
            return build_action_result(
                action=action_id,
                entity_type="service",
                entity_id=service_id,
                message="该服务动作需要由宿主机控制器执行。",
                entity=service,
                data={
                    "executionMode": "host_bridge",
                    "hostBridgeRequest": descriptor,
                    "audit": {
                        "kind": "service_action",
                        "serviceId": service_id,
                        "actionId": action_id,
                    },
                },
            )
        raise ValueError(f"Unsupported service action: {service_id}:{action_id}")

    def health_snapshot(self, memory_status: dict[str, object] | None = None) -> dict[str, object]:
        services = self.list_services(memory_status)
        return {
            "ok": all(bool(item.get("healthy")) for item in services if item.get("status") != "disabled"),
            "services": services,
        }

    def list_profiles(self) -> list[dict[str, object]]:
        return self.sandbox.list_profiles()

    def sandbox_status(self) -> dict[str, object]:
        return self.sandbox.describe()

    def paths_snapshot(self) -> dict[str, str]:
        return {
            "rootDir": str(settings.root_dir),
            "debugDir": str(settings.root_dir / "debug"),
            "configDir": str(settings.config_dir),
            "localDir": str(settings.local_dir),
            "localConfigDir": str(settings.local_config_dir),
            "localStateDir": str(settings.local_state_dir),
            "dataDir": str(settings.data_dir),
            "externalSkillsDir": str(settings.external_skills_dir),
            "runtimeDir": str(settings.runtime_dir),
            "workingMemoryDir": str(settings.working_memory_dir),
            "memoryEventsDir": str(settings.memory_events_dir),
        }

    def runtime_maintenance_snapshot(self) -> dict[str, object]:
        return {
            "cleanupScript": "clean-runtime.ps1",
            "startupScripts": {
                "backend": "start-backend.ps1",
            },
            "cleanupModes": [
                {"id": "runtime", "label": "清理运行目录"},
                {"id": "runtime_with_debug", "label": "清理运行目录和调试目录"},
                {"id": "runtime_with_provider_settings", "label": "清理运行目录并移除 provider 本地配置"},
            ],
            "managedDirectories": [
                str(settings.runtime_dir),
                str(settings.data_dir),
                str(settings.tool_runs_dir),
                str(settings.scene_skill_runs_dir),
                str(settings.workspaces_dir),
                str(settings.root_dir / "debug"),
            ],
        }

    def _cleanup_runtime(self, mode: str) -> dict[str, object]:
        if mode not in {"runtime", "runtime_with_debug", "runtime_with_provider_settings"}:
            raise ValueError(f"Unsupported cleanup mode: {mode}")
        include_debug = mode == "runtime_with_debug"
        remove_provider_settings = mode == "runtime_with_provider_settings"
        cleaned: list[str] = []
        self._clear_directory_contents(settings.data_dir / "tasks")
        self._clear_directory_contents(settings.data_dir / "runs")
        self._clear_directory_contents(settings.data_dir / "intel")
        self._clear_directory_contents(settings.data_dir / "sessions")
        self._clear_directory_contents(settings.data_dir / "approvals")
        self._clear_directory_contents(settings.data_dir / "generated_skills")
        cleaned.extend(
            [
                str(settings.data_dir / "tasks"),
                str(settings.data_dir / "runs"),
                str(settings.data_dir / "intel"),
                str(settings.data_dir / "sessions"),
                str(settings.data_dir / "approvals"),
                str(settings.data_dir / "generated_skills"),
            ]
        )
        keep_names = [".gitkeep"]
        if not remove_provider_settings:
            keep_names.append(settings.provider_local_config_path.name)
        self._clear_directory_contents(settings.data_dir, keep_names=keep_names)
        self._clear_directory_contents(settings.workspaces_dir, keep_names=[".gitkeep"])
        self._clear_directory_contents(settings.tool_runs_dir, keep_names=[".gitkeep"])
        self._clear_directory_contents(settings.scene_skill_runs_dir, keep_names=[".gitkeep"])
        cleaned.extend(
            [
                str(settings.data_dir),
                str(settings.workspaces_dir),
                str(settings.tool_runs_dir),
                str(settings.scene_skill_runs_dir),
            ]
        )
        if include_debug:
            self._clear_directory_contents(settings.root_dir / "debug", keep_names=[".gitkeep"])
            cleaned.append(str(settings.root_dir / "debug"))
        if remove_provider_settings:
            for path in (settings.provider_local_config_path, settings.provider_status_path):
                if path.exists():
                    path.unlink()
                    cleaned.append(str(path))
        return {
            "mode": mode,
            "paths": cleaned,
            "includeDebug": include_debug,
            "removeProviderSettings": remove_provider_settings,
        }

    def _clear_directory_contents(self, path: Path, keep_names: list[str] | None = None) -> None:
        keep_names = keep_names or []
        path.mkdir(parents=True, exist_ok=True)
        for child in path.iterdir():
            if child.name in keep_names:
                continue
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
