from __future__ import annotations

from typing import Any

from ..shared import now_iso


class ExecutionTaskGraphService:
    def __init__(self, graphs: Any) -> None:
        self.graphs = graphs

    def ensure_run_graph(self, *, run_id: str, task_id: str, title: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        existing = self.graphs.find_for_run(run_id)
        if existing:
            return existing
        return self.graphs.create(
            {
                "runId": run_id,
                "taskId": task_id,
                "title": title,
                "kind": "run_workflow",
                "status": "running",
                "nodes": [
                    {
                        "id": "root",
                        "kind": "run",
                        "label": title,
                        "status": "running",
                        "metadata": metadata or {},
                        "updatedAt": now_iso(),
                    }
                ],
                "edges": [],
                "metadata": metadata or {},
            }
        )

    def record_node(
        self,
        run_id: str,
        *,
        node_id: str,
        kind: str,
        label: str,
        status: str,
        parent_id: str = "root",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        graph = self.graphs.find_for_run(run_id)
        if not graph:
            raise KeyError(f"Task graph not found for run: {run_id}")
        nodes = list(graph.get("nodes") or [])
        edges = list(graph.get("edges") or [])
        existing = next((item for item in nodes if item.get("id") == node_id), None)
        if existing:
            existing.update(
                {
                    "kind": kind,
                    "label": label,
                    "status": status,
                    "metadata": metadata or existing.get("metadata", {}),
                    "updatedAt": now_iso(),
                }
            )
        else:
            nodes.append(
                {
                    "id": node_id,
                    "kind": kind,
                    "label": label,
                    "status": status,
                    "metadata": metadata or {},
                    "updatedAt": now_iso(),
                }
            )
        if parent_id and not any(edge.get("from") == parent_id and edge.get("to") == node_id for edge in edges):
            edges.append({"from": parent_id, "to": node_id, "kind": "depends_on"})
        return self.graphs.update(graph["id"], {"nodes": nodes, "edges": edges})

    def finish_graph(self, run_id: str, *, status: str) -> dict[str, Any]:
        graph = self.graphs.find_for_run(run_id)
        if not graph:
            raise KeyError(f"Task graph not found for run: {run_id}")
        nodes = list(graph.get("nodes") or [])
        root = next((item for item in nodes if item.get("id") == "root"), None)
        if root:
            root["status"] = status
            root["updatedAt"] = now_iso()
        return self.graphs.update(graph["id"], {"status": status, "nodes": nodes})

