from __future__ import annotations

from pathlib import Path
from typing import Any

from ..shared import make_id, now_iso
from .base import JsonRepository


class RunRepository(JsonRepository):
    def __init__(self, directory: Path, lock=None) -> None:
        super().__init__(directory, lock)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = now_iso()
        run = {
            "id": make_id("run", payload["taskId"]),
            "taskId": payload["taskId"],
            "providerId": payload["providerId"],
            "profileId": payload["profileId"],
            "status": "running",
            "decision": None,
            "controlState": "active",
            "workspacePath": None,
            "startedAt": now,
            "updatedAt": now,
            "stages": [],
            "artifacts": [],
            "logs": [],
        }
        return self.write(run["id"], run)

    def get(self, run_id: str) -> dict[str, Any] | None:
        return self.read(run_id)

    def update(self, run_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        run = self.read(run_id)
        if not run:
            raise KeyError(f"Run not found: {run_id}")
        run.update(patch)
        run["updatedAt"] = now_iso()
        return self.write(run_id, run)

    def append_stage(self, run_id: str, stage: dict[str, Any]) -> dict[str, Any]:
        run = self.get(run_id)
        if not run:
            raise KeyError(f"Run not found: {run_id}")
        run["stages"].append(stage)
        run["updatedAt"] = now_iso()
        return self.write(run_id, run)

    def append_log(self, run_id: str, log_entry: dict[str, Any]) -> dict[str, Any]:
        run = self.get(run_id)
        if not run:
            raise KeyError(f"Run not found: {run_id}")
        run["logs"].append(log_entry)
        run["updatedAt"] = now_iso()
        return self.write(run_id, run)

    def add_artifact(self, run_id: str, artifact: dict[str, Any]) -> dict[str, Any]:
        run = self.get(run_id)
        if not run:
            raise KeyError(f"Run not found: {run_id}")
        run["artifacts"].append(artifact)
        run["updatedAt"] = now_iso()
        return self.write(run_id, run)

    def list(self) -> list[dict[str, Any]]:
        return self.list_all()

    def latest_for_task(self, task_id: str, status: str | None = None) -> dict[str, Any] | None:
        runs = [run for run in self.list() if run.get("taskId") == task_id]
        if status:
            runs = [run for run in runs if run.get("status") == status]
        return runs[0] if runs else None
