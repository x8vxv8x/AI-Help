from __future__ import annotations

import time
from typing import Any

from .provider_catalog import ProviderCatalog
from .provider_planner import ProviderPlanner
from .provider_transport import OpenAICompatibleTransport


class ProviderGateway:
    def __init__(
        self,
        providers: list[dict[str, Any]] | None = None,
        settings_path: Any | None = None,
        state_path: Any | None = None,
    ) -> None:
        self.catalog = ProviderCatalog(providers=providers, settings_path=settings_path, state_path=state_path)
        self.transport = OpenAICompatibleTransport()
        self.planner = ProviderPlanner(self.catalog, self.transport)

    def list_providers(self) -> list[dict[str, Any]]:
        return self.catalog.list_providers()

    def get_provider(self, provider_id: str | None) -> dict[str, Any]:
        return self.catalog.get_provider(provider_id)

    def list_provider_models(self, provider_id: str) -> dict[str, Any]:
        return self.catalog.list_provider_models(provider_id)

    def save_provider_config(self, provider_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.catalog.save_provider_config(provider_id, payload)

    def test_provider(self, provider_id: str, overrides: dict[str, Any] | None = None) -> dict[str, Any]:
        provider = self.catalog.get_provider(provider_id)
        if overrides:
            provider = {
                **provider,
                "baseUrl": overrides.get("baseUrl") or provider.get("baseUrl"),
                "model": overrides.get("model") or provider.get("model"),
                "apiKey": overrides.get("apiKey") if overrides.get("apiKey") is not None else provider.get("apiKey"),
            }

        if not self.catalog.is_configured(provider):
            result = {
                "ok": False,
                "providerId": provider["id"],
                "mode": "missing-config",
                "message": "缺少必要配置，暂时无法测试。",
                "model": provider["model"],
                "baseUrl": provider.get("baseUrl"),
            }
            self.catalog.persist_test_status(provider["id"], result)
            return result

        started = time.time()
        try:
            body = self.transport.chat_completion(
                provider,
                [
                    {
                        "role": "system",
                        "content": "You are a health-check assistant. Reply with one short sentence in Chinese.",
                    },
                    {
                        "role": "user",
                        "content": "请回复一句简短中文，确认接口连通。",
                    },
                ],
            )
            result = {
                "ok": True,
                "providerId": provider["id"],
                "mode": "live",
                "message": self.transport.extract_content(body) or "接口测试通过。",
                "model": provider["model"],
                "baseUrl": provider.get("baseUrl"),
                "latencyMs": int((time.time() - started) * 1000),
                "tokenUsage": body.get("usage"),
            }
        except Exception as error:
            result = {
                "ok": False,
                "providerId": provider["id"],
                "mode": "failed",
                "message": str(error),
                "model": provider["model"],
                "baseUrl": provider.get("baseUrl"),
            }
        self.catalog.persist_test_status(provider["id"], result)
        return result

    def run_agent(
        self,
        provider_id: str | None,
        role: str,
        task: dict[str, Any],
        context: dict[str, Any] | None = None,
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        return self.planner.run_agent(provider_id, role, task, context, debug=debug)

    def chat(
        self,
        provider_id: str | None,
        messages: list[dict[str, str]],
        system_prompt: str | None = None,
    ) -> dict[str, Any]:
        return self.planner.chat(provider_id, messages, system_prompt)

    def route_scene_request(
        self,
        provider_id: str | None,
        message: str,
        context: dict[str, Any],
        available_capabilities: list[dict[str, Any]],
        system_prompt: str | None = None,
    ) -> dict[str, Any]:
        return self.planner.route_scene_request(provider_id, message, context, available_capabilities, system_prompt)

    def fill_skill_inputs(
        self,
        provider_id: str | None,
        skill_manifest: dict[str, Any],
        message: str,
        context: dict[str, Any],
        hints: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self.planner.fill_skill_inputs(provider_id, skill_manifest, message, context, hints)

    def plan_skill_blueprint(
        self,
        provider_id: str | None,
        task: dict[str, Any],
        context: dict[str, Any],
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        return self.planner.plan_skill_blueprint(provider_id, task, context, debug=debug)

    def materialize_skill_package_files(
        self,
        provider_id: str | None,
        task: dict[str, Any],
        blueprint: dict[str, Any],
        context: dict[str, Any],
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        return self.planner.materialize_skill_package_files(provider_id, task, blueprint, context, debug=debug)

    def plan_skill_build(
        self,
        provider_id: str | None,
        task: dict[str, Any],
        context: dict[str, Any],
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        return self.planner.plan_skill_build(provider_id, task, context, debug=debug)
