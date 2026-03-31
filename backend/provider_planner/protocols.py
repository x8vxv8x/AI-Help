from __future__ import annotations

from typing import Any


def skill_package_protocol() -> dict[str, Any]:
    return {
        "protocolVersion": "native_skill/v1-compiled",
        "requiredTopLevelFields": [
            "id",
            "title",
            "purpose",
            "route",
            "inputs",
            "outputs",
            "permissions",
            "implementation",
        ],
        "rules": [
            "Author-facing skill specs must use the native directory model rather than the legacy heavy manifest.",
            "Permissions must be declared structurally so the platform can project them deterministically.",
            "Implementation files are materialized into implementation/ rather than embedded into a manifest.",
        ],
    }


def skill_blueprint_protocol() -> dict[str, Any]:
    return {
        "protocolVersion": "native_skill/v1-blueprint",
        "requiredTopLevelFields": [
            "buildable",
            "buildReason",
            "id",
            "title",
            "purpose",
            "route",
            "inputs",
            "outputs",
            "permissions",
            "implementation",
            "filePlan",
        ],
        "optionalTopLevelFields": ["configSchema", "requirementsTxt"],
        "filePlanFields": ["path", "kind", "purpose", "generationHints"],
        "rules": [
            "Blueprint phase must not include file contents.",
            "implementation.entry and implementation.validation must reference paths declared in filePlan.",
            "Only the minimum required files should appear in filePlan.",
        ],
    }


def skill_file_bundle_protocol() -> dict[str, Any]:
    return {
        "protocolVersion": "native_skill/v1-files",
        "requiredTopLevelFields": ["implementationFiles"],
        "implementationFileFields": ["path", "content"],
        "rules": [
            "The response root must be a JSON object with implementationFiles only.",
            "implementationFiles.path must match the blueprint filePlan paths.",
            "File contents must be ready to write into implementation/ without markdown fences.",
        ],
    }
