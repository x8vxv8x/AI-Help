from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ..schemas import TaskCreateRequest
from .common import management_dep


def build_task_router() -> APIRouter:
    router = APIRouter()

    @router.get("/tasks", response_model=list[dict[str, Any]])
    def list_tasks(management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_tasks()

    @router.get("/tasks/{task_id}", response_model=dict[str, Any])
    def get_task(task_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        task = management.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        return task

    @router.post("/tasks", status_code=201, response_model=dict[str, Any])
    def create_task(payload: TaskCreateRequest, management=Depends(management_dep)) -> dict[str, Any]:
        return management.create_task(payload.model_dump(exclude_none=True))

    return router
