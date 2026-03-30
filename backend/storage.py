from __future__ import annotations

import random
import string
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import DEFAULT_INTEL_EVENTS, INTEL_DIR, RUNS_DIR, TASKS_DIR
from .utils import ensure_dir, read_json, safe_slug, write_json


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def make_id(prefix: str, label: str = "") -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    entropy = "".join(random.choices(string.ascii_lowercase + string.digits, k=6))
    return f"{prefix}_{stamp}_{safe_slug(label)}_{entropy}"


class FileStorage:
    def __init__(self, tasks_dir: Path = TASKS_DIR, runs_dir: Path = RUNS_DIR, intel_dir: Path = INTEL_DIR) -> None:
        self.tasks_dir = tasks_dir
        self.runs_dir = runs_dir
        self.intel_dir = intel_dir
        self._lock = threading.RLock()

    def init(self) -> None:
        ensure_dir(self.tasks_dir)
        ensure_dir(self.runs_dir)
        ensure_dir(self.intel_dir)
        if not any(self.intel_dir.glob("*.json")):
            for payload in DEFAULT_INTEL_EVENTS:
                self.create_intel_event(payload)

    def task_path(self, task_id: str) -> Path:
        return self.tasks_dir / f"{task_id}.json"

    def run_path(self, run_id: str) -> Path:
        return self.runs_dir / f"{run_id}.json"

    def intel_path(self, intel_id: str) -> Path:
        return self.intel_dir / f"{intel_id}.json"

    def create_task(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            now = now_iso()
            task = {
                "id": make_id("task", payload["title"]),
                "title": payload["title"],
                "goal": payload["goal"],
                "category": payload.get("category", "general"),
                "riskLevel": payload.get("riskLevel", "low"),
                "preferredProvider": payload.get("preferredProvider", "deepseek"),
                "notes": payload.get("notes", ""),
                "status": "queued",
                "createdAt": now,
                "updatedAt": now,
            }
            write_json(self.task_path(task["id"]), task)
            return task

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        with self._lock:
            return read_json(self.task_path(task_id), None)

    def update_task(self, task_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            task = read_json(self.task_path(task_id), None)
            if not task:
                raise KeyError(f"Task not found: {task_id}")
            task.update(patch)
            task["updatedAt"] = now_iso()
            write_json(self.task_path(task_id), task)
            return task

    def list_tasks(self) -> list[dict[str, Any]]:
        return self._list_records(self.tasks_dir)

    def create_intel_event(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            now = now_iso()
            intel = {
                "id": make_id("intel", payload["title"]),
                "title": payload["title"],
                "summary": payload["summary"],
                "source": payload.get("source", "未知来源"),
                "category": payload.get("category", "未分类"),
                "relevance": payload.get("relevance", "中"),
                "status": payload.get("status", "new"),
                "createdAt": now,
                "updatedAt": now,
            }
            write_json(self.intel_path(intel["id"]), intel)
            return intel

    def get_intel_event(self, intel_id: str) -> dict[str, Any] | None:
        with self._lock:
            return read_json(self.intel_path(intel_id), None)

    def update_intel_event(self, intel_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            intel = read_json(self.intel_path(intel_id), None)
            if not intel:
                raise KeyError(f"Intel event not found: {intel_id}")
            intel.update(patch)
            intel["updatedAt"] = now_iso()
            write_json(self.intel_path(intel_id), intel)
            return intel

    def list_intel_events(self) -> list[dict[str, Any]]:
        return self._list_records(self.intel_dir)

    def create_run(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            now = now_iso()
            run = {
                "id": make_id("run", payload["taskId"]),
                "taskId": payload["taskId"],
                "providerId": payload["providerId"],
                "profileId": payload["profileId"],
                "status": "running",
                "decision": None,
                "workspacePath": None,
                "startedAt": now,
                "updatedAt": now,
                "stages": [],
                "artifacts": [],
                "logs": [],
            }
            write_json(self.run_path(run["id"]), run)
            return run

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            return read_json(self.run_path(run_id), None)

    def update_run(self, run_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            run = read_json(self.run_path(run_id), None)
            if not run:
                raise KeyError(f"Run not found: {run_id}")
            run.update(patch)
            run["updatedAt"] = now_iso()
            write_json(self.run_path(run_id), run)
            return run

    def append_run_stage(self, run_id: str, stage: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            run = read_json(self.run_path(run_id), None)
            if not run:
                raise KeyError(f"Run not found: {run_id}")
            run["stages"].append(stage)
            run["updatedAt"] = now_iso()
            write_json(self.run_path(run_id), run)
            return run

    def append_run_log(self, run_id: str, log_entry: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            run = read_json(self.run_path(run_id), None)
            if not run:
                raise KeyError(f"Run not found: {run_id}")
            run["logs"].append(log_entry)
            run["updatedAt"] = now_iso()
            write_json(self.run_path(run_id), run)
            return run

    def add_run_artifact(self, run_id: str, artifact: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            run = read_json(self.run_path(run_id), None)
            if not run:
                raise KeyError(f"Run not found: {run_id}")
            run["artifacts"].append(artifact)
            run["updatedAt"] = now_iso()
            write_json(self.run_path(run_id), run)
            return run

    def list_runs(self) -> list[dict[str, Any]]:
        return self._list_records(self.runs_dir)

    def _list_records(self, directory: Path) -> list[dict[str, Any]]:
        ensure_dir(directory)
        values = [read_json(path) for path in directory.glob("*.json")]
        return sorted(
            [value for value in values if value],
            key=lambda value: value.get("updatedAt", value.get("createdAt", "")),
            reverse=True,
        )
