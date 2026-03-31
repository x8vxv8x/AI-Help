from __future__ import annotations

from pathlib import Path
from typing import Any


class ProposalPipelineService:
    def __init__(self, proposals: Any, worktrees: Any, compressor: Any) -> None:
        self.proposals = proposals
        self.worktrees = worktrees
        self.compressor = compressor

    def create_from_run(
        self,
        *,
        task: dict[str, Any],
        run: dict[str, Any],
        decision: dict[str, Any] | None,
        workspace_path: str | None,
    ) -> dict[str, Any]:
        include_paths = [Path(workspace_path)] if workspace_path else []
        worktree = self.worktrees.create(
            f'{task.get("title") or task.get("id")}-{run.get("id")}',
            include_paths=[path for path in include_paths if path.exists()],
        )
        summary = self.compressor.compress_text(
            (decision or {}).get("reason") or task.get("goal") or task.get("title") or "",
            limit=480,
        )
        return self.proposals.create(
            {
                "taskId": task.get("id"),
                "runId": run.get("id"),
                "title": task.get("title") or run.get("id"),
                "summary": summary,
                "decision": decision,
                "worktree": worktree,
                "artifacts": list(run.get("artifacts") or []),
                "metadata": {
                    "taskType": task.get("taskType"),
                    "riskLevel": task.get("riskLevel"),
                },
            }
        )

