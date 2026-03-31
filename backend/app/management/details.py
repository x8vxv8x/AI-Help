from __future__ import annotations

from typing import Any

from ...core.control_protocol import (
    build_detail_view,
    ensure_run_event,
    with_approval_state,
    with_intel_state,
    with_run_state,
    with_task_state,
)


class ManagementDetailService:
    def __init__(
        self,
        tasks: Any,
        runs: Any,
        intel: Any,
        approvals: Any,
        runtime: Any,
        service_control: Any,
        configuration: Any,
        capabilities: Any,
        providers: Any,
        actions: Any,
        governance: Any | None = None,
    ) -> None:
        self.tasks = tasks
        self.runs = runs
        self.intel = intel
        self.approvals = approvals
        self.runtime = runtime
        self.service_control = service_control
        self.configuration = configuration
        self.capabilities = capabilities
        self.providers = providers
        self.actions = actions
        self.governance = governance

    def task_detail(self, task_id: str) -> dict[str, Any] | None:
        task = self.tasks.get(task_id)
        if not task:
            return None
        runs = self.runs.list()
        approvals = self.approvals.list()
        entity = with_task_state(task, runs=runs, approvals=approvals)
        linked_runs = [self._decorate_run(run, task) for run in runs if run.get("taskId") == task_id]
        linked_approvals = [with_approval_state(item) for item in approvals if item.get("taskId") == task_id]
        return build_detail_view(
            entity_type="task",
            entity_id=task_id,
            entity=entity,
            related={
                "runs": linked_runs,
                "approvals": linked_approvals,
                "latestRun": linked_runs[0] if linked_runs else None,
                "latestApproval": linked_approvals[0] if linked_approvals else None,
            },
            events=self._collect_task_events(task_id),
            available_actions=self.actions.list_actions("task", task_id),
        )

    def intel_detail(self, intel_id: str) -> dict[str, Any] | None:
        intel = self.intel.get(intel_id)
        if not intel:
            return None
        entity = with_intel_state(intel)
        linked_task = None
        linked_run = None
        linked_task_id = intel.get("linkedTaskId")
        if linked_task_id:
            task = self.tasks.get(linked_task_id)
            if task:
                linked_task = with_task_state(task, runs=self.runs.list(), approvals=self.approvals.list())
                latest_run = self.runs.latest_task_run(linked_task_id)
                if latest_run:
                    linked_run = self._decorate_run(latest_run, task)
        return build_detail_view(
            entity_type="intel",
            entity_id=intel_id,
            entity=entity,
            related={"task": linked_task, "latestRun": linked_run},
            events=self._collect_intel_events(intel),
            available_actions=self.actions.list_actions("intel", intel_id),
        )

    def run_detail(self, run_id: str) -> dict[str, Any] | None:
        run = self.runs.get(run_id)
        if not run:
            return None
        task = self.tasks.get(run.get("taskId"))
        entity = self._decorate_run(run, task)
        approval = next((item for item in self.approvals.list() if item.get("runId") == run_id), None)
        return build_detail_view(
            entity_type="run",
            entity_id=run_id,
            entity=entity,
            related={
                "task": with_task_state(task, runs=self.runs.list(), approvals=self.approvals.list()) if task else None,
                "approval": with_approval_state(approval) if approval else None,
                "taskGraph": self.governance.run_task_graph(run_id) if self.governance else None,
                "subagents": self.governance.run_subagents(run_id) if self.governance else [],
                "latestProposal": self.governance.latest_run_proposal(run_id) if self.governance else None,
            },
            events=[ensure_run_event(item, run_id) for item in run.get("logs", []) if isinstance(item, dict)],
            available_actions=self.actions.list_actions("run", run_id),
        )

    def approval_detail(self, approval_id: str) -> dict[str, Any] | None:
        approval = self.approvals.get(approval_id)
        if not approval:
            return None
        run = self.runs.get(approval.get("runId"))
        task = self.tasks.get(approval.get("taskId"))
        entity = with_approval_state(approval)
        return build_detail_view(
            entity_type="approval",
            entity_id=approval_id,
            entity=entity,
            related={
                "task": with_task_state(task, runs=self.runs.list(), approvals=self.approvals.list()) if task else None,
                "run": self._decorate_run(run, task) if run else None,
            },
            events=self._collect_approval_events(approval),
            available_actions=self.actions.list_actions("approval", approval_id),
        )

    def session_detail(self, session_id: str) -> dict[str, Any] | None:
        session = self.runtime.get_session(session_id)
        if not session:
            return None
        return build_detail_view(
            entity_type="session",
            entity_id=session_id,
            entity=session,
            related={
                "messages": list(session.get("messages") or []),
                "memoryTraceHint": {
                    "queryField": "query",
                    "sessionId": session_id,
                    "defaultLimit": 8,
                },
            },
            events=self._collect_session_events(session_id),
            available_actions=[],
        )

    def provider_detail(self, provider_id: str) -> dict[str, Any] | None:
        provider = self.providers.get_provider(provider_id)
        if not provider:
            return None
        model_info = self.providers.list_provider_models(provider_id)
        catalog = self.configuration.provider_catalog_snapshot()
        catalog_entry = next((item for item in catalog.get("providers", []) if item.get("id") == provider_id), None)
        return build_detail_view(
            entity_type="provider",
            entity_id=provider_id,
            entity=provider,
            related={
                "catalog": catalog_entry,
                "models": model_info.get("models", []),
                "selection": model_info,
            },
            events=[],
            available_actions=self.actions.list_actions("provider", provider_id),
        )

    def service_detail(self, service_id: str) -> dict[str, Any] | None:
        memory_status = self.runtime.memory_status()
        service = self.service_control.get_service(service_id, memory_status)
        if not service:
            return None
        return build_detail_view(
            entity_type="service",
            entity_id=service_id,
            entity=service,
            related={
                "health": self.service_control.health_snapshot(memory_status),
                "runtimeConfig": self.configuration.runtime_config_snapshot(),
                "runtimeMaintenance": self.service_control.runtime_maintenance_snapshot(),
                "latestActionAudit": self.governance.latest_audit("service", service_id) if self.governance else None,
            },
            events=[],
            available_actions=self.actions.list_actions("service", service_id),
        )

    def generated_skill_detail(self, skill_id: str) -> dict[str, Any] | None:
        skill = self.capabilities.get_generated_skill(skill_id)
        if not skill:
            return None
        return build_detail_view(
            entity_type="skill",
            entity_id=skill_id,
            entity=skill,
            related=self._skill_related(skill),
            events=[],
            available_actions=[],
        )

    def published_skill_detail(self, skill_id: str) -> dict[str, Any] | None:
        skill = self.capabilities.get_published_skill(skill_id)
        if not skill:
            return None
        resolved_id = str(skill.get("id") or skill.get("label") or skill_id)
        return build_detail_view(
            entity_type="skill",
            entity_id=resolved_id,
            entity=skill,
            related=self._skill_related(skill),
            events=[],
            available_actions=[],
        )

    def _decorate_run(self, run: dict[str, Any], task: dict[str, Any] | None) -> dict[str, Any]:
        task_title = task.get("title") if task else run.get("taskId")
        normalized = with_run_state(run, task_title=task_title)
        normalized["logs"] = [ensure_run_event(item, normalized["id"]) for item in normalized.get("logs", []) if isinstance(item, dict)]
        return normalized

    def _collect_task_events(self, task_id: str) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        for run in self.runs.list():
            if run.get("taskId") != task_id:
                continue
            events.extend(ensure_run_event(item, run["id"]) for item in run.get("logs", []) if isinstance(item, dict))
        return self._sorted_events(events)

    def _collect_intel_events(self, intel: dict[str, Any]) -> list[dict[str, Any]]:
        linked_task_id = intel.get("linkedTaskId")
        if not linked_task_id:
            return []
        return self._collect_task_events(str(linked_task_id))

    def _collect_approval_events(self, approval: dict[str, Any]) -> list[dict[str, Any]]:
        run_id = approval.get("runId")
        if not run_id:
            return []
        run = self.runs.get(run_id)
        if not run:
            return []
        matched: list[dict[str, Any]] = []
        for item in run.get("logs", []):
            if not isinstance(item, dict):
                continue
            event = ensure_run_event(item, run_id)
            entity = event.get("entity") or {}
            if entity.get("type") == "approval" and entity.get("id") == approval.get("id"):
                matched.append(event)
        return self._sorted_events(matched)

    def _collect_session_events(self, session_id: str) -> list[dict[str, Any]]:
        events = [
            event
            for event in self.runtime.recent_memory_events(200)
            if isinstance(event, dict) and ((event.get("entity") or {}).get("id") == session_id)
        ]
        return self._sorted_events(events)

    def _skill_related(self, skill: dict[str, Any]) -> dict[str, Any]:
        related: dict[str, Any] = {}
        source_task_id = skill.get("sourceTaskId")
        source_run_id = skill.get("sourceRunId")
        if source_task_id:
            task = self.tasks.get(source_task_id)
            if task:
                related["task"] = with_task_state(task, runs=self.runs.list(), approvals=self.approvals.list())
        if source_run_id:
            run = self.runs.get(source_run_id)
            task = self.tasks.get(run.get("taskId")) if run else None
            if run:
                related["run"] = self._decorate_run(run, task)
        return related

    def _sorted_events(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(
            events,
            key=lambda item: item.get("timestamp") or item.get("createdAt") or "",
            reverse=True,
        )
