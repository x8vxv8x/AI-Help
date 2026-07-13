from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ddgs import DDGS

from ..utils import write_json


class HandlerBase:
    def __init__(self, owner: Any) -> None:
        self.owner = owner

    def run_json_tool(
        self,
        profile_id: str,
        tool_id: str,
        source_code: str,
        payload: dict[str, Any],
        *,
        timeout: int,
        workspace_path: Path | None = None,
    ) -> dict[str, Any]:
        workspace = workspace_path or self.owner.execution.create_tool_workspace(tool_id)
        runner_path = workspace / "tool_runner.py"
        payload_path = workspace / "tool_payload.json"
        runner_path.write_text(source_code, encoding="utf-8")
        write_json(payload_path, payload)
        completed = self.owner.execution.run_command(workspace, ["python", "tool_runner.py", "tool_payload.json"], timeout=timeout, profile_id=profile_id)
        if not completed["ok"]:
            error_text = completed["stderr"] or completed["stdout"] or f"{tool_id} failed."
            return {"ok": False, "error": error_text, "reply_text": error_text}
        stdout = str(completed.get("stdout") or "").strip()
        try:
            result = json.loads(stdout)
        except json.JSONDecodeError:
            return {
                "ok": False,
                "error": f"{tool_id} did not return valid JSON.",
                "rawOutput": stdout,
                "reply_text": f"{tool_id} 返回了不可解析的结果。",
            }
        if "ok" not in result:
            result["ok"] = True
        return result

    def new_ddgs(self, timeout_seconds: int) -> DDGS:
        return DDGS(timeout=timeout_seconds, verify=False)

    def truncate_text_by_bytes(self, text: str, max_bytes: int) -> str:
        encoded = text.encode("utf-8", errors="replace")
        if len(encoded) <= max_bytes:
            return text
        truncated = encoded[:max_bytes].decode("utf-8", errors="ignore").rstrip()
        return truncated + "\n...[truncated by AI-Help]"
