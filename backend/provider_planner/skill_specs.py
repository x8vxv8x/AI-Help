from __future__ import annotations

from pathlib import Path
from typing import Any

from .protocols import skill_package_protocol

_TEMPLATE_ROOT = Path(__file__).resolve().parent / "templates"


def default_skill_spec(task: dict[str, Any]) -> dict[str, Any]:
    metadata = task.get("metadata", {}) or {}
    missing = [str(item).strip() for item in metadata.get("missingCapabilities", []) if str(item).strip()]
    triggers = metadata.get("triggerExamples") or [task.get("goal", task.get("title", ""))]
    context_text = " ".join(
        [
            *missing,
            str(task.get("title") or ""),
            str(task.get("goal") or ""),
            str(metadata.get("summary") or ""),
            str(metadata.get("gapSummary") or ""),
        ]
    ).lower()

    if any(token in context_text for token in ["local_text_file_read", "local_file_access", "本地文件读取", "文本文档", ".txt", ".md"]):
        return {
            "buildable": True,
            "buildReason": "The capability gap can be implemented as a native skill with controlled host file access.",
            "id": "local_text_file_read",
            "title": "Local Text File Read Skill",
            "purpose": "通过受控宿主机文件绑定读取本机文本文件，并返回结构化 JSON 结果。",
            "route": {
                "description": "读取允许目录内的本机文本文件内容。",
                "labels": ["local_text_file_read", "local_file_access"],
                "examples": triggers,
            },
            "inputs": {
                "type": "object",
                "required": ["path"],
                "properties": {
                    "path": {"type": "string", "description": "优先提供 local/user_files/ 内路径；若超出该安全区，将触发宿主机文件访问审核。"},
                    "encoding": {"type": "string", "default": "utf-8"},
                },
            },
            "outputs": {
                "type": "object",
                "required": ["ok"],
                "properties": {
                    "ok": {"type": "boolean"},
                    "content": {"type": "string"},
                    "path": {"type": "string"},
                    "error": {"type": "object"},
                },
            },
            "permissions": {
                "hostAccess": [
                    {
                        "field": "path",
                        "mode": "read",
                        "policy": "user_files",
                        "target": "implementation/inputs/requested_file.txt",
                        "required": True,
                    }
                ],
                "networkAccess": [],
                "pythonDependencyAccess": [],
            },
            "implementation": {
                "kind": "sandbox_module",
                "runtime": "python",
                "entry": "runner/main.py",
                "validation": "tests/validate.py",
                "files": load_template_package("local_text_reader"),
            },
            "configSchema": {
                "type": "object",
                "properties": {"defaultEncoding": {"type": "string", "default": "utf-8"}},
                "required": [],
            },
            "sourceKind": "generated",
            "status": "validated",
        }

    if any(token in context_text for token in ["天气", "weather", "长春", "吉林"]):
        return {
            "buildable": True,
            "buildReason": "The capability gap can be implemented as a native weather query skill.",
            "id": "weather_query",
            "title": "Weather Query Skill",
            "purpose": "通过受控联网查询指定城市天气，并返回结构化 JSON 结果。",
            "route": {
                "description": "查询指定城市天气。",
                "labels": ["weather_query", "weather"],
                "examples": triggers,
            },
            "inputs": {
                "type": "object",
                "required": ["city"],
                "properties": {
                    "city": {"type": "string", "description": "城市名称。"},
                    "units": {"type": "string", "default": "celsius"},
                },
            },
            "outputs": {
                "type": "object",
                "required": ["ok"],
                "properties": {
                    "ok": {"type": "boolean"},
                    "city": {"type": "string"},
                    "temperature": {"type": "string"},
                    "weather": {"type": "string"},
                    "error": {"type": "object"},
                },
            },
            "permissions": {
                "hostAccess": [],
                "networkAccess": [
                    {
                        "profile": "weather",
                        "hosts": ["api.open-meteo.com", "geocoding-api.open-meteo.com"],
                        "methods": ["GET"],
                        "timeoutSeconds": 15,
                        "maxResponseBytes": 262144,
                    }
                ],
                "pythonDependencyAccess": [],
            },
            "implementation": {
                "kind": "sandbox_module",
                "runtime": "python",
                "entry": "runner/main.py",
                "validation": "tests/validate.py",
                "files": load_template_package("weather_query"),
            },
            "configSchema": {
                "type": "object",
                "properties": {"defaultUnits": {"type": "string", "default": "celsius"}},
                "required": [],
            },
            "sourceKind": "generated",
            "status": "validated",
        }

    label = missing[0] if missing else "unsupported_capability_gap"
    return {
        "buildable": False,
        "buildReason": f"No native skill blueprint could be generated for {label}.",
        "id": label,
        "title": f"{label} skill spec",
        "purpose": f"为场景核补充 {label} 能力。",
        "route": {"description": "", "labels": [label], "examples": triggers},
        "inputs": {"type": "object", "properties": {}, "required": []},
        "outputs": {"type": "object", "properties": {}, "required": []},
        "permissions": {"hostAccess": [], "networkAccess": [], "pythonDependencyAccess": []},
        "implementation": {"kind": "sandbox_module", "runtime": "python", "entry": "", "validation": "", "files": []},
        "configSchema": {"type": "object", "properties": {}, "required": []},
        "sourceKind": "generated",
        "status": "draft",
    }


def split_skill_spec(skill_spec: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, str]]]:
    implementation = skill_spec.get("implementation") if isinstance(skill_spec.get("implementation"), dict) else {}
    package_files = [dict(item) for item in implementation.get("files", []) if isinstance(item, dict)]
    blueprint = {
        **{key: value for key, value in skill_spec.items() if key != "buildable" and key != "buildReason"},
        "buildable": bool(skill_spec.get("buildable", True)),
        "buildReason": str(skill_spec.get("buildReason") or ""),
    }
    blueprint["implementation"] = {**implementation, "files": []}
    blueprint["filePlan"] = [_build_file_plan_item(item) for item in package_files]
    return blueprint, package_files


def default_skill_blueprint(task: dict[str, Any]) -> dict[str, Any]:
    blueprint, _ = split_skill_spec(default_skill_spec(task))
    return blueprint


def default_skill_package_files(task: dict[str, Any]) -> list[dict[str, str]]:
    _, package_files = split_skill_spec(default_skill_spec(task))
    return package_files


def load_template_package(template_name: str) -> list[dict[str, str]]:
    root = _TEMPLATE_ROOT / template_name
    return [
        {"path": "runner/main.py", "content": (root / "runner_main.py").read_text(encoding="utf-8")},
        {"path": "tests/validate.py", "content": (root / "tests_validate.py").read_text(encoding="utf-8")},
    ]


def _build_file_plan_item(item: dict[str, str]) -> dict[str, str]:
    path = str(item.get("path") or "").strip()
    lower_path = path.lower()
    if lower_path.startswith("tests/") or "/tests/" in lower_path:
        kind = "validation"
        purpose = "Validation entrypoint for the generated native skill."
    elif lower_path.endswith(".md") or lower_path.endswith(".txt"):
        kind = "support"
        purpose = "Reference or package support file."
    else:
        kind = "runtime"
        purpose = "Runtime implementation required by implementation.entry."
    return {
        "path": path,
        "kind": kind,
        "purpose": purpose,
        "generationHints": f"Generate {path} so it satisfies the native skill runtime constraints.",
    }


__all__ = [
    "default_skill_blueprint",
    "default_skill_package_files",
    "default_skill_spec",
    "load_template_package",
    "skill_package_protocol",
    "split_skill_spec",
]
