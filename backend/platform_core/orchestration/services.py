from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ...core.control_protocol import build_approval_state, build_control_event, build_run_state


class RunLogService:
    def __init__(self, runs: Any, event_bus: Any) -> None:
        self.runs = runs
        self.event_bus = event_bus

    def publish(
        self,
        run_id: str,
        stage: str,
        message: str,
        *,
        final: bool = False,
        event_type: str = "run.log",
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        run = self.runs.get(run_id) or {"id": run_id}
        entry = build_control_event(
            stream="run",
            event_type=event_type,
            entity_type="run",
            entity_id=run_id,
            message=message,
            payload={"stage": stage, **(payload or {})},
            state=build_run_state(run),
            final=final,
        )
        self.runs.append_log(run_id, entry)
        self.event_bus.publish(run_id, entry)
        return entry


class RunControlService:
    def __init__(self, runs: Any, tasks: Any, logger: RunLogService) -> None:
        self.runs = runs
        self.tasks = tasks
        self.logger = logger

    def checkpoint(self, run_id: str, task: dict[str, Any], stage: str, delay_ms: int) -> bool:
        self._sleep_with_control(run_id, delay_ms)
        while True:
            run = self.runs.get(run_id)
            if not run:
                return True
            control = run.get("controlState", "active")
            if control == "canceled":
                self.runs.update(run_id, {"status": "canceled", "decision": "archive"})
                self.tasks.update(task["id"], {"status": "canceled"})
                self.logger.publish(run_id, "canceled", f'Run canceled after stage "{stage}".', final=True)
                return True
            if control != "paused":
                return False
            time.sleep(0.1)

    def _sleep_with_control(self, run_id: str, delay_ms: int) -> None:
        if delay_ms <= 0:
            return
        elapsed = 0.0
        interval = 0.05
        total = delay_ms / 1000.0
        while elapsed < total:
            run = self.runs.get(run_id)
            if not run or run.get("controlState") == "canceled":
                return
            time.sleep(interval)
            elapsed += interval


class RunDecisionService:
    def decide_analysis(
        self,
        task: dict[str, Any],
        runtime_probe: dict[str, Any],
        evaluation: dict[str, Any],
        verification: dict[str, Any],
    ) -> dict[str, Any]:
        positive = "review" in f'{evaluation["content"]} {verification["content"]}'.lower()
        if task["riskLevel"] == "low" and runtime_probe["ok"] and positive:
            return {
                "status": "needs_human_review",
                "reason": "Low-risk experiment completed with a passing Python runtime probe and positive verification summary.",
            }
        return {
            "status": "archive",
            "reason": "Experiment stayed in the archive path because evidence, risk, or probe signals were not strong enough.",
        }

    def decide_skill_build(
        self,
        runtime_probe: dict[str, Any],
        generated_skill: dict[str, Any],
        validation: dict[str, Any],
    ) -> dict[str, Any]:
        if runtime_probe["ok"] and generated_skill.get("id") and validation.get("ok"):
            return {
                "status": "needs_human_review",
                "reason": f'Skill "{generated_skill["label"]}" passed local validation and is ready for human review.',
            }
        return {
            "status": "archive",
            "reason": "Skill build stayed in archive because artifact generation or validation did not complete cleanly.",
        }


class RunArtifactService:
    def __init__(self, runs: Any, capability_executor: Any) -> None:
        self.runs = runs
        self.capability_executor = capability_executor

    def write_analysis_artifacts(
        self,
        *,
        run_id: str,
        task: dict[str, Any],
        provider_id: str,
        profile_id: str,
        workspace_path: Path,
        runtime_probe: dict[str, Any],
        evaluation: dict[str, Any],
        implementation: dict[str, Any],
    ) -> list[str]:
        from ...core import CapabilityRequest

        note_result = self.capability_executor.execute(
            CapabilityRequest(
                actor="platform",
                capability_id="local_execution.write_experiment_note",
                profile_id=profile_id,
                payload={
                    "workspace_path": str(workspace_path),
                    "note": {
                        "taskTitle": task["title"],
                        "goal": task["goal"],
                        "summary": implementation["content"],
                        "recommendation": "Proceed to verification if the evidence remains consistent.",
                    },
                },
                context={"run_id": run_id, "task_id": task["id"]},
            )
        )
        note_output = note_result.get("output") if isinstance(note_result, dict) and note_result.get("ok") else None

        summary_path = workspace_path / "summary.json"
        summary_path.write_text(
            json.dumps(
                {
                    "taskId": task["id"],
                    "runId": run_id,
                    "providerId": provider_id,
                    "profileId": profile_id,
                    "runtimeProbe": runtime_probe,
                    "evaluation": evaluation["content"],
                    "implementation": implementation["content"],
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        if note_output:
            self.runs.add_artifact(run_id, {"type": "note", "path": note_output})
        self.runs.add_artifact(run_id, {"type": "summary", "path": str(summary_path)})
        return [item for item in [note_output, str(summary_path)] if item]

    def record_skill_artifacts(
        self,
        run_id: str,
        artifact: dict[str, Any],
        review_bundle: dict[str, Any],
        validation: dict[str, Any],
        skill_package_record: dict[str, Any],
    ) -> dict[str, Any]:
        self.runs.add_artifact(run_id, {"type": "skill_artifact", "path": artifact["packageRoot"]})
        self.runs.add_artifact(run_id, {"type": "skill_manifest", "path": artifact["manifestPath"]})
        review_output = review_bundle.get("output") if isinstance(review_bundle, dict) and review_bundle.get("ok") else {}
        if review_output.get("json"):
            self.runs.add_artifact(run_id, {"type": "skill_spec_json", "path": review_output["json"]})
        if review_output.get("markdown"):
            self.runs.add_artifact(run_id, {"type": "skill_review_markdown", "path": review_output["markdown"]})
        if validation.get("reportPath"):
            self.runs.add_artifact(run_id, {"type": "validation_report", "path": validation["reportPath"]})
        self.runs.add_artifact(run_id, {"type": "generated_skill", "id": skill_package_record["id"]})
        return review_output


class RunApprovalService:
    def __init__(self, approvals: Any, runs: Any, event_bus: Any) -> None:
        self.approvals = approvals
        self.runs = runs
        self.event_bus = event_bus

    def ensure_pending(self, *, task: dict[str, Any], run_id: str, title: str, summary: str, source: str) -> None:
        existing_approval = self.approvals.latest_for_task(task["id"], "pending")
        if existing_approval:
            return
        approval = self.approvals.create(
            {
                "runId": run_id,
                "taskId": task["id"],
                "title": title,
                "summary": summary,
                "source": source,
            }
        )
        run = self.runs.get(run_id) or {"id": run_id}
        event = build_control_event(
            stream="run",
            event_type="approval.pending",
            entity_type="approval",
            entity_id=approval["id"],
            message=f'已创建待审批项：{title}',
            payload={"runId": run_id, "taskId": task["id"], "summary": summary, "source": source},
            state=build_approval_state(approval),
            final=False,
        )
        self.runs.append_log(run_id, event)
        self.event_bus.publish(run_id, event)
