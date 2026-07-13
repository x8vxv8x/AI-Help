from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from ..agent_runtime import (
    ContextCompressionService,
    ExecutionTaskGraphService,
    IsolatedWorktreeManager,
    ProposalPipelineService,
    SubAgentCoordinator,
)
from .management import (
    ManagementActionService,
    CapabilityCatalogService,
    ConfigManagementService,
    GovernanceQueryService,
    ManagementDetailService,
    ManagementQueryService,
    ProviderManagementService,
    RuntimeStatusService,
    ServiceControlService,
)
from ..core import CapabilityExecutor, PermissionEngine, build_capability_registry, build_profile_registry
from ..core.tool_protocol import build_tool_protocol_registry
from ..events import EventBus
from ..memory import (
    LocalWorkingMemoryService,
    MemoryBridge,
    MemoryEventRepository,
    MemoryFacade,
    MemoryTraceService,
    NullLongTermMemoryBackend,
    SessionConversationStore,
    WorkingMemoryRepository,
)
from ..platform_core.orchestration import Orchestrator
from ..platform_core.services import ApprovalService, IntelService, RunService, SkillCatalogService, TaskService
from ..providers import ProviderGateway
from ..local_execution import LocalExecutionService
from ..repositories import RepositoryBundle
from ..scene_core import SceneConversationService, SceneKernel, SceneRouter, SceneSessionService
from ..shared import settings
from ..skill_runtime import SkillRuntime


@dataclass
class ServiceContainer:
    repositories: RepositoryBundle
    providers: ProviderGateway
    profiles: Any
    capabilities: Any
    permissions: PermissionEngine
    execution: LocalExecutionService
    skill_runtime: SkillRuntime
    capability_executor: CapabilityExecutor
    compressor: ContextCompressionService
    task_graphs: ExecutionTaskGraphService
    subagents: SubAgentCoordinator
    worktrees: IsolatedWorktreeManager
    proposals: ProposalPipelineService
    events: EventBus
    orchestrator: Orchestrator
    tasks: TaskService
    runs: RunService
    intel: IntelService
    approvals: ApprovalService
    skills: SkillCatalogService
    sessions: SceneSessionService
    memory: MemoryFacade
    scene_kernel: SceneKernel
    scene_conversations: SceneConversationService
    management: ManagementQueryService


def _build_container() -> ServiceContainer:
    repositories = RepositoryBundle.create()
    providers = ProviderGateway()
    profiles = build_profile_registry()
    tool_protocol = build_tool_protocol_registry()
    execution = LocalExecutionService()
    skill_runtime = SkillRuntime(
        execution=execution,
        data_dir=settings.data_dir,
        scene_runs_dir=settings.scene_skill_runs_dir,
        scene_profile_id=settings.scene_default_profile,
        tool_approval_requests=repositories.tool_approval_requests,
    )
    capabilities = build_capability_registry(skill_runtime)
    permissions = PermissionEngine(capabilities, profiles, settings.root_dir, settings.runtime_dir, settings.data_dir, tool_protocol=tool_protocol)
    capability_executor = CapabilityExecutor(capabilities, permissions, profiles, repositories, execution, skill_runtime, tool_protocol=tool_protocol)
    compressor = ContextCompressionService()
    task_graphs = ExecutionTaskGraphService(repositories.task_graphs)
    subagents = SubAgentCoordinator(repositories.subagent_runs, task_graphs=task_graphs)
    worktrees = IsolatedWorktreeManager(settings.isolated_worktrees_dir, settings.root_dir)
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
    conversation_store = SessionConversationStore(repositories.sessions)
    working_memory_store = WorkingMemoryRepository(settings.working_memory_dir)
    working_memory_store.init()
    memory_event_store = MemoryEventRepository(settings.memory_events_dir)
    memory_event_store.init()
    working_memory = LocalWorkingMemoryService(
        conversation_store,
        working_memory_store,
        max_messages=settings.memory_working_max_messages,
        max_tool_results=settings.memory_working_max_tool_results,
    )
    long_term_backend = NullLongTermMemoryBackend()
    memory_traces = MemoryTraceService(memory_event_store)
    memory = MemoryFacade(MemoryBridge(working_memory, long_term_backend, memory_traces, recall_limit=settings.memory_recall_limit), compressor=compressor)
    capability_executor.attach_memory(memory)
    scene_router = SceneRouter(providers)
    scene_kernel = SceneKernel(
        repositories.sessions,
        repositories.intel,
        repositories.tasks,
        repositories.approvals,
        scene_router,
        capability_executor,
        memory,
    )
    scene_conversations = SceneConversationService(sessions, scene_kernel, memory)
    runtime_status = RuntimeStatusService(sessions, memory)
    service_control = ServiceControlService(execution)
    configuration = ConfigManagementService(providers)
    capability_catalog = CapabilityCatalogService(capability_executor, skills)
    provider_management = ProviderManagementService(providers)
    actions = ManagementActionService(
        tasks,
        runs,
        intel,
        approvals,
        provider_management,
        service_control,
    )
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
        runtime_status,
        service_control,
        configuration,
        capability_catalog,
        provider_management,
        actions,
        governance,
    )
    management = ManagementQueryService(
        tasks,
        runs,
        intel,
        approvals,
        runtime_status,
        service_control,
        configuration,
        capability_catalog,
        provider_management,
        details,
        actions,
        governance,
        skill_runtime,
    )

    container = ServiceContainer(
        repositories=repositories,
        providers=providers,
        profiles=profiles,
        capabilities=capabilities,
        permissions=permissions,
        execution=execution,
        skill_runtime=skill_runtime,
        capability_executor=capability_executor,
        compressor=compressor,
        task_graphs=task_graphs,
        subagents=subagents,
        worktrees=worktrees,
        proposals=proposals,
        events=events,
        orchestrator=orchestrator,
        tasks=tasks,
        runs=runs,
        intel=intel,
        approvals=approvals,
        skills=skills,
        sessions=sessions,
        memory=memory,
        scene_kernel=scene_kernel,
        scene_conversations=scene_conversations,
        management=management,
    )
    return container


@lru_cache(maxsize=1)
def get_container() -> ServiceContainer:
    return _build_container()


def init_runtime() -> ServiceContainer:
    container = get_container()
    container.repositories.init()
    container.execution.init()
    container.skill_runtime.init()
    container.worktrees.init()
    return container
