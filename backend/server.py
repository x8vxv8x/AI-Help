from __future__ import annotations

import uvicorn

from .app.main import app
from .shared import settings


def main() -> None:
    uvicorn.run("backend.app.main:app", host=settings.host, port=settings.port, reload=False, use_colors=False)


if __name__ == "__main__":
    main()
