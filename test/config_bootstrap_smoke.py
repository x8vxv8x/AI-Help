from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.shared import settings


def main() -> None:
    expected = [
        settings.local_config_dir / "app.toml",
        settings.local_config_dir / "provider.toml",
        settings.local_config_dir / "execution.toml",
        settings.local_config_dir / "memory.toml",
        settings.local_config_dir / "skill.toml",
    ]
    for path in expected:
        assert path.exists(), f"missing local config: {path}"
    assert settings.provider_catalog
    assert settings.default_provider_catalog
    assert settings.public_dir.exists()
    print("Config bootstrap smoke test passed.")


if __name__ == "__main__":
    main()
