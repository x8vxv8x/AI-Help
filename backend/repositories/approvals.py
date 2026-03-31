from __future__ import annotations

from pathlib import Path
from typing import Any

from ..shared import make_id, now_iso
from .base import JsonRepository


class ApprovalRepository(JsonRepository):
    def __init__(self, directory: Path, lock=None) -> None:
        super().__init__(directory, lock)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = now_iso()
        approval = {
            "id": make_id("approval", payload.get("title", payload.get("runId", "review"))),
            "runId": payload["runId"],
            "taskId": payload["taskId"],
            "title": payload["title"],
            "summary": payload["summary"],
            "status": payload.get("status", "pending"),
            "source": payload.get("source", "system"),
            "createdAt": now,
            "updatedAt": now,
        }
        return self.write(approval["id"], approval)

    def get(self, approval_id: str) -> dict[str, Any] | None:
        return self.read(approval_id)

    def update(self, approval_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        approval = self.get(approval_id)
        if not approval:
            raise KeyError(f"Approval not found: {approval_id}")
        approval.update(patch)
        approval["updatedAt"] = now_iso()
        return self.write(approval_id, approval)

    def list(self, status: str | None = None) -> list[dict[str, Any]]:
        approvals = self.list_all()
        if not status:
            return approvals
        return [approval for approval in approvals if approval.get("status") == status]

    def latest_for_task(self, task_id: str, status: str | None = None) -> dict[str, Any] | None:
        approvals = self.list(status)
        approvals = [approval for approval in approvals if approval.get("taskId") == task_id]
        return approvals[0] if approvals else None
