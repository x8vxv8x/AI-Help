from __future__ import annotations

import json
import queue
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from ....core.control_protocol import ensure_run_event
from ...runtime import ServiceContainer
from ..schemas import RunCreateRequest
from .common import container_dep, management_dep


def build_run_router() -> APIRouter:
    router = APIRouter()

    @router.get("/runs", response_model=list[dict[str, Any]])
    def list_runs(management=Depends(management_dep)) -> list[dict[str, Any]]:
        return management.list_runs()

    @router.get("/runs/{run_id}", response_model=dict[str, Any])
    def get_run(run_id: str, management=Depends(management_dep)) -> dict[str, Any]:
        run = management.get_run_detail(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Run not found")
        return run

    @router.post("/runs", status_code=201, response_model=dict[str, Any])
    def create_run(payload: RunCreateRequest, management=Depends(management_dep)) -> dict[str, Any]:
        try:
            return management.execute_action(
                action_id="task.run",
                target_type="task",
                target_id=payload.taskId,
                payload={"providerId": payload.providerId, "profileId": payload.profileId},
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="Task not found") from None

    @router.get("/runs/{run_id}/events")
    def stream_run_events(
        run_id: str,
        container: ServiceContainer = Depends(container_dep),
        management=Depends(management_dep),
    ) -> StreamingResponse:
        def event_stream():
            subscriber = container.events.subscribe(run_id)
            detail = management.get_run_detail(run_id)
            run = detail.get("entity") if isinstance(detail, dict) else None
            if run:
                for log in run.get("logs", []):
                    yield f"data: {json.dumps(ensure_run_event(log, run_id), ensure_ascii=False)}\n\n"
                if run.get("state", {}).get("terminal"):
                    container.events.unsubscribe(run_id, subscriber)
                    return
            try:
                while True:
                    try:
                        message = subscriber.get(timeout=15)
                    except queue.Empty:
                        latest_detail = management.get_run_detail(run_id)
                        latest = latest_detail.get("entity") if isinstance(latest_detail, dict) else None
                        if latest and latest.get("state", {}).get("terminal"):
                            break
                        yield ": heartbeat\n\n"
                        continue
                    yield message
                    latest_detail = management.get_run_detail(run_id)
                    latest = latest_detail.get("entity") if isinstance(latest_detail, dict) else None
                    if latest and latest.get("state", {}).get("terminal"):
                        break
            finally:
                container.events.unsubscribe(run_id, subscriber)

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    return router
