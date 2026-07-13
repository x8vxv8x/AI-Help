from __future__ import annotations

from pathlib import Path
from typing import Any

from ...core import CapabilityRequest
from ...core.state_machine import apply_run_status, apply_task_status
from ...core.extension_protocol import normalize_skill_package_record
from ...shared import now_iso
from .services import RunApprovalService, RunArtifactService, RunControlService, RunDecisionService, RunLogService


class RunWorkflowWorker:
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
        self.generated_skills = generated_skills
        self.provider_gateway = provider_gateway
        self.capability_executor = capability_executor
        self.task_graphs = task_graphs
        self.subagents = subagents
        self.proposal_pipeline = proposal_pipeline
        self.logger = RunLogService(runs, event_bus)
        self.control = RunControlService(runs, tasks, self.logger)
        self.decisions = RunDecisionService()
        self.artifacts = RunArtifactService(runs, capability_executor)
        self.approvals = RunApprovalService(approvals, runs, event_bus)

    def execute(self, run_id: str) -> None:
        try:
            run, task = self._load_context(run_id)
            if not run or not task:
                return
            provider_id = run["providerId"]
            profile_id = run["profileId"]
            workspace_path = self._prepare_workspace(run_id, task)
            self.runs.update(run_id, {"workspacePath": str(workspace_path)})
            self.logger.publish(run_id, "run_started", f'Started run for "{task["title"]}".')
            if self.task_graphs:
                self.task_graphs.record_node(
                    run_id,
                    node_id="workspace",
                    kind="runtime",
                    label="workspace",
                    status="completed",
                    metadata={"workspacePath": str(workspace_path)},
                )
            if self._checkpoint(run_id, task, "run_started"):
                return
            if task.get("taskType") == "skill_build":
                self._execute_skill_build(run_id, task, provider_id, profile_id, workspace_path)
                return
            self._execute_analysis(run_id, task, provider_id, profile_id, workspace_path)
        except Exception as error:
            self._fail_run(run_id, str(error))

    def _load_context(self, run_id: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        run = self.runs.get(run_id)
        if not run:
            return None, None
        task = self.tasks.get(run["taskId"])
        if not task:
            return run, None
        return run, task

    def _prepare_workspace(self, run_id: str, task: dict[str, Any]) -> Path:
        workspace_result = self.capability_executor.execute(
            CapabilityRequest(
                actor="platform",
                capability_id="workspace.create",
                payload={"run_id": run_id, "task_title": task["title"]},
                context={"run_id": run_id, "task_id": task["id"]},
            )
        )
        return Path(workspace_result["workspacePath"])

    def _execute_analysis(self, run_id: str, task: dict[str, Any], provider_id: str, profile_id: str, workspace_path: Path) -> None:
        debug_planner = self._planner_debug_enabled(task)
        scout = self._run_subagent(run_id, task, provider_id, "scout", {"stage": "discovery"}, debug=debug_planner)
        self._record_stage(run_id, "discovery", scout)
        self.logger.publish(run_id, "discovery", scout["content"])
        if self._checkpoint(run_id, task, "discovery"):
            return

        evaluation = self._run_subagent(run_id, task, provider_id, "evaluator", {"discovery": scout["content"]}, debug=debug_planner)
        self._record_stage(run_id, "evaluation", evaluation)
        self.logger.publish(run_id, "evaluation", evaluation["content"])
        if self._checkpoint(run_id, task, "evaluation"):
            return

        runtime_probe = self._inspect_runtime(run_id, task, profile_id, workspace_path)
        if self._checkpoint(run_id, task, "runtime_probe"):
            return

        implementation = self._run_subagent(
            run_id,
            task,
            provider_id,
            "implementer",
            {
                "evaluation": evaluation["content"],
                "executionProfile": profile_id,
                "workspacePath": str(workspace_path),
            },
            debug=debug_planner,
        )
        self._record_stage(run_id, "implementation", implementation)
        self.logger.publish(run_id, "implementation", implementation["content"])
        if self._checkpoint(run_id, task, "implementation"):
            return

        artifact_paths = self.artifacts.write_analysis_artifacts(
            run_id=run_id,
            task=task,
            provider_id=provider_id,
            profile_id=profile_id,
            workspace_path=workspace_path,
            runtime_probe=runtime_probe,
            evaluation=evaluation,
            implementation=implementation,
        )
        self.logger.publish(run_id, "artifacts", "Wrote experiment note and summary artifacts.")
        if self._checkpoint(run_id, task, "artifacts"):
            return

        verification = self._run_subagent(
            run_id,
            task,
            provider_id,
            "verifier",
            {"runtimeProbe": runtime_probe, "artifacts": artifact_paths},
            debug=debug_planner,
        )
        self._record_stage(run_id, "verification", verification)
        self.logger.publish(run_id, "verification", verification["content"])
        if self._checkpoint(run_id, task, "verification"):
            return

        decision = self.decisions.decide_analysis(task, runtime_probe, evaluation, verification)
        self._finalize_decision(
            run_id=run_id,
            task=task,
            decision=decision,
            approval_title=task["title"],
            approval_source="orchestrator",
        )

    def _execute_skill_build(self, run_id: str, task: dict[str, Any], provider_id: str, profile_id: str, workspace_path: Path) -> None:
        debug_planner = self._planner_debug_enabled(task)
        discovery = self._run_subagent(
            run_id,
            task,
            provider_id,
            "scout",
            {"stage": "skill_build_discovery", "metadata": task.get("metadata", {})},
            debug=debug_planner,
        )
        self._record_stage(run_id, "discovery", discovery)
        self.logger.publish(run_id, "discovery", discovery["content"])
        if self._checkpoint(run_id, task, "discovery"):
            return

        runtime_probe = self._inspect_runtime(run_id, task, profile_id, workspace_path)
        if self._checkpoint(run_id, task, "runtime_probe"):
            return

        planner_context = {"workspacePath": str(workspace_path), "runtimeProbe": runtime_probe}

        try:
            blueprint_plan = self._record_subagent_step(
                run_id,
                task,
                provider_id,
                "skill_blueprint",
                planner_context,
                lambda: self.provider_gateway.plan_skill_blueprint(
                    provider_id,
                    task,
                    planner_context,
                    debug=debug_planner,
                ),
            )
        except Exception as error:
            self._record_failed_stage(run_id, "skill_blueprint", error)
            raise
        blueprint = blueprint_plan["blueprint"]
        self.runs.append_stage(
            run_id,
            {"name": "skill_blueprint", "status": "completed", "output": blueprint_plan, "timestamp": now_iso()},
        )
        self.logger.publish(
            run_id,
            "skill_blueprint",
            f'Planned skill blueprint: {blueprint.get("label")} | canonical={blueprint.get("canonicalCapability") or blueprint.get("label")} | protocol={blueprint.get("protocolVersion")}',
        )
        if self._checkpoint(run_id, task, "skill_blueprint"):
            return

        if not blueprint.get("buildable", True):
            self._finalize_decision(
                run_id=run_id,
                task=task,
                decision={
                    "status": "archive",
                    "reason": blueprint.get("buildReason") or "Skill blueprint is not buildable with the current package protocol.",
                },
                approval_title=task["title"],
                approval_source="skill_build",
            )
            return

        try:
            skill_files = self._record_subagent_step(
                run_id,
                task,
                provider_id,
                "skill_files",
                {"plannerContext": planner_context, "blueprint": blueprint},
                lambda: self.provider_gateway.materialize_skill_package_files(
                    provider_id,
                    task,
                    blueprint,
                    planner_context,
                    debug=debug_planner,
                ),
            )
        except Exception as error:
            self._record_failed_stage(run_id, "skill_files", error)
            raise
        self.runs.append_stage(
            run_id,
            {"name": "skill_files", "status": "completed", "output": skill_files, "timestamp": now_iso()},
        )
        self.logger.publish(
            run_id,
            "skill_files",
            f'Materialized native skill implementation files: {len(skill_files.get("implementationFiles", []))} file(s).',
        )
        if self._checkpoint(run_id, task, "skill_files"):
            return

        implementation = blueprint.get("implementation") if isinstance(blueprint.get("implementation"), dict) else {}
        generated_files = skill_files.get("implementationFiles", [])
        spec = {**blueprint, "implementation": {**implementation, "files": generated_files}}
        self.runs.append_stage(
            run_id,
            {
                "name": "skill_spec",
                "status": "completed",
                "output": {
                    "providerId": skill_files.get("providerId"),
                    "mode": skill_files.get("mode"),
                    "model": skill_files.get("model"),
                    "spec": {
                        "buildable": spec.get("buildable", True),
                        "buildReason": spec.get("buildReason"),
                        "protocolVersion": spec.get("protocolVersion"),
                        "label": spec.get("label"),
                        "title": spec.get("title"),
                        "canonicalCapability": spec.get("canonicalCapability"),
                        "fileCount": len(generated_files),
                        "entry": (spec.get("implementation") or {}).get("entry"),
                        "validation": (spec.get("implementation") or {}).get("validation"),
                    },
                },
                "timestamp": now_iso(),
            },
        )
        self.logger.publish(
            run_id,
            "skill_spec",
            f'Assembled final native skill spec: {spec.get("label")} with {len(generated_files)} implementation file(s).',
        )
        if self._checkpoint(run_id, task, "skill_spec"):
            return

        artifact = self.capability_executor.execute(
            CapabilityRequest(
                actor="platform",
                capability_id="skill.build_package",
                payload={"spec": spec, "workspace_path": str(workspace_path)},
                context={"run_id": run_id, "task_id": task["id"]},
            )
        )
        review_bundle = self.capability_executor.execute(
            CapabilityRequest(
                actor="platform",
                capability_id="local_execution.write_skill_review",
                profile_id=profile_id,
                payload={"workspace_path": str(workspace_path), "skill": {**spec, **artifact}},
                context={"run_id": run_id, "task_id": task["id"]},
            )
        )
        self.runs.append_stage(
            run_id,
            {
                "name": "artifact_build",
                "status": "completed" if review_bundle["ok"] else "failed",
                "output": {"artifact": artifact, "reviewBundle": review_bundle},
                "timestamp": now_iso(),
            },
        )
        self.logger.publish(run_id, "artifact_build", "Built executable skill artifact and wrote spec summary.")
        if self._checkpoint(run_id, task, "artifact_build"):
            return

        validation = self.capability_executor.execute(
            CapabilityRequest(
                actor="platform",
                capability_id="skill.test_package",
                profile_id=profile_id,
                payload={"package_root": artifact["packageRoot"]},
                context={"run_id": run_id, "task_id": task["id"]},
            )
        )
        self.runs.append_stage(
            run_id,
            {
                "name": "validation",
                "status": "completed" if validation["ok"] else "failed",
                "output": validation,
                "timestamp": now_iso(),
            },
        )
        self.logger.publish(run_id, "validation", validation["stdout"] or validation["stderr"] or "Skill validation completed.")
        if self._checkpoint(run_id, task, "validation"):
            return

        skill_package_record = self.generated_skills.create(
            normalize_skill_package_record(
                {
                    "label": artifact["label"],
                    "title": spec.get("title"),
                    "purpose": spec.get("purpose"),
                    "sourceKind": spec.get("sourceKind") or "generated",
                    "sourceRef": spec.get("sourceRef")
                    or {
                        "taskId": task["id"],
                        "runId": run_id,
                        "intelId": task.get("metadata", {}).get("sourceIntelId"),
                        "origin": "missing_skill" if task.get("category") == "missing_skill" else "platform_task",
                    },
                    "canonicalCapability": spec.get("canonicalCapability"),
                    "capabilityLabels": spec.get("capabilityLabels", []),
                    "rawCapabilityLabels": spec.get("rawCapabilityLabels", []),
                    "triggerExamples": spec.get("triggerExamples", []),
                    "protocolVersion": artifact["protocolVersion"],
                    "runtimeKind": artifact["runtimeKind"],
                    "executionProfile": spec.get("executionProfile"),
                    "inputSchema": spec.get("inputSchema", {}),
                    "outputSchema": spec.get("outputSchema", {}),
                    "permissions": artifact.get("projected", {}).get("permissions", {}),
                    "permissionProjection": artifact.get("projected", {}).get("permissionProjection", {}),
                    "runtimeProjection": artifact.get("projected", {}).get("runtimeProjection", {}),
                    "validationProjection": artifact.get("projected", {}).get("validationProjection", {}),
                    "catalogProjection": artifact.get("projected", {}).get("catalogProjection", {}),
                    "configSchema": artifact.get("projected", {}).get("configSchema", {}),
                    "implementation": artifact.get("projected", {}).get("implementation", {}),
                    "spec": spec,
                    "artifact": artifact,
                    "validation": validation,
                    "sourceTaskId": task["id"],
                    "sourceRunId": run_id,
                    "artifactPath": artifact["packageRoot"],
                    "metadataPath": artifact.get("metadataPath"),
                    "permissionsPath": artifact.get("permissionsPath"),
                    "configSchemaPath": artifact.get("configSchemaPath"),
                    "implementationPath": artifact.get("implementationPath"),
                    "status": "validated" if validation["ok"] else "validation_failed",
                    "metadata": {
                        "taskType": task.get("taskType"),
                        "sourceIntelId": task.get("metadata", {}).get("sourceIntelId"),
                    },
                },
                default_source_kind=str(spec.get("sourceKind") or "generated"),
                default_status="validated" if validation["ok"] else "validation_failed",
            )
        )
        review_output = self.artifacts.record_skill_artifacts(run_id, artifact, review_bundle, validation, skill_package_record)

        verification = self._run_subagent(
            run_id,
            task,
            provider_id,
            "verifier",
            {
                "runtimeProbe": runtime_probe,
                "generatedSkill": skill_package_record,
                "artifacts": [
                    review_output.get("json"),
                    review_output.get("markdown"),
                    artifact["packageRoot"],
                    validation.get("reportPath"),
                ],
            },
            debug=debug_planner,
        )
        self._record_stage(run_id, "verification", verification)
        self.logger.publish(run_id, "verification", verification["content"])
        if self._checkpoint(run_id, task, "verification"):
            return

        decision = self.decisions.decide_skill_build(runtime_probe, skill_package_record, validation)
        self._finalize_decision(
            run_id=run_id,
            task=task,
            decision=decision,
            approval_title=f'{task["title"]} / {skill_package_record["label"]}',
            approval_source="skill_build",
        )

    def _inspect_runtime(self, run_id: str, task: dict[str, Any], profile_id: str, workspace_path: Path) -> dict[str, Any]:
        runtime_probe = self.capability_executor.execute(
            CapabilityRequest(
                actor="platform",
                capability_id="local_execution.inspect_python_runtime",
                profile_id=profile_id,
                payload={"workspace_path": str(workspace_path)},
                context={"run_id": run_id, "task_id": task["id"]},
            )
        )
        self.runs.append_stage(
            run_id,
            {
                "name": "runtime_probe",
                "status": "completed" if runtime_probe["ok"] else "failed",
                "output": runtime_probe,
                "timestamp": now_iso(),
            },
        )
        self.logger.publish(run_id, "runtime_probe", f'Python runtime probe: {runtime_probe.get("output")}')
        return runtime_probe

    def _record_stage(self, run_id: str, name: str, output: dict[str, Any]) -> None:
        self.runs.append_stage(run_id, {"name": name, "status": "completed", "output": output, "timestamp": now_iso()})
        if self.task_graphs:
            self.task_graphs.record_node(
                run_id,
                node_id=f"stage:{name}",
                kind="stage",
                label=name,
                status="completed",
                metadata={"stage": name},
            )

    def _record_failed_stage(self, run_id: str, name: str, error: Exception) -> None:
        output: dict[str, Any] = {"error": str(error)}
        meta = getattr(error, "meta", None)
        trace = getattr(error, "trace", None)
        stage = getattr(error, "stage", None)
        if isinstance(meta, dict) and meta:
            output["meta"] = meta
        if isinstance(trace, dict) and trace:
            output["trace"] = trace
        if stage:
            output["plannerStage"] = stage
        self.runs.append_stage(run_id, {"name": name, "status": "failed", "output": output, "timestamp": now_iso()})
        if self.task_graphs:
            self.task_graphs.record_node(
                run_id,
                node_id=f"stage:{name}",
                kind="stage",
                label=name,
                status="failed",
                metadata=output,
            )

    def _finalize_decision(
        self,
        *,
        run_id: str,
        task: dict[str, Any],
        decision: dict[str, Any],
        approval_title: str,
        approval_source: str,
    ) -> None:
        self.runs.append_stage(
            run_id,
            {"name": "decision", "status": "completed", "output": decision, "timestamp": now_iso()},
        )
        if decision["status"] == "needs_human_review":
            self.approvals.ensure_pending(
                task=task,
                run_id=run_id,
                title=approval_title,
                summary=decision["reason"],
                source=approval_source,
            )
        next_task_status = "ready_for_review" if decision["status"] == "needs_human_review" else ("archived" if decision["status"] == "archive" else "completed")
        self.tasks.update(task["id"], apply_task_status(self.tasks.get(task["id"]) or task, next_task_status))
        current_run = self.runs.get(run_id) or {"status": "running"}
        self.runs.update(run_id, {**apply_run_status(current_run, "completed"), "decision": decision["status"]})
        if self.task_graphs:
            self.task_graphs.record_node(
                run_id,
                node_id="decision",
                kind="decision",
                label=decision["status"],
                status="completed",
                metadata=decision,
            )
            self.task_graphs.finish_graph(run_id, status=decision["status"])
        if self.proposal_pipeline:
            finalized_run = self.runs.get(run_id)
            if finalized_run:
                self.proposal_pipeline.create_from_run(
                    task=self.tasks.get(task["id"]) or task,
                    run=finalized_run,
                    decision=decision,
                    workspace_path=finalized_run.get("workspacePath"),
                )
        self.logger.publish(run_id, "decision", decision["reason"], final=True)

    def _fail_run(self, run_id: str, message: str) -> None:
        current_run = self.runs.get(run_id) or {"status": "running"}
        self.runs.update(run_id, {**apply_run_status(current_run, "failed"), "decision": "archive"})
        run = self.runs.get(run_id)
        if run:
            task_id = run.get("taskId")
            if task_id:
                task = self.tasks.get(task_id)
                if task:
                    self.tasks.update(task_id, apply_task_status(task, "failed"))
            if self.task_graphs:
                self.task_graphs.record_node(
                    run_id,
                    node_id="failure",
                    kind="decision",
                    label="failed",
                    status="failed",
                    metadata={"message": message},
                )
                self.task_graphs.finish_graph(run_id, status="failed")
        self.logger.publish(run_id, "error", message, final=True)

    def _run_subagent(
        self,
        run_id: str,
        task: dict[str, Any],
        provider_id: str,
        role: str,
        context: dict[str, Any],
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        if not self.subagents:
            return self.provider_gateway.run_agent(provider_id, role, task, context, debug=debug)
        return self.subagents.record_platform_agent(
            parent_run_id=run_id,
            parent_task_id=task["id"],
            role=role,
            input_payload={"providerId": provider_id, "context": context, "debug": debug},
            execute=lambda: self.provider_gateway.run_agent(provider_id, role, task, context, debug=debug),
        )

    def _record_subagent_step(
        self,
        run_id: str,
        task: dict[str, Any],
        provider_id: str,
        role: str,
        input_payload: dict[str, Any],
        execute,
    ) -> dict[str, Any]:
        if not self.subagents:
            return execute()
        return self.subagents.record_platform_agent(
            parent_run_id=run_id,
            parent_task_id=task["id"],
            role=role,
            input_payload={"providerId": provider_id, "context": input_payload},
            execute=execute,
        )

    def _checkpoint(self, run_id: str, task: dict[str, Any], stage: str) -> bool:
        delay_ms = int(task.get("metadata", {}).get("stepDelayMs", 0))
        return self.control.checkpoint(run_id, task, stage, delay_ms)

    def _planner_debug_enabled(self, task: dict[str, Any]) -> bool:
        metadata = task.get("metadata") or {}
        return bool(metadata.get("debugPlanner"))
