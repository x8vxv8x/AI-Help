from __future__ import annotations

from pathlib import Path
from typing import Any

from ..shared import make_id, now_iso
from .base import JsonRepository


class TaskRepository(JsonRepository):
    def __init__(self, directory: Path, lock=None) -> None:
        super().__init__(directory, lock)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = now_iso()
        task = {
            "id": make_id("task", payload["title"]),
            "title": payload["title"],
            "goal": payload["goal"],
            "category": payload.get("category", "general"),
            "taskType": payload.get("taskType", "analysis"),
            "riskLevel": payload.get("riskLevel", "low"),
            "preferredProvider": payload.get("preferredProvider", "deepseek"),
            "notes": payload.get("notes", ""),
            "metadata": payload.get("metadata", {}),
            "status": "queued",
            "createdAt": now,
            "updatedAt": now,
        }
        return self.write(task["id"], task)

    def get(self, task_id: str) -> dict[str, Any] | None:
        return self.read(task_id)

    def update(self, task_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        task = self.read(task_id)
        if not task:
            raise KeyError(f"Task not found: {task_id}")
        task.update(patch)
        task["updatedAt"] = now_iso()
        return self.write(task_id, task)

    def list(self) -> list[dict[str, Any]]:
        return self.list_all()
