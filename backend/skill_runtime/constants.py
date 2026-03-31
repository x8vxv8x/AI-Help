from __future__ import annotations

import sys

from ..shared import settings

SUPPORTED_RUNTIME_KINDS = {"python", "shell"}
SUPPORTED_SCENE_PROFILES = {settings.scene_default_profile, settings.scene_browser_profile}
SUPPORTED_REQUIRED_PRIMITIVES = {"host_file.bind_readonly", "artifact.write", "network.http_get"}
SUPPORTED_BINDING_PRIMITIVES = {"host_file.bind_readonly"}
SUPPORTED_NETWORK_METHODS = {"GET", "HEAD"}
UNSUPPORTED_DEPENDENCY_FILES = {
    "requirements.txt",
    "pyproject.toml",
    "poetry.lock",
    "pdm.lock",
    "pipfile",
    "pipfile.lock",
    "setup.py",
    "setup.cfg",
}
STDLIB_MODULE_NAMES = set(getattr(sys, "stdlib_module_names", set()))
RUNTIME_DATA_EXPORT_NAMES = {"fixtures", "seed", "seeds"}
