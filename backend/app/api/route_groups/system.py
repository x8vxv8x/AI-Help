from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ..schemas import DashboardResponse, HealthResponse, MemoryTraceRequest
from .common import management_dep


def build_system_router() -> APIRouter:
    router = APIRouter()

    @router.get("/health", response_model=HealthResponse)
    def health(management=Depends(management_dep)) -> HealthResponse:
        health_payload = management.service_health()
        return {"ok": bool(health_payload.get("ok"))}

    @router.get("/service-health", response_model=dict[str, Any])
    def service_health(management=Depends(management_dep)) -> dict[str, Any]:
        return management.service_health()

    @router.get("/services", response_model=list[dict[str, Any]])
    def list_services(management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_services()

    @router.get("/services/{service_id}", response_model=dict[str, Any])
    def get_service(service_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        service = management.get_service(service_id)
        if not service:
            raise HTTPException(status_code=404, detail="Service not found")
        return service

    @router.get("/runtime-config", response_model=dict[str, Any])
    def runtime_config(management=Depends(management_dep)) -> dict[str, Any]:
        return management.runtime_config()

    @router.get("/runtime-maintenance", response_model=dict[str, Any])
    def runtime_maintenance(management=Depends(management_dep)) -> dict[str, Any]:
        return management.runtime_maintenance()

    @router.get("/provider-catalog", response_model=dict[str, Any])
    def provider_catalog(management=Depends(management_dep)) -> dict[str, Any]:
        return management.provider_catalog()

    @router.get("/model-selection", response_model=dict[str, Any])
    def model_selection(management=Depends(management_dep)) -> dict[str, Any]:
        return management.model_selection()

    @router.get("/dashboard", response_model=DashboardResponse)
    def dashboard(management=Depends(management_dep)) -> DashboardResponse:
        return management.dashboard_snapshot()

    @router.get("/sessions", response_model=list[dict[str, Any]])
    def list_sessions(management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_sessions()

    @router.get("/sessions/{session_id}", response_model=dict[str, Any])
    def get_session(session_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        session = management.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        return session

    @router.get("/memory/status", response_model=dict[str, Any])
    def memory_status(management=Depends(management_dep)) -> dict[str, Any]:
        return management.memory_status()

    @router.get("/memory/events", response_model=list[dict[str, Any]])
    def memory_events(limit: int = 50, management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.recent_memory_events(limit)

    @router.get("/events", response_model=list[dict[str, Any]])
    def recent_events(limit: int = 50, management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.recent_events(limit)

    @router.get("/action-audits", response_model=list[dict[str, Any]])
    def list_action_audits(limit: int = 50, management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_action_audits(limit)

    @router.get("/action-audits/{audit_id}", response_model=dict[str, Any])
    def get_action_audit(audit_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        audit = management.get_action_audit(audit_id)
        if not audit:
            raise HTTPException(status_code=404, detail="Action audit not found")
        return audit

    @router.get("/task-graphs", response_model=list[dict[str, Any]])
    def list_task_graphs(limit: int = 50, management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_task_graphs(limit)

    @router.get("/task-graphs/{graph_id}", response_model=dict[str, Any])
    def get_task_graph(graph_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        graph = management.get_task_graph(graph_id)
        if not graph:
            raise HTTPException(status_code=404, detail="Task graph not found")
        return graph

    @router.get("/proposals", response_model=list[dict[str, Any]])
    def list_proposals(limit: int = 50, management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_proposals(limit)

    @router.get("/proposals/{proposal_id}", response_model=dict[str, Any])
    def get_proposal(proposal_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        proposal = management.get_proposal(proposal_id)
        if not proposal:
            raise HTTPException(status_code=404, detail="Proposal not found")
        return proposal

    @router.get("/subagents", response_model=list[dict[str, Any]])
    def list_subagents(limit: int = 100, management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_subagent_runs(limit)

    @router.get("/subagents/{subagent_id}", response_model=dict[str, Any])
    def get_subagent(subagent_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        subagent = management.get_subagent_run(subagent_id)
        if not subagent:
            raise HTTPException(status_code=404, detail="Sub-agent run not found")
        return subagent

    @router.post("/memory/trace", response_model=dict[str, Any])
    def memory_trace(payload: MemoryTraceRequest, management=Depends(management_dep)) -> dict[str, Any]:
        return management.trace_memory(
            query=payload.query,
            session_id=payload.sessionId,
            external_id=payload.externalId,
            limit=payload.limit,
        )

    @router.get("/providers", response_model=list[dict[str, Any]])
    def list_providers(management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_providers()

    @router.get("/providers/{provider_id}/models", response_model=dict[str, Any])
    def list_provider_models(provider_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        try:
            return management.list_provider_models(provider_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="Provider not found") from None

    @router.get("/providers/{provider_id}", response_model=dict[str, Any])
    def get_provider(provider_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        provider = management.get_provider(provider_id)
        if not provider:
            raise HTTPException(status_code=404, detail="Provider not found")
        return provider

    @router.get("/profiles", response_model=list[dict[str, Any]])
    def list_profiles(management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_profiles()

    @router.get("/sandbox", response_model=dict[str, Any])
    def sandbox_status(management=Depends(management_dep)) -> dict[str, Any]:
        return management.sandbox_status()

    @router.get("/capabilities", response_model=list[dict[str, Any]])
    def list_capabilities(management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_capabilities()

    @router.get("/tool-contracts", response_model=list[dict[str, Any]])
    def list_tool_contracts(management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_tool_contracts()

    return router
