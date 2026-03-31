from __future__ import annotations

import shutil
import tomllib
from pathlib import Path
from typing import Any

from ..utils import ensure_dir


def read_toml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("rb") as handle:
        value = tomllib.load(handle)
    return value if isinstance(value, dict) else {}


def bootstrap_local_configs(default_dir: Path, local_dir: Path, filenames: list[str]) -> None:
    ensure_dir(local_dir)
    for name in filenames:
        source = default_dir / name
        target = local_dir / name
        if not source.exists() or target.exists():
            continue
        ensure_dir(target.parent)
        shutil.copyfile(source, target)


def write_toml(path: Path, value: dict[str, Any]) -> None:
    ensure_dir(path.parent)
    path.write_text(dump_toml(value).strip() + "\n", encoding="utf-8")


def dump_toml(value: dict[str, Any]) -> str:
    lines: list[str] = []
    _render_table(lines, [], value)
    return "\n".join(lines).strip() + "\n"


def _render_table(lines: list[str], path: list[str], value: dict[str, Any]) -> None:
    scalars: list[tuple[str, Any]] = []
    tables: list[tuple[str, dict[str, Any]]] = []
    arrays: list[tuple[str, list[Any]]] = []

    for key, item in value.items():
        if isinstance(item, dict):
            tables.append((str(key), item))
        elif isinstance(item, list):
            arrays.append((str(key), item))
        else:
            scalars.append((str(key), item))

    if path:
        if lines and lines[-1] != "":
            lines.append("")
        lines.append(f"[{'.'.join(path)}]")
    for key, item in scalars:
        lines.append(f"{key} = {_format_value(item)}")

    for key, item in arrays:
        if item and all(isinstance(entry, dict) for entry in item):
            for entry in item:
                if lines and lines[-1] != "":
                    lines.append("")
                lines.append(f"[[{'.'.join([*path, key])}]]")
                _render_inline_dict(lines, entry)
        else:
            lines.append(f"{key} = {_format_value(item)}")

    for key, item in tables:
        _render_table(lines, [*path, key], item)


def _render_inline_dict(lines: list[str], value: dict[str, Any]) -> None:
    for key, item in value.items():
        if isinstance(item, dict):
            continue
        lines.append(f"{key} = {_format_value(item)}")
    for key, item in value.items():
        if isinstance(item, dict):
            _render_table(lines, [str(key)], item)


def _format_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        text = f"{value}"
        return text if "." in text else f"{text}.0"
    if value is None:
        return '""'
    if isinstance(value, list):
        return "[" + ", ".join(_format_value(item) for item in value) + "]"
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'
