from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from ..shared import settings
from .runtime import init_runtime


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_runtime()
    yield


def create_app() -> FastAPI:
    application = FastAPI(title="AI-Help", version="0.2.0", lifespan=lifespan)
    application.state.chat_allow_public = settings.chat_allow_public
    from .api.routes import router

    application.include_router(router)

    @application.get("/chat", include_in_schema=False)
    async def chat_entry() -> FileResponse:
        return FileResponse(Path(settings.public_dir) / "chat.html")

    @application.get("/chat/", include_in_schema=False)
    async def chat_entry_slash() -> FileResponse:
        return FileResponse(Path(settings.public_dir) / "chat.html")

    application.mount("/", StaticFiles(directory=settings.public_dir, html=True), name="public")
    return application


app = create_app()
