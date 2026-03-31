from __future__ import annotations

from pathlib import Path
from typing import Any

from ..shared import make_id, now_iso
from .base import JsonRepository


class SubAgentRunRepository(JsonRepository):
    def __init__(self, directory: Path, lock=None) -> None:
        super().__init__(directory, lock)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = now_iso()
        record = {
            "id": make_id("subagent", payload.get("role") or payload.get("kind") or "agent"),
            "parentRunId": payload.get("parentRunId"),
            "parentTaskId": payload.get("parentTaskId"),
            "kind": payload.get("kind", "planner_role"),
            "role": payload.get("role"),
            "status": payload.get("status", "running"),
            "input": payload.get("input", {}),
            "output": payload.get("output"),
            "trace": payload.get("trace"),
            "metadata": payload.get("metadata", {}),
            "createdAt": now,
            "updatedAt": now,
        }
        return self.write(record["id"], record)

    def get(self, subagent_id: str) -> dict[str, Any] | None:
        return self.read(subagent_id)

    def update(self, subagent_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        record = self.read(subagent_id)
        if not record:
            raise KeyError(f"Sub-agent run not found: {subagent_id}")
        record.update(patch)
        record["updatedAt"] = now_iso()
        return self.write(subagent_id, record)

    def list(self) -> list[dict[str, Any]]:
        return self.list_all()

