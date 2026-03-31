from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

from .config import read_toml, write_toml
from .shared import settings
from .utils import read_json, write_json


class ProviderCatalog:
    def __init__(
        self,
        providers: list[dict[str, Any]] | None = None,
        settings_path: Path | str | None = None,
        state_path: Path | str | None = None,
    ) -> None:
        self.providers = providers or settings.default_provider_catalog
        self.settings_path = Path(settings_path or settings.provider_local_config_path)
        self.state_path = Path(state_path or settings.provider_status_path)
        self._lock = threading.RLock()

    def list_providers(self) -> list[dict[str, Any]]:
        result = []
        current_settings = self._load_settings()
        current_status = self._load_status()
        for provider in self.providers:
            stored = current_settings.get(provider["id"], {})
            effective = self.get_provider(provider["id"])
            has_override = self._has_override(provider, stored)
            result.append(
                {
                    "id": provider["id"],
                    "label": provider["label"],
                    "type": provider["type"],
                    "model": effective["model"],
                    "configured": self.is_configured(effective),
                    "baseUrl": effective.get("baseUrl"),
                    "apiKeyRequired": self.requires_api_key(effective),
                    "hasStoredKey": bool(stored.get("apiKey")),
                    "source": "local" if has_override else "default",
                    "lastTestedAt": current_status.get(provider["id"], {}).get("lastTestedAt"),
                    "lastTestStatus": current_status.get(provider["id"], {}).get("lastTestStatus"),
                    "lastTestMessage": current_status.get(provider["id"], {}).get("lastTestMessage"),
                }
            )
        return result

    def list_provider_models(self, provider_id: str) -> dict[str, Any]:
        provider = self.get_provider(provider_id)
        current_model = str(provider.get("model") or "").strip()
        models: list[dict[str, Any]] = []
        if current_model:
            models.append(
                {
                    "id": current_model,
                    "label": current_model,
                    "source": "configured",
                    "recommended": True,
                    "selectable": True,
                }
            )
        return {
            "providerId": provider["id"],
            "providerLabel": provider.get("label") or provider["id"],
            "discoveryMode": "static_config",
            "supportsLiveDiscovery": False,
            "configuredModel": current_model or None,
            "recommendedModel": current_model or None,
            "models": models,
            "note": "当前仅支持基于本地配置的模型选择，不会主动从远端拉取模型列表。",
        }

    def get_provider(self, provider_id: str | None) -> dict[str, Any]:
        if provider_id:
            for provider in self.providers:
                if provider["id"] == provider_id:
                    return self._merge_provider(provider)
        return self._merge_provider(self.providers[0])

    def save_provider_config(self, provider_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        base_provider = next((provider for provider in self.providers if provider["id"] == provider_id), None)
        if not base_provider:
            raise KeyError(f"Provider not found: {provider_id}")

        with self._lock:
            current_settings = self._load_settings()
            previous = current_settings.get(provider_id, {})
            api_key = payload.get("apiKey")
            current_settings[provider_id] = {
                **previous,
                "baseUrl": payload.get("baseUrl") or base_provider.get("baseUrl"),
                "model": payload.get("model") or base_provider.get("model"),
                "apiKey": api_key if api_key is not None else previous.get("apiKey", ""),
            }
            self._write_settings(current_settings)
        return next(item for item in self.list_providers() if item["id"] == provider_id)

    def persist_test_status(self, provider_id: str, result: dict[str, Any]) -> None:
        with self._lock:
            current_status = self._load_status()
            current_status[provider_id] = {
                "lastTestedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "lastTestStatus": "success" if result["ok"] else "failed",
                "lastTestMessage": result["message"],
            }
            write_json(self.state_path, current_status)

    def is_configured(self, provider: dict[str, Any]) -> bool:
        if provider["type"] == "mock":
            return True
        if not provider.get("baseUrl"):
            return False
        if self.requires_api_key(provider):
            return bool(provider.get("apiKey"))
        return True

    def requires_api_key(self, provider: dict[str, Any]) -> bool:
        return bool(provider.get("apiKeyRequired", provider.get("envKey")))

    def _load_settings(self) -> dict[str, Any]:
        with self._lock:
            raw = read_toml(self.settings_path)
            catalog = raw.get("providers", {}).get("catalog", {})
            result: dict[str, Any] = {}
            for provider_id, item in catalog.items():
                if not isinstance(item, dict):
                    continue
                result[str(provider_id)] = {
                    "baseUrl": item.get("base_url"),
                    "model": item.get("model"),
                    "apiKey": item.get("api_key"),
                }
            return result

    def _write_settings(self, values: dict[str, Any]) -> None:
        raw = read_toml(self.settings_path)
        providers = raw.setdefault("providers", {})
        catalog = providers.setdefault("catalog", {})
        for base_provider in self.providers:
            provider_id = str(base_provider["id"])
            entry = catalog.get(provider_id)
            if not isinstance(entry, dict):
                entry = {}
            override = values.get(provider_id, {})
            entry["label"] = str(entry.get("label") or base_provider.get("label") or provider_id)
            entry["type"] = str(entry.get("type") or base_provider.get("type") or "openai-compatible")
            entry["model"] = override.get("model") or base_provider.get("model") or ""
            entry["base_url"] = override.get("baseUrl") or base_provider.get("baseUrl") or ""
            entry["api_key_required"] = bool(entry.get("api_key_required", base_provider.get("apiKeyRequired", False)))
            entry["api_key"] = override.get("apiKey") or ""
            catalog[provider_id] = entry
        providers["catalog"] = catalog
        if "default" not in providers and self.providers:
            providers["default"] = self.providers[0]["id"]
        raw["providers"] = providers
        write_toml(self.settings_path, raw)

    def _load_status(self) -> dict[str, Any]:
        with self._lock:
            return read_json(self.state_path, {}) or {}

    def _merge_provider(self, provider: dict[str, Any]) -> dict[str, Any]:
        stored = self._load_settings().get(provider["id"], {})
        return {
            **provider,
            "baseUrl": stored.get("baseUrl") or provider.get("baseUrl"),
            "model": stored.get("model") or provider.get("model"),
            "apiKey": stored.get("apiKey") or "",
        }

    def _has_override(self, provider: dict[str, Any], stored: dict[str, Any]) -> bool:
        if not stored:
            return False
        return any(
            [
                bool(stored.get("apiKey")),
                str(stored.get("baseUrl") or "") != str(provider.get("baseUrl") or ""),
                str(stored.get("model") or "") != str(provider.get("model") or ""),
            ]
        )
