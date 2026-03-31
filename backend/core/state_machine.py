from __future__ import annotations

from typing import Any


TASK_TRANSITIONS = {
    "queued": {"running", "archived", "failed"},
    "running": {"ready_for_review", "completed", "failed", "archived"},
    "ready_for_review": {"adopted", "archived"},
    "completed": {"archived"},
    "adopted": set(),
    "archived": set(),
    "failed": {"queued", "archived"},
}

RUN_STATUS_TRANSITIONS = {
    "running": {"completed", "failed", "canceled"},
    "completed": set(),
    "failed": set(),
    "canceled": set(),
}

APPROVAL_TRANSITIONS = {
    "pending": {"approved", "rejected"},
    "approved": set(),
    "rejected": set(),
}

RUN_CONTROL_TRANSITIONS = {
    "active": {"paused", "canceled"},
    "paused": {"active", "canceled"},
    "canceled": set(),
}


def apply_status_transition(
    value: dict[str, Any],
    *,
    field: str,
    next_status: str,
    transitions: dict[str, set[str]],
    default_status: str,
) -> dict[str, Any]:
    current = str(value.get(field) or default_status)
    if current != next_status and next_status not in transitions.get(current, set()):
        raise ValueError(f"invalid_{field}_transition:{current}->{next_status}")
    return {**value, field: next_status}


def apply_task_status(task: dict[str, Any], next_status: str) -> dict[str, Any]:
    return apply_status_transition(task, field="status", next_status=next_status, transitions=TASK_TRANSITIONS, default_status="queued")


def apply_run_status(run: dict[str, Any], next_status: str) -> dict[str, Any]:
    return apply_status_transition(run, field="status", next_status=next_status, transitions=RUN_STATUS_TRANSITIONS, default_status="running")


def apply_run_control(run: dict[str, Any], next_control: str) -> dict[str, Any]:
    return apply_status_transition(run, field="controlState", next_status=next_control, transitions=RUN_CONTROL_TRANSITIONS, default_status="active")


def apply_approval_status(approval: dict[str, Any], next_status: str) -> dict[str, Any]:
    return apply_status_transition(approval, field="status", next_status=next_status, transitions=APPROVAL_TRANSITIONS, default_status="pending")
