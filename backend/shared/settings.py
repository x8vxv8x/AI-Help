from __future__ import annotations

from functools import lru_cache

from ..config import RuntimeConfig, get_runtime_config


@lru_cache(maxsize=1)
def get_settings() -> RuntimeConfig:
    return get_runtime_config()


settings = get_settings()

AppSettings = RuntimeConfig
