from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.agent_runtime import (
    ContextCompressionService,
    ExecutionTaskGraphService,
    IsolatedWorktreeManager,
    ProposalPipelineService,
    SubAgentCoordinator,
)
from backend.app.management import (
    CapabilityCatalogService,
    ConfigManagementService,
    GovernanceQueryService,
    ManagementActionService,
    ManagementDetailService,
    ManagementQueryService,
    ProviderManagementService,
    RuntimeStatusService,
    ServiceControlService,
)
from backend.core import CapabilityExecutor, PermissionEngine, build_capability_registry, build_profile_registry, build_tool_protocol_registry
from backend.events import EventBus
from backend.memory import (
    LocalWorkingMemoryService,
    MemoryBridge,
    MemoryEventRepository,
    MemoryFacade,
    MemoryTraceService,
    NullLongTermMemoryBackend,
    SessionConversationStore,
    WorkingMemoryRepository,
)
from backend.platform_core.orchestration import Orchestrator
from backend.platform_core.services import ApprovalService, IntelService, RunService, SkillCatalogService, TaskService
from backend.providers import ProviderGateway
from backend.repositories import RepositoryBundle
from backend.sandbox import SandboxManager
from backend.scene_core import SceneConversationService, SceneKernel, SceneRouter, SceneSessionService
from backend.skill_runtime import SkillRuntime


def prepare_sandbox(sandbox) -> None:
    sandbox.endpoint = "http://127.0.0.1:8114"
    sandbox.access_token = "test-token"
    sandbox._refresh_profiles = lambda: sandbox._available_profiles.update(  # type: ignore[attr-defined]
        {
            spec.id: {
                "capabilities": list(spec.neo_capabilities),
                "resources": None,
                "idle_timeout": None,
                "image": None,
                "containers": None,
            }
            for spec in sandbox.profiles.list_specs()
        }
    )
    sandbox.run_command = lambda profile_id, workspace_path, command, cwd=None, env=None, timeout=30, mounts=None: _run_local_command(  # type: ignore[method-assign]
        profile_id,
        workspace_path,
        command,
        cwd=cwd,
        env=env,
        timeout=timeout,
    )


def _run_local_command(profile_id, workspace_path, command, *, cwd=None, env=None, timeout=30):
    completed = subprocess.run(
        command,
        cwd=str(cwd or workspace_path),
        env=env,
        timeout=timeout,
        capture_output=True,
        text=True,
    )
    return {
        "ok": completed.returncode == 0,
        "returncode": completed.returncode,
        "stdout": completed.stdout.strip(),
        "stderr": completed.stderr.strip(),
        "driver": "local-test",
        "command": " ".join(command),
        "sandboxId": "local-test",
        "profileId": profile_id,
        "warnings": [],
    }


def wait_until(fn, *, timeout=12.0):
    started = time.time()
    while time.time() - started < timeout:
        value = fn()
        if value:
            return value
        time.sleep(0.05)
    raise TimeoutError("Timed out waiting for condition")


def build_stack(root: Path):
    repositories = RepositoryBundle.create(
        tasks_dir=root / "data" / "tasks",
        runs_dir=root / "data" / "runs",
        intel_dir=root / "data" / "intel",
        sessions_dir=root / "data" / "sessions",
        approvals_dir=root / "data" / "approvals",
        generated_skills_dir=root / "data" / "generated_skills",
        action_audits_dir=root / "data" / "action_audits",
        task_graphs_dir=root / "data" / "task_graphs",
        proposals_dir=root / "data" / "proposals",
        subagent_runs_dir=root / "data" / "subagent_runs",
    )
    profiles = build_profile_registry()
    sandbox = SandboxManager(root / "workspaces", profiles=profiles)
    prepare_sandbox(sandbox)
    providers = ProviderGateway(
        providers=[
            {
                "id": "mock",
                "label": "Test Mock",
                "type": "mock",
                "model": "test-simulator",
                "envKey": None,
                "baseUrl": "",
                "apiKeyRequired": False,
            }
        ],
        settings_path=root / "provider.toml",
        state_path=root / "provider_status.json",
    )
    skill_runtime = SkillRuntime(
        root / "published_skills",
        sandbox=sandbox,
        data_dir=root / "data",
        scene_runs_dir=root / "scene_skill_runs",
        tool_approval_requests=repositories.tool_approval_requests,
    )
    tool_protocol = build_tool_protocol_registry()
    capabilities = build_capability_registry(skill_runtime)
    permissions = PermissionEngine(capabilities, profiles, ROOT, root, root, tool_protocol=tool_protocol)
    capability_executor = CapabilityExecutor(capabilities, permissions, profiles, repositories, sandbox, skill_runtime, tool_protocol=tool_protocol)
    compressor = ContextCompressionService(max_text_length=160, max_messages=4, max_events=10)
    task_graphs = ExecutionTaskGraphService(repositories.task_graphs)
    subagents = SubAgentCoordinator(repositories.subagent_runs, task_graphs)
    worktrees = IsolatedWorktreeManager(root / "proposal_worktrees", ROOT)
    proposals = ProposalPipelineService(repositories.proposals, worktrees, compressor)
    events = EventBus()
    orchestrator = Orchestrator(
        repositories.tasks,
        repositories.runs,
        repositories.approvals,
        repositories.generated_skills,
        providers,
        capability_executor,
        events,
        task_graphs=task_graphs,
        subagents=subagents,
        proposal_pipeline=proposals,
    )
    tasks = TaskService(repositories.tasks)
    skills = SkillCatalogService(repositories.generated_skills, skill_runtime, capability_executor)
    intel = IntelService(repositories.intel, tasks)
    runs = RunService(repositories.runs, orchestrator, events)
    approvals = ApprovalService(repositories.approvals, repositories.runs, tasks, skills, events)
    tasks.runs = runs
    tasks.approvals = approvals
    sessions = SceneSessionService(repositories.sessions)
    working_memory_store = WorkingMemoryRepository(root / "working_memory")
    memory_event_store = MemoryEventRepository(root / "memory_events")
    working_memory_store.init()
    memory_event_store.init()
    memory = MemoryFacade(
        MemoryBridge(
            LocalWorkingMemoryService(SessionConversationStore(repositories.sessions), working_memory_store),
            NullLongTermMemoryBackend(),
            MemoryTraceService(memory_event_store),
        ),
        compressor=compressor,
    )
    capability_executor.attach_memory(memory)
    scene_router = SceneRouter(providers)
    scene_kernel = SceneKernel(repositories.sessions, repositories.intel, repositories.tasks, repositories.approvals, scene_router, capability_executor, memory)
    scene_conversations = SceneConversationService(sessions, scene_kernel, memory)

    repositories.init()
    sandbox.init()
    skill_runtime.init()
    worktrees.init()

    runtime = RuntimeStatusService(sessions, memory)
    service_control = ServiceControlService(sandbox)
    configuration = ConfigManagementService(providers)
    capability_catalog = CapabilityCatalogService(capability_executor, skills)
    provider_management = ProviderManagementService(providers)
    action_service = ManagementActionService(tasks, runs, intel, approvals, provider_management, service_control)
    governance = GovernanceQueryService(
        repositories.action_audits,
        repositories.task_graphs,
        repositories.proposals,
        repositories.subagent_runs,
        repositories.tool_approval_requests,
    )
    details = ManagementDetailService(
        tasks,
        runs,
        intel,
        approvals,
        runtime,
        service_control,
        configuration,
        capability_catalog,
        provider_management,
        action_service,
        governance,
    )
    management = ManagementQueryService(
        tasks,
        runs,
        intel,
        approvals,
        runtime,
        service_control,
        configuration,
        capability_catalog,
        provider_management,
        details,
        action_service,
        governance,
        skill_runtime,
    )
    return {
        "repositories": repositories,
        "providers": providers,
        "tasks": tasks,
        "runs": runs,
        "management": management,
        "scene_conversations": scene_conversations,
        "memory": memory,
        "skill_runtime": skill_runtime,
    }


def main() -> None:
    root = ROOT / "debug" / "smoke_backend"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)
    stack = build_stack(root)

    task = stack["repositories"].tasks.create(
        {
            "title": "Track agent runtime evolution",
            "goal": "Validate the new unified runtime backbone.",
            "riskLevel": "low",
            "preferredProvider": "mock",
        }
    )
    run = stack["runs"].start(task["id"], "mock", "python-default")
    completed_run = wait_until(lambda: stack["repositories"].runs.get(run["id"]) if stack["repositories"].runs.get(run["id"]) and stack["repositories"].runs.get(run["id"])["status"] == "completed" else None)
    assert completed_run["decision"] == "needs_human_review"

    graph = stack["repositories"].task_graphs.find_for_run(run["id"])
    assert graph is not None
    assert any(node["id"] == "stage:discovery" for node in graph["nodes"])
    assert any(node["kind"] == "subagent" for node in graph["nodes"])

    proposal = wait_until(lambda: next((item for item in stack["repositories"].proposals.list() if item["runId"] == run["id"]), None))
    assert proposal["worktree"]["mode"] == "snapshot"

    action_result = stack["management"].execute_action(action_id="task.archive", target_type="task", target_id=task["id"], payload={})
    audit_id = action_result["data"]["auditId"]
    assert stack["management"].get_action_audit(audit_id)["status"] == "succeeded"

    bridge = stack["management"].execute_action(action_id="service.start", target_type="service", target_id="backend_api", payload={})
    bridge_audit_id = bridge["data"]["auditId"]
    assert stack["management"].get_action_audit(bridge_audit_id)["status"] == "pending_bridge"
    completion = stack["management"].complete_host_bridge_action(audit_id=bridge_audit_id, ok=True, summary="backend started", payload={"pid": 321})
    assert completion["data"]["bridgeResult"]["payload"]["pid"] == 321

    long_message = "请记住：" + ("结构化回答。" * 80)
    session = stack["scene_conversations"].handle_payload({"sessionId": "scene_1", "userId": "user_1", "providerId": "mock"}, long_message)
    assert session["loop"]["kind"] == "scene_turn"
    context = stack["memory"].build_context({"id": "scene_1", "messages": [{"role": "user", "content": long_message}]}, long_message)
    assert "compression" in context
    assert len(context["summary"]) <= 160

    print("Python backend smoke test passed.")


if __name__ == "__main__":
    main()
