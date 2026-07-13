from __future__ import annotations

import shutil
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core import (
    CapabilityExecutor,
    CapabilityRequest,
    PermissionEngine,
    build_capability_registry,
    build_profile_registry,
    build_tool_protocol_registry,
)
from backend.providers import ProviderGateway


class DummySkillRuntime:
    def available_capabilities(self) -> list[dict]:
        return []

    def resolve_skill(self, label: str) -> None:
        return None


class DummyExecution:
    def create_tool_workspace(self, tool_id: str) -> Path:  # pragma: no cover - only for subprocess tools
        raise RuntimeError(f"Dummy execution cannot create workspace for {tool_id}")

    def run_command(self, *args, **kwargs):  # pragma: no cover
        raise RuntimeError("Dummy execution should not be called in tool_protocol_smoke.py")


class FakeMemory:
    def explicit_recall(self, session: dict, query: str, limit: int | None = None) -> dict:
        return {
            "ok": True,
            "query": query,
            "count": 1,
            "recalledMemories": [{"kind": "memory", "text": "用户偏好简洁模块化"}],
            "reply_text": "我找到了 1 条相关长期记忆，其中最相关的是：用户偏好简洁模块化",
        }

    def explicit_write(self, session: dict, item: dict, *, source: str = "scene_memory_write") -> dict:
        return {
            "ok": True,
            "item": item,
            "reply_text": f'已写入长期记忆：{item["title"]}。',
        }


class InMemoryToolApprovalRequests:
    def __init__(self) -> None:
        self._items: dict[str, dict] = {}
        self._counter = 0

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        self._counter += 1
        record = {"id": f"toolreq_{self._counter}", **payload}
        self._items[record["id"]] = record
        return record

    def get(self, request_id: str) -> dict | None:
        return self._items.get(request_id)

    def update(self, request_id: str, patch: dict[str, Any]) -> dict:
        record = dict(self._items[request_id])
        record.update(patch)
        self._items[request_id] = record
        return record

    def list(self, status: str | None = None) -> list[dict]:
        values = list(self._items.values())
        if not status:
            return values
        return [item for item in values if item.get("status") == status]


def main() -> None:
    root = ROOT / "local" / "user_files" / "tool_protocol_smoke"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)

    tool_protocol = build_tool_protocol_registry()
    tool_ids = [item["id"] for item in tool_protocol.list_contracts()]
    for required_id in ["web_search", "file_write_text", "directory_list", "file_stat", "memory_write", "memory_recall"]:
        assert required_id in tool_ids

    capabilities = build_capability_registry()
    scene_capability_ids = [item["id"] for item in capabilities.list_scene_capabilities()]
    for required_id in ["web_search", "file_write_text", "directory_list", "file_stat"]:
        assert required_id in scene_capability_ids
    for disabled_id in ["memory_write", "memory_recall"]:
        assert disabled_id not in scene_capability_ids

    providers = ProviderGateway(
        providers=[
            {
                "id": "mock",
                "label": "Test Mock",
                "type": "mock",
                "model": "test-simulator",
                "envKey": None,
                "baseUrl": "",
                "apiKeyRequired": False,
            }
        ]
    )
    available_capabilities = capabilities.list_scene_capabilities()
    search_route = providers.route_scene_request("mock", "帮我搜一下 Python 最新发布", {}, available_capabilities)
    assert search_route["route"]["skillId"] == "scene_tool_result_answer"
    write_route = providers.route_scene_request("mock", '把 "hello tool protocol" 写入 local/user_files/tool_protocol_smoke/note.txt', {}, available_capabilities)
    assert write_route["route"]["toolId"] == "file_write_text"
    list_route = providers.route_scene_request("mock", "看看 local/user_files/tool_protocol_smoke 目录里有什么", {}, available_capabilities)
    assert list_route["route"]["toolId"] == "directory_list"
    stat_route = providers.route_scene_request("mock", "帮我看一下 local/user_files/tool_protocol_smoke/note.txt 的文件信息", {}, available_capabilities)
    assert stat_route["route"]["toolId"] == "file_stat"
    profiles = build_profile_registry()
    permissions = PermissionEngine(capabilities, profiles, ROOT, root, root)
    repositories = SimpleNamespace(tasks=None, approvals=None, intel=None, tool_approval_requests=InMemoryToolApprovalRequests())
    executor = CapabilityExecutor(capabilities, permissions, profiles, repositories, DummyExecution(), DummySkillRuntime(), tool_protocol=tool_protocol)
    executor.attach_memory(FakeMemory())

    target_file = root / "note.txt"
    write_result = executor.execute(
        CapabilityRequest(
            actor="scene",
            capability_id="file_write_text",
            payload={"path": str(target_file), "content": "hello tool protocol", "createParents": True},
        )
    )
    assert write_result["ok"] is True
    assert target_file.read_text(encoding="utf-8") == "hello tool protocol"

    append_result = executor.execute(
        CapabilityRequest(
            actor="scene",
            capability_id="file_write_text",
            payload={"path": str(target_file), "content": "\nappend line", "append": True},
        )
    )
    assert append_result["ok"] is True
    assert "append line" in target_file.read_text(encoding="utf-8")

    list_result = executor.execute(
        CapabilityRequest(
            actor="scene",
            capability_id="directory_list",
            payload={"path": str(root), "recursive": False, "maxEntries": 20},
        )
    )
    assert list_result["ok"] is True
    assert any(item["name"] == "note.txt" for item in list_result["entries"])

    stat_result = executor.execute(
        CapabilityRequest(
            actor="scene",
            capability_id="file_stat",
            payload={"path": str(target_file)},
        )
    )
    assert stat_result["ok"] is True
    assert stat_result["exists"] is True
    assert stat_result["kind"] == "file"
    assert stat_result["sizeBytes"] > 0

    approval_result = executor.execute(
        CapabilityRequest(
            actor="scene",
            capability_id="file_stat",
            payload={"path": str(ROOT / "docs" / "INDEX.md")},
        )
    )
    assert approval_result["ok"] is False
    assert approval_result["state"] == "needs_approval"
    assert approval_result["error"]["code"] == "host_file_approval_required"
    assert repositories.tool_approval_requests.list("pending")

    memory_write_result = executor.execute(
        CapabilityRequest(
            actor="scene",
            capability_id="memory_write",
            payload={"session": {"id": "session_1", "userId": "user_1"}, "content": "以后保持简洁、模块化", "title": "用户长期偏好"},
        )
    )
    assert memory_write_result["ok"] is True
    memory_recall_result = executor.execute(
        CapabilityRequest(
            actor="scene",
            capability_id="memory_recall",
            payload={"session": {"id": "session_1", "userId": "user_1"}, "query": "我的偏好", "limit": 3},
        )
    )
    assert memory_recall_result["ok"] is True
    assert memory_recall_result["count"] == 1

    contracts = executor.list_tool_contracts()
    web_search_contract = next(item for item in contracts if item["id"] == "web_search")
    assert "SKILL.md-project" in web_search_contract["compatibleSurfaces"]
    assert web_search_contract["needsNetwork"] is True
    file_write_contract = next(item for item in contracts if item["id"] == "file_write_text")
    assert file_write_contract["destructive"] is True
    permission_denied = False
    try:
        permissions.decide(
            CapabilityRequest(
                actor="scene",
                capability_id="web_search",
                payload={"query": "latest"},
                context={"permissionRules": {"allowNetwork": False}},
            )
        )
    except Exception:
        permission_denied = True
    decision = permissions.decide(
        CapabilityRequest(
            actor="scene",
            capability_id="web_search",
            payload={"query": "latest"},
            context={"permissionRules": {"allowNetwork": False}},
        )
    )
    assert decision.effect == "deny"
    print("Tool protocol smoke test passed.")


if __name__ == "__main__":
    main()
