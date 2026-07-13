from __future__ import annotations

from typing import Any


SKILL_PACKAGE_STATUSES = {
    "draft",
    "generated",
    "validated",
    "validation_failed",
    "published",
    "disabled",
    "retired",
}
SKILL_PACKAGE_SOURCE_KINDS = {"generated", "external", "internal_patch", "native"}


def _unique_strings(values: list[Any]) -> list[str]:
    items: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        items.append(text)
    return items


def normalize_skill_package_status(value: Any, *, default: str = "validated") -> str:
    normalized = str(value or "").strip().lower() or default
    return normalized if normalized in SKILL_PACKAGE_STATUSES else normalized


def normalize_skill_package_source_kind(value: Any, *, default: str = "generated") -> str:
    normalized = str(value or "").strip().lower() or default
    return normalized if normalized in SKILL_PACKAGE_SOURCE_KINDS else default


def build_skill_lifecycle(skill: dict[str, Any], *, default_status: str = "validated") -> dict[str, Any]:
    lifecycle = dict(skill.get("lifecycle") or {})
    status = normalize_skill_package_status(lifecycle.get("status") or skill.get("status"), default=default_status)
    source_kind = normalize_skill_package_source_kind(skill.get("sourceKind"), default="generated")
    phase_map = {
        "draft": "draft",
        "generated": "generated",
        "validated": "ready_for_publish",
        "validation_failed": "validation_failed",
        "published": "published",
        "disabled": "disabled",
        "retired": "retired",
    }
    published = status == "published"
    validated = status in {"validated", "published", "disabled", "retired"}
    scene_visible = lifecycle.get("sceneVisible")
    if not isinstance(scene_visible, bool):
        scene_visible = published
    management_visible = lifecycle.get("managementVisible")
    if not isinstance(management_visible, bool):
        management_visible = status != "retired"
    return {
        "status": status,
        "phase": str(lifecycle.get("phase") or phase_map.get(status) or status),
        "sourceKind": source_kind,
        "validated": validated,
        "published": published,
        "sceneVisible": scene_visible,
        "managementVisible": management_visible,
        "reviewRequired": status == "validated",
        "disabled": status == "disabled",
        "retired": status == "retired",
    }


def _normalize_skill_source_ref(skill: dict[str, Any], source_kind: str) -> dict[str, Any]:
    source_ref = dict(skill.get("sourceRef") or {})
    if skill.get("sourceTaskId") and "taskId" not in source_ref:
        source_ref["taskId"] = skill["sourceTaskId"]
    if skill.get("sourceRunId") and "runId" not in source_ref:
        source_ref["runId"] = skill["sourceRunId"]
    metadata = skill.get("metadata") or {}
    if isinstance(metadata, dict) and metadata.get("sourceIntelId") and "intelId" not in source_ref:
        source_ref["intelId"] = metadata["sourceIntelId"]
    if "origin" not in source_ref:
        if source_kind == "generated":
            source_ref["origin"] = "missing_skill" if source_ref.get("intelId") else "platform_task"
        elif source_kind == "internal_patch":
            source_ref["origin"] = "internal_patch"
        else:
            source_ref["origin"] = "external"
    return source_ref


def normalize_skill_package_record(
    record: dict[str, Any] | None,
    *,
    default_source_kind: str = "generated",
    default_status: str = "validated",
) -> dict[str, Any]:
    value = dict(record or {})
    label = str(value.get("label") or value.get("canonicalCapability") or value.get("title") or "").strip()
    if label:
        value["label"] = label
    source_kind = normalize_skill_package_source_kind(value.get("sourceKind"), default=default_source_kind)
    status = normalize_skill_package_status(value.get("status"), default=default_status)
    canonical = str(value.get("canonicalCapability") or label).strip() or label
    capability_labels = _unique_strings([canonical, *list(value.get("capabilityLabels") or [])])
    raw_capability_labels = _unique_strings(list(value.get("rawCapabilityLabels") or []))
    route_labels = _unique_strings([label, *capability_labels])
    value["packageType"] = str(value.get("packageType") or "scene_skill").strip() or "scene_skill"
    value["surface"] = str(value.get("surface") or "scene").strip() or "scene"
    value["sourceKind"] = source_kind
    value["status"] = status
    value["canonicalCapability"] = canonical
    value["capabilityLabels"] = capability_labels
    value["rawCapabilityLabels"] = raw_capability_labels
    value["triggerExamples"] = _unique_strings(list(value.get("triggerExamples") or []))
    value["routeLabels"] = route_labels
    value["sourceRef"] = _normalize_skill_source_ref(value, source_kind)
    value["lifecycle"] = build_skill_lifecycle({**value, "sourceKind": source_kind, "status": status}, default_status=status)
    value["sceneVisible"] = value["lifecycle"]["sceneVisible"]
    value["managementVisible"] = value["lifecycle"]["managementVisible"]
    return value


def build_builtin_capability_entry(spec: Any) -> dict[str, Any]:
    return {
        "id": spec.id,
        "label": spec.id,
        "owner": spec.owner,
        "kind": spec.kind,
        "description": spec.description,
        "routingDescription": spec.routing_description or spec.description,
        "defaultProfile": spec.default_profile,
        "approvalRequired": spec.approval_required,
        "inputSchema": spec.input_schema,
        "riskLevel": getattr(spec, "risk_level", "low"),
        "readOnly": getattr(spec, "read_only", True),
        "destructive": getattr(spec, "destructive", False),
        "concurrencySafe": getattr(spec, "concurrency_safe", True),
        "needsNetwork": getattr(spec, "needs_network", False),
        "observability": getattr(spec, "observability", {}),
        "sourceType": "builtin",
        "sourceKind": "builtin",
        "packageType": None,
        "canonicalCapability": spec.id,
        "sceneVisible": spec.exposed_to_scene,
        "managementVisible": True,
        "lifecycle": {
            "status": "active",
            "phase": "active",
            "sourceKind": "builtin",
            "validated": True,
            "published": True,
            "sceneVisible": spec.exposed_to_scene,
            "managementVisible": True,
            "reviewRequired": False,
            "disabled": False,
            "retired": False,
        },
        "routeLabels": [spec.id],
        "sourceRef": {"origin": "builtin"},
    }


def build_skill_capability_entries(skill: dict[str, Any]) -> list[dict[str, Any]]:
    normalized = normalize_skill_package_record(skill, default_source_kind=str(skill.get("sourceKind") or "external"))
    description = str(normalized.get("purpose") or "").strip()
    routing_description = str(normalized.get("routingDescription") or "").strip() or description
    base = {
        "owner": "skill_runtime",
        "description": description,
        "routingDescription": routing_description,
        "defaultProfile": normalized.get("executionProfile"),
        "approvalRequired": False,
        "inputSchema": normalized.get("inputSchema", {}),
        "sourceType": "skill_package",
        "sourceKind": normalized.get("sourceKind"),
        "packageType": normalized.get("packageType"),
        "canonicalCapability": normalized.get("canonicalCapability"),
        "sceneVisible": normalized.get("sceneVisible"),
        "managementVisible": normalized.get("managementVisible"),
        "lifecycle": normalized.get("lifecycle", {}),
        "routeLabels": normalized.get("routeLabels", []),
        "sourceRef": normalized.get("sourceRef", {}),
        "package": {
            "label": normalized.get("label"),
            "protocolVersion": normalized.get("protocolVersion"),
            "runtimeKind": normalized.get("runtimeKind"),
            "manifestPath": normalized.get("manifestPath"),
            "artifactPath": normalized.get("artifactPath"),
            "publishedPath": normalized.get("publishedPath"),
        },
    }
    entries = [
        {
            **base,
            "id": normalized.get("label"),
            "label": normalized.get("label"),
            "kind": "skill_package",
        }
    ]
    for capability_label in normalized.get("capabilityLabels", []):
        if capability_label == normalized.get("label"):
            continue
        entries.append(
            {
                **base,
                "id": capability_label,
                "label": capability_label,
                "kind": "skill_capability",
            }
        )
    return entries
