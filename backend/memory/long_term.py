from __future__ import annotations

from typing import Any


class NullLongTermMemoryBackend:
    def available(self) -> bool:
        return False

    def status(self) -> dict[str, Any]:
        return {
            "enabled": False,
            "ready": False,
            "backend": "disabled",
            "reason": "long_term_memory_disabled",
        }

    def recall(self, *, external_id: str, session_id: str, query: str, limit: int = 5) -> list[dict[str, Any]]:
        return []

    def write(self, *, external_id: str, session_id: str, item: dict[str, Any]) -> dict[str, Any]:
        return {
            "ok": False,
            "backend": "disabled",
            "reason": "long_term_memory_disabled",
            "item": item,
        }
