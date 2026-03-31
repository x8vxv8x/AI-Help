from __future__ import annotations

from pathlib import Path
from typing import Any

from ..shared import make_id, now_iso
from .base import JsonRepository


class ProposalRepository(JsonRepository):
    def __init__(self, directory: Path, lock=None) -> None:
        super().__init__(directory, lock)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = now_iso()
        proposal = {
            "id": make_id("proposal", payload.get("taskId") or payload.get("runId") or "proposal"),
            "taskId": payload.get("taskId"),
            "runId": payload.get("runId"),
            "status": payload.get("status", "draft"),
            "title": payload.get("title") or payload.get("taskId") or payload.get("runId"),
            "summary": payload.get("summary", ""),
            "decision": payload.get("decision"),
            "worktree": payload.get("worktree"),
            "patchCandidates": payload.get("patchCandidates", []),
            "artifacts": payload.get("artifacts", []),
            "metadata": payload.get("metadata", {}),
            "createdAt": now,
            "updatedAt": now,
        }
        return self.write(proposal["id"], proposal)

    def get(self, proposal_id: str) -> dict[str, Any] | None:
        return self.read(proposal_id)

    def update(self, proposal_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        proposal = self.read(proposal_id)
        if not proposal:
            raise KeyError(f"Proposal not found: {proposal_id}")
        proposal.update(patch)
        proposal["updatedAt"] = now_iso()
        return self.write(proposal_id, proposal)

    def list(self) -> list[dict[str, Any]]:
        return self.list_all()

