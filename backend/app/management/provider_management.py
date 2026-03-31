from __future__ import annotations

from ...core.control_protocol import build_action_result, with_provider_state


class ProviderManagementService:
    def __init__(self, providers: object) -> None:
        self.providers = providers

    def list_providers(self) -> list[dict[str, object]]:
        return [with_provider_state(item) for item in self.providers.list_providers()]

    def get_provider(self, provider_id: str) -> dict[str, object] | None:
        try:
            return with_provider_state(self.providers.get_provider(provider_id))
        except KeyError:
            return None

    def list_provider_models(self, provider_id: str) -> dict[str, object]:
        return self.providers.list_provider_models(provider_id)

    def save_provider_config(self, provider_id: str, *, api_key: str | None, base_url: str | None, model: str | None) -> dict[str, object]:
        provider = with_provider_state(
            self.providers.save_provider_config(
                provider_id,
                {"apiKey": api_key, "baseUrl": base_url, "model": model},
            )
        )
        return build_action_result(
            action="save_provider_config",
            entity_type="provider",
            entity_id=provider_id,
            message=f"已保存模型接口配置：{provider.get('label') or provider_id}。",
            entity=provider,
        )

    def test_provider(self, provider_id: str, *, api_key: str | None, base_url: str | None, model: str | None) -> dict[str, object]:
        result = self.providers.test_provider(
            provider_id,
            {"apiKey": api_key, "baseUrl": base_url, "model": model},
        )
        provider = next((item for item in self.list_providers() if item["id"] == provider_id), None)
        return build_action_result(
            action="test_provider",
            entity_type="provider",
            entity_id=provider_id,
            message=result.get("message") or "模型接口测试已完成。",
            entity=provider,
            data={"test": result},
        )
