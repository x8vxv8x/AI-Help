from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ..schemas import IntelCreateRequest
from .common import management_dep


def build_intel_router() -> APIRouter:
    router = APIRouter()

    @router.get("/intel", response_model=list[dict[str, Any]])
    def list_intel(management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_intel()

    @router.get("/intel/{intel_id}", response_model=dict[str, Any])
    def get_intel(intel_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        intel = management.get_intel(intel_id)
        if not intel:
            raise HTTPException(status_code=404, detail="Intel event not found")
        return intel

    @router.post("/intel", status_code=201, response_model=dict[str, Any])
    def create_intel(payload: IntelCreateRequest, management=Depends(management_dep)) -> dict[str, Any]:
        return management.create_intel(payload.model_dump(exclude_none=True))

    return router
