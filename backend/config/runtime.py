from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from ..utils import ensure_dir
from .toml_io import bootstrap_local_configs, read_toml

DEFAULT_CONFIG_FILES = [
    "app.toml",
    "provider.toml",
    "execution.toml",
    "memory.toml",
    "skill.toml",
]


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


@dataclass(frozen=True)
class RuntimeConfig:
    root_dir: Path
    default_data: dict[str, Any]
    local_data: dict[str, Any]
    data: dict[str, Any]

    @property
    def config_dir(self) -> Path:
        return self.root_dir / "config"

    @property
    def local_dir(self) -> Path:
        return self.root_dir / "local"

    @property
    def local_config_dir(self) -> Path:
        return self.local_dir / "config"

    @property
    def local_state_dir(self) -> Path:
        return self.local_dir / "state"

    @property
    def runtime_dir(self) -> Path:
        return self.root_dir / "runtime"

    @property
    def data_dir(self) -> Path:
        return self.runtime_dir / "data"

    @property
    def public_dir(self) -> Path:
        return self.root_dir / "public"

    @property
    def workspaces_dir(self) -> Path:
        return self.runtime_dir / "workspaces"

    @property
    def tool_runs_dir(self) -> Path:
        return self.runtime_dir / "tool_runs"

    @property
    def scene_skill_runs_dir(self) -> Path:
        custom = self._skill().get("scene_runs_dir")
        return self._resolve_runtime_path(custom, self.runtime_dir / "scene_skill_runs")

    @property
    def isolated_worktrees_dir(self) -> Path:
        return self.runtime_dir / "proposal_worktrees"

    @property
    def tasks_dir(self) -> Path:
        return self.data_dir / "tasks"

    @property
    def runs_dir(self) -> Path:
        return self.data_dir / "runs"

    @property
    def intel_dir(self) -> Path:
        return self.data_dir / "intel"

    @property
    def sessions_dir(self) -> Path:
        return self.data_dir / "sessions"

    @property
    def approvals_dir(self) -> Path:
        return self.data_dir / "approvals"

    @property
    def generated_skills_dir(self) -> Path:
        return self.data_dir / "generated_skills"

    @property
    def action_audits_dir(self) -> Path:
        return self.data_dir / "action_audits"

    @property
    def task_graphs_dir(self) -> Path:
        return self.data_dir / "task_graphs"

    @property
    def proposals_dir(self) -> Path:
        return self.data_dir / "proposals"

    @property
    def subagent_runs_dir(self) -> Path:
        return self.data_dir / "subagent_runs"

    @property
    def working_memory_dir(self) -> Path:
        return self.data_dir / "working_memory"

    @property
    def memory_events_dir(self) -> Path:
        return self.data_dir / "memory_events"

    @property
    def external_skills_dir(self) -> Path:
        return self._resolve_root_path(self._skill().get("external_dir"), self.root_dir / "external_skills")

    @property
    def published_skills_dir(self) -> Path:
        return self._resolve_root_path(self._skill().get("published_dir"), self.root_dir / "skills")

    @property
    def provider_local_config_path(self) -> Path:
        return self.local_config_dir / "provider.toml"

    @property
    def provider_status_path(self) -> Path:
        return self.local_state_dir / "provider_status.json"

    @property
    def host(self) -> str:
        return str(self._server().get("host") or "127.0.0.1")

    @property
    def port(self) -> int:
        return int(self._server().get("port") or 8000)

    @property
    def chat_allow_public(self) -> bool:
        return bool(self.data.get("chat", {}).get("allow_public", True))

    @property
    def chat_entry_path(self) -> str:
        return str(self.data.get("chat", {}).get("entry_path") or "/chat")

    @property
    def chat_public_base_url(self) -> str:
        return str(self.data.get("chat", {}).get("public_base_url") or "").strip()

    @property
    def local_execution_timeout(self) -> float:
        return float(self._execution().get("local", {}).get("timeout") or 30.0)

    @property
    def platform_default_profile(self) -> str:
        return str(self._profiles().get("platform_default") or "python-default")

    @property
    def platform_heavy_profile(self) -> str:
        return str(self._profiles().get("platform_heavy") or "python-data")

    @property
    def scene_default_profile(self) -> str:
        return str(self._profiles().get("scene_default") or "python-default")

    @property
    def scene_browser_profile(self) -> str:
        return str(self._profiles().get("scene_browser") or "browser-python")

    @property
    def memory_enabled(self) -> bool:
        return bool(self._memory().get("enabled", True))

    @property
    def memory_working_max_messages(self) -> int:
        return int(self._memory().get("working", {}).get("max_messages") or 12)

    @property
    def memory_working_max_tool_results(self) -> int:
        return int(self._memory().get("working", {}).get("max_tool_results") or 3)

    @property
    def memory_recall_limit(self) -> int:
        return int(self._memory().get("working", {}).get("recall_limit") or 5)

    @property
    def memory_long_term_backend(self) -> str:
        return "disabled"

    @property
    def provider_catalog(self) -> list[dict[str, Any]]:
        catalog = self._providers().get("catalog") or {}
        result: list[dict[str, Any]] = []
        for provider_id, item in catalog.items():
            if not isinstance(item, dict):
                continue
            result.append(
                {
                    "id": provider_id,
                    "label": str(item.get("label") or provider_id),
                    "type": str(item.get("type") or "openai-compatible"),
                    "model": str(item.get("model") or ""),
                    "envKey": None,
                    "baseUrl": str(item.get("base_url") or ""),
                    "apiKeyRequired": bool(item.get("api_key_required", False)),
                    "baseUrlEnvKey": None,
                }
            )
        return result

    @property
    def default_provider_catalog(self) -> list[dict[str, Any]]:
        catalog = self.default_data.get("providers", {}).get("catalog") or {}
        result: list[dict[str, Any]] = []
        for provider_id, item in catalog.items():
            if not isinstance(item, dict):
                continue
            result.append(
                {
                    "id": provider_id,
                    "label": str(item.get("label") or provider_id),
                    "type": str(item.get("type") or "openai-compatible"),
                    "model": str(item.get("model") or ""),
                    "envKey": None,
                    "baseUrl": str(item.get("base_url") or ""),
                    "apiKeyRequired": bool(item.get("api_key_required", False)),
                    "baseUrlEnvKey": None,
                }
            )
        return result

    @property
    def default_intel_events(self) -> list[dict[str, str]]:
        values = self.data.get("intel", {}).get("default_events") or []
        return [dict(item) for item in values if isinstance(item, dict)]

    def _server(self) -> dict[str, Any]:
        return self.data.get("server", {})

    def _execution(self) -> dict[str, Any]:
        return self.data.get("execution", {})

    def _profiles(self) -> dict[str, Any]:
        return self.data.get("profiles", {})

    def _memory(self) -> dict[str, Any]:
        return self.data.get("memory", {})

    def _skill(self) -> dict[str, Any]:
        return self.data.get("skills", {})

    def _providers(self) -> dict[str, Any]:
        return self.data.get("providers", {})

    def _resolve_root_path(self, configured: Any, fallback: Path) -> Path:
        text = str(configured or "").strip()
        if not text:
            return fallback
        candidate = Path(text)
        return candidate if candidate.is_absolute() else self.root_dir / candidate

    def _resolve_runtime_path(self, configured: Any, fallback: Path) -> Path:
        text = str(configured or "").strip()
        if not text:
            return fallback
        candidate = Path(text)
        return candidate if candidate.is_absolute() else self.root_dir / candidate


def _load_layered_config(root_dir: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    default_dir = root_dir / "config"
    local_dir = root_dir / "local" / "config"
    bootstrap_local_configs(default_dir, local_dir, DEFAULT_CONFIG_FILES)
    default_data: dict[str, Any] = {}
    local_data: dict[str, Any] = {}
    for filename in DEFAULT_CONFIG_FILES:
        default_data = _deep_merge(default_data, read_toml(default_dir / filename))
        local_data = _deep_merge(local_data, read_toml(local_dir / filename))
    merged = _deep_merge(default_data, local_data)
    return default_data, local_data, merged


@lru_cache(maxsize=1)
def get_runtime_config() -> RuntimeConfig:
    root_dir = Path(__file__).resolve().parents[2]
    ensure_dir(root_dir / "local")
    ensure_dir(root_dir / "local" / "config")
    ensure_dir(root_dir / "local" / "state")
    default_data, local_data, merged = _load_layered_config(root_dir)
    return RuntimeConfig(root_dir=root_dir, default_data=default_data, local_data=local_data, data=merged)
