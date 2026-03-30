from __future__ import annotations

import json
from pathlib import Path
from threading import Thread
from typing import Any

from .storage import FileStorage, now_iso


class Orchestrator:
    def __init__(self, storage: FileStorage, provider_gateway: Any, sandbox_manager: Any, event_bus: Any) -> None:
        self.storage = storage
        self.provider_gateway = provider_gateway
        self.sandbox_manager = sandbox_manager
        self.event_bus = event_bus

    def start_run(self, task_id: str, provider_id: str | None, profile_id: str | None) -> dict[str, Any]:
        task = self.storage.get_task(task_id)
        if not task:
            raise KeyError(f"Task not found: {task_id}")

        provider = self.provider_gateway.get_provider(provider_id or task["preferredProvider"])
        sandbox_profile = profile_id or "restricted"
        run = self.storage.create_run(
            {
                "taskId": task["id"],
                "providerId": provider["id"],
                "profileId": sandbox_profile,
            }
        )
        self.storage.update_task(task["id"], {"status": "running"})

        worker = Thread(target=self._execute_run, args=(run["id"],), daemon=True)
        worker.start()
        return self.storage.get_run(run["id"])

    def _execute_run(self, run_id: str) -> None:
        try:
            run = self.storage.get_run(run_id)
            if not run:
                return
            task = self.storage.get_task(run["taskId"])
            if not task:
                return
            provider_id = run["providerId"]
            profile_id = run["profileId"]

            workspace_path = self.sandbox_manager.create_workspace(run_id, task["title"])
            self.storage.update_run(run_id, {"workspacePath": str(workspace_path)})
            self._log(run_id, "run_started", f'Started run for "{task["title"]}".')

            scout = self.provider_gateway.run_agent(provider_id, "scout", task, {"stage": "discovery"})
            self.storage.append_run_stage(run_id, self._stage("discovery", scout))
            self._log(run_id, "discovery", scout["content"])

            evaluation = self.provider_gateway.run_agent(
                provider_id,
                "evaluator",
                task,
                {"discovery": scout["content"]},
            )
            self.storage.append_run_stage(run_id, self._stage("evaluation", evaluation))
            self._log(run_id, "evaluation", evaluation["content"])

            runtime_probe = self.sandbox_manager.execute_action(profile_id, "inspect_python_runtime", workspace_path)
            self.storage.append_run_stage(
                run_id,
                {
                    "name": "sandbox_probe",
                    "status": "completed" if runtime_probe["ok"] else "failed",
                    "output": runtime_probe,
                    "timestamp": now_iso(),
                },
            )
            self._log(run_id, "sandbox_probe", f'Python runtime probe: {runtime_probe.get("output")}')

            implementation = self.provider_gateway.run_agent(
                provider_id,
                "implementer",
                task,
                {
                    "evaluation": evaluation["content"],
                    "sandboxProfile": profile_id,
                    "workspacePath": str(workspace_path),
                },
            )
            self.storage.append_run_stage(run_id, self._stage("implementation", implementation))
            self._log(run_id, "implementation", implementation["content"])

            note_result = self.sandbox_manager.execute_action(
                profile_id,
                "write_experiment_note",
                workspace_path,
                {
                    "taskTitle": task["title"],
                    "goal": task["goal"],
                    "summary": implementation["content"],
                    "recommendation": "Proceed to verification if the evidence remains consistent.",
                },
            )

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
            self.storage.add_run_artifact(run_id, {"type": "note", "path": note_result["output"]})
            self.storage.add_run_artifact(run_id, {"type": "summary", "path": str(summary_path)})
            self._log(run_id, "artifacts", "Wrote experiment note and summary artifacts.")

            verification = self.provider_gateway.run_agent(
                provider_id,
                "verifier",
                task,
                {"runtimeProbe": runtime_probe, "artifacts": [note_result["output"], str(summary_path)]},
            )
            self.storage.append_run_stage(run_id, self._stage("verification", verification))
            self._log(run_id, "verification", verification["content"])

            decision = self._decide(task, runtime_probe, evaluation, verification)
            self.storage.append_run_stage(
                run_id,
                {"name": "decision", "status": "completed", "output": decision, "timestamp": now_iso()},
            )
            self.storage.update_task(
                task["id"],
                {"status": "ready_for_review" if decision["status"] == "needs_human_review" else "completed"},
            )
            self.storage.update_run(run_id, {"status": "completed", "decision": decision["status"]})
            self._log(run_id, "decision", decision["reason"], final=True)
        except Exception as error:
            self.storage.update_run(run_id, {"status": "failed", "decision": "archive"})
            run = self.storage.get_run(run_id)
            if run:
                task_id = run.get("taskId")
                if task_id:
                    self.storage.update_task(task_id, {"status": "failed"})
            self._log(run_id, "error", str(error), final=True)

    def _stage(self, name: str, output: dict[str, Any]) -> dict[str, Any]:
        return {"name": name, "status": "completed", "output": output, "timestamp": now_iso()}

    def _decide(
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

    def _log(self, run_id: str, stage: str, message: str, final: bool = False) -> None:
        entry = {"timestamp": now_iso(), "stage": stage, "message": message, "final": final}
        self.storage.append_run_log(run_id, entry)
        self.event_bus.publish(run_id, entry)
