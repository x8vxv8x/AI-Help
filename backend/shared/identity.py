from __future__ import annotations

import random
import string
from datetime import datetime, timezone

from ..utils import safe_slug


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def make_id(prefix: str, label: str = "") -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    entropy = "".join(random.choices(string.ascii_lowercase + string.digits, k=6))
    return f"{prefix}_{stamp}_{safe_slug(label)}_{entropy}"
