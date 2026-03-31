from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from ..config import read_toml
from ..shared import make_id, now_iso
from ..utils import ensure_dir, read_json, safe_slug, write_json


class ExternalSkillRegistry:
    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir
        self._cache: list[dict[str, Any]] | None = None

    def init(self) -> None:
        ensure_dir(self.root_dir)
        self.invalidate()

    def list_skills(self) -> list[dict[str, Any]]:
        if self._cache is not None:
            return list(self._cache)
        ensure_dir(self.root_dir)
        items: list[dict[str, Any]] = []
        for path in self.root_dir.iterdir():
            if not path.is_dir():
                continue
            record = self._read_skill(path)
            if record:
                items.append(record)
        self._cache = sorted(items, key=lambda item: item["id"])
        return list(self._cache)

    def get(self, skill_id: str) -> dict[str, Any] | None:
        normalized = str(skill_id or "").strip()
        if not normalized:
            return None
        for item in self.list_skills():
            labels = [item["id"], *list(item.get("routeLabels") or [])]
            if normalized in labels:
                return dict(item)
        return None

    def list_capability_entries(self) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        for skill in self.list_skills():
            entries.append(
                {
                    "id": skill["id"],
                    "label": skill["id"],
                    "owner": "external_skill",
                    "kind": "external_skill",
                    "description": skill.get("description", ""),
                    "routingDescription": skill.get("routingDescription") or skill.get("description", ""),
                    "defaultProfile": None,
                    "approvalRequired": True,
                    "inputSchema": skill.get("inputSchema", {}),
                    "riskLevel": "high",
                    "readOnly": False,
                    "destructive": False,
                    "concurrencySafe": False,
                    "needsNetwork": None,
                    "observability": {},
                    "sourceType": "external_skill",
                    "sourceKind": "external",
                    "packageType": "external_skill",
                    "canonicalCapability": skill["id"],
                    "sceneVisible": True,
                    "managementVisible": True,
                    "lifecycle": {
                        "status": "unmanaged",
                        "phase": "external_unmanaged",
                        "sourceKind": "external",
                        "validated": False,
                        "published": False,
                        "sceneVisible": True,
                        "managementVisible": True,
                        "reviewRequired": True,
                        "disabled": False,
                        "retired": False,
                    },
                    "routeLabels": skill.get("routeLabels", [skill["id"]]),
                    "sourceRef": {"origin": "external_skill", "cwd": skill.get("cwd")},
                    "package": {
                        "label": skill["id"],
                        "runtimeKind": skill.get("runtime"),
                        "publishedPath": skill.get("cwd"),
                    },
                }
            )
        return entries

    def available_capabilities(self) -> list[dict[str, Any]]:
        return [
            {
                "id": skill["id"],
                "label": skill["id"],
                "kind": "external_skill",
                "description": skill.get("description", ""),
                "routingDescription": skill.get("routingDescription") or skill.get("description", ""),
                "inputSchema": skill.get("inputSchema", {}),
                "sourceType": "external_skill",
                "sourceKind": "external",
                "canonicalCapability": skill["id"],
                "lifecycle": {
                    "status": "unmanaged",
                    "phase": "external_unmanaged",
                    "sourceKind": "external",
                    "validated": False,
                    "published": False,
                    "sceneVisible": True,
                    "managementVisible": True,
                    "reviewRequired": True,
                    "disabled": False,
                    "retired": False,
                },
            }
            for skill in self.list_skills()
        ]

    def invalidate(self) -> None:
        self._cache = None

    def _read_skill(self, skill_root: Path) -> dict[str, Any] | None:
        metadata = read_toml(skill_root / "metadata.toml")
        if metadata:
            skill_table = metadata.get("skill") if isinstance(metadata.get("skill"), dict) else {}
            route_table = metadata.get("route") if isinstance(metadata.get("route"), dict) else {}
            if skill_table:
                skill_id = str(skill_table.get("id") or skill_root.name).strip() or skill_root.name
                return {
                    "id": skill_id,
                    "title": str(skill_table.get("title") or skill_id).strip() or skill_id,
                    "description": str(skill_table.get("purpose") or route_table.get("description") or skill_id).strip() or skill_id,
                    "routingDescription": str(route_table.get("description") or skill_table.get("purpose") or "").strip(),
                    "runtime": str(skill_table.get("runtime") or "custom").strip() or "custom",
                    "entry": str(skill_table.get("entry") or "").strip(),
                    "cwd": str(skill_root),
                    "routeLabels": _unique_strings(route_table.get("labels") or [skill_id]),
                    "inputSchema": _schema_payload(metadata.get("inputs") or {}),
                    "sourceType": "external_skill",
                    "trusted": False,
                }
        package_json = read_json(skill_root / "package.json", None)
        if isinstance(package_json, dict):
            skill_id = str(package_json.get("name") or skill_root.name).strip() or skill_root.name
            return {
                "id": skill_id,
                "title": str(package_json.get("name") or skill_id).strip() or skill_id,
                "description": str(package_json.get("description") or skill_id).strip() or skill_id,
                "routingDescription": str(package_json.get("description") or "").strip(),
                "runtime": "node",
                "entry": str(package_json.get("main") or "").strip(),
                "cwd": str(skill_root),
                "routeLabels": [skill_id],
                "inputSchema": {"type": "object", "properties": {}, "required": []},
                "sourceType": "external_skill",
                "trusted": False,
            }
        if (skill_root / "main.py").exists():
            return {
                "id": skill_root.name,
                "title": skill_root.name,
                "description": skill_root.name,
                "routingDescription": "",
                "runtime": "python",
                "entry": "main.py",
                "cwd": str(skill_root),
                "routeLabels": [skill_root.name],
                "inputSchema": {"type": "object", "properties": {}, "required": []},
                "sourceType": "external_skill",
                "trusted": False,
            }
        return None


class ExternalSkillExecutionService:
    def __init__(self, registry: ExternalSkillRegistry, requests: Any | None, runs_dir: Path) -> None:
        self.registry = registry
        self.requests = requests
        self.runs_dir = runs_dir

    def init(self) -> None:
        ensure_dir(self.runs_dir)

    def request_execution(self, skill_id: str, payload: dict[str, Any], *, source: dict[str, Any] | None = None) -> dict[str, Any]:
        skill = self.registry.get(skill_id)
        if not skill:
            raise KeyError(f"External skill not found: {skill_id}")
        if self.requests is None:
            raise RuntimeError("Tool approval request repository is not configured.")
        request = self.requests.create(
            {
                "kind": "external_skill_run",
                "status": "pending",
                "capabilityId": None,
                "skillId": skill["id"],
                "title": skill.get("title") or skill["id"],
                "runtime": skill.get("runtime"),
                "entry": skill.get("entry"),
                "cwd": skill.get("cwd"),
                "argsPreview": _preview_args(payload),
                "payloadPreview": payload,
                "riskReason": "external_skill_unmanaged",
                "pathSummary": skill.get("cwd"),
                "metadata": {
                    "source": source or {},
                    "requestPayload": payload,
                },
            }
        )
        return request

    def approve_and_run(self, request_id: str) -> dict[str, Any]:
        if self.requests is None:
            raise RuntimeError("Tool approval request repository is not configured.")
        request = self.requests.get(request_id)
        if not request:
            raise KeyError(f"Tool approval request not found: {request_id}")
        if request.get("kind") != "external_skill_run":
            raise ValueError("Only external_skill_run requests are supported.")
        if request.get("status") != "pending":
            raise ValueError("Tool approval request has already been handled.")
        payload = request.get("metadata", {}).get("requestPayload") if isinstance(request.get("metadata"), dict) else {}
        payload = payload if isinstance(payload, dict) else {}
        result = self._run_external_skill(request, payload)
        next_status = "approved" if result.get("ok") else "failed"
        self.requests.update(request_id, {"status": next_status, "result": result})
        return result

    def reject(self, request_id: str) -> dict[str, Any]:
        if self.requests is None:
            raise RuntimeError("Tool approval request repository is not configured.")
        request = self.requests.get(request_id)
        if not request:
            raise KeyError(f"Tool approval request not found: {request_id}")
        if request.get("status") != "pending":
            raise ValueError("Tool approval request has already been handled.")
        return self.requests.update(request_id, {"status": "rejected"})

    def _run_external_skill(self, request: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
        skill = self.registry.get(str(request.get("skillId") or ""))
        if not skill:
            raise KeyError(f"External skill not found: {request.get('skillId')}")
        runtime = str(skill.get("runtime") or "custom").strip()
        entry = str(skill.get("entry") or "").strip()
        cwd = Path(str(skill.get("cwd") or "")).expanduser()
        if not entry:
            raise ValueError(f"External skill {skill['id']} has no entry.")
        command = self._build_command(runtime, entry)
        run_root = self.runs_dir / f"{make_id('external_skill', skill['id'])}_{safe_slug(skill['id'])}"
        ensure_dir(run_root)
        input_path = run_root / "input.json"
        output_path = run_root / "output.json"
        write_json(input_path, payload)
        completed = subprocess.run(
            [*command, str(input_path)],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
        )
        stdout = completed.stdout.strip()
        stderr = completed.stderr.strip()
        result: dict[str, Any]
        if completed.returncode == 0:
            try:
                parsed = json.loads(stdout) if stdout else {}
            except json.JSONDecodeError:
                parsed = {"ok": True, "content": stdout}
            result = {
                "ok": True,
                "runtime": runtime,
                "entry": entry,
                "cwd": str(cwd),
                "returncode": completed.returncode,
                "stdout": stdout,
                "stderr": stderr,
                "result": parsed,
            }
        else:
            result = {
                "ok": False,
                "runtime": runtime,
                "entry": entry,
                "cwd": str(cwd),
                "returncode": completed.returncode,
                "stdout": stdout,
                "stderr": stderr,
                "error": stderr or stdout or "external skill execution failed",
            }
        write_json(output_path, result)
        result["outputPath"] = str(output_path)
        return result

    def _build_command(self, runtime: str, entry: str) -> list[str]:
        if runtime == "python":
            return [sys.executable, entry]
        if runtime == "node":
            return ["node", entry]
        if runtime == "shell":
            return [entry]
        raise ValueError(f"Unsupported external skill runtime: {runtime}")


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


def _schema_payload(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {"type": "object", "properties": {}, "required": []}
    return {
        "type": str(value.get("type") or "object").strip() or "object",
        "properties": value.get("properties") if isinstance(value.get("properties"), dict) else {},
        "required": [str(item).strip() for item in value.get("required", []) if str(item).strip()],
    }


def _preview_args(payload: dict[str, Any]) -> dict[str, Any]:
    preview: dict[str, Any] = {}
    for key, value in payload.items():
        if isinstance(value, str):
            preview[key] = value[:200]
        else:
            preview[key] = value
    return preview
