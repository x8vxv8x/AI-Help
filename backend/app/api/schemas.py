from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    ok: bool


class DashboardResponse(BaseModel):
    intel: list[dict[str, Any]]
    tasks: list[dict[str, Any]]
    runs: list[dict[str, Any]]
    runningRuns: list[dict[str, Any]]
    sessions: list[dict[str, Any]]
    approvals: list[dict[str, Any]]
    generatedSkills: list[dict[str, Any]]
    publishedSkills: list[dict[str, Any]]
    providers: list[dict[str, Any]]
    profiles: list[dict[str, Any]]
    sandbox: dict[str, Any]
    services: list[dict[str, Any]]
    skills: list[dict[str, Any]]
    toolContracts: list[dict[str, Any]]
    events: list[dict[str, Any]]
    paths: dict[str, str]
    runtimeMaintenance: dict[str, Any]
    runtimeConfig: dict[str, Any]
    providerCatalog: dict[str, Any]
    modelSelection: dict[str, Any]
    memory: dict[str, Any]
    actionAudits: list[dict[str, Any]]
    taskGraphs: list[dict[str, Any]]
    proposals: list[dict[str, Any]]
    pendingHostBridge: list[dict[str, Any]]
    chatAccess: dict[str, Any]
    externalSkills: list[dict[str, Any]]
    toolApprovalRequests: list[dict[str, Any]]


class TaskCreateRequest(BaseModel):
    title: str = Field(min_length=1)
    goal: str = Field(min_length=1)
    riskLevel: str = "low"
    preferredProvider: str | None = None
    notes: str = ""
    category: str | None = None
    taskType: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class IntelCreateRequest(BaseModel):
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    source: str = "手动录入"
    category: str = "general"
    relevance: str = "高"
    status: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class IntelCleanupRequest(BaseModel):
    mode: Literal["promoted", "archived", "stale", "all"] = "promoted"


class PromoteIntelRequest(BaseModel):
    providerId: str | None = None


class RunCreateRequest(BaseModel):
    taskId: str = Field(min_length=1)
    providerId: str | None = None
    profileId: str | None = None


class ProviderConfigRequest(BaseModel):
    providerId: str = Field(min_length=1)
    model: str | None = None
    baseUrl: str | None = None
    apiKey: str | None = None


class ActionExecuteRequest(BaseModel):
    actionId: str = Field(min_length=1)
    targetType: str = Field(min_length=1)
    targetId: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class MemoryTraceRequest(BaseModel):
    query: str = ""
    sessionId: str | None = None
    externalId: str | None = None
    limit: int = 8


class HostBridgeCompletionRequest(BaseModel):
    auditId: str = Field(min_length=1)
    ok: bool = True
    summary: str = Field(min_length=1)
    payload: dict[str, Any] = Field(default_factory=dict)


class SceneChatRequest(BaseModel):
    sessionId: str | None = None
    message: str = Field(min_length=1)
    persona: str | None = None


class SceneCommandRequest(BaseModel):
    sessionId: str = Field(min_length=1)
    command: str = Field(min_length=1)


