from __future__ import annotations

from typing import Any, Callable

from ..shared import make_id, now_iso


class SceneAgentLoop:
    def __init__(self, compressor: Any) -> None:
        self.compressor = compressor

    def run(
        self,
        *,
        session: dict[str, Any],
        message: str,
        persona: str | None,
        engine: Any,
        metadata_updater,
        context_builder,
        available_capabilities: list[dict[str, Any]],
        route_runner,
        execution_handler,
    ) -> dict[str, Any]:
        payload = dict(
            engine.run(
                session=session,
                message=message,
                persona=persona,
                metadata_updater=metadata_updater,
                context_builder=context_builder,
                available_capabilities=available_capabilities,
                route_runner=route_runner,
                execution_handler=execution_handler,
            )
        )
        payload.setdefault(
            "loop",
            {
                "id": make_id("loop", session.get("id") or "scene"),
                "kind": "scene_turn",
                "timestamp": now_iso(),
                "compressed": True,
            },
        )
        return payload


class PlatformAgentLoop:
    def __init__(self, worker: Any, task_graphs: Any, proposals: Any) -> None:
        self.worker = worker
        self.task_graphs = task_graphs
        self.proposals = proposals

    def execute_run(self, run_id: str) -> None:
        run = self.worker.runs.get(run_id)
        if not run:
            return
        task = self.worker.tasks.get(run.get("taskId"))
        if not task:
            return
        self.task_graphs.ensure_run_graph(
            run_id=run_id,
            task_id=task["id"],
            title=task.get("title") or run_id,
            metadata={"taskType": task.get("taskType"), "profileId": run.get("profileId"), "providerId": run.get("providerId")},
        )
        self.worker.execute(run_id)
