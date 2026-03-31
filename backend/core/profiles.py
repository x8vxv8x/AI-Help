from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SandboxProfileSpec:
    id: str
    label: str
    description: str
    neo_capabilities: tuple[str, ...]
    browser_enabled: bool
    allowed_capabilities: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "description": self.description,
            "neoCapabilities": list(self.neo_capabilities),
            "browserEnabled": self.browser_enabled,
            "allowedCapabilities": list(self.allowed_capabilities),
        }


class SandboxProfileRegistry:
    def __init__(self, profiles: list[SandboxProfileSpec]) -> None:
        self._profiles = {profile.id: profile for profile in profiles}

    def get(self, profile_id: str | None) -> SandboxProfileSpec:
        key = profile_id or "python-default"
        if key not in self._profiles:
            raise KeyError(f"Sandbox profile not found: {key}")
        return self._profiles[key]

    def list_specs(self) -> list[SandboxProfileSpec]:
        return list(self._profiles.values())

    def list_dicts(self) -> list[dict[str, Any]]:
        return [profile.to_dict() for profile in self.list_specs()]

    def as_mapping(self) -> dict[str, dict[str, Any]]:
        return {profile.id: profile.to_dict() for profile in self.list_specs()}


def build_profile_registry() -> SandboxProfileRegistry:
    return SandboxProfileRegistry(
        [
            SandboxProfileSpec(
                id="python-default",
                label="本机标准执行",
                description="默认本机 Python/Shell/FileSystem 执行标签，覆盖平台核与大多数场景工具。",
                neo_capabilities=("filesystem", "python", "shell"),
                browser_enabled=False,
                allowed_capabilities=(
                    "scene.skill.execute",
                    "weather_query",
                    "memory_recall",
                    "memory_write",
                    "http_fetch",
                    "web_search",
                    "file_read_text",
                    "file_write_text",
                    "directory_list",
                    "file_stat",
                    "workspace.create",
                    "sandbox.inspect_python_runtime",
                    "sandbox.write_experiment_note",
                    "sandbox.write_skill_review",
                    "skill.test_package",
                ),
            ),
            SandboxProfileSpec(
                id="python-data",
                label="本机重任务执行",
                description="给平台核复杂构建和验证使用的本机执行标签。",
                neo_capabilities=("filesystem", "python", "shell"),
                browser_enabled=False,
                allowed_capabilities=(
                    "workspace.create",
                    "sandbox.inspect_python_runtime",
                    "sandbox.write_experiment_note",
                    "sandbox.write_skill_review",
                    "skill.test_package",
                    "scene.skill.execute",
                    "memory_recall",
                    "memory_write",
                ),
            ),
            SandboxProfileSpec(
                id="browser-python",
                label="本机浏览器执行",
                description="预留给浏览器自动化的本机执行标签，当前开发期未接入真实浏览器驱动。",
                neo_capabilities=("browser", "filesystem", "python", "shell"),
                browser_enabled=True,
                allowed_capabilities=(
                    "browser_exec",
                    "scene.skill.execute",
                    "workspace.create",
                    "sandbox.inspect_python_runtime",
                    "skill.test_package",
                ),
            ),
        ]
    )
