from __future__ import annotations

from pathlib import Path
from typing import Any

from ..shared import make_id, now_iso
from .base import JsonRepository


class GeneratedSkillRepository(JsonRepository):
    def __init__(self, directory: Path, lock=None) -> None:
        super().__init__(directory, lock)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = now_iso()
        skill = {
            "id": make_id("skill", payload["label"]),
            "label": payload["label"],
            "title": payload.get("title", payload["label"]),
            "purpose": payload.get("purpose", ""),
            "sourceKind": payload.get("sourceKind", "generated"),
            "sourceRef": payload.get("sourceRef", {}),
            "canonicalCapability": payload.get("canonicalCapability"),
            "capabilityLabels": payload.get("capabilityLabels", []),
            "rawCapabilityLabels": payload.get("rawCapabilityLabels", []),
            "routeLabels": payload.get("routeLabels", []),
            "triggerExamples": payload.get("triggerExamples", []),
            "protocolVersion": payload.get("protocolVersion"),
            "runtimeKind": payload.get("runtimeKind"),
            "executionProfile": payload.get("executionProfile"),
            "metadataPath": payload.get("metadataPath"),
            "permissionsPath": payload.get("permissionsPath"),
            "configSchemaPath": payload.get("configSchemaPath"),
            "implementationPath": payload.get("implementationPath"),
            "permissions": payload.get("permissions", {}),
            "permissionProjection": payload.get("permissionProjection", {}),
            "runtimeProjection": payload.get("runtimeProjection", {}),
            "validationProjection": payload.get("validationProjection", {}),
            "catalogProjection": payload.get("catalogProjection", {}),
            "configSchema": payload.get("configSchema", {}),
            "implementation": payload.get("implementation", {}),
            "spec": payload.get("spec", {}),
            "artifact": payload.get("artifact", {}),
            "validation": payload.get("validation", {}),
            "status": payload.get("status", "validation_failed"),
            "lifecycle": payload.get("lifecycle", {}),
            "sceneVisible": payload.get("sceneVisible", False),
            "managementVisible": payload.get("managementVisible", True),
            "sourceTaskId": payload.get("sourceTaskId"),
            "sourceRunId": payload.get("sourceRunId"),
            "artifactPath": payload.get("artifactPath"),
            "manifestPath": payload.get("manifestPath"),
            "publishedPath": payload.get("publishedPath"),
            "publishedAt": payload.get("publishedAt"),
            "metadata": payload.get("metadata", {}),
            "createdAt": now,
            "updatedAt": now,
        }
        return self.write(skill["id"], skill)

    def get(self, skill_id: str) -> dict[str, Any] | None:
        return self.read(skill_id)

    def update(self, skill_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        skill = self.get(skill_id)
        if not skill:
            raise KeyError(f"Generated skill not found: {skill_id}")
        skill.update(patch)
        skill["updatedAt"] = now_iso()
        return self.write(skill_id, skill)

    def list(self) -> list[dict[str, Any]]:
        return self.list_all()
