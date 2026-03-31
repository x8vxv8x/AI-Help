from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from ..shared import make_id, now_iso


class IsolatedWorktreeManager:
    def __init__(self, base_dir: Path, project_root: Path, *, mode: str = "snapshot") -> None:
        self.base_dir = base_dir
        self.project_root = project_root
        self.mode = mode

    def init(self) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def create(self, label: str, *, include_paths: list[Path] | None = None) -> dict[str, Any]:
        worktree_id = make_id("worktree", label)
        target = self.base_dir / worktree_id
        target.mkdir(parents=True, exist_ok=True)
        copied: list[str] = []
        for source in include_paths or []:
            if not source.exists():
                continue
            destination = target / source.name
            if source.is_dir():
                shutil.copytree(source, destination, dirs_exist_ok=True)
            else:
                shutil.copy2(source, destination)
            copied.append(str(destination))
        return {
            "id": worktree_id,
            "mode": self.mode,
            "path": str(target),
            "copied": copied,
            "createdAt": now_iso(),
        }

