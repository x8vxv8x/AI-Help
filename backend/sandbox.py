from __future__ import annotations

import os
import subprocess
import time
from collections import deque
from pathlib import Path
from typing import Any

from .core.profiles import SandboxProfileRegistry, build_profile_registry
from .shared import settings
from .utils import ensure_dir, safe_slug


class SandboxManager:
    def __init__(
        self,
        workspaces_dir: Path | None = None,
        profiles: SandboxProfileRegistry | None = None,
        endpoint: str | None = None,
        access_token: str | None = None,
        timeout: float | None = None,
        sandbox_ttl: int | None = None,
    ) -> None:
        self.workspaces_dir = workspaces_dir or settings.workspaces_dir
        self.tool_runs_dir = settings.tool_runs_dir
        self.scene_runs_dir = settings.scene_skill_runs_dir
        self.profiles = profiles or build_profile_registry()
        self.endpoint = endpoint or "local-subprocess"
        self.access_token = access_token or ""
        self.timeout = float(timeout or settings.local_execution_timeout)
        self.sandbox_ttl = int(sandbox_ttl or 0)
        self._recent_executions: deque[dict[str, Any]] = deque(maxlen=24)
        self._available_profiles: dict[str, dict[str, Any]] = {}

    def init(self) -> None:
        ensure_dir(self.workspaces_dir)
        ensure_dir(self.tool_runs_dir)
        ensure_dir(self.scene_runs_dir)
        self._refresh_profiles()

    def list_profiles(self) -> list[dict[str, Any]]:
        if not self._available_profiles:
            self._refresh_profiles()
        return [
            {
                **spec.to_dict(),
                "runtimeResources": None,
                "runtimeIdleTimeout": None,
                "runtimeImage": "local-subprocess",
                "runtimeContainers": None,
                "availableInNeo": False,
                "availableLocal": True,
            }
            for spec in self.profiles.list_specs()
        ]

    def get_profile(self, profile_id: str | None) -> dict[str, Any]:
        spec = self.profiles.get(profile_id)
        return {**spec.to_dict(), "availableInNeo": False, "availableLocal": True, "runtime": {"driver": "local-subprocess"}}

    def describe(self) -> dict[str, Any]:
        return {
            "driver": "local-subprocess",
            "endpoint": self.endpoint,
            "workspacesDir": str(self.workspaces_dir),
            "toolRunsDir": str(self.tool_runs_dir),
            "sceneRunsDir": str(self.scene_runs_dir),
            "recentExecutions": list(self._recent_executions),
            "availableProfiles": self.list_profiles(),
        }

    def python_command(self, *args: str) -> list[str]:
        return ["python", *args]

    def create_workspace(self, run_id: str, task_title: str) -> Path:
        workspace = self.workspaces_dir / f"{run_id}_{safe_slug(task_title)}"
        ensure_dir(workspace)
        return workspace

    def create_tool_workspace(self, tool_id: str) -> Path:
        workspace = self.tool_runs_dir / f"{int(time.time() * 1000)}_{safe_slug(tool_id)}"
        ensure_dir(workspace)
        return workspace

    def run_command(
        self,
        profile_id: str,
        workspace_path: Path,
        command: list[str],
        cwd: str | Path | None = None,
        env: dict[str, str] | None = None,
        timeout: int = 30,
        mounts: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        ensure_dir(workspace_path)
        profile = self.profiles.get(profile_id)
        run_cwd = Path(cwd or workspace_path)
        if not run_cwd.is_absolute():
            run_cwd = workspace_path / run_cwd
        ensure_dir(run_cwd)
        merged_env = os.environ.copy()
        merged_env.update(env or {})
        merged_env["AI_HELP_EXECUTION_DRIVER"] = "local-subprocess"
        merged_env["AI_HELP_WORKSPACE"] = str(workspace_path)
        started = time.time()
        try:
            completed = subprocess.run(
                command,
                cwd=str(run_cwd),
                env=merged_env,
                timeout=timeout,
                capture_output=True,
                text=True,
            )
            result = {
                "ok": completed.returncode == 0,
                "returncode": completed.returncode,
                "stdout": (completed.stdout or "").strip(),
                "stderr": (completed.stderr or "").strip(),
                "driver": "local-subprocess",
                "command": " ".join(command),
                "sandboxId": "local",
                "profileId": profile.id,
                "cwd": str(run_cwd),
                "durationMs": int((time.time() - started) * 1000),
                "warnings": self._mount_warnings(mounts or []),
            }
        except subprocess.TimeoutExpired as error:
            result = {
                "ok": False,
                "returncode": -1,
                "stdout": (error.stdout or "").strip() if isinstance(error.stdout, str) else "",
                "stderr": f"Command timed out after {timeout} seconds.",
                "driver": "local-subprocess",
                "command": " ".join(command),
                "sandboxId": "local",
                "profileId": profile.id,
                "cwd": str(run_cwd),
                "durationMs": int((time.time() - started) * 1000),
                "warnings": self._mount_warnings(mounts or []),
            }
        except Exception as error:
            result = {
                "ok": False,
                "returncode": -1,
                "stdout": "",
                "stderr": str(error),
                "driver": "local-subprocess",
                "command": " ".join(command),
                "sandboxId": "local",
                "profileId": profile.id,
                "cwd": str(run_cwd),
                "durationMs": int((time.time() - started) * 1000),
                "warnings": self._mount_warnings(mounts or []),
            }
        self._record_execution(profile.id, workspace_path, run_cwd, result)
        return result

    def run_browser_command(self, profile_id: str, command: str, timeout: int = 60) -> dict[str, Any]:
        result = {
            "ok": False,
            "error": "browser_exec_unavailable",
            "reply_text": "开发期本机执行模式暂未接入浏览器自动化。",
            "driver": "local-subprocess",
            "profileId": self.profiles.get(profile_id).id,
            "command": command,
        }
        self._record_execution(str(result["profileId"]), self.tool_runs_dir, None, result)
        return result

    def run_browser_commands(self, profile_id: str, commands: list[str], timeout: int = 60) -> dict[str, Any]:
        result = self.run_browser_command(profile_id, "\n".join(commands), timeout=timeout)
        result["results"] = []
        return result

    def _refresh_profiles(self) -> None:
        self._available_profiles = {
            spec.id: {
                "capabilities": list(spec.neo_capabilities),
                "resources": None,
                "idle_timeout": None,
                "image": "local-subprocess",
                "containers": None,
            }
            for spec in self.profiles.list_specs()
        }

    def _mount_warnings(self, mounts: list[dict[str, Any]]) -> list[str]:
        if not mounts:
            return []
        return ["mounts are ignored by local-subprocess execution"]

    def _record_execution(self, profile_id: str, workspace_path: Path, cwd: Path | None, result: dict[str, Any]) -> None:
        self._recent_executions.appendleft(
            {
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "profileId": profile_id,
                "workspacePath": str(workspace_path),
                "cwd": str(cwd) if cwd else None,
                "ok": bool(result.get("ok")),
                "returncode": result.get("returncode"),
                "driver": "local-subprocess",
                "command": result.get("command"),
            }
        )
