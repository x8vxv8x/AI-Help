from __future__ import annotations

import re
from typing import Any

from ..core.control_protocol import (
    build_approval_state,
    build_control_event,
    build_run_state,
)
from ..core.state_machine import apply_approval_status, apply_run_control, apply_task_status
from ..core.extension_protocol import normalize_skill_package_record
from ..shared import now_iso
from ..shared import settings


def _loose_key(text: str) -> str:
    lowered = str(text or "").strip().lower()
    return re.sub(r"[`\s'\"“”‘’.,，。!?！？:：;；·…\-\[\](){}<>]+", "", lowered)


def _strip_bridge_prefix(text: str) -> str:
    cleaned = str(text or "").strip()
    match = re.match(r"^(?:/)?aihelp(?:\s+|$)(.*)$", cleaned, re.IGNORECASE | re.DOTALL)
    if match:
        return (match.group(1) or "").strip()
    return cleaned


class TaskService:
    def __init__(self, tasks: Any, runs: Any | None = None, approvals: Any | None = None) -> None:
        self.tasks = tasks
        self.runs = runs
        self.approvals = approvals

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.tasks.create(payload)

    def get(self, task_id: str) -> dict[str, Any] | None:
        return self.tasks.get(task_id)

    def list(self) -> list[dict[str, Any]]:
        return self.tasks.list()

    def update(self, task_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        return self.tasks.update(task_id, patch)

    def archive(self, task_id: str) -> dict[str, Any]:
        task = self.get(task_id)
        if not task:
            raise KeyError(f"Task not found: {task_id}")
        return self.update(task_id, apply_task_status(task, "archived"))

    def delete(self, task_id: str) -> None:
        task = self.get(task_id)
        if not task:
            raise KeyError(f"Task not found: {task_id}")
        if self.runs is not None:
            active_run = next(
                (
                    run
                    for run in self.runs.list()
                    if run.get("taskId") == task_id and run.get("status") not in {"completed", "failed", "canceled"}
                ),
                None,
            )
            if active_run:
                raise ValueError("Task has an active run and cannot be deleted")
        if self.approvals is not None:
            pending_approval = self.approvals.latest_for_task(task_id, "pending")
            if pending_approval:
                raise ValueError("Task has a pending approval and cannot be deleted")
        if not self.tasks.delete(task_id):
            raise KeyError(f"Task not found: {task_id}")

    def latest(self) -> dict[str, Any] | None:
        tasks = self.list()
        return tasks[0] if tasks else None

    def find_by_title(self, raw_title: str) -> dict[str, Any] | None:
        query = _loose_key(raw_title)
        if not query:
            return None
        exact_matches = [item for item in self.list() if _loose_key(str(item.get("title") or "")) == query]
        if exact_matches:
            return exact_matches[0]
        partial_matches = [item for item in self.list() if query in _loose_key(str(item.get("title") or ""))]
        return partial_matches[0] if partial_matches else None


class IntelService:
    def __init__(self, intel: Any, tasks: TaskService) -> None:
        self.intel = intel
        self.tasks = tasks

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.intel.create(payload)

    def get(self, intel_id: str) -> dict[str, Any] | None:
        return self.intel.get(intel_id)

    def list(self) -> list[dict[str, Any]]:
        return self.intel.list()

    def delete(self, intel_id: str) -> bool:
        return self.intel.delete(intel_id)

    def cleanup(self, mode: str) -> dict[str, Any]:
        return self.intel.cleanup(mode)

    def find_by_title(self, raw_title: str) -> dict[str, Any] | None:
        query = _loose_key(raw_title)
        if not query:
            return None
        exact_matches = [item for item in self.list() if _loose_key(str(item.get("title") or "")) == query]
        if exact_matches:
            return exact_matches[0]
        partial_matches = [item for item in self.list() if query in _loose_key(str(item.get("title") or ""))]
        return partial_matches[0] if partial_matches else None

    def promote(self, intel_id: str, provider_id: str | None, notes_prefix: str) -> dict[str, Any]:
        intel = self.get(intel_id)
        if not intel:
            raise KeyError(f"Intel event not found: {intel_id}")

        linked_task_id = intel.get("linkedTaskId")
        if linked_task_id:
            linked_task = self.tasks.get(linked_task_id)
            if linked_task:
                return linked_task

        task = self.tasks.create(
            {
                "title": intel["title"],
                "goal": intel["summary"],
                "category": intel.get("category", "general"),
                "taskType": "skill_build" if intel.get("category") == "missing_skill" else "analysis",
                "riskLevel": "low" if intel.get("relevance") == "高" else "medium",
                "preferredProvider": provider_id or "deepseek",
                "notes": f'{notes_prefix}，来源: {intel.get("source", "未知来源")}',
                "metadata": {
                    **intel.get("metadata", {}),
                    "sourceIntelId": intel["id"],
                },
            }
        )
        self.intel.update(intel_id, {"status": "promoted", "linkedTaskId": task["id"]})
        return task


class RunService:
    def __init__(self, runs: Any, orchestrator: Any, event_bus: Any | None = None) -> None:
        self.runs = runs
        self.orchestrator = orchestrator
        self.event_bus = event_bus

    def start(self, task_id: str, provider_id: str | None, profile_id: str | None) -> dict[str, Any]:
        return self.orchestrator.start_run(task_id, provider_id, profile_id)

    def get(self, run_id: str) -> dict[str, Any] | None:
        return self.runs.get(run_id)

    def list(self) -> list[dict[str, Any]]:
        return self.runs.list()

    def latest_task_run(self, task_id: str, status: str | None = None) -> dict[str, Any] | None:
        return self.runs.latest_for_task(task_id, status)

    def pause(self, run_id: str) -> dict[str, Any]:
        run = self.get(run_id)
        if not run:
            raise KeyError(f"Run not found: {run_id}")
        if run.get("status") in {"completed", "failed", "canceled"}:
            raise ValueError("Run is not active")
        updated = self.runs.update(run_id, apply_run_control(run, "paused"))
        self._publish_control_event(updated, "run.control_changed", "运行已暂停。")
        return updated

    def resume(self, run_id: str) -> dict[str, Any]:
        run = self.get(run_id)
        if not run:
            raise KeyError(f"Run not found: {run_id}")
        if run.get("status") in {"completed", "failed", "canceled"}:
            raise ValueError("Run is not active")
        updated = self.runs.update(run_id, apply_run_control(run, "active"))
        self._publish_control_event(updated, "run.control_changed", "运行已继续。")
        return updated

    def cancel(self, run_id: str) -> dict[str, Any]:
        run = self.get(run_id)
        if not run:
            raise KeyError(f"Run not found: {run_id}")
        if run.get("status") in {"completed", "failed", "canceled"}:
            raise ValueError("Run is not active")
        updated = self.runs.update(run_id, apply_run_control(run, "canceled"))
        self._publish_control_event(updated, "run.control_changed", "已请求取消运行。")
        return updated

    def delete(self, run_id: str) -> None:
        run = self.get(run_id)
        if not run:
            raise KeyError(f"Run not found: {run_id}")
        if run.get("status") not in {"completed", "failed", "canceled"}:
            raise ValueError("Only finished runs can be deleted")
        self.runs.delete(run_id)

    def _publish_control_event(self, run: dict[str, Any], event_type: str, message: str) -> None:
        if not self.event_bus:
            return
        event = build_control_event(
            stream="run",
            event_type=event_type,
            entity_type="run",
            entity_id=run["id"],
            message=message,
            payload={"controlState": run.get("controlState"), "status": run.get("status"), "decision": run.get("decision")},
            state=build_run_state(run),
        )
        self.runs.append_log(run["id"], event)
        self.event_bus.publish(run["id"], event)


class SkillCatalogService:
    def __init__(self, generated_skills: Any, skill_runtime: Any, capability_executor: Any) -> None:
        self.generated_skills = generated_skills
        self.skill_runtime = skill_runtime
        self.capability_executor = capability_executor

    def list_generated(self) -> list[dict[str, Any]]:
        return [
            normalize_skill_package_record(item, default_source_kind=str(item.get("sourceKind") or "generated"), default_status=str(item.get("status") or "validated"))
            for item in self.generated_skills.list()
        ]

    def list_published(self) -> list[dict[str, Any]]:
        return self.skill_runtime.list_published_skills()

    def publish_generated_for_run(self, run_id: str) -> str | None:
        for skill_package in self.generated_skills.list():
            if skill_package.get("sourceRunId") == run_id:
                published = self.capability_executor.execute(
                    {
                        "actor": "platform",
                        "capability_id": "skill.publish_generated",
                        "payload": {"skill_package": skill_package},
                        "approved": True,
                    }
                )
                self.generated_skills.update(
                    skill_package["id"],
                    {
                        "status": "published",
                        "publishedPath": published["path"],
                        "publishedAt": published["manifest"].get("publishedAt"),
                        "lifecycle": published["manifest"].get("lifecycle", {}),
                        "sceneVisible": published["manifest"].get("sceneVisible", True),
                        "managementVisible": published["manifest"].get("managementVisible", True),
                    },
                )
                return skill_package["label"]
        return None


class ApprovalService:
    def __init__(
        self,
        approvals: Any,
        runs: Any,
        tasks: TaskService,
        skills: SkillCatalogService,
        event_bus: Any | None = None,
    ) -> None:
        self.approvals = approvals
        self.runs = runs
        self.tasks = tasks
        self.skills = skills
        self.event_bus = event_bus

    def get(self, approval_id: str) -> dict[str, Any] | None:
        return self.approvals.get(approval_id)

    def list(self, status: str | None = None) -> list[dict[str, Any]]:
        return self.approvals.list(status)

    def latest_for_task(self, task_id: str, status: str | None = None) -> dict[str, Any] | None:
        return self.approvals.latest_for_task(task_id, status)

    def approve(self, approval_id: str, handled_by: str) -> dict[str, Any]:
        return self._handle_decision(approval_id, "approved", handled_by)

    def reject(self, approval_id: str, handled_by: str) -> dict[str, Any]:
        return self._handle_decision(approval_id, "rejected", handled_by)

    def delete(self, approval_id: str) -> None:
        approval = self.get(approval_id)
        if not approval:
            raise KeyError(f"Approval not found: {approval_id}")
        if approval.get("status") == "pending":
            raise ValueError("Pending approvals should be approved or rejected first")
        self.approvals.delete(approval_id)

    def _handle_decision(self, approval_id: str, next_status: str, handled_by: str) -> dict[str, Any]:
        approval = self.get(approval_id)
        if not approval:
            raise KeyError(f"Approval not found: {approval_id}")
        if approval.get("status") != "pending":
            raise ValueError("Approval has already been handled")

        next_approval = apply_approval_status(approval, next_status)
        self.approvals.update(
            approval_id,
            {
                "status": next_approval["status"],
                "handledBy": handled_by,
                "handledAt": now_iso(),
            },
        )
        self.runs.update(
            approval["runId"],
            {"decision": "adopted" if next_status == "approved" else "archive"},
        )
        self.tasks.update(
            approval["taskId"],
            {"status": "adopted" if next_status == "approved" else "archived"},
        )
        published_skill = None
        if next_status == "approved":
            task = self.tasks.get(approval["taskId"])
            if task and task.get("taskType") == "skill_build":
                published_skill = self.skills.publish_generated_for_run(approval["runId"])
        updated = self.get(approval_id)
        run = self.runs.get(approval["runId"])
        if updated and run:
            self._publish_approval_event(
                updated,
                run,
                "approval.decided",
                "审批已通过。" if next_status == "approved" else "审批已拒绝。",
                published_skill=published_skill,
            )
        return {
            "ok": True,
            "approval": updated,
            "publishedSkill": published_skill,
        }

    def _publish_approval_event(
        self,
        approval: dict[str, Any],
        run: dict[str, Any],
        event_type: str,
        message: str,
        *,
        published_skill: str | None = None,
    ) -> None:
        if not self.event_bus:
            return
        event = build_control_event(
            stream="run",
            event_type=event_type,
            entity_type="approval",
            entity_id=approval["id"],
            message=message,
            payload={
                "runId": approval.get("runId"),
                "taskId": approval.get("taskId"),
                "status": approval.get("status"),
                "handledBy": approval.get("handledBy"),
                "publishedSkill": published_skill,
            },
            state=build_approval_state(approval),
            final=False,
        )
        self.runs.append_log(run["id"], event)
        self.event_bus.publish(run["id"], event)


class PlatformCommandService:
    def __init__(
        self,
        tasks: TaskService,
        intel: IntelService,
        runs: RunService,
        approvals: ApprovalService,
        skills: SkillCatalogService,
        sessions: Any,
    ) -> None:
        self.tasks = tasks
        self.intel = intel
        self.runs = runs
        self.approvals = approvals
        self.skills = skills
        self.sessions = sessions

    def handles(self, message: str) -> bool:
        intent, _ = self._classify(message)
        return intent != "chat"

    def handle_payload(self, payload: dict[str, Any], message: str) -> dict[str, Any]:
        session = self.sessions.ensure_session(payload)
        request_message_id = self.sessions.request_message_id(payload)
        cached = self.sessions.lookup_cached_response(session, request_message_id, message)
        if cached:
            return cached

        self.sessions.append_user_message(session["id"], message)
        intent, args = self._classify(message)

        if intent == "help":
            return self.sessions.finalize_response(session["id"], self._help_text(), intent, "platform", {"approval_needed": bool(self.approvals.list("pending"))}, request_message_id=request_message_id, request_message=message)
        if intent == "status":
            return self.sessions.finalize_response(session["id"], self._status_text(), intent, "platform", {"approval_needed": bool(self.approvals.list("pending"))}, request_message_id=request_message_id, request_message=message)

        if intent == "task":
            task = self.tasks.create(
                {
                    "title": args["title"],
                    "goal": args["goal"],
                    "category": args.get("category", "qq_scene"),
                    "riskLevel": args.get("riskLevel", "low"),
                    "preferredProvider": payload.get("providerId") or session.get("providerId") or "deepseek",
                    "notes": "由平台控制面消息创建",
                }
            )
            return self.sessions.finalize_response(session["id"], f'已创建任务：{task["title"]}（{task["id"]}）。', intent, "platform", {"task_id": task["id"], "approval_needed": bool(self.approvals.list("pending"))}, request_message_id=request_message_id, request_message=message)

        if intent == "intel":
            intel = self.intel.create(
                {
                    "title": args["title"],
                    "summary": args["summary"],
                    "source": "场景反馈",
                    "category": args.get("category", "scene_feedback"),
                    "relevance": args.get("relevance", "高"),
                }
            )
            return self.sessions.finalize_response(session["id"], f'已记录情报事件：{intel["title"]}（{intel["id"]}）。', intent, "platform", {"intel_id": intel["id"], "approval_needed": bool(self.approvals.list("pending"))}, request_message_id=request_message_id, request_message=message)

        if intent == "intel_list":
            intel_items = self.intel.list()
            reply = "当前情报池为空。"
            if intel_items:
                lines = ["最近情报标题："]
                for item in intel_items[:8]:
                    lines.append(f'- {item["title"]} [{item["status"]}]')
                lines.append('可发送“/promote 标题”转任务，或“/run 标题”直接转任务并运行。')
                reply = "\n".join(lines)
            return self.sessions.finalize_response(session["id"], reply, intent, "platform", {"approval_needed": bool(self.approvals.list("pending"))}, request_message_id=request_message_id, request_message=message)

        if intent == "promote_intel":
            intel = self.intel.find_by_title(args["title"])
            if not intel:
                return self.sessions.finalize_response(session["id"], f'没有找到标题匹配“{args["title"]}”的情报。', intent, "platform", {"approval_needed": bool(self.approvals.list("pending"))}, request_message_id=request_message_id, request_message=message)
            task = self.intel.promote(intel["id"], payload.get("providerId") or session.get("providerId") or "deepseek", "由 QQ 情报命令转入任务")
            return self.sessions.finalize_response(session["id"], f'已将情报“{intel["title"]}”转成任务：{task["title"]}（{task["id"]}）。', intent, "platform", {"intel_id": intel["id"], "task_id": task["id"], "approval_needed": bool(self.approvals.list("pending"))}, request_message_id=request_message_id, request_message=message)

        if intent == "run_latest":
            task = self.tasks.latest()
            if not task:
                return self.sessions.finalize_response(session["id"], "当前还没有可运行的任务。", intent, "platform", {"approval_needed": bool(self.approvals.list("pending"))}, request_message_id=request_message_id, request_message=message)
            return self._start_or_reuse_run(session["id"], task, intent, payload.get("providerId") or task.get("preferredProvider"), payload.get("profileId") or settings.platform_default_profile, request_message_id, message)

        if intent == "run_target":
            task = self.tasks.find_by_title(args["title"])
            intel = None
            if not task:
                intel = self.intel.find_by_title(args["title"])
                if intel:
                    task = self.intel.promote(intel["id"], payload.get("providerId") or session.get("providerId") or "deepseek", "由 QQ 情报命令转入任务")
            if not task:
                return self.sessions.finalize_response(session["id"], f'没有找到标题匹配“{args["title"]}”的任务或情报。', intent, "platform", {"approval_needed": bool(self.approvals.list("pending"))}, request_message_id=request_message_id, request_message=message)
            return self._start_or_reuse_run(session["id"], task, intent, payload.get("providerId") or task.get("preferredProvider"), payload.get("profileId") or settings.platform_default_profile, request_message_id, message, intel)

        if intent == "approvals":
            approvals = self.approvals.list("pending")
            reply = "当前没有待审批项。"
            if approvals:
                lines = ["待审批项："]
                for approval in approvals[:5]:
                    lines.append(f'- {approval["id"]} | {approval["title"]}')
                lines.append("发送“批准 <approval_id>”或“拒绝 <approval_id>”进行处理。")
                reply = "\n".join(lines)
            return self.sessions.finalize_response(session["id"], reply, intent, "platform", {"approval_needed": bool(self.approvals.list("pending"))}, request_message_id=request_message_id, request_message=message)

        if intent in {"approve", "reject"}:
            handled = self.approvals.approve(args["approval_id"], payload.get("user_id") or payload.get("userId") or "unknown") if intent == "approve" else self.approvals.reject(args["approval_id"], payload.get("user_id") or payload.get("userId") or "unknown")
            reply = ("已批准" if intent == "approve" else "已拒绝") + f"审批项：{args['approval_id']}。"
            if handled.get("publishedSkill"):
                reply += f"\n已发布技能：{handled['publishedSkill']}。"
            return self.sessions.finalize_response(session["id"], reply, intent, "platform", {"approval_needed": bool(self.approvals.list("pending")), "published_skill": handled.get("publishedSkill")}, request_message_id=request_message_id, request_message=message)

        raise ValueError(f"Unsupported platform intent: {intent}")

    def _status_text(self) -> str:
        return (
            f"系统状态：会话 {len(self.sessions.list_sessions())}，任务 {len(self.tasks.list())}，运行 {len(self.runs.list())}，"
            f"待审批 {len(self.approvals.list('pending'))}。"
        )

    def _help_text(self) -> str:
        return "\n".join(
            [
                "可用指令：",
                "/status 查看系统状态",
                "/task 标题 | 目标",
                "/intel 标题 | 摘要",
                "/intel-list 查看最近情报标题",
                "/promote 标题",
                "/run 启动最近任务",
                "/run 标题",
                "待审批 查看审批列表",
                "批准 <approval_id> / 拒绝 <approval_id>",
                "其他内容默认进入场景聊天。",
            ]
        )

    def _classify(self, message: str) -> tuple[str, dict[str, Any]]:
        text = _strip_bridge_prefix(message)
        compact = re.sub(r"\s+", " ", text.strip())
        lowered = compact.lower()
        loose = _loose_key(compact)
        if loose in {"/help", "help", "帮助"}:
            return "help", {}
        if loose in {"/status", "status", "状态"}:
            return "status", {}
        if loose in {"/intellist", "intellist", "情报池", "情报列表", "查看情报"}:
            return "intel_list", {}
        if loose in {"/run", "运行最近任务", "运行最新任务", "运行任务"}:
            return "run_latest", {}
        if loose in {"/approvals", "待审批", "审批列表", "审批"}:
            return "approvals", {}
        approval_match = re.match(r"^(批准|同意|approve)\s*[:：#]?\s*([a-z0-9_-]+)$", lowered, re.IGNORECASE)
        if approval_match:
            return "approve", {"approval_id": approval_match.group(2).strip()}
        reject_match = re.match(r"^(拒绝|驳回|reject)\s*[:：#]?\s*([a-z0-9_-]+)$", lowered, re.IGNORECASE)
        if reject_match:
            return "reject", {"approval_id": reject_match.group(2).strip()}
        task_match = re.match(r"^/task(?:\s+|$)(.*)$", compact, re.IGNORECASE)
        if task_match and task_match.group(1).strip():
            return "task", self._parse_title_and_body(task_match.group(1).strip(), "QQ 触发任务")
        if compact.startswith("创建任务:") or compact.startswith("创建任务："):
            content = compact.split(":", 1)[1].strip() if ":" in compact else compact.split("：", 1)[1].strip()
            return "task", self._parse_title_and_body(content, "QQ 触发任务")
        promote_match = re.match(r"^/promote(?:\s+|$)(.*)$", compact, re.IGNORECASE)
        if promote_match and promote_match.group(1).strip():
            return "promote_intel", {"title": promote_match.group(1).strip()}
        promote_cn_match = re.match(r"^(转任务|转成任务|转为任务)\s*[:：]?\s*(.+)$", compact, re.IGNORECASE)
        if promote_cn_match:
            return "promote_intel", {"title": promote_cn_match.group(2).strip()}
        run_match = re.match(r"^/run(?:\s+|$)(.*)$", compact, re.IGNORECASE)
        if run_match and run_match.group(1).strip():
            return "run_target", {"title": run_match.group(1).strip()}
        run_cn_match = re.match(r"^(运行|运行任务|执行)\s*[:：]?\s*(.+)$", compact, re.IGNORECASE)
        if run_cn_match:
            return "run_target", {"title": run_cn_match.group(2).strip()}
        intel_match = re.match(r"^/intel(?:\s+|$)(.*)$", compact, re.IGNORECASE)
        if intel_match and intel_match.group(1).strip():
            return "intel", self._parse_title_and_body(intel_match.group(1).strip(), "QQ 场景反馈")
        if compact.startswith("记录情报:") or compact.startswith("记录情报：") or compact.startswith("反馈:") or compact.startswith("反馈：") or compact.startswith("问题:") or compact.startswith("问题："):
            content = compact.split(":", 1)[1].strip() if ":" in compact else compact.split("：", 1)[1].strip()
            return "intel", self._parse_title_and_body(content, "QQ 场景反馈")
        return "chat", {}

    def _parse_title_and_body(self, raw: str, fallback_title: str) -> dict[str, Any]:
        if "|" in raw:
            title, body = raw.split("|", 1)
            return {"title": title.strip() or fallback_title, "goal": body.strip() or raw, "summary": body.strip() or raw}
        return {"title": fallback_title, "goal": raw, "summary": raw}

    def _start_or_reuse_run(self, session_id: str, task: dict[str, Any], intent: str, provider_id: str | None, profile_id: str | None, request_message_id: str | None, request_message: str, intel: dict[str, Any] | None = None) -> dict[str, Any]:
        pending_approval = self.approvals.latest_for_task(task["id"], "pending")
        if pending_approval:
            extra = {"task_id": task["id"], "approval_id": pending_approval["id"], "run_id": pending_approval.get("runId"), "approval_needed": True}
            if intel:
                extra["intel_id"] = intel["id"]
            return self.sessions.finalize_response(session_id, f'任务“{task["title"]}”已有待审批项：{pending_approval["id"]}，无需重复运行。发送“待审批”查看详情。', intent, "platform", extra, request_message_id=request_message_id, request_message=request_message)
        active_run = self.runs.latest_task_run(task["id"], "running")
        if active_run:
            reply = f'任务“{task["title"]}”正在运行：{active_run["id"]}。请稍后再查看结果。'
            if intel:
                reply = f'情报“{intel["title"]}”对应的任务已在运行：{active_run["id"]}。请稍后再查看结果。'
            extra = {"task_id": task["id"], "run_id": active_run["id"], "approval_needed": bool(self.approvals.list("pending"))}
            if intel:
                extra["intel_id"] = intel["id"]
            return self.sessions.finalize_response(session_id, reply, intent, "platform", extra, request_message_id=request_message_id, request_message=request_message)
        run = self.runs.start(task["id"], provider_id, profile_id)
        reply = f'已启动运行：{run["id"]}，对应任务“{task["title"]}”。'
        if intel:
            reply = f'已将情报“{intel["title"]}”转成任务，并启动运行：{run["id"]}。'
        elif intent == "run_target":
            reply = f'已按标题命中任务“{task["title"]}”，启动运行：{run["id"]}。'
        extra = {"task_id": task["id"], "run_id": run["id"], "approval_needed": bool(self.approvals.list("pending"))}
        if intel:
            extra["intel_id"] = intel["id"]
        return self.sessions.finalize_response(session_id, reply, intent, "platform", extra, request_message_id=request_message_id, request_message=request_message)
