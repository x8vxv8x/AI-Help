from __future__ import annotations

from threading import Thread
from typing import Any

from ...agent_runtime import PlatformAgentLoop
from ...core.state_machine import apply_task_status
from ...shared import settings
from .worker import RunWorkflowWorker


class Orchestrator:
    def __init__(
        self,
        tasks: Any,
        runs: Any,
        approvals: Any,
        generated_skills: Any,
        provider_gateway: Any,
        capability_executor: Any,
        event_bus: Any,
        task_graphs: Any | None = None,
        subagents: Any | None = None,
        proposal_pipeline: Any | None = None,
    ) -> None:
        self.tasks = tasks
        self.runs = runs
        self.provider_gateway = provider_gateway
        self.worker = RunWorkflowWorker(
            tasks=tasks,
            runs=runs,
            approvals=approvals,
            generated_skills=generated_skills,
            provider_gateway=provider_gateway,
            capability_executor=capability_executor,
            event_bus=event_bus,
            task_graphs=task_graphs,
            subagents=subagents,
            proposal_pipeline=proposal_pipeline,
        )
        self.loop = PlatformAgentLoop(self.worker, task_graphs, proposal_pipeline)

    def start_run(self, task_id: str, provider_id: str | None, profile_id: str | None) -> dict[str, Any]:
        task = self.tasks.get(task_id)
        if not task:
            raise KeyError(f"Task not found: {task_id}")

        provider = self.provider_gateway.get_provider(provider_id or task["preferredProvider"])
        execution_profile = profile_id or settings.platform_default_profile
        run = self.runs.create(
            {
                "taskId": task["id"],
                "providerId": provider["id"],
                "profileId": execution_profile,
            }
        )
        self.tasks.update(task["id"], apply_task_status(task, "running"))

        worker = Thread(target=self.loop.execute_run, args=(run["id"],), daemon=True)
        worker.start()
        return self.runs.get(run["id"])
