from __future__ import annotations

import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import backend.core.execution_handler_base as handler_base_module
from backend.core import CapabilityExecutor, CapabilityRequest, PermissionEngine, build_capability_registry, build_profile_registry


class DummySkillRuntime:
    def available_capabilities(self) -> list[dict]:
        return []

    def resolve_skill(self, label: str) -> None:
        return None


class DummyExecution:
    def create_tool_workspace(self, tool_id: str) -> Path:  # pragma: no cover
        raise RuntimeError(f"Dummy execution cannot create workspace for {tool_id}")

    def run_command(self, *args, **kwargs):  # pragma: no cover
        raise RuntimeError("Dummy execution should not be called in ddgs_tool_smoke.py")


class FakeDDGS:
    def __init__(self, timeout: int, verify: bool) -> None:
        self.timeout = timeout
        self.verify = verify

    def text(self, query: str, **kwargs) -> list[dict[str, str]]:
        return [
            {
                "title": "OpenAI API Docs",
                "href": "https://platform.openai.com/docs",
                "body": f"Result for {query}",
            },
            {
                "title": "OpenAI News",
                "href": "https://openai.com/news",
                "body": "Latest announcements",
            },
        ]

    def extract(self, url: str, fmt: str = "text_markdown") -> dict[str, str]:
        return {
            "url": url,
            "content": "# Example Page\n\nThis is extracted content." if fmt == "text_markdown" else "This is extracted content.",
        }


def main() -> None:
    root = ROOT / "debug" / "ddgs_tool_smoke"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)

    original_ddgs = handler_base_module.DDGS
    handler_base_module.DDGS = FakeDDGS
    try:
        capabilities = build_capability_registry()
        profiles = build_profile_registry()
        permissions = PermissionEngine(capabilities, profiles, ROOT, root, root)
        repositories = SimpleNamespace(tasks=None, approvals=None, intel=None)
        executor = CapabilityExecutor(capabilities, permissions, profiles, repositories, DummyExecution(), DummySkillRuntime())

        search_result = executor.execute(
            CapabilityRequest(
                actor="scene",
                capability_id="web_search",
                payload={"query": "OpenAI docs", "maxResults": 2, "backend": "duckduckgo"},
            )
        )
        assert search_result["ok"] is True
        assert len(search_result["results"]) == 2
        assert search_result["results"][0]["url"] == "https://platform.openai.com/docs"

        fetch_result = executor.execute(
            CapabilityRequest(
                actor="scene",
                capability_id="http_fetch",
                payload={"url": "https://example.com", "format": "text_markdown"},
            )
        )
        assert fetch_result["ok"] is True
        assert fetch_result["statusCode"] == 200
        assert fetch_result["contentType"].startswith("text/markdown")
        assert "Example Page" in fetch_result["content"]
        print("DDGS tool smoke test passed.")
    finally:
        handler_base_module.DDGS = original_ddgs


if __name__ == "__main__":
    main()
