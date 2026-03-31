from __future__ import annotations

from pathlib import Path
from typing import Any

from ..shared import make_id, now_iso
from .base import JsonRepository


class TaskGraphRepository(JsonRepository):
    def __init__(self, directory: Path, lock=None) -> None:
        super().__init__(directory, lock)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = now_iso()
        graph = {
            "id": make_id("graph", payload.get("taskId") or payload.get("runId") or "graph"),
            "taskId": payload.get("taskId"),
            "runId": payload.get("runId"),
            "kind": payload.get("kind", "run_workflow"),
            "status": payload.get("status", "running"),
            "title": payload.get("title") or payload.get("runId") or payload.get("taskId"),
            "rootNodeId": payload.get("rootNodeId", "root"),
            "nodes": payload.get("nodes", []),
            "edges": payload.get("edges", []),
            "metadata": payload.get("metadata", {}),
            "createdAt": now,
            "updatedAt": now,
        }
        return self.write(graph["id"], graph)

    def get(self, graph_id: str) -> dict[str, Any] | None:
        return self.read(graph_id)

    def update(self, graph_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        graph = self.read(graph_id)
        if not graph:
            raise KeyError(f"Task graph not found: {graph_id}")
        graph.update(patch)
        graph["updatedAt"] = now_iso()
        return self.write(graph_id, graph)

    def list(self) -> list[dict[str, Any]]:
        return self.list_all()

    def find_for_run(self, run_id: str) -> dict[str, Any] | None:
        return next((item for item in self.list() if item.get("runId") == run_id), None)

