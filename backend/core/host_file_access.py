from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


def _is_within(candidate: Path, root: Path) -> bool:
    return candidate == root or root in candidate.parents


@dataclass(frozen=True)
class ResolvedHostPath:
    raw_input: str
    normalized_input: str
    host_path: Path
    scope: str
    source_kind: str
    exists: bool
    is_file: bool
    is_dir: bool


class HostFileAccessService:
    def __init__(self, *, root_dir: Path, local_dir: Path, requests: Any | None = None) -> None:
        self.root_dir = root_dir.resolve()
        self.local_dir = local_dir.resolve()
        self.user_files_root = (self.local_dir / "user_files").resolve()
        self.requests = requests

    def resolve(self, raw_path: str | None) -> ResolvedHostPath:
        value = str(raw_path or "").strip()
        if not value:
            raise ValueError("missing_path")

        normalized = value.replace("\\", "/").strip()
        lowered = normalized.lower()
        source_kind = "absolute"

        if lowered in {"local/user_files", "local/user_files/", "user_files", "user_files/"}:
            host_path = self.user_files_root
            source_kind = "safe_relative"
        elif lowered.startswith("local/user_files/") or lowered.startswith("user_files/"):
            prefix = "local/user_files/" if lowered.startswith("local/user_files/") else "user_files/"
            relative_part = normalized[len(prefix) :].strip("/")
            host_path = (self.user_files_root / Path(relative_part)).resolve()
            source_kind = "safe_relative"
            if not _is_within(host_path, self.user_files_root):
                raise ValueError("path_escape_denied")
        else:
            candidate = Path(value).expanduser()
            if candidate.is_absolute():
                host_path = candidate.resolve()
                source_kind = "absolute"
            else:
                host_path = (self.root_dir / candidate).resolve()
                source_kind = "project_relative"

        if _is_within(host_path, self.user_files_root):
            scope = "user_files"
        elif _is_within(host_path, self.root_dir):
            scope = "project_repo"
        else:
            scope = "external_host"

        return ResolvedHostPath(
            raw_input=value,
            normalized_input=normalized,
            host_path=host_path,
            scope=scope,
            source_kind=source_kind,
            exists=host_path.exists(),
            is_file=host_path.is_file(),
            is_dir=host_path.is_dir(),
        )

    def authorize(
        self,
        *,
        capability_id: str,
        operation: str,
        raw_path: str | None,
        payload: dict[str, Any] | None = None,
        source: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        try:
            resolved = self.resolve(raw_path)
        except ValueError as error:
            code = str(error)
            message = {
                "missing_path": "缺少目标路径。",
                "path_escape_denied": "路径试图从 local/user_files 安全区逃逸，已拒绝。",
            }.get(code, f"路径无效：{code}")
            return {"state": "invalid", "code": code, "message": message}

        if resolved.scope == "user_files":
            return {"state": "allowed", "resolved": resolved}

        approved = self._find_request(capability_id, operation, resolved.host_path, status="approved")
        if approved:
            return {"state": "allowed", "resolved": resolved, "approvalRequest": approved}

        pending = self._find_request(capability_id, operation, resolved.host_path, status="pending")
        if pending:
            return {"state": "needs_approval", "resolved": resolved, "approvalRequest": pending}

        if self.requests is None:
            return {"state": "needs_approval", "resolved": resolved, "approvalRequest": None}

        request = self._create_request(capability_id, operation, resolved, payload or {}, source or {})
        return {"state": "needs_approval", "resolved": resolved, "approvalRequest": request}

    def _find_request(
        self,
        capability_id: str,
        operation: str,
        host_path: Path,
        *,
        status: str,
    ) -> dict[str, Any] | None:
        if self.requests is None:
            return None
        normalized_path = str(host_path)
        for item in self.requests.list(status):
            if not isinstance(item, dict):
                continue
            metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
            if item.get("kind") != "host_file_access":
                continue
            if item.get("capabilityId") != capability_id:
                continue
            if metadata.get("operation") != operation:
                continue
            if metadata.get("normalizedPath") != normalized_path:
                continue
            return item
        return None

    def _create_request(
        self,
        capability_id: str,
        operation: str,
        resolved: ResolvedHostPath,
        payload: dict[str, Any],
        source: dict[str, Any],
    ) -> dict[str, Any]:
        if self.requests is None:
            raise RuntimeError("Tool approval request repository is not configured.")
        return self.requests.create(
            {
                "kind": "host_file_access",
                "status": "pending",
                "capabilityId": capability_id,
                "title": f"{operation} {resolved.host_path.name or resolved.host_path}",
                "argsPreview": {"operation": operation, "path": str(resolved.host_path)},
                "payloadPreview": payload,
                "riskReason": f"host_path_outside_user_files:{resolved.scope}",
                "pathSummary": str(resolved.host_path),
                "metadata": {
                    "operation": operation,
                    "scope": resolved.scope,
                    "normalizedPath": str(resolved.host_path),
                    "sourceKind": resolved.source_kind,
                    "source": source,
                },
            }
        )
