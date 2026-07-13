from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..utils import write_json


def write_experiment_note(workspace_path: Path, note_payload: dict[str, Any]) -> dict[str, Any]:
    note_path = workspace_path / "experiment-note.md"
    lines = [
        "# Experiment Note",
        "",
        f"Task: {note_payload.get('taskTitle', 'Untitled task')}",
        f"Goal: {note_payload.get('goal', 'Not provided')}",
        "",
        "## Summary",
        str(note_payload.get("summary") or "No summary was provided."),
        "",
        "## Recommendation",
        str(note_payload.get("recommendation") or "Continue to verification."),
    ]
    note_path.write_text("\n".join(lines), encoding="utf-8")
    return {"ok": True, "output": str(note_path)}


def write_skill_review(workspace_path: Path, skill: dict[str, Any]) -> dict[str, Any]:
    json_path = workspace_path / "skill-spec.json"
    md_path = workspace_path / "skill-review.md"
    write_json(json_path, skill)

    trigger_lines = [f"- {item}" for item in skill.get("triggerExamples", [])]
    permissions = skill.get("permissions") or {}
    permission_projection = skill.get("permissionProjection") or {}
    runtime_projection = skill.get("runtimeProjection") or {}
    validation_projection = skill.get("validationProjection") or {}
    host_access = json.dumps(permissions.get("hostAccess", []), ensure_ascii=False, indent=2)
    network_access = json.dumps(permissions.get("networkAccess", []), ensure_ascii=False, indent=2)
    dependency_access = json.dumps(permissions.get("pythonDependencyAccess", []), ensure_ascii=False, indent=2)
    lines = [
        "# Skill Review",
        "",
        f"Title: {skill.get('title', 'Untitled Skill')}",
        f"Label: {skill.get('label', 'unknown')}",
        f"Purpose: {skill.get('purpose', 'Not provided')}",
        "",
        "## Canonical Capability",
        str(skill.get("canonicalCapability") or skill.get("label", "unknown")),
        "",
        "## Capability Labels",
        ", ".join(skill.get("capabilityLabels", [])) or "None",
        "",
        "## Runtime",
        f"protocol={skill.get('protocolVersion', 'unknown')} · runtimeKind={skill.get('runtimeKind', 'unknown')} · execution={skill.get('executionProfile', 'unknown')}",
        "",
        "## Metadata Path",
        str(skill.get("metadataPath") or "None"),
        "",
        "## Permissions Path",
        str(skill.get("permissionsPath") or "None"),
        "",
        "## Config Schema Path",
        str(skill.get("configSchemaPath") or "None"),
        "",
        "## Implementation Path",
        str(skill.get("implementationPath") or "None"),
        "",
        "## Host Access",
        host_access,
        "",
        "## Network Access",
        network_access,
        "",
        "## Python Dependency Access",
        dependency_access,
        "",
        "## Permission Projection",
        json.dumps(permission_projection, ensure_ascii=False, indent=2),
        "",
        "## Runtime Projection",
        json.dumps(runtime_projection, ensure_ascii=False, indent=2),
        "",
        "## Validation Projection",
        json.dumps(validation_projection, ensure_ascii=False, indent=2),
        "",
        "## Trigger Examples",
        "\n".join(trigger_lines) or "- None",
        "",
        "## Input Schema",
        json.dumps(skill.get("inputSchema", {}), ensure_ascii=False, indent=2),
        "",
        "## Output Schema",
        json.dumps(skill.get("outputSchema", {}), ensure_ascii=False, indent=2),
        "",
        "## Config Schema",
        json.dumps(skill.get("configSchema", {}), ensure_ascii=False, indent=2),
        "",
        "## Implementation",
        json.dumps(skill.get("implementation", {}), ensure_ascii=False, indent=2),
    ]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return {"ok": True, "output": {"json": str(json_path), "markdown": str(md_path)}}
