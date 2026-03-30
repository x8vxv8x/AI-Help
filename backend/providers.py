from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from typing import Any

from .config import PROVIDER_CATALOG, PROVIDER_SETTINGS_PATH
from .utils import read_json, write_json


def _mock_message(role: str, task: dict[str, Any]) -> str:
    snippets = {
        "scout": f'Tracked candidate "{task["title"]}" and normalized it into a structured event for downstream review.',
        "evaluator": f'Assessed "{task["title"]}" as {task["riskLevel"]} risk and recommend a constrained experiment.',
        "implementer": f'Prepared a lean experiment plan for "{task["title"]}" with one isolated workspace artifact and one runtime probe.',
        "verifier": f'Compared the experiment against the task contract and found it suitable for human review if the runtime probe and artifacts are present.',
    }
    return snippets.get(role, f'Completed {role} step for "{task["title"]}".')


class ProviderGateway:
    def __init__(
        self,
        providers: list[dict[str, Any]] | None = None,
        settings_path=PROVIDER_SETTINGS_PATH,
    ) -> None:
        self.providers = providers or PROVIDER_CATALOG
        self.settings_path = settings_path
        self._lock = threading.RLock()

    def list_providers(self) -> list[dict[str, Any]]:
        result = []
        settings = self._load_settings()
        for provider in self.providers:
            stored = settings.get(provider["id"], {})
            effective = self._merge_provider(provider)
            result.append(
                {
                    "id": provider["id"],
                    "label": provider["label"],
                    "type": provider["type"],
                    "model": effective["model"],
                    "configured": self._is_configured(effective),
                    "baseUrl": effective.get("baseUrl"),
                    "apiKeyRequired": self._requires_api_key(effective),
                    "hasStoredKey": bool(stored.get("apiKey")),
                    "source": "webui" if stored else ("env" if provider.get("envKey") and os.getenv(provider["envKey"]) else "default"),
                    "lastTestedAt": stored.get("lastTestedAt"),
                    "lastTestStatus": stored.get("lastTestStatus"),
                    "lastTestMessage": stored.get("lastTestMessage"),
                }
            )
        return result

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
            settings = self._load_settings()
            previous = settings.get(provider_id, {})
            api_key = payload.get("apiKey")
            settings[provider_id] = {
                **previous,
                "baseUrl": payload.get("baseUrl") or base_provider.get("baseUrl"),
                "model": payload.get("model") or base_provider.get("model"),
                "apiKey": api_key if api_key is not None else previous.get("apiKey", ""),
                "updatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            write_json(self.settings_path, settings)
        return next(item for item in self.list_providers() if item["id"] == provider_id)

    def test_provider(self, provider_id: str, overrides: dict[str, Any] | None = None) -> dict[str, Any]:
        provider = self.get_provider(provider_id)
        if overrides:
            provider = {
                **provider,
                "baseUrl": overrides.get("baseUrl") or provider.get("baseUrl"),
                "model": overrides.get("model") or provider.get("model"),
                "apiKey": overrides.get("apiKey") if overrides.get("apiKey") is not None else provider.get("apiKey"),
            }

        if not self._is_configured(provider):
            result = {
                "ok": False,
                "providerId": provider["id"],
                "mode": "missing-config",
                "message": "缺少必要配置，暂时无法测试。",
                "model": provider["model"],
                "baseUrl": provider.get("baseUrl"),
            }
            self._persist_test_status(provider["id"], result)
            return result

        started = time.time()
        try:
            body = self._chat_completion(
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
            content = self._extract_openai_content(body)
            result = {
                "ok": True,
                "providerId": provider["id"],
                "mode": "live",
                "message": content or "接口测试通过。",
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
        self._persist_test_status(provider["id"], result)
        return result

    def run_agent(self, provider_id: str | None, role: str, task: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        provider = self.get_provider(provider_id)
        configured = self._is_configured(provider)
        if provider["type"] == "mock":
            return {
                "providerId": provider["id"],
                "mode": "mock",
                "model": provider["model"],
                "role": role,
                "content": _mock_message(role, task),
                "meta": {
                    "configured": True,
                    "reason": "mock-provider",
                    "contextSummary": sorted((context or {}).keys()),
                    "baseUrl": provider.get("baseUrl"),
                },
            }

        if not configured:
            raise RuntimeError(f'Provider "{provider["label"]}" 缺少必要配置，无法运行。')

        try:
            if provider["type"] in {"openai-compatible", "openai"}:
                return self._call_openai_compatible(provider, role, task, context or {})
            raise RuntimeError(f'Provider "{provider["label"]}" 暂未实现该类型调用。')
        except Exception as error:
            raise RuntimeError(f'Provider "{provider["label"]}" 调用失败: {error}') from error

    def _call_openai_compatible(
        self,
        provider: dict[str, Any],
        role: str,
        task: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        started = time.time()
        prompt = self._build_prompt(role, task, context)
        body = self._chat_completion(
            provider,
            [
                {
                    "role": "system",
                    "content": "You are a precise system agent. Reply in concise Chinese with one operational summary and one recommendation.",
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
        )
        content = self._extract_openai_content(body)
        latency_ms = int((time.time() - started) * 1000)
        return {
            "providerId": provider["id"],
            "mode": "live",
            "model": provider["model"],
            "role": role,
            "content": content or _mock_message(role, task),
            "meta": {
                "configured": True,
                "baseUrl": provider["baseUrl"],
                "latencyMs": latency_ms,
                "tokenUsage": body.get("usage"),
                "contextSummary": sorted(context.keys()),
            },
        }

    def _chat_completion(self, provider: dict[str, Any], messages: list[dict[str, str]]) -> dict[str, Any]:
        api_key = provider.get("apiKey") or ""
        payload = {
            "model": provider["model"],
            "temperature": 0.2,
            "messages": messages,
        }
        endpoint = provider["baseUrl"].rstrip("/") + "/chat/completions"
        headers = {
            "Content-Type": "application/json",
        }
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        request = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"HTTP {error.code}: {detail}") from error
        except urllib.error.URLError as error:
            raise RuntimeError(f"Network error: {error.reason}") from error

    def _build_prompt(self, role: str, task: dict[str, Any], context: dict[str, Any]) -> str:
        return "\n".join(
            [
                f"角色: {role}",
                f'任务标题: {task["title"]}',
                f'任务目标: {task["goal"]}',
                f'风险等级: {task["riskLevel"]}',
                f'任务分类: {task.get("category", "general")}',
                f'备注: {task.get("notes") or "无"}',
                f"上下文: {json.dumps(context, ensure_ascii=False)}",
                "请返回简短中文内容，包含：1）当前判断 2）下一步建议。",
            ]
        )

    def _extract_openai_content(self, payload: dict[str, Any]) -> str:
        choices = payload.get("choices") or []
        if not choices:
            return ""
        message = choices[0].get("message") or {}
        content = message.get("content", "")
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, dict) and item.get("text"):
                    parts.append(str(item["text"]))
                elif isinstance(item, str):
                    parts.append(item)
            return "\n".join(parts).strip()
        return ""

    def _load_settings(self) -> dict[str, Any]:
        with self._lock:
            return read_json(self.settings_path, {}) or {}

    def _merge_provider(self, provider: dict[str, Any]) -> dict[str, Any]:
        stored = self._load_settings().get(provider["id"], {})
        merged = {
            **provider,
            "baseUrl": stored.get("baseUrl") or provider.get("baseUrl"),
            "model": stored.get("model") or provider.get("model"),
            "apiKey": stored.get("apiKey") or (os.getenv(provider["envKey"]) if provider.get("envKey") else ""),
        }
        return merged

    def _is_configured(self, provider: dict[str, Any]) -> bool:
        if provider["type"] == "mock":
            return True
        if not provider.get("baseUrl"):
            return False
        if self._requires_api_key(provider):
            return bool(provider.get("apiKey"))
        return True

    def _requires_api_key(self, provider: dict[str, Any]) -> bool:
        return bool(provider.get("apiKeyRequired", provider.get("envKey")))

    def _persist_test_status(self, provider_id: str, result: dict[str, Any]) -> None:
        with self._lock:
            settings = self._load_settings()
            provider_settings = settings.get(provider_id, {})
            provider_settings["lastTestedAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            provider_settings["lastTestStatus"] = "success" if result["ok"] else "failed"
            provider_settings["lastTestMessage"] = result["message"]
            settings[provider_id] = provider_settings
            write_json(self.settings_path, settings)
