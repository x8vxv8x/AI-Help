from __future__ import annotations

from pathlib import Path
from typing import Any

from .native import build_native_skill_directory


class SkillPackageBuilder:
    def __init__(self, *, metadata_loader: Any, permission_loader: Any, projector: Any) -> None:
        self.metadata_loader = metadata_loader
        self.permission_loader = permission_loader
        self.projector = projector

    def build_skill_package(self, skill_spec: dict[str, Any], workspace_path: Path) -> dict[str, Any]:
        return build_native_skill_directory(skill_spec, workspace_path)
