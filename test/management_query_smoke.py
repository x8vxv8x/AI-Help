from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
TEST_DIR = Path(__file__).resolve().parent
if str(TEST_DIR) not in sys.path:
    sys.path.insert(0, str(TEST_DIR))

from smoke_backend import build_stack


def main() -> None:
    root = ROOT / "debug" / "management_query_smoke"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)
    stack = build_stack(root)
    management = stack["management"]
    repositories = stack["repositories"]

    task = repositories.tasks.create(
        {
            "title": "Management runtime query",
            "goal": "Verify new control-plane views.",
            "riskLevel": "low",
            "preferredProvider": "mock",
        }
    )

    dashboard = management.dashboard_snapshot()
    assert "actionAudits" in dashboard
    assert "taskGraphs" in dashboard
    assert "proposals" in dashboard

    task_detail = management.get_task(task["id"])
    assert task_detail["entityType"] == "task"

    task_run = stack["runs"].start(task["id"], "mock", "python-default")
    import time
    started = time.time()
    while time.time() - started < 12:
        run_detail = management.get_run_detail(task_run["id"])
        latest_proposal = management.get_proposal(next((item["id"] for item in management.list_proposals() if item.get("runId") == task_run["id"]), "")) if management.list_proposals() else None
        if run_detail and run_detail["entity"]["status"] == "completed" and latest_proposal is not None:
            assert run_detail["related"]["taskGraph"] is not None
            assert isinstance(run_detail["related"]["subagents"], list)
            assert run_detail["related"]["latestProposal"] is not None
            break
        time.sleep(0.05)
    else:
        raise TimeoutError("Run did not complete in management_query_smoke")

    bridge = management.execute_action(action_id="service.start", target_type="service", target_id="backend_api", payload={})
    bridge_audit_id = bridge["data"]["auditId"]
    pending = management.list_pending_host_bridge_requests()
    assert any(item["id"] == bridge_audit_id for item in pending)
    completed = management.complete_host_bridge_action(audit_id=bridge_audit_id, ok=True, summary="bridge ok", payload={"pid": 1234})
    assert completed["ok"] is True

    audits = management.list_action_audits()
    graphs = management.list_task_graphs()
    proposals = management.list_proposals()
    subagents = management.list_subagent_runs()
    assert audits
    assert graphs
    assert proposals
    assert subagents
    print("Management query smoke test passed.")


if __name__ == "__main__":
    main()
