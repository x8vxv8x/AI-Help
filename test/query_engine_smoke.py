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
    root = ROOT / "debug" / "query_engine_smoke"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)
    stack = build_stack(root)
    scene = stack["scene_conversations"]
    repositories = stack["repositories"]

    planning = scene.handle_payload(
        {"sessionId": "scene_plan_1", "userId": "user_1", "providerId": "mock"},
        "先做个计划，不要执行，帮我分析一下这个项目的技能导入架构。",
    )
    assert planning["mode"] == "scene-plan"
    assert planning["loop"]["planningActive"] is True
    assert planning["planning"]["active"] is True
    session = repositories.sessions.get("scene_plan_1")
    assert session["metadata"]["planningMode"]["active"] is True

    executed = scene.handle_payload(
        {"sessionId": "scene_plan_1", "userId": "user_1", "providerId": "mock"},
        "按计划执行，帮我查一下这个项目的技能导入架构。",
    )
    assert executed["loop"]["queryEngine"] == "headless"
    assert isinstance(executed.get("knowledge"), list)
    session = repositories.sessions.get("scene_plan_1")
    assert session["metadata"].get("planningMode") is None
    assert isinstance(session["metadata"].get("lastExecutedPlan"), dict)

    context = stack["memory"].build_context(
        {"id": "scene_plan_1", "messages": [{"role": "user", "content": "请分析这个项目的技能导入架构和记忆事件模型。"}]},
        "请分析这个项目的技能导入架构和记忆事件模型。",
    )
    assert "compression" in context
    assert context["compression"]["maxTextLength"] > 0
    print("Query engine smoke test passed.")


if __name__ == "__main__":
    main()
