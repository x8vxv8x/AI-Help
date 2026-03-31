from __future__ import annotations

from typing import Any

from ...core.extension_protocol import build_skill_capability_entries
from ...core.control_protocol import with_skill_state


class CapabilityCatalogService:
    def __init__(self, capability_executor: Any, skills: Any) -> None:
        self.capability_executor = capability_executor
        self.skills = skills

    def list_capabilities(self) -> list[dict[str, Any]]:
        items = list(self.capability_executor.list_public_capabilities())
        for skill in self.skills.list_generated():
            for capability in build_skill_capability_entries(skill):
                capability["sceneVisible"] = False
                lifecycle = dict(capability.get("lifecycle") or {})
                lifecycle["sceneVisible"] = False
                capability["lifecycle"] = lifecycle
                items.append(capability)
        deduped: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in items:
            label = str(item.get("label") or "").strip()
            if not label or label in seen:
                continue
            seen.add(label)
            deduped.append(item)
        return deduped

    def list_tool_contracts(self) -> list[dict[str, Any]]:
        return self.capability_executor.list_tool_contracts()

    def list_generated_skills(self) -> list[dict[str, Any]]:
        return [with_skill_state(item) for item in self.skills.list_generated()]

    def list_published_skills(self) -> list[dict[str, Any]]:
        return [with_skill_state(item) for item in self.skills.list_published()]

    def list_external_skills(self) -> list[dict[str, Any]]:
        if not hasattr(self.capability_executor.skill_runtime, "list_external_skills"):
            return []
        return list(self.capability_executor.skill_runtime.list_external_skills())

    def get_generated_skill(self, skill_id: str) -> dict[str, Any] | None:
        item = next((skill for skill in self.skills.list_generated() if skill.get("id") == skill_id), None)
        return with_skill_state(item) if item else None

    def get_published_skill(self, skill_id: str) -> dict[str, Any] | None:
        published = self.skills.list_published()
        item = next(
            (
                skill
                for skill in published
                if skill.get("id") == skill_id
                or skill.get("label") == skill_id
                or skill.get("canonicalCapability") == skill_id
                or skill_id in list(skill.get("capabilityLabels") or [])
            ),
            None,
        )
        return with_skill_state(item) if item else None

    def get_external_skill(self, skill_id: str) -> dict[str, Any] | None:
        if not hasattr(self.capability_executor.skill_runtime, "resolve_external_skill"):
            return None
        return self.capability_executor.skill_runtime.resolve_external_skill(skill_id)
