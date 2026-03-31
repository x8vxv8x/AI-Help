from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from .common import management_dep


def build_approval_router() -> APIRouter:
    router = APIRouter()

    @router.get("/approvals", response_model=list[dict[str, Any]])
    def list_approvals(status: str | None = None, management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_approvals(status)

    @router.get("/approvals/{approval_id}", response_model=dict[str, Any])
    def get_approval(approval_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        approval = management.get_approval(approval_id)
        if not approval:
            raise HTTPException(status_code=404, detail="Approval not found")
        return approval

    @router.get("/generated-skills", response_model=list[dict[str, Any]])
    def list_generated_skills(management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_generated_skills()

    @router.get("/generated-skills/{skill_id}", response_model=dict[str, Any])
    def get_generated_skill(skill_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        skill = management.get_generated_skill(skill_id)
        if not skill:
            raise HTTPException(status_code=404, detail="Generated skill not found")
        return skill

    @router.get("/published-skills", response_model=list[dict[str, Any]])
    def list_published_skills(management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_published_skills()

    @router.get("/published-skills/{skill_id}", response_model=dict[str, Any])
    def get_published_skill(skill_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        skill = management.get_published_skill(skill_id)
        if not skill:
            raise HTTPException(status_code=404, detail="Published skill not found")
        return skill

    @router.get("/external-skills", response_model=list[dict[str, Any]])
    def list_external_skills(management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_external_skills()

    @router.get("/external-skills/{skill_id}", response_model=dict[str, Any])
    def get_external_skill(skill_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        skill = management.get_external_skill(skill_id)
        if not skill:
            raise HTTPException(status_code=404, detail="External skill not found")
        return skill

    @router.get("/tool-approval-requests", response_model=list[dict[str, Any]])
    def list_tool_approval_requests(status: str | None = None, management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_tool_approval_requests(status)

    @router.get("/tool-approval-requests/{request_id}", response_model=dict[str, Any])
    def get_tool_approval_request(request_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        request = management.get_tool_approval_request(request_id)
        if not request:
            raise HTTPException(status_code=404, detail="Tool approval request not found")
        return request

    @router.post("/tool-approval-requests/{request_id}/approve", response_model=dict[str, Any])
    def approve_tool_approval_request(request_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        try:
            return management.approve_tool_approval_request(request_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="Tool approval request not found") from None
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @router.post("/tool-approval-requests/{request_id}/reject", response_model=dict[str, Any])
    def reject_tool_approval_request(request_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        try:
            return management.reject_tool_approval_request(request_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="Tool approval request not found") from None
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    return router
