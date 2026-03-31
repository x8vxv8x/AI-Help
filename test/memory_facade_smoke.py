from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.memory import (
    LocalWorkingMemoryService,
    MemoryBridge,
    MemoryEventRepository,
    MemoryFacade,
    MemoryTraceService,
    SessionConversationStore,
    WorkingMemoryRepository,
)


class DummySessions:
    def __init__(self) -> None:
        self.items: dict[str, dict] = {}

    def get(self, session_id: str) -> dict | None:
        return self.items.get(session_id)

    def upsert(self, payload: dict) -> dict:
        self.items[payload["id"]] = {
            **self.items.get(payload["id"], {}),
            **payload,
        }
        return self.items[payload["id"]]

    def append_message(self, session_id: str, entry: dict) -> dict:
        session = self.items.setdefault(session_id, {"id": session_id, "messages": [], "metadata": {}, "userId": "user_1"})
        session.setdefault("messages", []).append(entry)
        return session


class FakeLongTermBackend:
    def __init__(self) -> None:
        self.writes: list[dict] = []

    def available(self) -> bool:
        return True

    def recall(self, *, external_id: str, session_id: str, query: str, limit: int = 5) -> list[dict]:
        return [{"kind": "synthesis", "text": f"历史摘要: {query}"}]

    def write(self, *, external_id: str, session_id: str, item: dict[str, str]) -> dict:
        self.writes.append({"external_id": external_id, "session_id": session_id, **item})
        return {"ok": True}


def main() -> None:
    root = ROOT / "debug" / "memory_facade_smoke"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)

    sessions = DummySessions()
    session = sessions.upsert(
        {
            "id": "session_1",
            "userId": "user_1",
            "messages": [
                {"role": "user", "content": "记住我喜欢简洁、模块化的结构"},
                {"role": "assistant", "content": "好的，我会偏向简洁模块化。"},
            ],
        }
    )
    working_store = WorkingMemoryRepository(root / "working_memory")
    working_store.init()
    trace_store = MemoryEventRepository(root / "memory_events")
    trace_store.init()
    backend = FakeLongTermBackend()
    facade = MemoryFacade(
        MemoryBridge(
            LocalWorkingMemoryService(SessionConversationStore(sessions), working_store),
            backend,
            MemoryTraceService(trace_store),
        )
    )

    facade.record_user_message(session, "记住我喜欢简洁、模块化的结构")
    context = facade.build_context(session, "你还记得我的偏好吗", None)
    assert context["current_goal"]
    assert context["recalled_memories"]
    facade.record_route(session, {"route": "use_tool", "summary": "需要联网", "toolId": "web_search"}, context)
    facade.record_tool_result(session, "web_search", {"ok": True, "results": [{"title": "AI-Help", "snippet": "模块化架构"}]}, context)
    facade.record_reply(session, "我记得你偏好简洁、模块化。", {"used_skill": "web_search", "resolved": True})
    state = working_store.get("session_1") or {}
    assert state.get("recentToolResults")
    assert state.get("lastReplyPreview")
    assert backend.writes
    assert trace_store.list_recent(20)
    print("Memory facade smoke test passed.")


if __name__ == "__main__":
    main()
