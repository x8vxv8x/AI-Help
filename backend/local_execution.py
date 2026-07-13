from __future__ import annotations

import os
import subprocess
import time
from collections import deque
from pathlib import Path
from typing import Any

from .shared import settings
from .utils import ensure_dir, safe_slug


class LocalExecutionService:
    def __init__(self, workspaces_dir: Path | None = None, timeout: float | None = None) -> None:
        self.workspaces_dir = workspaces_dir or settings.workspaces_dir
        self.tool_runs_dir = settings.tool_runs_dir
        self.scene_runs_dir = settings.scene_skill_runs_dir
        self.timeout = float(timeout or settings.local_execution_timeout)
        self._recent_executions: deque[dict[str, Any]] = deque(maxlen=24)

    def init(self) -> None:
        ensure_dir(self.workspaces_dir)
        ensure_dir(self.tool_runs_dir)
        ensure_dir(self.scene_runs_dir)

    def describe(self) -> dict[str, Any]:
        return {
            "driver": "local-subprocess",
            "workspacesDir": str(self.workspaces_dir),
            "toolRunsDir": str(self.tool_runs_dir),
            "sceneRunsDir": str(self.scene_runs_dir),
            "recentExecutions": list(self._recent_executions),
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
        workspace_path: Path,
        command: list[str],
        cwd: str | Path | None = None,
        env: dict[str, str] | None = None,
        timeout: int | None = None,
        profile_id: str | None = None,
    ) -> dict[str, Any]:
        ensure_dir(workspace_path)
        run_cwd = Path(cwd or workspace_path)
        if not run_cwd.is_absolute():
            run_cwd = workspace_path / run_cwd
        ensure_dir(run_cwd)
        merged_env = os.environ.copy()
        merged_env.update(env or {})
        merged_env["AI_HELP_EXECUTION_DRIVER"] = "local-subprocess"
        merged_env["AI_HELP_WORKSPACE"] = str(workspace_path)
        started = time.time()
        timeout_seconds = int(timeout or self.timeout)
        try:
            completed = subprocess.run(
                command,
                cwd=str(run_cwd),
                env=merged_env,
                timeout=timeout_seconds,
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
                "executionId": "local",
                "profileId": profile_id,
                "cwd": str(run_cwd),
                "durationMs": int((time.time() - started) * 1000),
                "warnings": [],
            }
        except subprocess.TimeoutExpired as error:
            result = {
                "ok": False,
                "returncode": -1,
                "stdout": (error.stdout or "").strip() if isinstance(error.stdout, str) else "",
                "stderr": f"Command timed out after {timeout_seconds} seconds.",
                "driver": "local-subprocess",
                "command": " ".join(command),
                "executionId": "local",
                "profileId": profile_id,
                "cwd": str(run_cwd),
                "durationMs": int((time.time() - started) * 1000),
                "warnings": [],
            }
        except Exception as error:
            result = {
                "ok": False,
                "returncode": -1,
                "stdout": "",
                "stderr": str(error),
                "driver": "local-subprocess",
                "command": " ".join(command),
                "executionId": "local",
                "profileId": profile_id,
                "cwd": str(run_cwd),
                "durationMs": int((time.time() - started) * 1000),
                "warnings": [],
            }
        self._record_execution(profile_id, workspace_path, run_cwd, result)
        return result

    def run_browser_command(self, command: str, timeout: int = 60, profile_id: str | None = None) -> dict[str, Any]:
        result = {
            "ok": False,
            "error": "browser_exec_unavailable",
            "reply_text": "开发期本机执行模式暂未接入浏览器自动化。",
            "driver": "local-subprocess",
            "profileId": profile_id,
            "command": command,
        }
        self._record_execution(profile_id, self.tool_runs_dir, None, result)
        return result

    def run_browser_commands(self, commands: list[str], timeout: int = 60, profile_id: str | None = None) -> dict[str, Any]:
        result = self.run_browser_command("\n".join(commands), timeout=timeout, profile_id=profile_id)
        result["results"] = []
        return result

    def _record_execution(self, profile_id: str | None, workspace_path: Path, cwd: Path | None, result: dict[str, Any]) -> None:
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
