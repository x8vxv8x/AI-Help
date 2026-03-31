from __future__ import annotations

from pathlib import Path
from typing import Any

from ..shared import make_id, now_iso
from .base import JsonRepository


class ToolApprovalRequestRepository(JsonRepository):
    def __init__(self, directory: Path, lock=None) -> None:
        super().__init__(directory, lock)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = now_iso()
        record = {
            "id": make_id("toolreq", payload.get("skillId") or payload.get("capabilityId") or "request"),
            "kind": payload.get("kind", "tool_access"),
            "status": payload.get("status", "pending"),
            "capabilityId": payload.get("capabilityId"),
            "skillId": payload.get("skillId"),
            "title": payload.get("title") or payload.get("skillId") or payload.get("capabilityId") or "approval request",
            "runtime": payload.get("runtime"),
            "entry": payload.get("entry"),
            "cwd": payload.get("cwd"),
            "argsPreview": payload.get("argsPreview"),
            "payloadPreview": payload.get("payloadPreview"),
            "riskReason": payload.get("riskReason"),
            "pathSummary": payload.get("pathSummary"),
            "requestedAt": payload.get("requestedAt") or now,
            "expiresAt": payload.get("expiresAt"),
            "metadata": payload.get("metadata", {}),
            "createdAt": now,
            "updatedAt": now,
        }
        return self.write(record["id"], record)

    def get(self, request_id: str) -> dict[str, Any] | None:
        return self.read(request_id)

    def update(self, request_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        record = self.get(request_id)
        if not record:
            raise KeyError(f"Tool approval request not found: {request_id}")
        record.update(patch)
        record["updatedAt"] = now_iso()
        return self.write(request_id, record)

    def list(self, status: str | None = None) -> list[dict[str, Any]]:
        items = self.list_all()
        if not status:
            return items
        return [item for item in items if item.get("status") == status]
