from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..config import read_toml, write_toml
from ..shared import now_iso, settings
from ..utils import ensure_dir, read_json, safe_slug, write_json

DEFAULT_PROTOCOL_VERSION = "native_skill/v1"
DEFAULT_CONFIG_SCHEMA = {"type": "object", "properties": {}, "required": []}


class SkillMetadataLoader:
    def load(self, skill_root: Path) -> dict[str, Any]:
        metadata_path = skill_root / "metadata.toml"
        metadata = read_toml(metadata_path)
        if not metadata:
            raise FileNotFoundError(f"metadata.toml not found in {skill_root}")
        skill = metadata.get("skill")
        if not isinstance(skill, dict):
            raise ValueError(f"Invalid skill metadata: missing [skill] table in {metadata_path}")
        skill_id = str(skill.get("id") or "").strip()
        if not skill_id:
            raise ValueError(f"Invalid skill metadata: skill.id is required in {metadata_path}")
        entry = str(skill.get("entry") or "").strip()
        if not entry:
            raise ValueError(f"Invalid skill metadata: skill.entry is required in {metadata_path}")
        runtime_kind = str(skill.get("runtime") or "python").strip().lower() or "python"
        if runtime_kind not in {"python", "shell"}:
            raise ValueError(f"Unsupported skill runtime: {runtime_kind}")
        validation = str(skill.get("validation") or "").strip()
        inputs = self._normalize_schema(metadata.get("inputs") or {}, default_title="inputs")
        outputs = self._normalize_schema(metadata.get("outputs") or {}, default_title="outputs")
        route = metadata.get("route") if isinstance(metadata.get("route"), dict) else {}
        return {
            "metadataPath": str(metadata_path),
            "id": skill_id,
            "title": str(skill.get("title") or skill_id).strip() or skill_id,
            "purpose": str(skill.get("purpose") or "").strip(),
            "version": str(skill.get("version") or "0.1.0").strip() or "0.1.0",
            "author": str(skill.get("author") or "").strip(),
            "publishedAt": str(skill.get("published_at") or "").strip(),
            "updatedAt": str(skill.get("updated_at") or "").strip(),
            "runtimeKind": runtime_kind,
            "executionProfile": str(skill.get("execution_profile") or settings.scene_default_profile).strip() or settings.scene_default_profile,
            "implementationKind": str(skill.get("implementation_kind") or "local_module").strip() or "local_module",
            "entry": entry,
            "validation": validation,
            "sourceKind": str(skill.get("source_kind") or "native").strip() or "native",
            "status": str(skill.get("status") or "published").strip() or "published",
            "route": {
                "description": str(route.get("description") or "").strip(),
                "labels": _unique_strings(route.get("labels") or [skill_id]),
                "examples": _unique_strings(route.get("examples") or []),
            },
            "inputs": inputs,
            "outputs": outputs,
        }

    def _normalize_schema(self, value: dict[str, Any], *, default_title: str) -> dict[str, Any]:
        schema = dict(value) if isinstance(value, dict) else {}
        schema_type = str(schema.get("type") or "object").strip() or "object"
        properties = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        required = [str(item).strip() for item in schema.get("required", []) if str(item).strip()]
        return {
            "type": schema_type,
            "title": str(schema.get("title") or default_title).strip() or default_title,
            "properties": properties,
            "required": required,
        }


class SkillPermissionLoader:
    def load(self, skill_root: Path) -> dict[str, Any]:
        permissions_path = skill_root / "permissions.toml"
        permissions = read_toml(permissions_path)
        if not permissions:
            permissions = {}
        return {
            "permissionsPath": str(permissions_path),
            "hostAccess": self._normalize_host_access(permissions.get("host_access")),
            "networkAccess": self._normalize_network_access(permissions.get("network_access")),
            "pythonDependencyAccess": self._normalize_python_dependency_access(permissions.get("python_dependency_access")),
        }

    def _normalize_host_access(self, value: Any) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        if isinstance(value, list):
            candidates = value
        elif isinstance(value, dict):
            candidates = [value]
        else:
            candidates = []
        for item in candidates:
            if not isinstance(item, dict):
                continue
            field = str(item.get("field") or "").strip()
            mode = str(item.get("mode") or "read").strip().lower() or "read"
            if not field:
                continue
            items.append(
                {
                    "field": field,
                    "mode": mode,
                    "policy": str(item.get("policy") or "user_files").strip() or "user_files",
                    "target": str(item.get("target") or f"inputs/{safe_slug(field)}").strip() or f"inputs/{safe_slug(field)}",
                    "required": bool(item.get("required", True)),
                }
            )
        return items

    def _normalize_network_access(self, value: Any) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        if isinstance(value, list):
            candidates = value
        elif isinstance(value, dict):
            candidates = [value]
        else:
            candidates = []
        for item in candidates:
            if not isinstance(item, dict):
                continue
            hosts = _unique_strings(item.get("hosts") or item.get("allowed_hosts") or [])
            methods = [str(method).strip().upper() for method in item.get("methods", ["GET"]) if str(method).strip()]
            if not hosts:
                continue
            items.append(
                {
                    "profile": str(item.get("profile") or "custom").strip() or "custom",
                    "hosts": hosts,
                    "methods": methods or ["GET"],
                    "timeoutSeconds": int(item.get("timeout_seconds") or item.get("timeoutSeconds") or 15),
                    "maxResponseBytes": int(item.get("max_response_bytes") or item.get("maxResponseBytes") or 262144),
                }
            )
        return items

    def _normalize_python_dependency_access(self, value: Any) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        if isinstance(value, list):
            candidates = value
        elif isinstance(value, dict):
            candidates = [value]
        else:
            candidates = []
        for item in candidates:
            if not isinstance(item, dict):
                continue
            profile = str(item.get("profile") or "").strip()
            if not profile:
                continue
            items.append({"profile": profile})
        return items


class SkillProjector:
    def project(self, skill_root: Path, metadata: dict[str, Any], permissions: dict[str, Any]) -> dict[str, Any]:
        config_schema_path = skill_root / "config.schema.json"
        config_schema = read_json(config_schema_path, DEFAULT_CONFIG_SCHEMA)
        implementation_root = skill_root / "implementation"
        if not implementation_root.exists() or not implementation_root.is_dir():
            raise FileNotFoundError(f"implementation/ directory not found in {skill_root}")
        entry_rel = _normalize_relative_path(metadata["entry"], "skill.entry")
        validation_rel = _normalize_relative_path(metadata.get("validation"), "skill.validation") if metadata.get("validation") else ""
        entry_path = implementation_root / entry_rel
        if not entry_path.exists():
            raise FileNotFoundError(f"Skill entry not found: {entry_path}")
        if validation_rel:
            validation_path = implementation_root / validation_rel
            if not validation_path.exists():
                raise FileNotFoundError(f"Skill validation entry not found: {validation_path}")
        else:
            validation_path = None

        host_access = permissions.get("hostAccess") or []
        network_access = permissions.get("networkAccess") or []
        python_dep_access = permissions.get("pythonDependencyAccess") or []
        source_kind = str(metadata.get("sourceKind") or "native").strip() or "native"
        status = str(metadata.get("status") or "published").strip() or "published"
        lifecycle = {
            "status": status,
            "phase": "published" if status == "published" else status,
            "sourceKind": source_kind,
            "validated": status in {"validated", "published", "disabled", "retired"},
            "published": status == "published",
            "sceneVisible": status == "published",
            "managementVisible": status != "retired",
            "reviewRequired": status == "validated",
            "disabled": status == "disabled",
            "retired": status == "retired",
        }
        input_schema = metadata.get("inputs") or {"type": "object", "properties": {}, "required": []}
        output_schema = metadata.get("outputs") or {"type": "object", "properties": {}, "required": []}
        network_policy = _network_policy_projection(network_access)
        host_bindings = _host_access_projection(host_access)
        output_artifacts = _default_output_artifacts(output_schema)
        entry_command = _entry_command(metadata["runtimeKind"], entry_rel)
        validation_command = _validation_command(metadata["runtimeKind"], validation_rel) if validation_rel else []
        acceptance_criteria = _acceptance_criteria_projection(metadata, host_bindings, network_policy)
        safety_notes = _safety_notes_projection(metadata, host_bindings, network_policy, python_dep_access)
        route_labels = _unique_strings([metadata["id"], *metadata["route"]["labels"]])
        capability_labels = route_labels or [metadata["id"]]
        return {
            "id": metadata["id"],
            "label": metadata["id"],
            "title": metadata["title"],
            "purpose": metadata["purpose"],
            "description": metadata["purpose"],
            "routingDescription": metadata["route"]["description"] or metadata["purpose"],
            "triggerExamples": metadata["route"]["examples"],
            "canonicalCapability": metadata["id"],
            "capabilityLabels": capability_labels,
            "rawCapabilityLabels": [],
            "routeLabels": route_labels,
            "protocolVersion": DEFAULT_PROTOCOL_VERSION,
            "runtimeKind": metadata["runtimeKind"],
            "executionProfile": metadata["executionProfile"],
            "inputSchema": input_schema,
            "outputSchema": output_schema,
            "configSchema": config_schema or DEFAULT_CONFIG_SCHEMA,
            "configSchemaPath": str(config_schema_path),
            "metadataPath": metadata["metadataPath"],
            "permissionsPath": permissions["permissionsPath"],
            "implementationPath": str(implementation_root),
            "implementation": {
                "kind": metadata["implementationKind"],
                "runtime": metadata["runtimeKind"],
                "entry": str(entry_rel).replace("\\", "/"),
                "validation": str(validation_rel).replace("\\", "/") if validation_rel else None,
            },
            "permissions": {
                "hostAccess": host_access,
                "networkAccess": network_access,
                "pythonDependencyAccess": python_dep_access,
            },
            "runtimeProjection": {
                "entryCommand": entry_command,
                "validationEntryCommand": validation_command,
                "implementationPath": str(implementation_root),
                "outputDescriptors": output_artifacts,
            },
            "permissionProjection": {
                "hostBindings": host_bindings,
                "networkPolicy": network_policy,
                "requiredCapabilities": _required_capabilities_projection(host_bindings, network_policy, output_artifacts, python_dep_access),
            },
            "validationProjection": {
                "command": validation_command,
                "acceptanceCriteria": acceptance_criteria,
                "safetyNotes": safety_notes,
            },
            "catalogProjection": {
                "routeLabels": route_labels,
                "capabilityLabels": capability_labels,
                "routingDescription": metadata["route"]["description"] or metadata["purpose"],
            },
            "sourceKind": source_kind,
            "status": status,
            "lifecycle": lifecycle,
            "sceneVisible": lifecycle["sceneVisible"],
            "managementVisible": lifecycle["managementVisible"],
            "sourceRef": {"origin": source_kind},
            "publishedPath": str(skill_root),
            "publishedAt": metadata.get("publishedAt") or None,
            "updatedAt": metadata.get("updatedAt") or now_iso(),
        }


def build_native_skill_directory(skill_spec: dict[str, Any], workspace_path: Path) -> dict[str, Any]:
    skill_root = workspace_path / "skill"
    if skill_root.exists():
        _remove_tree(skill_root)
    ensure_dir(skill_root)
    metadata = _build_metadata_toml_payload(skill_spec)
    permissions = _build_permissions_toml_payload(skill_spec)
    config_schema = _build_config_schema(skill_spec)
    files = _build_implementation_files(skill_spec)
    implementation_root = skill_root / "implementation"
    ensure_dir(implementation_root)
    write_toml(skill_root / "metadata.toml", metadata)
    write_toml(skill_root / "permissions.toml", permissions)
    write_json(skill_root / "config.schema.json", config_schema)
    for item in files:
        relative_path = _normalize_relative_path(str(item.get("path") or ""), "implementation.file")
        target = implementation_root / relative_path
        ensure_dir(target.parent)
        target.write_text(str(item.get("content") or ""), encoding="utf-8")
    requirements = str(skill_spec.get("requirementsTxt") or skill_spec.get("requirements") or "").strip()
    if requirements:
        (implementation_root / "requirements.txt").write_text(requirements.rstrip() + "\n", encoding="utf-8")
    loader = SkillMetadataLoader()
    permission_loader = SkillPermissionLoader()
    projector = SkillProjector()
    projected = projector.project(skill_root, loader.load(skill_root), permission_loader.load(skill_root))
    return {
        "skillRoot": str(skill_root),
        "packageRoot": str(skill_root),
        "metadataPath": str(skill_root / "metadata.toml"),
        "manifestPath": str(skill_root / "metadata.toml"),
        "permissionsPath": str(skill_root / "permissions.toml"),
        "configSchemaPath": str(skill_root / "config.schema.json"),
        "implementationPath": str(skill_root / "implementation"),
        "protocolVersion": projected["protocolVersion"],
        "label": projected["label"],
        "runtimeKind": projected["runtimeKind"],
        "entryCommand": projected["runtimeProjection"]["entryCommand"],
        "projected": projected,
    }


def load_native_skill_projection(skill_root: Path) -> dict[str, Any]:
    loader = SkillMetadataLoader()
    permission_loader = SkillPermissionLoader()
    projector = SkillProjector()
    return projector.project(skill_root, loader.load(skill_root), permission_loader.load(skill_root))


def _build_metadata_toml_payload(skill_spec: dict[str, Any]) -> dict[str, Any]:
    skill_id = str(skill_spec.get("id") or skill_spec.get("label") or skill_spec.get("canonicalCapability") or "").strip()
    if not skill_id:
        raise ValueError("Skill spec is missing id.")
    implementation = skill_spec.get("implementation") if isinstance(skill_spec.get("implementation"), dict) else {}
    route = skill_spec.get("route") if isinstance(skill_spec.get("route"), dict) else {}
    inputs = skill_spec.get("inputs") if isinstance(skill_spec.get("inputs"), dict) else skill_spec.get("inputSchema", {})
    outputs = skill_spec.get("outputs") if isinstance(skill_spec.get("outputs"), dict) else skill_spec.get("outputSchema", {})
    metadata = {
        "skill": {
            "id": skill_id,
            "title": str(skill_spec.get("title") or skill_id).strip() or skill_id,
            "purpose": str(skill_spec.get("purpose") or "").strip(),
            "version": str(skill_spec.get("version") or "0.1.0").strip() or "0.1.0",
            "author": str(skill_spec.get("author") or "AI-Help").strip() or "AI-Help",
            "runtime": str(implementation.get("runtime") or skill_spec.get("runtimeKind") or "python").strip().lower() or "python",
            "execution_profile": str(skill_spec.get("executionProfile") or settings.scene_default_profile).strip() or settings.scene_default_profile,
            "implementation_kind": str(implementation.get("kind") or "local_module").strip() or "local_module",
            "entry": str(implementation.get("entry") or skill_spec.get("entry") or "runner/main.py").strip() or "runner/main.py",
            "validation": str(implementation.get("validation") or skill_spec.get("validation") or "tests/validate.py").strip(),
            "source_kind": str(skill_spec.get("sourceKind") or "native").strip() or "native",
            "status": str(skill_spec.get("status") or "published").strip() or "published",
        },
        "route": {
            "description": str(route.get("description") or skill_spec.get("routingDescription") or skill_spec.get("purpose") or "").strip(),
            "labels": _unique_strings(route.get("labels") or skill_spec.get("capabilityLabels") or [skill_id]),
            "examples": _unique_strings(route.get("examples") or skill_spec.get("triggerExamples") or []),
        },
        "inputs": _normalize_schema_payload(inputs),
        "outputs": _normalize_schema_payload(outputs),
    }
    return metadata


def _build_permissions_toml_payload(skill_spec: dict[str, Any]) -> dict[str, Any]:
    permissions = skill_spec.get("permissions") if isinstance(skill_spec.get("permissions"), dict) else {}
    host_access = permissions.get("hostAccess") if isinstance(permissions.get("hostAccess"), list) else []
    network_access = permissions.get("networkAccess") if isinstance(permissions.get("networkAccess"), list) else []
    python_dep_access = permissions.get("pythonDependencyAccess") if isinstance(permissions.get("pythonDependencyAccess"), list) else []
    return {
        "host_access": host_access,
        "network_access": network_access,
        "python_dependency_access": python_dep_access,
    }


def _build_config_schema(skill_spec: dict[str, Any]) -> dict[str, Any]:
    config_schema = skill_spec.get("configSchema")
    if isinstance(config_schema, dict):
        return config_schema
    return DEFAULT_CONFIG_SCHEMA


def _build_implementation_files(skill_spec: dict[str, Any]) -> list[dict[str, str]]:
    implementation = skill_spec.get("implementation") if isinstance(skill_spec.get("implementation"), dict) else {}
    files = implementation.get("files")
    if isinstance(files, list) and files:
        return [dict(item) for item in files if isinstance(item, dict)]
    raise ValueError("Skill spec is missing implementation files.")


def _normalize_schema_payload(value: Any) -> dict[str, Any]:
    schema = dict(value) if isinstance(value, dict) else {}
    schema_type = str(schema.get("type") or "object").strip() or "object"
    properties = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
    required = [str(item).strip() for item in schema.get("required", []) if str(item).strip()]
    result = {
        "type": schema_type,
        "properties": properties,
        "required": required,
    }
    if schema.get("title"):
        result["title"] = str(schema["title"])
    return result


def _entry_command(runtime_kind: str, relative_path: str) -> list[str]:
    normalized = str(relative_path).replace("\\", "/")
    if runtime_kind == "python":
        return ["python", f"implementation/{normalized}"]
    if runtime_kind == "shell":
        return ["sh", f"implementation/{normalized}"]
    raise ValueError(f"Unsupported runtimeKind: {runtime_kind}")


def _validation_command(runtime_kind: str, relative_path: str) -> list[str]:
    return _entry_command(runtime_kind, relative_path)


def _network_policy_projection(network_access: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not network_access:
        return None
    first = network_access[0]
    hosts = _unique_strings(first.get("hosts") or [])
    if not hosts:
        return None
    return {
        "mode": "whitelist",
        "allowedHosts": hosts,
        "allowedMethods": [str(item).strip().upper() for item in first.get("methods", ["GET"]) if str(item).strip()],
        "timeoutSeconds": int(first.get("timeoutSeconds") or 15),
        "maxResponseBytes": int(first.get("maxResponseBytes") or 262144),
    }


def _host_access_projection(host_access: list[dict[str, Any]]) -> list[dict[str, Any]]:
    bindings: list[dict[str, Any]] = []
    for item in host_access:
        if str(item.get("mode") or "read").strip().lower() != "read":
            continue
        field = str(item.get("field") or "").strip()
        if not field:
            continue
        target = str(item.get("target") or f"inputs/{safe_slug(field)}").strip() or f"inputs/{safe_slug(field)}"
        normalized_target = target.replace("\\", "/").lstrip("/")
        bindings.append(
            {
                "name": f"{field}_input",
                "field": field,
                "primitive": "host_file.bind_readonly",
                "target": f"/workspace/{normalized_target}",
                "policy": str(item.get("policy") or "user_files").strip() or "user_files",
            }
        )
    return bindings


def _required_capabilities_projection(
    host_bindings: list[dict[str, Any]],
    network_policy: dict[str, Any] | None,
    output_artifacts: list[dict[str, Any]],
    python_dependency_access: list[dict[str, Any]],
) -> list[str]:
    values: list[str] = []
    if host_bindings:
        values.append("host_file.read")
    if network_policy:
        values.append("network.http")
    if output_artifacts:
        values.append("artifact.write")
    if python_dependency_access:
        values.append("python_dependency.access")
    return _unique_strings(values)


def _default_output_artifacts(output_schema: dict[str, Any]) -> list[dict[str, Any]]:
    properties = output_schema.get("properties") if isinstance(output_schema, dict) else {}
    if not isinstance(properties, dict) or not properties:
        return []
    return [{"name": "result", "path": "/outputs/result.json", "kind": "json"}]


def _acceptance_criteria_projection(
    metadata: dict[str, Any],
    host_bindings: list[dict[str, Any]],
    network_policy: dict[str, Any] | None,
) -> list[str]:
    items = ["Skill stdout must remain valid JSON."]
    if host_bindings:
        items.append("Host file inputs must be staged through declared host access bindings only.")
    if network_policy:
        items.append("Network access must stay within the declared whitelist.")
    if metadata.get("validation"):
        items.append("Validation entrypoint must complete successfully before publish.")
    return items


def _safety_notes_projection(
    metadata: dict[str, Any],
    host_bindings: list[dict[str, Any]],
    network_policy: dict[str, Any] | None,
    python_dependency_access: list[dict[str, Any]],
) -> list[str]:
    notes = ["Skill permissions are projected from permissions.toml and enforced by platform policy."]
    if host_bindings:
        notes.append("Host file paths are not read directly from arbitrary locations; staged bindings are required.")
    if network_policy:
        notes.append("Network access is restricted to the projected host whitelist.")
    if python_dependency_access:
        notes.append("Python dependency environment access is controlled by platform policy and never auto-granted.")
    return notes


def _normalize_relative_path(value: str | None, label: str) -> str:
    text = str(value or "").strip().replace("\\", "/")
    if not text:
        raise ValueError(f"{label} cannot be empty.")
    path = Path(text)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"{label} must stay within implementation/: {value}")
    return path.as_posix()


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


def _remove_tree(path: Path) -> None:
    if not path.exists():
        return
    for child in path.rglob("*"):
        if child.is_file():
            child.unlink()
    for child in sorted(path.rglob("*"), reverse=True):
        if child.is_dir():
            child.rmdir()
    path.rmdir()
