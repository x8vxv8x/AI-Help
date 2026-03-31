from __future__ import annotations

from typing import Any

from ...core.control_protocol import build_action_result, ensure_run_event, with_approval_state, with_intel_state, with_run_state, with_task_state


class ManagementQueryService:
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
        details: Any,
        actions: Any,
        governance: Any,
        skill_runtime: Any | None = None,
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
        self.details = details
        self.actions = actions
        self.governance = governance
        self.skill_runtime = skill_runtime

    def dashboard_snapshot(self) -> dict[str, Any]:
        tasks_raw = self.tasks.list()
        runs_raw = self.runs.list()
        approvals_raw = self.approvals.list()
        tasks = [with_task_state(item, runs=runs_raw, approvals=approvals_raw) for item in tasks_raw]
        runs = self._decorate_runs(runs_raw, tasks_raw)
        memory_status = self.runtime.memory_status()
        return {
            "intel": [with_intel_state(item) for item in self.intel.list()],
            "tasks": tasks,
            "runs": runs,
            "runningRuns": self._running_runs_snapshot(runs),
            "sessions": self.runtime.list_sessions(),
            "approvals": [with_approval_state(item) for item in approvals_raw],
            "generatedSkills": self.capabilities.list_generated_skills(),
            "publishedSkills": self.capabilities.list_published_skills(),
            "providers": self.providers.list_providers(),
            "profiles": self.service_control.list_profiles(),
            "sandbox": self.service_control.sandbox_status(),
            "services": self.service_control.list_services(memory_status),
            "skills": self.capabilities.list_capabilities(),
            "toolContracts": self.capabilities.list_tool_contracts(),
            "paths": self.service_control.paths_snapshot(),
            "runtimeMaintenance": self.service_control.runtime_maintenance_snapshot(),
            "runtimeConfig": self.configuration.runtime_config_snapshot(),
            "providerCatalog": self.configuration.provider_catalog_snapshot(),
            "modelSelection": self.configuration.model_selection_snapshot(),
            "memory": {
                "status": memory_status,
                "events": self.runtime.recent_memory_events(20),
            },
            "events": self.recent_events(30),
            "actionAudits": self.governance.list_action_audits(limit=20),
            "taskGraphs": self.governance.list_task_graphs(limit=12),
            "proposals": self.governance.list_proposals(limit=12),
            "pendingHostBridge": self.governance.list_pending_host_bridge_requests(),
            "chatAccess": {"mode": "lan_guest", "bindingRequired": False},
            "externalSkills": self.list_external_skills(),
            "toolApprovalRequests": self.list_tool_approval_requests(limit=20),
        }

    def list_tasks(self) -> list[dict[str, Any]]:
        runs = self.runs.list()
        approvals = self.approvals.list()
        return [with_task_state(item, runs=runs, approvals=approvals) for item in self.tasks.list()]

    def create_task(self, payload: dict[str, Any]) -> dict[str, Any]:
        task = self.tasks.create(payload)
        entity = with_task_state(task, runs=self.runs.list(), approvals=self.approvals.list())
        return build_action_result(
            action="create_task",
            entity_type="task",
            entity_id=task["id"],
            message=f'已创建任务：{task["title"]}。',
            entity=entity,
        )

    def archive_task(self, task_id: str) -> dict[str, Any]:
        task = self.tasks.archive(task_id)
        entity = with_task_state(task, runs=self.runs.list(), approvals=self.approvals.list())
        return build_action_result(
            action="archive_task",
            entity_type="task",
            entity_id=task_id,
            message=f'已归档任务：{task["title"]}。',
            entity=entity,
        )

    def delete_task(self, task_id: str) -> dict[str, Any]:
        task = self.tasks.get(task_id)
        self.tasks.delete(task_id)
        return build_action_result(
            action="delete_task",
            entity_type="task",
            entity_id=task_id,
            message=f'已删除任务：{task.get("title") if task else task_id}。',
        )

    def list_intel(self) -> list[dict[str, Any]]:
        return [with_intel_state(item) for item in self.intel.list()]

    def create_intel(self, payload: dict[str, Any]) -> dict[str, Any]:
        intel = self.intel.create(payload)
        entity = with_intel_state(intel)
        return build_action_result(
            action="create_intel",
            entity_type="intel",
            entity_id=intel["id"],
            message=f'已记录情报事件：{intel["title"]}。',
            entity=entity,
        )

    def cleanup_intel(self, mode: str) -> dict[str, Any]:
        result = self.intel.cleanup(mode)
        return build_action_result(
            action="cleanup_intel",
            entity_type="intel_collection",
            entity_id=None,
            message=f'情报清理完成，已移除 {result.get("removed", 0)} 条。',
            data=result,
        )

    def promote_intel(self, intel_id: str, provider_id: str | None) -> dict[str, Any]:
        task = self.intel.promote(intel_id, provider_id or "deepseek", "由情报事件转入任务")
        intel = self.intel.get(intel_id)
        return build_action_result(
            action="promote_intel",
            entity_type="intel",
            entity_id=intel_id,
            message=f'已将情报转为任务：{task["title"]}。',
            entity=with_intel_state(intel) if intel else None,
            data={"task": with_task_state(task, runs=self.runs.list(), approvals=self.approvals.list())},
        )

    def delete_intel(self, intel_id: str) -> dict[str, Any]:
        intel = self.intel.get(intel_id)
        deleted = self.intel.delete(intel_id)
        if not deleted:
            raise KeyError(f"Intel event not found: {intel_id}")
        return build_action_result(
            action="delete_intel",
            entity_type="intel",
            entity_id=intel_id,
            message=f'已删除情报事件：{intel.get("title") if intel else intel_id}。',
        )

    def list_runs(self) -> list[dict[str, Any]]:
        return self._decorate_runs(self.runs.list(), self.tasks.list())

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        run = self.runs.get(run_id)
        if not run:
            return None
        tasks = self.tasks.list()
        task_title = next((task["title"] for task in tasks if task["id"] == run["taskId"]), run["taskId"])
        normalized = with_run_state(run, task_title=task_title)
        normalized["logs"] = [ensure_run_event(item, run_id) for item in run.get("logs", []) if isinstance(item, dict)]
        return normalized

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        return self.details.task_detail(task_id)

    def get_intel(self, intel_id: str) -> dict[str, Any] | None:
        return self.details.intel_detail(intel_id)

    def get_run_detail(self, run_id: str) -> dict[str, Any] | None:
        return self.details.run_detail(run_id)

    def get_approval(self, approval_id: str) -> dict[str, Any] | None:
        return self.details.approval_detail(approval_id)

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        return self.details.session_detail(session_id)

    def get_provider(self, provider_id: str) -> dict[str, Any] | None:
        return self.details.provider_detail(provider_id)

    def get_service(self, service_id: str) -> dict[str, Any] | None:
        return self.details.service_detail(service_id)

    def get_generated_skill(self, skill_id: str) -> dict[str, Any] | None:
        return self.details.generated_skill_detail(skill_id)

    def get_published_skill(self, skill_id: str) -> dict[str, Any] | None:
        return self.details.published_skill_detail(skill_id)

    def create_run(self, task_id: str, provider_id: str | None, profile_id: str | None) -> dict[str, Any]:
        run = self.runs.start(task_id, provider_id, profile_id)
        entity = self.get_run(run["id"])
        task = self.tasks.get(task_id)
        return build_action_result(
            action="start_run",
            entity_type="run",
            entity_id=run["id"],
            message=f'已启动运行：{run["id"]}，对应任务“{task.get("title") if task else task_id}”。',
            entity=entity,
        )

    def pause_run(self, run_id: str) -> dict[str, Any]:
        self.runs.pause(run_id)
        return build_action_result(
            action="pause_run",
            entity_type="run",
            entity_id=run_id,
            message="运行已暂停。",
            entity=self.get_run(run_id),
        )

    def resume_run(self, run_id: str) -> dict[str, Any]:
        self.runs.resume(run_id)
        return build_action_result(
            action="resume_run",
            entity_type="run",
            entity_id=run_id,
            message="运行已继续。",
            entity=self.get_run(run_id),
        )

    def cancel_run(self, run_id: str) -> dict[str, Any]:
        self.runs.cancel(run_id)
        return build_action_result(
            action="cancel_run",
            entity_type="run",
            entity_id=run_id,
            message="已请求取消运行。",
            entity=self.get_run(run_id),
        )

    def delete_run(self, run_id: str) -> dict[str, Any]:
        self.runs.delete(run_id)
        return build_action_result(
            action="delete_run",
            entity_type="run",
            entity_id=run_id,
            message=f"已删除运行记录：{run_id}。",
        )

    def list_approvals(self, status: str | None = None) -> list[dict[str, Any]]:
        return [with_approval_state(item) for item in self.approvals.list(status)]

    def approve_approval(self, approval_id: str) -> dict[str, Any]:
        handled = self.approvals.approve(approval_id, "webui")
        approval = handled.get("approval")
        return build_action_result(
            action="approve_approval",
            entity_type="approval",
            entity_id=approval_id,
            message="审批已通过。",
            entity=with_approval_state(approval) if approval else None,
            data={"publishedSkill": handled.get("publishedSkill")},
        )

    def reject_approval(self, approval_id: str) -> dict[str, Any]:
        handled = self.approvals.reject(approval_id, "webui")
        approval = handled.get("approval")
        return build_action_result(
            action="reject_approval",
            entity_type="approval",
            entity_id=approval_id,
            message="审批已拒绝。",
            entity=with_approval_state(approval) if approval else None,
            data={"publishedSkill": handled.get("publishedSkill")},
        )

    def delete_approval(self, approval_id: str) -> dict[str, Any]:
        self.approvals.delete(approval_id)
        return build_action_result(
            action="delete_approval",
            entity_type="approval",
            entity_id=approval_id,
            message=f"已删除审批记录：{approval_id}。",
        )

    def list_sessions(self) -> list[dict[str, Any]]:
        return self.runtime.list_sessions()

    def memory_status(self) -> dict[str, Any]:
        return self.runtime.memory_status()

    def recent_memory_events(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.runtime.recent_memory_events(limit)

    def recent_events(self, limit: int = 50) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        for run in self.runs.list():
            run_id = str(run.get("id") or "")
            for item in run.get("logs", []):
                if isinstance(item, dict):
                    events.append(ensure_run_event(item, run_id))
        events.extend(self.runtime.recent_memory_events(limit))
        events.extend(self.governance.recent_audit_events(limit))
        return sorted(events, key=lambda item: item.get("timestamp") or item.get("createdAt") or "", reverse=True)[:limit]

    def trace_memory(
        self,
        *,
        query: str,
        session_id: str | None = None,
        external_id: str | None = None,
        limit: int = 8,
    ) -> dict[str, Any]:
        return self.runtime.trace_memory(query=query, session_id=session_id, external_id=external_id, limit=limit)

    def list_profiles(self) -> list[dict[str, Any]]:
        return self.service_control.list_profiles()

    def sandbox_status(self) -> dict[str, Any]:
        return self.service_control.sandbox_status()

    def service_health(self) -> dict[str, Any]:
        return self.service_control.health_snapshot(self.runtime.memory_status())

    def list_services(self) -> list[dict[str, Any]]:
        return self.service_control.list_services(self.runtime.memory_status())

    def runtime_config(self) -> dict[str, Any]:
        return self.configuration.runtime_config_snapshot()

    def runtime_maintenance(self) -> dict[str, Any]:
        return self.service_control.runtime_maintenance_snapshot()

    def provider_catalog(self) -> dict[str, Any]:
        return self.configuration.provider_catalog_snapshot()

    def model_selection(self) -> dict[str, Any]:
        return self.configuration.model_selection_snapshot()

    def list_capabilities(self) -> list[dict[str, Any]]:
        return self.capabilities.list_capabilities()

    def list_actions(self, target_type: str | None = None, target_id: str | None = None) -> list[dict[str, Any]]:
        return self.actions.list_actions(target_type, target_id)

    def execute_action(self, *, action_id: str, target_type: str, target_id: str | None, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        request_payload = dict(payload or {})
        if not self.governance.action_audits:
            return self.actions.execute(self, action_id=action_id, target_type=target_type, target_id=target_id, payload=payload)
        audit = self.governance.action_audits.create(
            {
                "actionId": action_id,
                "targetType": target_type,
                "targetId": target_id,
                "status": "started",
                "request": request_payload,
                "actor": "webui",
            }
        )
        try:
            result = self.actions.execute(self, action_id=action_id, target_type=target_type, target_id=target_id, payload=request_payload)
        except Exception as error:
            self.governance.action_audits.update(
                audit["id"],
                {
                    "status": "failed",
                    "error": {"message": str(error)},
                },
            )
            raise
        result_data = dict(result.get("data") or {})
        execution_mode = result_data.get("executionMode") or result.get("executionMode")
        patch = {
            "executionMode": execution_mode,
            "result": result,
            "status": "pending_bridge" if execution_mode == "host_bridge" else "succeeded",
            "bridgeRequest": result_data.get("hostBridgeRequest"),
            "metadata": {
                "actionMessage": result.get("message"),
                "audit": result_data.get("audit"),
            },
        }
        self.governance.action_audits.update(audit["id"], patch)
        result_data["auditId"] = audit["id"]
        result["data"] = result_data
        return result

    def list_action_audits(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.governance.list_action_audits(limit)

    def get_action_audit(self, audit_id: str) -> dict[str, Any] | None:
        return self.governance.get_action_audit(audit_id)

    def list_task_graphs(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.governance.list_task_graphs(limit)

    def get_task_graph(self, graph_id: str) -> dict[str, Any] | None:
        return self.governance.get_task_graph(graph_id)

    def list_pending_host_bridge_requests(self) -> list[dict[str, Any]]:
        return self.governance.list_pending_host_bridge_requests()

    def complete_host_bridge_action(
        self,
        *,
        audit_id: str,
        ok: bool,
        summary: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self.governance.complete_host_bridge_action(audit_id=audit_id, ok=ok, summary=summary, payload=payload)

    def list_proposals(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.governance.list_proposals(limit)

    def get_proposal(self, proposal_id: str) -> dict[str, Any] | None:
        return self.governance.get_proposal(proposal_id)

    def list_subagent_runs(self, limit: int = 100) -> list[dict[str, Any]]:
        return self.governance.list_subagent_runs(limit)

    def get_subagent_run(self, subagent_id: str) -> dict[str, Any] | None:
        return self.governance.get_subagent_run(subagent_id)

    def list_tool_contracts(self) -> list[dict[str, Any]]:
        return self.capabilities.list_tool_contracts()

    def list_generated_skills(self) -> list[dict[str, Any]]:
        return self.capabilities.list_generated_skills()

    def list_published_skills(self) -> list[dict[str, Any]]:
        return self.capabilities.list_published_skills()

    def list_external_skills(self) -> list[dict[str, Any]]:
        return self.capabilities.list_external_skills() if hasattr(self.capabilities, "list_external_skills") else []

    def get_external_skill(self, skill_id: str) -> dict[str, Any] | None:
        return self.capabilities.get_external_skill(skill_id) if hasattr(self.capabilities, "get_external_skill") else None

    def list_tool_approval_requests(self, status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        return self.governance.list_tool_approval_requests(status, limit) if hasattr(self.governance, "list_tool_approval_requests") else []

    def get_tool_approval_request(self, request_id: str) -> dict[str, Any] | None:
        return self.governance.get_tool_approval_request(request_id) if hasattr(self.governance, "get_tool_approval_request") else None

    def approve_tool_approval_request(self, request_id: str) -> dict[str, Any]:
        if not self.skill_runtime:
            raise RuntimeError("Skill runtime is not configured.")
        result = self.skill_runtime.approve_tool_request(request_id)
        request = self.get_tool_approval_request(request_id)
        message = "已批准外部 skill 运行请求。" if request and request.get("kind") == "external_skill_run" else "已批准宿主机文件访问请求。"
        return build_action_result(
            action="approve_tool_approval_request",
            entity_type="tool_approval_request",
            entity_id=request_id,
            message=message,
            entity=request,
            data={"result": result},
        )

    def reject_tool_approval_request(self, request_id: str) -> dict[str, Any]:
        if not self.skill_runtime:
            raise RuntimeError("Skill runtime is not configured.")
        request = self.skill_runtime.reject_tool_request(request_id)
        message = "已拒绝外部 skill 运行请求。" if request.get("kind") == "external_skill_run" else "已拒绝宿主机文件访问请求。"
        return build_action_result(
            action="reject_tool_approval_request",
            entity_type="tool_approval_request",
            entity_id=request_id,
            message=message,
            entity=request,
        )

    def list_providers(self) -> list[dict[str, Any]]:
        return self.providers.list_providers()

    def list_provider_models(self, provider_id: str) -> dict[str, Any]:
        return self.providers.list_provider_models(provider_id)

    def save_provider_config(self, provider_id: str, *, api_key: str | None, base_url: str | None, model: str | None) -> dict[str, Any]:
        return self.providers.save_provider_config(provider_id, api_key=api_key, base_url=base_url, model=model)

    def test_provider(self, provider_id: str, *, api_key: str | None, base_url: str | None, model: str | None) -> dict[str, Any]:
        return self.providers.test_provider(provider_id, api_key=api_key, base_url=base_url, model=model)

    def _decorate_runs(self, runs: list[dict[str, Any]], tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        task_titles = {task["id"]: task["title"] for task in tasks}
        return [with_run_state(run, task_title=task_titles.get(run["taskId"], run["taskId"])) for run in runs]

    def _running_runs_snapshot(self, runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [run for run in runs if isinstance(run.get("state"), dict) and run["state"].get("active")]
