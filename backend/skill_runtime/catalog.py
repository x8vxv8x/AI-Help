from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from ..shared import now_iso
from ..config import read_toml, write_toml
from ..utils import ensure_dir


class PublishedSkillCatalog:
    def __init__(self, published_dir: Path, *, metadata_loader: Any, permission_loader: Any, projector: Any) -> None:
        self.published_dir = published_dir
        self.metadata_loader = metadata_loader
        self.permission_loader = permission_loader
        self.projector = projector
        self._published_skill_cache: list[dict[str, Any]] | None = None
        self._published_capabilities_cache: list[dict[str, Any]] | None = None
        self._published_routing_cache: list[dict[str, Any]] | None = None
        self._published_skill_index: dict[str, dict[str, Any]] | None = None

    def init(self) -> None:
        ensure_dir(self.published_dir)
        self.invalidate()

    def list_published_skills(self) -> list[dict[str, Any]]:
        if self._published_skill_cache is not None:
            return list(self._published_skill_cache)
        ensure_dir(self.published_dir)
        items: list[dict[str, Any]] = []
        for path in self.published_dir.iterdir():
            if not path.is_dir():
                continue
            try:
                items.append(self.projector.project(path, self.metadata_loader.load(path), self.permission_loader.load(path)))
            except (FileNotFoundError, ValueError):
                continue
        items = sorted(items, key=lambda item: item.get("updatedAt", item.get("createdAt", "")), reverse=True)
        self._published_skill_cache = items
        self._published_skill_index = self._build_skill_index(items)
        self._published_capabilities_cache = None
        self._published_routing_cache = None
        return list(items)

    def list_capability_entries(self) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        for skill in self.list_published_skills():
            entries.extend(self._capability_entries(skill))
        return self._dedupe_by_label(entries)

    def available_capabilities(self) -> list[dict[str, Any]]:
        if self._published_capabilities_cache is not None:
            return list(self._published_capabilities_cache)
        items = [
            {
                "id": skill["label"],
                "label": skill["label"],
                "kind": "native_skill",
                "description": skill.get("purpose", ""),
                "routingDescription": skill.get("routingDescription") or skill.get("purpose", ""),
                "inputSchema": skill.get("inputSchema", {}),
                "sourceType": "native_skill",
                "sourceKind": skill.get("sourceKind"),
                "canonicalCapability": skill.get("canonicalCapability"),
                "lifecycle": skill.get("lifecycle", {}),
            }
            for skill in self.list_published_skills()
            if skill.get("sceneVisible")
        ]
        self._published_capabilities_cache = self._dedupe_by_label(items)
        return list(self._published_capabilities_cache)

    def available_routing_capabilities(self) -> list[dict[str, Any]]:
        if self._published_routing_cache is not None:
            return list(self._published_routing_cache)
        items = [
            {
                "id": skill["label"],
                "label": skill["label"],
                "kind": "native_skill",
                "routingDescription": skill.get("routingDescription") or skill.get("purpose", ""),
                "inputSchema": skill.get("inputSchema", {}),
                "sourceType": "native_skill",
                "sourceKind": skill.get("sourceKind"),
                "canonicalCapability": skill.get("canonicalCapability"),
                "lifecycle": skill.get("lifecycle", {}),
            }
            for skill in self.list_published_skills()
            if skill.get("sceneVisible")
        ]
        self._published_routing_cache = self._dedupe_by_label(items)
        return list(self._published_routing_cache)

    def resolve_skill(self, label: str) -> dict[str, Any] | None:
        normalized = str(label or "").strip()
        if not normalized:
            return None
        self.list_published_skills()
        if not self._published_skill_index:
            return None
        skill = self._published_skill_index.get(normalized)
        if not isinstance(skill, dict) or not (skill.get("lifecycle") or {}).get("sceneVisible", False):
            return None
        return dict(skill)

    def publish_skill(self, skill_package_record: dict[str, Any]) -> dict[str, Any]:
        skill_root = Path(str(skill_package_record.get("artifactPath") or skill_package_record.get("skillRoot") or "")).expanduser()
        if not skill_root.exists():
            raise FileNotFoundError(f"Skill package not found: {skill_root}")
        metadata = self.metadata_loader.load(skill_root)
        label = str(metadata.get("id") or "").strip()
        if not label:
            raise ValueError("Generated skill is missing metadata skill.id.")
        target = self.published_dir / label
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(skill_root, target)
        metadata_path = target / "metadata.toml"
        raw_metadata = read_toml(metadata_path)
        skill_table = raw_metadata.get("skill") if isinstance(raw_metadata.get("skill"), dict) else {}
        skill_table = {
            **skill_table,
            "status": "published",
            "source_kind": str(skill_package_record.get("sourceKind") or skill_table.get("source_kind") or "generated"),
            "published_at": now_iso(),
            "updated_at": now_iso(),
        }
        raw_metadata["skill"] = skill_table
        write_toml(metadata_path, raw_metadata)
        self.invalidate()
        manifest = self.projector.project(target, self.metadata_loader.load(target), self.permission_loader.load(target))
        return {"path": str(target), "manifest": manifest}

    def resolve_published_skill_dir(self, skill: dict[str, Any]) -> Path:
        published_path = Path(str(skill.get("publishedPath") or "")).expanduser()
        if published_path.exists():
            return published_path
        label = str(skill.get("label") or "").strip()
        if not label:
            raise ValueError("Published skill is missing label.")
        candidate = self.published_dir / label
        if candidate.exists():
            return candidate
        raise FileNotFoundError(f"Published skill directory not found for label: {label}")

    def invalidate(self) -> None:
        self._published_skill_cache = None
        self._published_capabilities_cache = None
        self._published_routing_cache = None
        self._published_skill_index = None

    def _capability_entries(self, skill: dict[str, Any]) -> list[dict[str, Any]]:
        base = {
            "owner": "skill_runtime",
            "description": skill.get("purpose", ""),
            "routingDescription": skill.get("routingDescription") or skill.get("purpose", ""),
            "defaultProfile": skill.get("executionProfile"),
            "approvalRequired": False,
            "inputSchema": skill.get("inputSchema", {}),
            "sourceType": "native_skill",
            "sourceKind": skill.get("sourceKind"),
            "packageType": "native_skill",
            "canonicalCapability": skill.get("canonicalCapability"),
            "sceneVisible": skill.get("sceneVisible"),
            "managementVisible": skill.get("managementVisible"),
            "lifecycle": skill.get("lifecycle", {}),
            "routeLabels": skill.get("routeLabels", []),
            "sourceRef": skill.get("sourceRef", {}),
            "package": {
                "label": skill.get("label"),
                "protocolVersion": skill.get("protocolVersion"),
                "runtimeKind": skill.get("runtimeKind"),
                "metadataPath": skill.get("metadataPath"),
                "permissionsPath": skill.get("permissionsPath"),
                "implementationPath": skill.get("implementationPath"),
                "publishedPath": skill.get("publishedPath"),
            },
        }
        entries = [
            {
                **base,
                "id": skill.get("label"),
                "label": skill.get("label"),
                "kind": "native_skill",
            }
        ]
        for capability_label in skill.get("capabilityLabels", []):
            if capability_label == skill.get("label"):
                continue
            entries.append(
                {
                    **base,
                    "id": capability_label,
                    "label": capability_label,
                    "kind": "native_skill_capability",
                }
            )
        return entries

    def _build_skill_index(self, skills: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        index: dict[str, dict[str, Any]] = {}
        for skill in skills:
            label = str(skill.get("label") or "").strip()
            if label:
                index[label] = skill
            canonical = str(skill.get("canonicalCapability") or "").strip()
            if canonical and canonical not in index:
                index[canonical] = skill
            for capability_label in skill.get("capabilityLabels", []):
                normalized = str(capability_label or "").strip()
                if normalized and normalized not in index:
                    index[normalized] = skill
        return index

    def _dedupe_by_label(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        deduped: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in items:
            label = str(item.get("label") or "").strip()
            if not label or label in seen:
                continue
            seen.add(label)
            deduped.append(item)
        return deduped
