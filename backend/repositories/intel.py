from __future__ import annotations

from pathlib import Path
from typing import Any

from ..shared import make_id, now_iso
from .base import JsonRepository


class IntelRepository(JsonRepository):
    def __init__(self, directory: Path, lock=None) -> None:
        super().__init__(directory, lock)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = now_iso()
        intel = {
            "id": make_id("intel", payload["title"]),
            "title": payload["title"],
            "summary": payload["summary"],
            "source": payload.get("source", "未知来源"),
            "category": payload.get("category", "未分类"),
            "relevance": payload.get("relevance", "中"),
            "status": payload.get("status", "new"),
            "metadata": payload.get("metadata", {}),
            "createdAt": now,
            "updatedAt": now,
        }
        return self.write(intel["id"], intel)

    def get(self, intel_id: str) -> dict[str, Any] | None:
        return self.read(intel_id)

    def update(self, intel_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        intel = self.get(intel_id)
        if not intel:
            raise KeyError(f"Intel event not found: {intel_id}")
        intel.update(patch)
        intel["updatedAt"] = now_iso()
        return self.write(intel_id, intel)

    def list(self) -> list[dict[str, Any]]:
        return self.list_all()

    def cleanup(self, mode: str) -> dict[str, Any]:
        removed = 0
        for intel in self.list():
            should_remove = False
            if mode == "all":
                should_remove = True
            elif mode == "promoted":
                should_remove = intel.get("status") == "promoted"
            elif mode == "archived":
                should_remove = intel.get("status") == "archived"
            elif mode == "stale":
                should_remove = intel.get("status") in {"promoted", "archived"}
            if should_remove and self.delete(intel["id"]):
                removed += 1
        return {"ok": True, "mode": mode, "removed": removed}
