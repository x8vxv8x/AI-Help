from __future__ import annotations

import re
from typing import Any

FILE_PATH_PATTERN = re.compile(
    r"([A-Za-z]:[\\/][^\r\n]+?\.(?:txt|text|md|json|csv|log|docx|pdf)|[^\s，。！？\"']+?\.(?:txt|text|md|json|csv|log|docx|pdf))",
    re.IGNORECASE,
)
CITY_PATTERNS = (
    re.compile(r"(?:帮我|请|麻烦)?(?:查一下|查查|看一下|看看|搜一下|搜搜)?(?:今天|现在|明天|后天)?([A-Za-z\u4e00-\u9fff]{2,20}?)(?:今天|现在|明天|后天)?(?:的)?天气"),
    re.compile(r"([A-Za-z\u4e00-\u9fff]{2,20}?)(?:天气如何|天气怎么样|天气怎样|天气呢)"),
)
SKILL_MESSAGE_FIELD_NAMES = {"message", "query", "prompt", "text", "request", "question", "user_message"}
SKILL_SUMMARY_FIELD_NAMES = {"summary", "context_summary"}
SKILL_HINT_FIELD_NAMES = {"session_id", "user_id", "skill_id"}
SKILL_PATH_FIELD_HINTS = {"path", "file", "file_path", "filepath", "source_path", "document_path"}
SKILL_CITY_FIELD_HINTS = {"city", "city_name"}
SKILL_UNIT_FIELD_HINTS = {"unit", "units", "temperature_unit"}


def schema_properties(schema: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(schema, dict):
        return {}
    properties = schema.get("properties")
    if not isinstance(properties, dict):
        return {}
    return {str(key): value for key, value in properties.items() if isinstance(value, dict)}


def optional_parameter_defaults(skill_manifest: dict[str, Any]) -> dict[str, Any]:
    defaults: dict[str, Any] = {}
    for item in skill_manifest.get("optionalParameters", []):
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name or "default" not in item:
            continue
        defaults[name] = item.get("default")
    return defaults


def extract_candidate_path(message: str) -> str | None:
    match = FILE_PATH_PATTERN.search(message or "")
    if not match:
        return None
    return match.group(1).strip("。，“”\"'")


def extract_candidate_city(message: str) -> str | None:
    text = str(message or "").strip()
    if not text:
        return None
    for pattern in CITY_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        candidate = match.group(1).strip()
        if candidate:
            return candidate
    return None


def extract_candidate_units(message: str) -> str | None:
    text = str(message or "").lower()
    if any(marker in text for marker in ["fahrenheit", "华氏"]):
        return "fahrenheit"
    if any(marker in text for marker in ["celsius", "摄氏", "℃"]):
        return "celsius"
    return None


def missing_skill_input_value(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    return False


def coerce_skill_input_value(value: Any, spec: dict[str, Any]) -> Any:
    if value is None:
        return None
    expected_type = str(spec.get("type") or "").strip().lower()
    if expected_type == "string":
        return str(value)
    if expected_type == "integer":
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
    if expected_type == "number":
        try:
            return float(value)
        except (TypeError, ValueError):
            return None
    if expected_type == "boolean":
        if isinstance(value, bool):
            return value
        normalized = str(value).strip().lower()
        if normalized in {"true", "1", "yes"}:
            return True
        if normalized in {"false", "0", "no"}:
            return False
        return None
    return value


def infer_skill_input_value(name: str, spec: dict[str, Any], message: str, context: dict[str, Any], hints: dict[str, Any]) -> Any:
    normalized = str(name).strip().lower().replace("-", "_")
    description = str(spec.get("description") or "").lower()

    if normalized in SKILL_HINT_FIELD_NAMES:
        return hints.get(normalized)
    if normalized in SKILL_MESSAGE_FIELD_NAMES:
        return str(message or "").strip()
    if normalized in SKILL_SUMMARY_FIELD_NAMES:
        return context.get("summary")
    if normalized in SKILL_PATH_FIELD_HINTS or any(token in description for token in ["path", "file", "filepath", "路径", "文件"]):
        return extract_candidate_path(message)
    if normalized in SKILL_CITY_FIELD_HINTS or "城市" in description:
        return extract_candidate_city(message)
    if normalized in SKILL_UNIT_FIELD_HINTS or "单位" in description:
        return extract_candidate_units(message)
    return None


def build_skill_input_payload(skill_manifest: dict[str, Any], candidate: Any, message: str, context: dict[str, Any], hints: dict[str, Any]) -> dict[str, Any]:
    properties = schema_properties(skill_manifest.get("inputSchema"))
    defaults = optional_parameter_defaults(skill_manifest)
    provided = candidate if isinstance(candidate, dict) else {}
    payload: dict[str, Any] = {}
    for name, spec in properties.items():
        value = provided.get(name)
        if missing_skill_input_value(value):
            value = infer_skill_input_value(name, spec, message, context, hints)
        if missing_skill_input_value(value):
            value = spec.get("default") if "default" in spec else defaults.get(name)
        coerced = coerce_skill_input_value(value, spec)
        if not missing_skill_input_value(coerced):
            payload[name] = coerced
    return payload
