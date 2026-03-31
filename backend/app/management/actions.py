from __future__ import annotations

from typing import Any

from ...core.control_protocol import build_action_descriptor


class ManagementActionService:
    def __init__(
        self,
        tasks: Any,
        runs: Any,
        intel: Any,
        approvals: Any,
        providers: Any,
        service_control: Any,
    ) -> None:
        self.tasks = tasks
        self.runs = runs
        self.intel = intel
        self.approvals = approvals
        self.providers = providers
        self.service_control = service_control

    def list_actions(self, target_type: str | None = None, target_id: str | None = None) -> list[dict[str, Any]]:
        if target_type == "task" and target_id:
            return self._task_actions(target_id)
        if target_type == "intel" and target_id:
            return self._intel_actions(target_id)
        if target_type == "run" and target_id:
            return self._run_actions(target_id)
        if target_type == "approval" and target_id:
            return self._approval_actions(target_id)
        if target_type == "provider" and target_id:
            return self._provider_actions(target_id)
        if target_type == "service" and target_id:
            return self.service_control.list_service_actions(target_id)
        if target_type == "intel_collection":
            return [self._intel_cleanup_action()]
        if not target_type and not target_id:
            return [self._intel_cleanup_action()]
        return []

    def execute(self, management: Any, *, action_id: str, target_type: str, target_id: str | None, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = payload or {}
        if action_id == "task.run":
            if not target_id:
                raise ValueError("task.run requires target_id")
            return management.create_run(target_id, payload.get("providerId"), payload.get("profileId"))
        if action_id == "task.archive":
            if not target_id:
                raise ValueError("task.archive requires target_id")
            return management.archive_task(target_id)
        if action_id == "task.delete":
            if not target_id:
                raise ValueError("task.delete requires target_id")
            return management.delete_task(target_id)
        if action_id == "intel.promote":
            if not target_id:
                raise ValueError("intel.promote requires target_id")
            return management.promote_intel(target_id, payload.get("providerId"))
        if action_id == "intel.delete":
            if not target_id:
                raise ValueError("intel.delete requires target_id")
            return management.delete_intel(target_id)
        if action_id == "intel.cleanup":
            return management.cleanup_intel(str(payload.get("mode") or "promoted"))
        if action_id == "run.pause":
            if not target_id:
                raise ValueError("run.pause requires target_id")
            return management.pause_run(target_id)
        if action_id == "run.resume":
            if not target_id:
                raise ValueError("run.resume requires target_id")
            return management.resume_run(target_id)
        if action_id == "run.cancel":
            if not target_id:
                raise ValueError("run.cancel requires target_id")
            return management.cancel_run(target_id)
        if action_id == "run.delete":
            if not target_id:
                raise ValueError("run.delete requires target_id")
            return management.delete_run(target_id)
        if action_id == "approval.approve":
            if not target_id:
                raise ValueError("approval.approve requires target_id")
            return management.approve_approval(target_id)
        if action_id == "approval.reject":
            if not target_id:
                raise ValueError("approval.reject requires target_id")
            return management.reject_approval(target_id)
        if action_id == "approval.delete":
            if not target_id:
                raise ValueError("approval.delete requires target_id")
            return management.delete_approval(target_id)
        if action_id == "provider.save_config":
            if not target_id:
                raise ValueError("provider.save_config requires target_id")
            return management.save_provider_config(
                target_id,
                api_key=payload.get("apiKey"),
                base_url=payload.get("baseUrl"),
                model=payload.get("model"),
            )
        if action_id == "provider.test":
            if not target_id:
                raise ValueError("provider.test requires target_id")
            return management.test_provider(
                target_id,
                api_key=payload.get("apiKey"),
                base_url=payload.get("baseUrl"),
                model=payload.get("model"),
            )
        if action_id.startswith("service."):
            if target_type != "service" or not target_id:
                raise ValueError("Service actions require service target")
            return self.service_control.execute_service_action(target_id, action_id, payload)
        raise ValueError(f"Unsupported action: {action_id}")

    def _task_actions(self, task_id: str) -> list[dict[str, Any]]:
        task = self.tasks.get(task_id)
        if not task:
            return []
        runs = self.runs.list()
        approvals = self.approvals.list()
        has_active_run = any(
            run.get("taskId") == task_id and run.get("status") not in {"completed", "failed", "canceled"}
            for run in runs
        )
        has_pending_approval = any(
            approval.get("taskId") == task_id and approval.get("status") == "pending"
            for approval in approvals
        )
        runnable = task.get("status") not in {"archived", "adopted"} and not has_active_run and not has_pending_approval
        return [
            build_action_descriptor(
                action_id="task.run",
                label="启动运行",
                description="基于当前任务创建新的运行实例。",
                target_type="task",
                target_id=task_id,
                execution_mode="backend",
                available=runnable,
                reason=None if runnable else "当前任务不可运行，可能已归档、已有运行或存在待审批。",
                input_schema={
                    "type": "object",
                    "properties": {
                        "providerId": {"type": "string"},
                        "profileId": {"type": "string"},
                    },
                },
            ),
            build_action_descriptor(
                action_id="task.archive",
                label="归档任务",
                description="将任务状态标记为 archived。",
                target_type="task",
                target_id=task_id,
                execution_mode="backend",
                available=task.get("status") != "archived",
                reason="任务已归档。" if task.get("status") == "archived" else None,
                requires_confirmation=True,
                confirmation_text="确认归档这个任务吗？",
            ),
            build_action_descriptor(
                action_id="task.delete",
                label="删除任务",
                description="删除任务记录，但不会删除已有运行产物。",
                target_type="task",
                target_id=task_id,
                execution_mode="backend",
                risk_level="high",
                available=not has_active_run and not has_pending_approval,
                reason="存在活跃运行或待审批，暂不允许删除。" if has_active_run or has_pending_approval else None,
                requires_confirmation=True,
                confirmation_text="确认删除这个任务吗？",
            ),
        ]

    def _intel_actions(self, intel_id: str) -> list[dict[str, Any]]:
        intel = self.intel.get(intel_id)
        if not intel:
            return []
        promoted = intel.get("status") == "promoted"
        return [
            build_action_descriptor(
                action_id="intel.promote",
                label="转成任务",
                description="将情报事件提升为平台任务。",
                target_type="intel",
                target_id=intel_id,
                execution_mode="backend",
                available=not promoted,
                reason="该情报已经转成任务。" if promoted else None,
                input_schema={
                    "type": "object",
                    "properties": {"providerId": {"type": "string"}},
                },
            ),
            build_action_descriptor(
                action_id="intel.delete",
                label="删除情报",
                description="删除这条情报记录。",
                target_type="intel",
                target_id=intel_id,
                execution_mode="backend",
                risk_level="medium",
                requires_confirmation=True,
                confirmation_text="确认删除这条情报吗？",
            ),
        ]

    def _run_actions(self, run_id: str) -> list[dict[str, Any]]:
        run = self.runs.get(run_id)
        if not run:
            return []
        status = str(run.get("status") or "")
        control = str(run.get("controlState") or "active")
        terminal = status in {"completed", "failed", "canceled"}
        return [
            build_action_descriptor(
                action_id="run.pause",
                label="暂停运行",
                description="将运行的控制状态切换为 paused。",
                target_type="run",
                target_id=run_id,
                execution_mode="backend",
                available=not terminal and control != "paused",
                reason="运行已结束或已暂停。" if terminal or control == "paused" else None,
            ),
            build_action_descriptor(
                action_id="run.resume",
                label="继续运行",
                description="将运行的控制状态切换为 active。",
                target_type="run",
                target_id=run_id,
                execution_mode="backend",
                available=not terminal and control == "paused",
                reason="只有已暂停运行才能继续。" if terminal or control != "paused" else None,
            ),
            build_action_descriptor(
                action_id="run.cancel",
                label="取消运行",
                description="请求当前运行进入取消流程。",
                target_type="run",
                target_id=run_id,
                execution_mode="backend",
                risk_level="medium",
                available=not terminal and control != "canceled",
                reason="运行已结束或已经取消。" if terminal or control == "canceled" else None,
                requires_confirmation=True,
                confirmation_text="确认取消这个运行吗？",
            ),
            build_action_descriptor(
                action_id="run.delete",
                label="删除运行记录",
                description="删除已结束的运行记录。",
                target_type="run",
                target_id=run_id,
                execution_mode="backend",
                risk_level="medium",
                available=terminal,
                reason="只有已结束的运行才允许删除。" if not terminal else None,
                requires_confirmation=True,
                confirmation_text="确认删除这个运行记录吗？",
            ),
        ]

    def _approval_actions(self, approval_id: str) -> list[dict[str, Any]]:
        approval = self.approvals.get(approval_id)
        if not approval:
            return []
        pending = approval.get("status") == "pending"
        return [
            build_action_descriptor(
                action_id="approval.approve",
                label="批准审批",
                description="批准当前审批项，并推动技能发布或任务采纳。",
                target_type="approval",
                target_id=approval_id,
                execution_mode="backend",
                available=pending,
                reason="审批已处理。" if not pending else None,
            ),
            build_action_descriptor(
                action_id="approval.reject",
                label="拒绝审批",
                description="拒绝当前审批项，并归档对应任务。",
                target_type="approval",
                target_id=approval_id,
                execution_mode="backend",
                available=pending,
                reason="审批已处理。" if not pending else None,
            ),
            build_action_descriptor(
                action_id="approval.delete",
                label="删除审批记录",
                description="删除已经处理完成的审批记录。",
                target_type="approval",
                target_id=approval_id,
                execution_mode="backend",
                risk_level="medium",
                available=not pending,
                reason="待审批项必须先处理后才能删除。" if pending else None,
                requires_confirmation=True,
                confirmation_text="确认删除这个审批记录吗？",
            ),
        ]

    def _provider_actions(self, provider_id: str) -> list[dict[str, Any]]:
        provider = self.providers.get_provider(provider_id)
        if not provider:
            return []
        provider_label = str(provider.get("label") or provider_id)
        common_schema = {
            "type": "object",
            "properties": {
                "model": {"type": "string"},
                "baseUrl": {"type": "string"},
                "apiKey": {"type": "string"},
            },
        }
        return [
            build_action_descriptor(
                action_id="provider.save_config",
                label="保存模型接口配置",
                description=f"保存 {provider_label} 的接口配置。",
                target_type="provider",
                target_id=provider_id,
                execution_mode="backend",
                input_schema=common_schema,
            ),
            build_action_descriptor(
                action_id="provider.test",
                label="测试模型接口",
                description=f"测试 {provider_label} 的接口连通性。",
                target_type="provider",
                target_id=provider_id,
                execution_mode="backend",
                input_schema=common_schema,
            ),
        ]

    def _intel_cleanup_action(self) -> dict[str, Any]:
        return build_action_descriptor(
            action_id="intel.cleanup",
            label="清理情报池",
            description="按模式清理已提升、已归档或全部情报记录。",
            target_type="intel_collection",
            target_id=None,
            execution_mode="backend",
            risk_level="medium",
            requires_confirmation=True,
            confirmation_text="确认按当前模式清理情报池吗？",
            input_schema={
                "type": "object",
                "properties": {
                    "mode": {
                        "type": "string",
                        "enum": ["promoted", "archived", "stale", "all"],
                        "default": "promoted",
                    }
                },
            },
        )
