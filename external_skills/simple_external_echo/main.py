from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> None:
    payload = {}
    if len(sys.argv) > 1:
        payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps({"ok": True, "echo": payload}, ensure_ascii=False))


if __name__ == "__main__":
    main()
