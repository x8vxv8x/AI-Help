from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

from ..shared import settings
from ..utils import ensure_dir
from .action_audits import ActionAuditRepository
from .approvals import ApprovalRepository
from .generated_skills import GeneratedSkillRepository
from .intel import IntelRepository
from .proposals import ProposalRepository
from .runs import RunRepository
from .sessions import SessionRepository
from .subagents import SubAgentRunRepository
from .tasks import TaskRepository
from .task_graphs import TaskGraphRepository
from .tool_approval_requests import ToolApprovalRequestRepository


@dataclass
class RepositoryBundle:
    tasks: TaskRepository
    runs: RunRepository
    intel: IntelRepository
    sessions: SessionRepository
    approvals: ApprovalRepository
    generated_skills: GeneratedSkillRepository
    action_audits: ActionAuditRepository
    task_graphs: TaskGraphRepository
    proposals: ProposalRepository
    subagent_runs: SubAgentRunRepository
    tool_approval_requests: ToolApprovalRequestRepository

    @classmethod
    def create(
        cls,
        tasks_dir: Path | None = None,
        runs_dir: Path | None = None,
        intel_dir: Path | None = None,
        sessions_dir: Path | None = None,
        approvals_dir: Path | None = None,
        generated_skills_dir: Path | None = None,
        action_audits_dir: Path | None = None,
        task_graphs_dir: Path | None = None,
        proposals_dir: Path | None = None,
        subagent_runs_dir: Path | None = None,
        tool_approval_requests_dir: Path | None = None,
    ) -> "RepositoryBundle":
        lock = threading.RLock()
        tasks_path = tasks_dir or settings.tasks_dir
        base_dir = tasks_path.parent if tasks_dir else settings.data_dir
        return cls(
            tasks=TaskRepository(tasks_path, lock),
            runs=RunRepository(runs_dir or (base_dir / "runs"), lock),
            intel=IntelRepository(intel_dir or (base_dir / "intel"), lock),
            sessions=SessionRepository(sessions_dir or (base_dir / "sessions"), lock),
            approvals=ApprovalRepository(approvals_dir or (base_dir / "approvals"), lock),
            generated_skills=GeneratedSkillRepository(generated_skills_dir or (base_dir / "generated_skills"), lock),
            action_audits=ActionAuditRepository(action_audits_dir or (base_dir / "action_audits"), lock),
            task_graphs=TaskGraphRepository(task_graphs_dir or (base_dir / "task_graphs"), lock),
            proposals=ProposalRepository(proposals_dir or (base_dir / "proposals"), lock),
            subagent_runs=SubAgentRunRepository(subagent_runs_dir or (base_dir / "subagent_runs"), lock),
            tool_approval_requests=ToolApprovalRequestRepository(tool_approval_requests_dir or (base_dir / "tool_approval_requests"), lock),
        )

    def init(self) -> None:
        for repo in [
            self.tasks,
            self.runs,
            self.intel,
            self.sessions,
            self.approvals,
            self.generated_skills,
            self.action_audits,
            self.task_graphs,
            self.proposals,
            self.subagent_runs,
            self.tool_approval_requests,
        ]:
            repo.init()
        ensure_dir(self.intel.directory)
        if not any(self.intel.directory.glob("*.json")):
            for payload in settings.default_intel_events:
                self.intel.create(payload)
