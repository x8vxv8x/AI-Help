from __future__ import annotations

import os
from typing import Any

from .config import PROVIDER_CATALOG


def _mock_message(role: str, task: dict[str, Any]) -> str:
    snippets = {
        "scout": f'Tracked candidate "{task["title"]}" and normalized it into a structured event for downstream review.',
        "evaluator": f'Assessed "{task["title"]}" as {task["riskLevel"]} risk and recommend a constrained experiment.',
        "implementer": f'Prepared a lean experiment plan for "{task["title"]}" with one isolated workspace artifact and one runtime probe.',
        "verifier": f'Compared the experiment against the task contract and found it suitable for human review if the runtime probe and artifacts are present.',
    }
    return snippets.get(role, f'Completed {role} step for "{task["title"]}".')


class ProviderGateway:
    def __init__(self, providers: list[dict[str, Any]] | None = None) -> None:
        self.providers = providers or PROVIDER_CATALOG

    def list_providers(self) -> list[dict[str, Any]]:
        result = []
        for provider in self.providers:
            result.append(
                {
                    "id": provider["id"],
                    "label": provider["label"],
                    "type": provider["type"],
                    "model": provider["model"],
                    "configured": bool(os.getenv(provider["envKey"])) if provider["envKey"] else True,
                    "baseUrl": provider.get("baseUrl"),
                }
            )
        return result

    def get_provider(self, provider_id: str | None) -> dict[str, Any]:
        if provider_id:
            for provider in self.providers:
                if provider["id"] == provider_id:
                    return provider
        return self.providers[0]

    def run_agent(self, provider_id: str | None, role: str, task: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        provider = self.get_provider(provider_id)
        configured = bool(os.getenv(provider["envKey"])) if provider["envKey"] else True
        mode = "mock" if provider["type"] == "mock" or not configured else "mock-fallback"
        return {
            "providerId": provider["id"],
            "mode": mode,
            "model": provider["model"],
            "role": role,
            "content": _mock_message(role, task),
            "meta": {
                "configured": configured,
                "reason": "mock-provider" if configured else "provider-not-configured",
                "contextSummary": sorted((context or {}).keys()),
            },
        }
