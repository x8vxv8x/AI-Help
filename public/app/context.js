export const META = {
  dashboard: ["仪表盘", "查看当前服务状态、运行任务、待审批项与最近沙盒活动。"],
  "scene-welcome": ["场景核 / 欢迎", "围绕当前已实现的会话、路由、技能和模型提供商查看场景运行面。"],
  "scene-sessions": ["场景核 / 会话", "查看最近会话、最后一次处理意图、能力标签与回流信息。"],
  "scene-capabilities": ["场景核 / 场景能力", "展示当前已注册能力与已发布技能。"],
  "scene-skills": ["场景核 / 已发布技能", "展示已经进入场景核的技能包与能力标签。"],
  "scene-providers": ["场景核 / 模型提供商", "管理 provider 配置并执行连通性测试。"],
  "platform-overview": ["平台核 / 总览", "围绕情报、任务、运行、审批和 skill package 查看平台核的当前状态。"],
  "platform-intel": ["平台核 / 情报池", "记录外部观察与能力缺口，再决定是否转成任务。"],
  "platform-tasks": ["平台核 / 任务中心", "创建、查看、运行和归档任务。"],
  "platform-runs": ["平台核 / 运行中心", "查看 run，并控制暂停、继续、取消和删除。"],
  "platform-approvals": ["平台核 / 审批中心", "查看和处理当前审批项。"],
  "platform-generated": ["平台核 / 生成技能", "查看 skill_build 流产生的 skill package 与发布结果。"],
  "platform-logs": ["平台核 / 运行日志", "查看单个运行的阶段日志。"],
  "platform-audits": ["平台核 / 动作审计", "查看统一动作审计、bridge 回填和最近控制面结果。"],
  "platform-task-graphs": ["平台核 / 任务图", "查看运行阶段、sub-agent 节点与执行图。"],
  "platform-proposals": ["平台核 / 提案封套", "查看运行完成后沉淀出的 proposal 和隔离 worktree。"],
  "security-capabilities": ["能力与执行 / Capability Registry", "展示当前注册能力、归属内核与默认执行环境。"],
  "security-profiles": ["能力与执行 / 本机执行环境", "展示本机开发期执行环境与允许能力。"],
  "security-sandbox": ["能力与执行 / 执行记录", "查看当前本机执行配置与最近命令摘要。"],
  "system-host-bridge": ["系统与接入 / Host Bridge", "查看待处理宿主机 bridge 请求，并回填执行结果。"],
  "system-chat-access": ["系统与接入 / 局域网聊天", "查看开发期免绑定聊天入口。"],
  "system-memory": ["系统与接入 / 记忆系统", "查看工作记忆、上下文压缩和最近记忆事件。"],
  "system-diagnostics": ["系统与接入 / 接口诊断", "显示健康状态和当前路径信息。"],
};

export const S = {
  dashboard: null,
  health: { ok: false },
  providers: [],
  stream: null,
  selectedRunId: null,
  timer: null,
};

export const $ = (selector) => document.querySelector(selector);
export const $$ = (selector) => [...document.querySelectorAll(selector)];

export const els = {
  nav: $$(".nav-item"),
  views: $$(".view"),
  title: $("#view-title"),
  subtitle: $("#view-subtitle"),
  refresh: $("#refresh-button"),
  feedback: $("#page-feedback"),
  template: $("#entity-template"),
  taskForm: $("#task-form"),
  taskPlannerDebug: $("#task-planner-debug"),
  intelForm: $("#intel-form"),
  intelCleanupMode: $("#intel-cleanup-mode"),
  intelCleanupButton: $("#intel-cleanup-button"),
  intelCleanupResult: $("#intel-cleanup-result"),
  providerSelect: $("#provider-select"),
  providerConfigForm: $("#provider-config-form"),
  providerConfigSelect: $("#provider-config-select"),
  providerModelInput: $("#provider-model-input"),
  providerBaseUrlInput: $("#provider-base-url-input"),
  providerApiKeyInput: $("#provider-api-key-input"),
  providerTestButton: $("#provider-test-button"),
  providerTestResult: $("#provider-test-result"),
  memoryTraceForm: $("#memory-trace-form"),
  memoryTraceQuery: $("#memory-trace-query"),
  memoryTraceSession: $("#memory-trace-session"),
  memoryTraceResult: $("#memory-trace-result"),
  memoryTraceOutput: $("#memory-trace-output"),
  logMeta: $("#log-meta"),
  logOutput: $("#log-output"),
  logTraceMeta: $("#log-trace-meta"),
  logTraceOutput: $("#log-trace-output"),
};

export function setView(view) {
  const [title, subtitle] = META[view] ?? META.dashboard;
  els.title.textContent = title;
  els.subtitle.textContent = subtitle;
  els.nav.forEach((item) => item.classList.toggle("active", item.dataset.view === view));
  els.views.forEach((item) => item.classList.toggle("active", item.dataset.viewPanel === view));
}

export function showFeedback(message, type = "success") {
  els.feedback.hidden = false;
  els.feedback.textContent = message;
  els.feedback.className = `floating-note ${type}`;
  if (S.timer) window.clearTimeout(S.timer);
  S.timer = window.setTimeout(() => {
    els.feedback.hidden = true;
  }, 2800);
}
