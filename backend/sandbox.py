from __future__ import annotations

import platform
from pathlib import Path
from typing import Any

from .config import SANDBOX_PROFILES, WORKSPACES_DIR
from .utils import ensure_dir, safe_slug


class SandboxManager:
    def __init__(self, workspaces_dir: Path = WORKSPACES_DIR, profiles: dict[str, Any] | None = None) -> None:
        self.workspaces_dir = workspaces_dir
        self.profiles = profiles or SANDBOX_PROFILES

    def init(self) -> None:
        ensure_dir(self.workspaces_dir)

    def list_profiles(self) -> list[dict[str, Any]]:
        return list(self.profiles.values())

    def get_profile(self, profile_id: str | None) -> dict[str, Any]:
        return self.profiles.get(profile_id or "restricted", self.profiles["restricted"])

    def create_workspace(self, run_id: str, task_title: str) -> Path:
        workspace = self.workspaces_dir / f"{run_id}_{safe_slug(task_title)}"
        ensure_dir(workspace)
        return workspace

    def execute_action(
        self,
        profile_id: str,
        action_id: str,
        workspace_path: Path,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload = payload or {}
        profile = self.get_profile(profile_id)
        if action_id not in profile["allowed_actions"]:
            return {
                "ok": False,
                "actionId": action_id,
                "error": f'Action "{action_id}" is not allowed for profile "{profile_id}".',
            }

        if action_id == "inspect_python_runtime":
            return {
                "ok": True,
                "actionId": action_id,
                "output": platform.python_version(),
            }

        if action_id == "inspect_project_runtime":
            output = {
                "python": platform.python_version(),
                "platform": platform.platform(),
            }
            return {"ok": True, "actionId": action_id, "output": output}

        if action_id == "list_workspace":
            return {
                "ok": True,
                "actionId": action_id,
                "output": [item.name for item in workspace_path.iterdir()],
            }

        if action_id == "write_experiment_note":
            note_path = workspace_path / "experiment-note.md"
            note_path.write_text(
                "\n".join(
                    [
                        "# Experiment Note",
                        "",
                        f'Task: {payload.get("taskTitle", "Untitled task")}',
                        f'Goal: {payload.get("goal", "Not provided")}',
                        "",
                        "## Summary",
                        payload.get("summary", "No summary was provided."),
                        "",
                        "## Recommendation",
                        payload.get("recommendation", "Continue to verification."),
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            return {"ok": True, "actionId": action_id, "output": str(note_path)}

        return {"ok": False, "actionId": action_id, "error": f'Unsupported action "{action_id}".'}
