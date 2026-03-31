from __future__ import annotations

from typing import Any

from .extension_protocol import build_skill_lifecycle
from ..shared import make_id, now_iso

RUN_TERMINAL_STATUSES = {"completed", "failed", "canceled"}


def build_run_state(run: dict[str, Any] | None) -> dict[str, Any]:
    value = dict(run or {})
    status = str(value.get("status") or "unknown")
    control = str(value.get("controlState") or ("canceled" if status == "canceled" else "active"))
    decision = value.get("decision")
    stages = value.get("stages") or []
    latest_stage = stages[-1]["name"] if stages else None
    terminal = status in RUN_TERMINAL_STATUSES
    active = not terminal and control in {"active", "paused"}
    if status == "failed":
        label = "failed"
    elif status == "canceled" or control == "canceled":
        label = "canceled"
    elif control == "paused":
        label = "paused"
    elif status == "running":
        label = "running"
    elif decision == "needs_human_review":
        label = "waiting_review"
    elif decision == "adopted":
        label = "adopted"
    elif decision == "archive":
        label = "archived"
    else:
        label = status
    return {
        "entityType": "run",
        "status": status,
        "control": control,
        "decision": decision,
        "label": label,
        "active": active,
        "terminal": terminal,
        "latestStage": latest_stage,
        "stageCount": len(stages),
    }


def with_run_state(run: dict[str, Any], *, task_title: str | None = None) -> dict[str, Any]:
    result = dict(run)
    result["state"] = build_run_state(run)
    if task_title is not None:
        result["taskTitle"] = task_title
    return result


def build_task_state(
    task: dict[str, Any] | None,
    *,
    runs: list[dict[str, Any]] | None = None,
    approvals: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    value = dict(task or {})
    status = str(value.get("status") or "unknown")
    task_id = value.get("id")
    linked_runs = [run for run in (runs or []) if run.get("taskId") == task_id]
    linked_approvals = [approval for approval in (approvals or []) if approval.get("taskId") == task_id]
    active_run = next((run for run in linked_runs if build_run_state(run)["active"]), None)
    pending_approval = next((approval for approval in linked_approvals if approval.get("status") == "pending"), None)
    return {
        "entityType": "task",
        "status": status,
        "label": status,
        "activeRunId": active_run.get("id") if active_run else None,
        "pendingApprovalId": pending_approval.get("id") if pending_approval else None,
        "hasActiveRun": active_run is not None,
        "hasPendingApproval": pending_approval is not None,
        "runnable": status not in {"archived", "adopted"} and active_run is None and pending_approval is None,
    }


def with_task_state(
    task: dict[str, Any],
    *,
    runs: list[dict[str, Any]] | None = None,
    approvals: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    result = dict(task)
    result["state"] = build_task_state(task, runs=runs, approvals=approvals)
    return result


def build_approval_state(approval: dict[str, Any] | None) -> dict[str, Any]:
    value = dict(approval or {})
    status = str(value.get("status") or "unknown")
    pending = status == "pending"
    return {
        "entityType": "approval",
        "status": status,
        "label": status,
        "pending": pending,
        "handled": not pending,
        "outcome": None if pending else status,
    }


def with_approval_state(approval: dict[str, Any]) -> dict[str, Any]:
    result = dict(approval)
    result["state"] = build_approval_state(approval)
    return result


def build_session_state(session: dict[str, Any] | None) -> dict[str, Any]:
    value = dict(session or {})
    metadata = value.get("metadata") or {}
    messages = value.get("messages") or []
    missing_skills = list(metadata.get("lastMissingSkills") or [])
    planning = metadata.get("planningMode") if isinstance(metadata.get("planningMode"), dict) else None
    return {
        "entityType": "session",
        "lastIntent": metadata.get("lastIntent"),
        "lastHandledBy": metadata.get("lastHandledBy"),
        "lastSkill": metadata.get("lastSkill"),
        "messageCount": len(messages),
        "hasMissingSkills": bool(missing_skills),
        "missingSkills": missing_skills,
        "planningActive": bool(planning and planning.get("active")),
        "planningGoal": planning.get("goal") if planning else None,
    }


def with_session_state(session: dict[str, Any]) -> dict[str, Any]:
    result = dict(session)
    result["state"] = build_session_state(session)
    return result


def build_intel_state(intel: dict[str, Any] | None) -> dict[str, Any]:
    value = dict(intel or {})
    status = str(value.get("status") or "unknown")
    return {
        "entityType": "intel",
        "status": status,
        "label": status,
        "promoted": status == "promoted",
        "linkedTaskId": value.get("linkedTaskId"),
    }


def with_intel_state(intel: dict[str, Any]) -> dict[str, Any]:
    result = dict(intel)
    result["state"] = build_intel_state(intel)
    return result


def build_skill_state(skill: dict[str, Any] | None) -> dict[str, Any]:
    value = dict(skill or {})
    lifecycle = build_skill_lifecycle(value, default_status=str(value.get("status") or "validated"))
    status = lifecycle["status"]
    return {
        "entityType": "skill",
        "status": status,
        "label": lifecycle.get("phase") or status,
        "published": lifecycle.get("published", False),
        "validated": lifecycle.get("validated", False),
        "sceneVisible": lifecycle.get("sceneVisible", False),
        "managementVisible": lifecycle.get("managementVisible", True),
        "sourceKind": value.get("sourceKind"),
    }


def with_skill_state(skill: dict[str, Any]) -> dict[str, Any]:
    result = dict(skill)
    result["state"] = build_skill_state(skill)
    return result


def build_provider_state(provider: dict[str, Any] | None) -> dict[str, Any]:
    value = dict(provider or {})
    configured = bool(value.get("configured"))
    test_status = value.get("lastTestStatus")
    return {
        "entityType": "provider",
        "configured": configured,
        "healthy": test_status == "success",
        "label": "ready" if configured and test_status == "success" else ("configured" if configured else "not_configured"),
    }


def with_provider_state(provider: dict[str, Any]) -> dict[str, Any]:
    result = dict(provider)
    result["state"] = build_provider_state(provider)
    return result


def build_control_event(
    *,
    stream: str,
    event_type: str,
    entity_type: str,
    entity_id: str,
    message: str = "",
    payload: dict[str, Any] | None = None,
    state: dict[str, Any] | None = None,
    final: bool = False,
) -> dict[str, Any]:
    event = {
        "eventId": make_id("event", entity_id or event_type),
        "stream": stream,
        "type": event_type,
        "timestamp": now_iso(),
        "entity": {"type": entity_type, "id": entity_id},
        "message": message,
        "payload": payload or {},
        "final": final,
    }
    if state is not None:
        event["state"] = state
    return event


def ensure_run_event(entry: dict[str, Any], run_id: str) -> dict[str, Any]:
    if entry.get("stream") and entry.get("entity"):
        return dict(entry)
    payload = dict(entry.get("payload") or {})
    stage = entry.get("stage")
    if stage is not None and "stage" not in payload:
        payload["stage"] = stage
    return {
        "eventId": str(entry.get("id") or make_id("event", run_id)),
        "stream": "run",
        "type": str(entry.get("type") or "run.log"),
        "timestamp": str(entry.get("timestamp") or entry.get("createdAt") or now_iso()),
        "entity": {"type": "run", "id": run_id},
        "message": str(entry.get("message") or ""),
        "payload": payload,
        "final": bool(entry.get("final")),
    }


def build_memory_event_view(event: dict[str, Any]) -> dict[str, Any]:
    payload = dict(event.get("payload") or {})
    return {
        "eventId": str(event.get("id") or make_id("event", event.get("sessionId") or "memory")),
        "stream": "memory",
        "type": f'memory.{event.get("type") or "unknown"}',
        "timestamp": str(event.get("createdAt") or now_iso()),
        "entity": {"type": "session", "id": str(event.get("sessionId") or "")},
        "message": str(event.get("type") or "memory"),
        "payload": payload,
        "final": False,
    }


def build_action_result(
    *,
    action: str,
    entity_type: str,
    entity_id: str | None,
    message: str,
    entity: dict[str, Any] | None = None,
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    result = {
        "ok": True,
        "action": action,
        "target": {"type": entity_type, "id": entity_id},
        "message": message,
        "entity": entity,
        "data": data or {},
    }
    if entity and isinstance(entity, dict) and isinstance(entity.get("state"), dict):
        result["state"] = entity["state"]
    return result


def build_detail_view(
    *,
    entity_type: str,
    entity_id: str,
    entity: dict[str, Any],
    related: dict[str, Any] | None = None,
    events: list[dict[str, Any]] | None = None,
    available_actions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    result = {
        "ok": True,
        "entityType": entity_type,
        "entityId": entity_id,
        "entity": entity,
        "related": related or {},
        "events": events or [],
        "availableActions": available_actions or [],
    }
    if isinstance(entity.get("state"), dict):
        result["state"] = entity["state"]
    return result


def build_action_descriptor(
    *,
    action_id: str,
    label: str,
    description: str,
    target_type: str,
    target_id: str | None,
    execution_mode: str,
    risk_level: str = "low",
    available: bool = True,
    reason: str | None = None,
    requires_confirmation: bool = False,
    confirmation_text: str | None = None,
    input_schema: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "actionId": action_id,
        "label": label,
        "description": description,
        "targetType": target_type,
        "targetId": target_id,
        "executionMode": execution_mode,
        "riskLevel": risk_level,
        "available": available,
        "reason": reason,
        "requiresConfirmation": requires_confirmation,
        "confirmationText": confirmation_text,
        "inputSchema": input_schema or {"type": "object", "properties": {}},
        "metadata": metadata or {},
    }


def build_action_audit_event(audit: dict[str, Any]) -> dict[str, Any]:
    status = str(audit.get("status") or "unknown")
    payload = {
        "actionId": audit.get("actionId"),
        "targetType": audit.get("targetType"),
        "targetId": audit.get("targetId"),
        "executionMode": audit.get("executionMode"),
        "bridgeRequest": audit.get("bridgeRequest"),
        "bridgeResult": audit.get("bridgeResult"),
        "error": audit.get("error"),
    }
    return {
        "eventId": str(audit.get("id") or make_id("event", audit.get("actionId") or "audit")),
        "stream": "action_audit",
        "type": f"action.{status}",
        "timestamp": str(audit.get("updatedAt") or audit.get("createdAt") or now_iso()),
        "entity": {"type": str(audit.get("targetType") or "action"), "id": str(audit.get("targetId") or audit.get("id") or "")},
        "message": str(audit.get("actionId") or "action"),
        "payload": payload,
        "final": status in {"succeeded", "failed", "bridge_completed", "bridge_failed"},
        "state": {"entityType": "action_audit", "status": status, "label": status},
    }
