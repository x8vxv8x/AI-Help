from __future__ import annotations

import json
import os
import re
import time
import threading
from pathlib import Path
from typing import Any


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def read_json(path: Path, fallback: Any = None) -> Any:
    if not path.exists():
        return fallback
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    ensure_dir(path.parent)
    temp_path = path.with_suffix(path.suffix + f".{threading.get_ident()}.tmp")
    temp_path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    last_error: PermissionError | None = None
    for _ in range(8):
        try:
            os.replace(temp_path, path)
            return
        except PermissionError as error:
            last_error = error
            time.sleep(0.02)
    if temp_path.exists():
        temp_path.unlink(missing_ok=True)
    if last_error:
        raise last_error


def safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")
    return (slug[:40] or "item")
