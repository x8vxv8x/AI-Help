from __future__ import annotations

from pathlib import Path
from typing import Any

from ..shared import make_id, now_iso
from .base import JsonRepository


class ActionAuditRepository(JsonRepository):
    def __init__(self, directory: Path, lock=None) -> None:
        super().__init__(directory, lock)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = now_iso()
        record = {
            "id": make_id("audit", payload.get("actionId") or payload.get("targetId") or "action"),
            "actionId": payload["actionId"],
            "targetType": payload["targetType"],
            "targetId": payload.get("targetId"),
            "status": payload.get("status", "started"),
            "executionMode": payload.get("executionMode"),
            "actor": payload.get("actor", "webui"),
            "request": payload.get("request", {}),
            "result": payload.get("result"),
            "error": payload.get("error"),
            "bridgeRequest": payload.get("bridgeRequest"),
            "bridgeResult": payload.get("bridgeResult"),
            "metadata": payload.get("metadata", {}),
            "createdAt": now,
            "updatedAt": now,
        }
        return self.write(record["id"], record)

    def get(self, audit_id: str) -> dict[str, Any] | None:
        return self.read(audit_id)

    def update(self, audit_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        record = self.read(audit_id)
        if not record:
            raise KeyError(f"Action audit not found: {audit_id}")
        record.update(patch)
        record["updatedAt"] = now_iso()
        return self.write(audit_id, record)

    def list(self) -> list[dict[str, Any]]:
        return self.list_all()

    def list_pending_bridge(self) -> list[dict[str, Any]]:
        return [item for item in self.list() if item.get("status") == "pending_bridge"]

