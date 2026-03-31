from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.memory import (
    LocalWorkingMemoryService,
    MemoryBridge,
    MemoryFacade,
    NullLongTermMemoryBackend,
    SessionConversationStore,
    WorkingMemoryRepository,
)
from backend.scene_core import SceneKernel


class DummyRepo:
    def __init__(self) -> None:
        self.items: dict[str, dict] = {}

    def get(self, item_id: str) -> dict | None:
        return self.items.get(item_id)

    def upsert(self, payload: dict) -> dict:
        self.items[payload["id"]] = {
            **self.items.get(payload["id"], {}),
            **payload,
        }
        return self.items[payload["id"]]

    def append_message(self, session_id: str, entry: dict) -> dict:
        session = self.items.setdefault(session_id, {"id": session_id, "messages": [], "metadata": {}, "providerId": "mock"})
        session.setdefault("messages", []).append(entry)
        return session


class DummyIntel:
    def create(self, payload: dict) -> dict:
        return {"id": "intel_1", **payload}

    def get(self, item_id: str) -> dict | None:
        return None


class DummyRouter:
    def route(self, provider_id: str | None, message: str, context: dict, capabilities: list[dict], system_prompt: str | None) -> dict:
        return {
            "providerId": provider_id or "mock",
            "mode": "mock",
            "route": {
                "route": "use_skill",
                "summary": "需要先取外部结果再作答。",
                "skillId": "scene_tool_result_answer",
            },
        }

    def chat(self, provider_id: str | None, messages: list[dict[str, str]], system_prompt: str | None) -> dict:
        return {
            "providerId": provider_id or "mock",
            "mode": "mock",
            "content": "根据网页内容，现在的北京时间大约是 22:48:08。",
            "meta": {},
        }


class DummyCapabilities:
    def get(self, capability_id: str):
        return None


class DummySkillRuntime:
    def resolve_skill(self, label: str) -> None:
        return None


class DummyCapabilityExecutor:
    def __init__(self) -> None:
        self.capabilities = DummyCapabilities()
        self.permissions = SimpleNamespace(root_dir=ROOT)
        self.skill_runtime = DummySkillRuntime()

    def list_scene_capabilities(self) -> list[dict]:
        return self.list_scene_routing_capabilities()

    def list_scene_routing_capabilities(self) -> list[dict]:
        return [
            {"id": "scene_tool_result_answer", "label": "scene_tool_result_answer", "kind": "skill", "routingDescription": "先调工具再回答"},
            {"id": "http_fetch", "label": "http_fetch", "kind": "tool", "routingDescription": "网页抓取"},
        ]

    def resolve_scene_capability(self, capability_id: str | None) -> str | None:
        return capability_id

    def execute(self, request):
        capability_id = request.capability_id if hasattr(request, "capability_id") else request["capability_id"]
        if capability_id == "http_fetch":
            return {
                "ok": True,
                "url": "http://time.syiban.com/",
                "contentType": "text/markdown; charset=utf-8",
                "format": "text_markdown",
                "content": "北京时间 22:48:08",
                "reply_text": "已抓取并提取网页内容。",
            }
        raise RuntimeError(f"Unexpected capability: {capability_id}")


def main() -> None:
    sessions = DummyRepo()
    working_dir = ROOT / "debug" / "scene_tool_result_answer_memory"
    if working_dir.exists():
        for path in working_dir.glob("*.json"):
            path.unlink()
    working_dir.mkdir(parents=True, exist_ok=True)
    session = sessions.upsert(
        {
            "id": "session_1",
            "platform": "qq",
            "userId": "user_1",
            "chatType": "private",
            "providerId": "mock",
            "title": "session_1",
            "metadata": {},
            "messages": [{"role": "user", "content": "现在的北京时间是多少"}],
        }
    )
    memory = MemoryFacade(
        MemoryBridge(
            LocalWorkingMemoryService(
                SessionConversationStore(sessions),
                WorkingMemoryRepository(working_dir),
            ),
            NullLongTermMemoryBackend(),
        )
    )
    memory.record_user_message(session, "现在的北京时间是多少")
    kernel = SceneKernel(
        sessions,
        DummyIntel(),
        object(),
        object(),
        DummyRouter(),
        DummyCapabilityExecutor(),
        memory,
    )
    result = kernel.handle_message(session, "现在的北京时间是多少", None)
    assert result["mode"] == "scene-skill"
    assert result["used_skill"] == "scene_tool_result_answer"
    assert "22:48:08" in result["reply_text"]
    print("Scene tool result answer smoke test passed.")


if __name__ == "__main__":
    main()
