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
    root = ROOT / "debug" / "external_skill_approval_smoke"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)
    stack = build_stack(root)
    management = stack["management"]
    runtime = stack["skill_runtime"]

    external_skills = management.list_external_skills()
    assert any(item["id"] == "simple_external_echo" for item in external_skills)

    request_result = runtime.execute_skill("simple_external_echo", {"message": "hello"})
    assert request_result["ok"] is False
    assert request_result["state"] == "needs_approval"
    request_id = request_result["error"]["requestId"]

    pending = management.get_tool_approval_request(request_id)
    assert pending
    assert pending["status"] == "pending"

    approved = management.approve_tool_approval_request(request_id)
    assert approved["ok"] is True
    assert approved["data"]["result"]["result"]["echo"]["message"] == "hello"
    print("External skill approval smoke test passed.")


if __name__ == "__main__":
    main()
