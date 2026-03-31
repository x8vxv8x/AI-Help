from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ..schemas import ActionExecuteRequest, HostBridgeCompletionRequest
from .common import management_dep


def build_control_router() -> APIRouter:
    router = APIRouter()

    @router.get("/actions", response_model=list[dict[str, Any]])
    def list_actions(
        targetType: str | None = None,
        targetId: str | None = None,
        management=Depends(management_dep),
    ) -> list[dict[str, Any]]:
        return management.list_actions(targetType, targetId)

    @router.post("/actions/execute", response_model=dict[str, Any])
    def execute_action(payload: ActionExecuteRequest, management=Depends(management_dep)) -> dict[str, Any]:
        try:
            return management.execute_action(
                action_id=payload.actionId,
                target_type=payload.targetType,
                target_id=payload.targetId,
                payload=payload.payload,
            )
        except KeyError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @router.get("/host-bridge/pending", response_model=list[dict[str, Any]])
    def list_pending_host_bridge_requests(management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_pending_host_bridge_requests()

    @router.post("/host-bridge/complete", response_model=dict[str, Any])
    def complete_host_bridge_action(
        payload: HostBridgeCompletionRequest,
        management=Depends(management_dep),
    ) -> dict[str, Any]:
        try:
            return management.complete_host_bridge_action(
                audit_id=payload.auditId,
                ok=payload.ok,
                summary=payload.summary,
                payload=payload.payload,
            )
        except KeyError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error

    return router
