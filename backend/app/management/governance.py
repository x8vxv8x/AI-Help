from __future__ import annotations

from typing import Any

from ...core.control_protocol import build_action_audit_event, build_action_result


class GovernanceQueryService:
    def __init__(
        self,
        action_audits: Any | None = None,
        task_graphs: Any | None = None,
        proposals: Any | None = None,
        subagent_runs: Any | None = None,
        tool_approval_requests: Any | None = None,
    ) -> None:
        self.action_audits = action_audits
        self.task_graphs = task_graphs
        self.proposals = proposals
        self.subagent_runs = subagent_runs
        self.tool_approval_requests = tool_approval_requests

    def list_action_audits(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.action_audits.list()[:limit] if self.action_audits else []

    def get_action_audit(self, audit_id: str) -> dict[str, Any] | None:
        return self.action_audits.get(audit_id) if self.action_audits else None

    def list_task_graphs(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.task_graphs.list()[:limit] if self.task_graphs else []

    def get_task_graph(self, graph_id: str) -> dict[str, Any] | None:
        return self.task_graphs.get(graph_id) if self.task_graphs else None

    def list_pending_host_bridge_requests(self) -> list[dict[str, Any]]:
        return self.action_audits.list_pending_bridge() if self.action_audits else []

    def complete_host_bridge_action(
        self,
        *,
        audit_id: str,
        ok: bool,
        summary: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not self.action_audits:
            raise KeyError("Action audit repository is not configured")
        audit = self.action_audits.get(audit_id)
        if not audit:
            raise KeyError(f"Action audit not found: {audit_id}")
        next_status = "bridge_completed" if ok else "bridge_failed"
        updated = self.action_audits.update(
            audit_id,
            {
                "status": next_status,
                "bridgeResult": {
                    "ok": ok,
                    "summary": summary,
                    "payload": dict(payload or {}),
                },
            },
        )
        return build_action_result(
            action="host_bridge.complete",
            entity_type="action_audit",
            entity_id=audit_id,
            message=summary,
            entity=updated,
            data={"bridgeResult": updated.get("bridgeResult")},
        )

    def list_proposals(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.proposals.list()[:limit] if self.proposals else []

    def get_proposal(self, proposal_id: str) -> dict[str, Any] | None:
        return self.proposals.get(proposal_id) if self.proposals else None

    def list_subagent_runs(self, limit: int = 100) -> list[dict[str, Any]]:
        return self.subagent_runs.list()[:limit] if self.subagent_runs else []

    def get_subagent_run(self, subagent_id: str) -> dict[str, Any] | None:
        return self.subagent_runs.get(subagent_id) if self.subagent_runs else None

    def recent_audit_events(self, limit: int = 50) -> list[dict[str, Any]]:
        return [build_action_audit_event(item) for item in self.list_action_audits(limit)]

    def latest_audit(self, target_type: str, target_id: str) -> dict[str, Any] | None:
        return next(
            (
                item
                for item in self.list_action_audits()
                if item.get("targetType") == target_type and item.get("targetId") == target_id
            ),
            None,
        )

    def run_task_graph(self, run_id: str) -> dict[str, Any] | None:
        if not self.task_graphs:
            return None
        return self.task_graphs.find_for_run(run_id)

    def run_subagents(self, run_id: str) -> list[dict[str, Any]]:
        return [item for item in self.list_subagent_runs() if item.get("parentRunId") == run_id]

    def latest_run_proposal(self, run_id: str) -> dict[str, Any] | None:
        return next((item for item in self.list_proposals() if item.get("runId") == run_id), None)

    def list_tool_approval_requests(self, status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        if not self.tool_approval_requests:
            return []
        return self.tool_approval_requests.list(status)[:limit]

    def get_tool_approval_request(self, request_id: str) -> dict[str, Any] | None:
        return self.tool_approval_requests.get(request_id) if self.tool_approval_requests else None
