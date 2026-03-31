from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from ..utils import ensure_dir, read_json, write_json


class JsonRepository:
    def __init__(self, directory: Path, lock: threading.RLock | None = None) -> None:
        self.directory = directory
        self._lock = lock or threading.RLock()

    def init(self) -> None:
        ensure_dir(self.directory)

    def path_for(self, record_id: str) -> Path:
        return self.directory / f"{record_id}.json"

    def read(self, record_id: str) -> dict[str, Any] | None:
        with self._lock:
            return read_json(self.path_for(record_id), None)

    def write(self, record_id: str, value: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            write_json(self.path_for(record_id), value)
            return value

    def delete(self, record_id: str) -> bool:
        with self._lock:
            path = self.path_for(record_id)
            if not path.exists():
                return False
            path.unlink()
            return True

    def list_all(self) -> list[dict[str, Any]]:
        ensure_dir(self.directory)
        values = [read_json(path) for path in self.directory.glob("*.json")]
        return sorted(
            [value for value in values if value],
            key=lambda value: value.get("updatedAt", value.get("createdAt", "")),
            reverse=True,
        )
