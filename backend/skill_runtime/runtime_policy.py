from __future__ import annotations

import json
import shutil
from pathlib import Path

from ..utils import ensure_dir
from .constants import RUNTIME_DATA_EXPORT_NAMES


class SkillRuntimePolicy:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir

    def runtime_env(self) -> dict[str, str]:
        return {
            "AI_HELP_DATA_DIR": "/workspace/.ai_help_runtime/data",
            "AI_HELP_WORKSPACE_DIR": "/workspace",
        }

    def prepare_runtime_env(self, workspace_root: Path, manifest: dict[str, object]) -> dict[str, str]:
        network_policy = manifest.get("networkPolicy") or {}
        runtime_root = workspace_root / ".ai_help_runtime"
        if runtime_root.exists():
            shutil.rmtree(runtime_root)
        ensure_dir(runtime_root)
        data_root = runtime_root / "data"
        ensure_dir(data_root)
        self._stage_runtime_seed_data(data_root, workspace_root)
        if not network_policy:
            return {}
        (runtime_root / "sitecustomize.py").write_text(self.sitecustomize_source(), encoding="utf-8")
        return {
            "PYTHONPATH": "/workspace/.ai_help_runtime",
            "AI_HELP_NETWORK_MODE": str(network_policy.get("mode") or "whitelist"),
            "AI_HELP_ALLOWED_HOSTS": json.dumps(network_policy.get("allowedHosts", []), ensure_ascii=False),
            "AI_HELP_ALLOWED_HTTP_METHODS": json.dumps(network_policy.get("allowedMethods", []), ensure_ascii=False),
            "AI_HELP_HTTP_TIMEOUT_SECONDS": str(network_policy.get("timeoutSeconds") or 15),
            "AI_HELP_HTTP_MAX_RESPONSE_BYTES": str(network_policy.get("maxResponseBytes") or 262144),
        }

    def _stage_runtime_seed_data(self, data_root: Path, workspace_root: Path) -> None:
        if not self.data_dir.exists() or not self.data_dir.is_dir():
            return
        workspace_root_resolved = workspace_root.resolve()
        data_dir_resolved = self.data_dir.resolve()
        if workspace_root_resolved == data_dir_resolved:
            return
        for child in self.data_dir.iterdir():
            if child.name not in RUNTIME_DATA_EXPORT_NAMES:
                continue
            try:
                child_resolved = child.resolve()
            except FileNotFoundError:
                continue
            if child_resolved == workspace_root_resolved or workspace_root_resolved in child_resolved.parents:
                continue
            target = data_root / child.name
            if child.is_dir():
                shutil.copytree(child, target, dirs_exist_ok=True)
            elif child.is_file():
                shutil.copy2(child, target)

    def sitecustomize_source(self) -> str:
        return """from __future__ import annotations
import http.client
import json
import os
import socket


def _load_list(name: str) -> set[str]:
    try:
        raw = json.loads(os.environ.get(name, "[]"))
    except json.JSONDecodeError:
        raw = []
    values = set()
    for item in raw if isinstance(raw, list) else []:
        text = str(item).strip().lower().rstrip(".")
        if text:
            values.add(text)
    return values


ALLOWED_HOSTS = _load_list("AI_HELP_ALLOWED_HOSTS")
ALLOWED_METHODS = {item.upper() for item in _load_list("AI_HELP_ALLOWED_HTTP_METHODS")}
_ORIGINAL_GETADDRINFO = socket.getaddrinfo
_ORIGINAL_CREATE_CONNECTION = socket.create_connection
_ORIGINAL_SOCKET_CONNECT = socket.socket.connect
_ORIGINAL_PUTREQUEST = http.client.HTTPConnection.putrequest


def _normalize_host(host: object) -> str:
    return str(host or "").strip().lower().rstrip(".")


def _assert_allowed_host(host: object) -> None:
    normalized = _normalize_host(host)
    if ALLOWED_HOSTS and normalized not in ALLOWED_HOSTS:
        raise OSError(f"network host not allowed by AI-Help policy: {normalized}")


def guarded_getaddrinfo(host, *args, **kwargs):
    _assert_allowed_host(host)
    return _ORIGINAL_GETADDRINFO(host, *args, **kwargs)


def guarded_create_connection(address, *args, **kwargs):
    host = address[0] if isinstance(address, tuple) and address else address
    _assert_allowed_host(host)
    return _ORIGINAL_CREATE_CONNECTION(address, *args, **kwargs)


def guarded_socket_connect(self, address):
    host = address[0] if isinstance(address, tuple) and address else address
    _assert_allowed_host(host)
    return _ORIGINAL_SOCKET_CONNECT(self, address)


def guarded_putrequest(self, method, url, *args, **kwargs):
    normalized_method = str(method or "").upper()
    if ALLOWED_METHODS and normalized_method not in ALLOWED_METHODS:
        raise OSError(f"http method not allowed by AI-Help policy: {normalized_method}")
    return _ORIGINAL_PUTREQUEST(self, method, url, *args, **kwargs)


socket.getaddrinfo = guarded_getaddrinfo
socket.create_connection = guarded_create_connection
socket.socket.connect = guarded_socket_connect
http.client.HTTPConnection.putrequest = guarded_putrequest
http.client.HTTPSConnection.putrequest = guarded_putrequest
"""
