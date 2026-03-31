from __future__ import annotations

from ...shared import settings


class ConfigManagementService:
    def __init__(self, providers: object) -> None:
        self.providers = providers

    def runtime_config_snapshot(self) -> dict[str, object]:
        return {
            "server": {
                "host": settings.host,
                "port": settings.port,
            },
            "chat": {
                "allowPublic": settings.chat_allow_public,
                "entryPath": settings.chat_entry_path,
                "publicBaseUrl": settings.chat_public_base_url,
                "requireDeviceBinding": False,
            },
            "sandbox": {
                "driver": "local-subprocess",
                "timeoutSeconds": settings.local_execution_timeout,
            },
            "profiles": {
                "platformDefault": settings.platform_default_profile,
                "platformHeavy": settings.platform_heavy_profile,
                "sceneDefault": settings.scene_default_profile,
                "sceneBrowser": settings.scene_browser_profile,
            },
            "memory": {
                "enabled": settings.memory_enabled,
                "backend": "disabled",
                "recallLimit": settings.memory_recall_limit,
            },
            "paths": {
                "providerLocalConfigPath": str(settings.provider_local_config_path),
                "providerStatusPath": str(settings.provider_status_path),
                "publishedSkillsDir": str(settings.published_skills_dir),
                "externalSkillsDir": str(settings.external_skills_dir),
                "runtimeDir": str(settings.runtime_dir),
                "dataDir": str(settings.data_dir),
            },
        }

    def provider_catalog_snapshot(self) -> dict[str, object]:
        configured = {item["id"]: item for item in self.providers.list_providers()}
        default_provider_id = str(settings.data.get("providers", {}).get("default") or (settings.default_provider_catalog[0]["id"] if settings.default_provider_catalog else ""))
        providers: list[dict[str, object]] = []
        for item in settings.default_provider_catalog:
            configured_item = configured.get(item["id"], {})
            providers.append(
                {
                    "id": item["id"],
                    "label": item["label"],
                    "type": item["type"],
                    "defaultModel": item.get("model"),
                    "defaultBaseUrl": item.get("baseUrl"),
                    "apiKeyRequired": item.get("apiKeyRequired", False),
                    "configured": configured_item.get("configured"),
                    "activeModel": configured_item.get("model"),
                    "activeBaseUrl": configured_item.get("baseUrl"),
                    "source": configured_item.get("source", "default"),
                }
            )
        return {
            "defaultProviderId": default_provider_id,
            "localConfigPath": str(settings.provider_local_config_path),
            "statePath": str(settings.provider_status_path),
            "providers": providers,
        }

    def model_selection_snapshot(self) -> dict[str, object]:
        providers = self.providers.list_providers()
        default_provider_id = str(settings.data.get("providers", {}).get("default") or (providers[0]["id"] if providers else ""))
        items: list[dict[str, object]] = []
        for provider in providers:
            model_info = self.providers.list_provider_models(provider["id"])
            items.append(
                {
                    "providerId": provider["id"],
                    "providerLabel": provider["label"],
                    "configured": provider["configured"],
                    "configuredModel": model_info.get("configuredModel"),
                    "recommendedModel": model_info.get("recommendedModel"),
                    "supportsLiveDiscovery": model_info.get("supportsLiveDiscovery"),
                    "discoveryMode": model_info.get("discoveryMode"),
                    "models": model_info.get("models", []),
                    "note": model_info.get("note"),
                }
            )
        return {
            "defaultProviderId": default_provider_id,
            "providers": items,
        }
