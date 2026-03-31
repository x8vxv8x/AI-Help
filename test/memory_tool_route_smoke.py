from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core import build_capability_registry
from backend.providers import ProviderGateway


def main() -> None:
    root = ROOT / "debug" / "memory_tool_route_smoke"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)

    capabilities = build_capability_registry()
    scene_capabilities = capabilities.list_scene_capabilities()
    scene_ids = {item["id"] for item in scene_capabilities}
    assert "memory_write" not in scene_ids
    assert "memory_recall" not in scene_ids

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

    write_route = providers.route_scene_request("mock", "记住：我以后喜欢简洁、模块化的回答", {}, scene_capabilities)
    assert write_route["route"].get("toolId") != "memory_write"
    recall_route = providers.route_scene_request("mock", "你还记得我的偏好吗", {}, scene_capabilities)
    assert recall_route["route"].get("toolId") != "memory_recall"
    print("Memory tool route smoke test passed.")


if __name__ == "__main__":
    main()
