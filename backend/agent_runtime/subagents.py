from __future__ import annotations

from typing import Any


class SubAgentCoordinator:
    def __init__(self, repository: Any, task_graphs: Any | None = None) -> None:
        self.repository = repository
        self.task_graphs = task_graphs

    def record_platform_agent(
        self,
        *,
        parent_run_id: str,
        parent_task_id: str,
        role: str,
        input_payload: dict[str, Any],
        execute,
    ) -> dict[str, Any]:
        record = self.repository.create(
            {
                "parentRunId": parent_run_id,
                "parentTaskId": parent_task_id,
                "role": role,
                "kind": "planner_role",
                "input": input_payload,
                "metadata": {"role": role},
            }
        )
        if self.task_graphs:
            self.task_graphs.record_node(
                parent_run_id,
                node_id=record["id"],
                kind="subagent",
                label=role,
                status="running",
                metadata={"role": role},
            )
        try:
            result = execute()
        except Exception as error:
            self.repository.update(record["id"], {"status": "failed", "output": {"error": str(error)}})
            if self.task_graphs:
                self.task_graphs.record_node(
                    parent_run_id,
                    node_id=record["id"],
                    kind="subagent",
                    label=role,
                    status="failed",
                    metadata={"role": role, "error": str(error)},
                )
            raise
        trace = None
        if isinstance(result, dict) and isinstance(result.get("meta"), dict):
            trace = result["meta"].get("trace")
        self.repository.update(record["id"], {"status": "completed", "output": result, "trace": trace})
        if self.task_graphs:
            self.task_graphs.record_node(
                parent_run_id,
                node_id=record["id"],
                kind="subagent",
                label=role,
                status="completed",
                metadata={"role": role},
            )
        return result

