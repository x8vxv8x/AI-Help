from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .capabilities import CapabilityRequest
from .execution_handler_base import HandlerBase
from .host_file_access import HostFileAccessService


_TEXT_ENCODINGS = ("utf-8", "utf-8-sig", "gb18030", "cp936")


class HostCapabilityHandlers(HandlerBase):
    def __init__(self, owner: Any) -> None:
        super().__init__(owner)
        self.access = HostFileAccessService(
            root_dir=self.owner.permissions.root_dir,
            local_dir=self.owner.permissions.root_dir / "local",
            requests=getattr(self.owner.repositories, "tool_approval_requests", None),
        )

    def file_read_text(self, request: CapabilityRequest, decision: Any) -> dict[str, Any]:
        raw_path = str(request.payload.get("path") or request.payload.get("filePath") or "").strip()
        if not raw_path:
            return {"ok": False, "error": "missing_path", "reply_text": "读取本地文件需要提供路径。默认安全区是 local/user_files/。"}
        access = self.access.authorize(
            capability_id="file_read_text",
            operation="read_text",
            raw_path=raw_path,
            payload=dict(request.payload),
            source={"actor": request.actor, "sessionId": (request.context or {}).get("session_id")},
        )
        blocked = self._blocked_result(access, "读取该路径")
        if blocked:
            return blocked
        source_path = access["resolved"].host_path
        if not source_path.exists() or not source_path.is_file():
            return {"ok": False, "error": "path_not_found", "reply_text": f"本地文件不存在：{source_path}"}
        content = None
        encoding_used = None
        for encoding in _TEXT_ENCODINGS:
            try:
                content = source_path.read_text(encoding=encoding)
                encoding_used = encoding
                break
            except UnicodeDecodeError:
                continue
        if content is None:
            return {"ok": False, "error": "decode_error", "reply_text": "文件不是可读取的文本文件。"}
        if len(content) > 20000:
            content = content[:20000] + "\n...[truncated by AI-Help]"
        preview = content if len(content) <= 1200 else content[:1200] + "\n...[truncated by AI-Help]"
        result = {
            "ok": True,
            "path": str(source_path),
            "encoding": encoding_used,
            "content": content,
            "reply_text": f"文件 {source_path} 的内容如下：\n{preview}",
        }
        if access.get("approvalRequest"):
            result["approvalRequestId"] = access["approvalRequest"]["id"]
        return result

    def file_write_text(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        raw_path = str(request.payload.get("path") or request.payload.get("filePath") or "").strip()
        if not raw_path:
            return {"ok": False, "error": "missing_path", "reply_text": "写入文件需要提供路径。默认安全区是 local/user_files/。"}
        access = self.access.authorize(
            capability_id="file_write_text",
            operation="write_text",
            raw_path=raw_path,
            payload=dict(request.payload),
            source={"actor": request.actor, "sessionId": (request.context or {}).get("session_id")},
        )
        blocked = self._blocked_result(access, "写入该路径")
        if blocked:
            return blocked
        target_path = access["resolved"].host_path
        content = request.payload.get("content")
        if content is None:
            return {"ok": False, "error": "missing_content", "reply_text": "写入文件需要提供 content。"}
        text = str(content)
        if len(text) > 200_000:
            return {"ok": False, "error": "content_too_large", "reply_text": "单次写入内容过大，当前上限为 200000 个字符。"}
        create_parents = bool(request.payload.get("createParents"))
        if not target_path.parent.exists():
            if create_parents:
                target_path.parent.mkdir(parents=True, exist_ok=True)
            else:
                return {"ok": False, "error": "parent_missing", "reply_text": f"目标目录不存在：{target_path.parent}"}
        encoding = str(request.payload.get("encoding") or "utf-8").strip() or "utf-8"
        append = bool(request.payload.get("append"))
        mode = "a" if append else "w"
        with target_path.open(mode, encoding=encoding, newline="") as handle:
            handle.write(text)
        bytes_written = len(text.encode(encoding, errors="replace"))
        action_text = "追加" if append else "写入"
        result = {
            "ok": True,
            "path": str(target_path),
            "encoding": encoding,
            "bytesWritten": bytes_written,
            "charactersWritten": len(text),
            "appended": append,
            "reply_text": f"已{action_text}文件 {target_path}，共 {len(text)} 个字符。",
        }
        if access.get("approvalRequest"):
            result["approvalRequestId"] = access["approvalRequest"]["id"]
        return result

    def directory_list(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        raw_path = str(request.payload.get("path") or request.payload.get("directoryPath") or "").strip()
        if not raw_path:
            return {"ok": False, "error": "missing_path", "reply_text": "列目录需要提供路径；若未指定，我只能默认查看 local/user_files/。"}
        access = self.access.authorize(
            capability_id="directory_list",
            operation="list_directory",
            raw_path=raw_path,
            payload=dict(request.payload),
            source={"actor": request.actor, "sessionId": (request.context or {}).get("session_id")},
        )
        blocked = self._blocked_result(access, "列出该目录")
        if blocked:
            return blocked
        directory = access["resolved"].host_path
        if not directory.exists():
            return {"ok": False, "error": "path_not_found", "reply_text": f"目录不存在：{directory}"}
        if not directory.is_dir():
            return {"ok": False, "error": "not_a_directory", "reply_text": f"目标不是目录：{directory}"}
        include_hidden = bool(request.payload.get("includeHidden"))
        recursive = bool(request.payload.get("recursive"))
        max_entries = max(1, min(200, int(request.payload.get("maxEntries") or 50)))
        iterator = directory.rglob("*") if recursive else directory.iterdir()
        entries: list[dict[str, Any]] = []
        for child in sorted(iterator, key=lambda item: item.as_posix().lower()):
            try:
                relative_path = child.relative_to(directory).as_posix()
            except ValueError:
                relative_path = child.name
            if not include_hidden and any(part.startswith(".") for part in Path(relative_path).parts):
                continue
            stat_result = child.stat()
            entries.append(
                {
                    "name": child.name,
                    "relativePath": relative_path,
                    "path": str(child),
                    "isDir": child.is_dir(),
                    "sizeBytes": stat_result.st_size if child.is_file() else 0,
                    "modifiedAt": datetime.fromtimestamp(stat_result.st_mtime, tz=timezone.utc).isoformat(),
                }
            )
            if len(entries) >= max_entries:
                break
        preview_lines = [f"已列出目录 {directory}，共返回 {len(entries)} 项。"]
        for item in entries[:10]:
            kind = "dir" if item["isDir"] else "file"
            preview_lines.append(f'- [{kind}] {item["relativePath"]}')
        result = {
            "ok": True,
            "path": str(directory),
            "recursive": recursive,
            "includeHidden": include_hidden,
            "entries": entries,
            "reply_text": "\n".join(preview_lines),
        }
        if access.get("approvalRequest"):
            result["approvalRequestId"] = access["approvalRequest"]["id"]
        return result

    def file_stat(self, request: CapabilityRequest, _: Any) -> dict[str, Any]:
        raw_path = str(request.payload.get("path") or request.payload.get("filePath") or "").strip()
        if not raw_path:
            return {"ok": False, "error": "missing_path", "reply_text": "读取文件信息需要提供路径。默认安全区是 local/user_files/。"}
        access = self.access.authorize(
            capability_id="file_stat",
            operation="stat_path",
            raw_path=raw_path,
            payload=dict(request.payload),
            source={"actor": request.actor, "sessionId": (request.context or {}).get("session_id")},
        )
        blocked = self._blocked_result(access, "读取该路径信息")
        if blocked:
            return blocked
        target = access["resolved"].host_path
        if not target.exists():
            return {"ok": False, "path": str(target), "exists": False, "error": "path_not_found", "reply_text": f"路径不存在：{target}"}
        stat_result = target.stat()
        kind = "directory" if target.is_dir() else "file"
        modified_at = datetime.fromtimestamp(stat_result.st_mtime, tz=timezone.utc).isoformat()
        created_at = datetime.fromtimestamp(stat_result.st_ctime, tz=timezone.utc).isoformat()
        size_bytes = stat_result.st_size if target.is_file() else 0
        result = {
            "ok": True,
            "path": str(target),
            "exists": True,
            "kind": kind,
            "sizeBytes": size_bytes,
            "modifiedAt": modified_at,
            "createdAt": created_at,
            "reply_text": f"路径 {target} 存在，类型为 {kind}，大小 {size_bytes} 字节，最近修改时间 {modified_at}。",
        }
        if access.get("approvalRequest"):
            result["approvalRequestId"] = access["approvalRequest"]["id"]
        return result

    def _blocked_result(self, access: dict[str, Any], action_text: str) -> dict[str, Any] | None:
        state = str(access.get("state") or "")
        if state == "allowed":
            return None
        if state == "invalid":
            return {
                "ok": False,
                "error": access.get("code") or "invalid_path",
                "reply_text": str(access.get("message") or "路径无效。"),
            }
        if state != "needs_approval":
            return {
                "ok": False,
                "error": state or "path_access_denied",
                "reply_text": f"{action_text}当前未被允许。",
            }
        request = access.get("approvalRequest") or {}
        resolved = access.get("resolved")
        path_summary = str(resolved.host_path) if resolved is not None else str(request.get("pathSummary") or "")
        request_id = request.get("id")
        if not request or request.get("status") == "pending":
            return {
                "ok": False,
                "state": "needs_approval",
                "error": {
                    "code": "host_file_approval_required",
                    "message": f"{action_text}需要主人先审核批准：{path_summary}",
                    "requestId": request_id,
                },
                "reply_text": f"{action_text}需要主人先审核批准：{path_summary}" + (f"。审批单号：{request_id}" if request_id else "。"),
            }
        return {
            "ok": False,
            "error": "path_access_denied",
            "reply_text": f"{action_text}当前未被允许：{path_summary}",
        }
