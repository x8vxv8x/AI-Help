import { S, $, els } from "./context.js";
import {
  fillKv,
  fillList,
  fillNotes,
  getApprovalState,
  getRunState,
  getTaskState,
  isPendingApproval,
  toPrettyJson,
} from "./helpers.js";

function renderStats(data) {
  const root = $("#stats");
  root.innerHTML = "";
  [
    ["情报事件", data.intel.length],
    ["任务总数", data.tasks.length],
    ["运行记录", data.runs.length],
    ["场景会话", data.sessions.length],
    ["待审批", data.approvals.filter((item) => isPendingApproval(item)).length],
    ["运行中", data.runningRuns.length],
    ["已发布技能", data.publishedSkills.length],
    ["能力项", data.skills.length],
    ["近期事件", (data.events ?? []).length],
    ["记忆事件", (data.memory?.events ?? []).length],
    ["动作审计", (data.actionAudits ?? []).length],
    ["任务图", (data.taskGraphs ?? []).length],
    ["提案封套", (data.proposals ?? []).length],
    ["待 Bridge", (data.pendingHostBridge ?? []).length],
  ].forEach(([label, value]) => {
    const node = document.createElement("div");
    node.className = "stat-card";
    node.innerHTML = `<strong>${value}</strong><span>${label}</span>`;
    root.append(node);
  });
}

function renderHealth(data) {
  const memoryStatus = data.memory?.status ?? {};
  fillList("#health-summary", [
    {
      title: "后端 API",
      summary: S.health.ok ? "健康检查通过，HTTP 接口可用。" : "健康状态未知或请求失败。",
      meta: `GET /api/health · ${S.health.ok ? "ok" : "unavailable"}`,
    },
    {
      title: "本机执行",
      summary: data.sandbox?.driver === "local-subprocess" ? "当前命令和技能验证直接在本机进程中执行。" : "当前没有检测到本机执行驱动。",
      meta: `driver=${data.sandbox?.driver ?? "unknown"} · endpoint=${data.sandbox?.endpoint ?? "unknown"}`,
    },
    {
      title: "场景核",
      summary: data.sessions.length ? "已接收到场景会话，场景核正在处理最近请求。" : "暂时还没有场景会话进入系统。",
      meta: `sessions=${data.sessions.length} · publishedSkills=${data.publishedSkills.length}`,
    },
    {
      title: "平台核",
      summary: data.runningRuns.length ? "存在运行中的平台任务。" : "当前没有正在执行的平台运行。",
      meta: `tasks=${data.tasks.length} · approvals=${data.approvals.length}`,
    },
    {
      title: "长期记忆",
      summary: "长期记忆已关闭，当前仅保留会话工作记忆与上下文压缩。",
      meta: `backend=${memoryStatus.backend ?? "disabled"} · ready=${memoryStatus.ready ? "true" : "false"}`,
    },
  ], "暂无服务状态");
}

function renderRunningRuns(selector, items) {
  fillList(selector, items.map((item) => ({
    title: item.taskTitle,
    summary: `run=${item.runId}\nworkspace=${item.workspacePath ?? "未创建"}`,
    meta: `provider=${item.providerId} · profile=${item.profileId} · status=${getRunState(item).status ?? item.status} · control=${getRunState(item).control ?? item.controlState} · stage=${getRunState(item).latestStage ?? item.latestStage ?? "waiting"}`,
  })), "当前没有正在运行中的任务。");
}

function renderDashboardAttention(data) {
  const cards = [];
  (data.pendingHostBridge ?? []).slice(0, 3).forEach((item) => cards.push({
    title: `待 Bridge: ${item.actionId}`,
    summary: `${item.targetType}/${item.targetId ?? "none"}`,
    meta: `status=${item.status} · executionMode=${item.executionMode ?? "unknown"}`,
  }));
  data.approvals.filter((item) => isPendingApproval(item)).slice(0, 3).forEach((item) => cards.push({
    title: `待审批: ${item.title}`,
    summary: item.summary,
    meta: `approval=${item.id} · run=${item.runId}`,
  }));
  data.runs.filter((item) => ["failed", "canceled"].includes(getRunState(item).label ?? item.status)).slice(0, 3).forEach((item) => cards.push({
    title: `异常运行: ${item.id}`,
    summary: `decision=${getRunState(item).decision ?? item.decision ?? "unknown"}`,
    meta: `status=${getRunState(item).label ?? item.status} · profile=${item.profileId}`,
  }));
  data.sessions.filter((session) => session.metadata?.lastMissingSkills?.length).slice(0, 3).forEach((session) => cards.push({
    title: `能力缺口: ${session.title || session.id}`,
    summary: `missing=${session.metadata.lastMissingSkills.join(", ")}`,
    meta: `lastIntent=${session.metadata?.lastIntent ?? "unknown"}`,
  }));
  fillList("#dashboard-attention", cards, "当前没有需要优先关注的事项。");
}

function renderDashboardSessions(sessions) {
  fillList("#dashboard-sessions", sessions.slice(0, 5).map((session) => {
    const lastMessage = (session.messages ?? []).slice(-1)[0];
    return {
      title: session.title || session.id,
      summary: lastMessage ? `${lastMessage.role}: ${lastMessage.content}` : "还没有消息记录。",
      meta: `${session.platform} · ${session.chatType} · lastIntent=${session.metadata?.lastIntent ?? "none"} · handledBy=${session.metadata?.lastHandledBy ?? "unknown"}`,
      detailUrl: `/api/sessions/${session.id}`,
    };
  }), "还没有场景会话。");
}

function renderSandbox(selector, sandbox, limit = 8) {
  const cards = [];
  if (sandbox) {
    cards.push({
      title: "运行时配置",
      summary: `dockerBin=${sandbox.dockerBin}\ndockerConfig=${sandbox.dockerConfigDir}\nworkspaces=${sandbox.workspacesDir}\nsceneRuns=${sandbox.sceneRunsDir}\ndataMount=${sandbox.dataMountSource} -> ${sandbox.dataMountTarget}`,
      meta: `driver=${sandbox.driver} · image=${sandbox.image} · sceneProfile=${sandbox.sceneProfileId}`,
    });
    (sandbox.recentExecutions ?? []).slice(0, limit).forEach((item, index) => {
      const mounts = (item.mounts ?? []).length
        ? item.mounts.map((mount) => `${mount.source} -> ${mount.target}${mount.readOnly ? " (ro)" : ""}`).join(" | ")
        : "无额外挂载";
      const output = item.ok ? (item.stdoutPreview || "执行成功") : (item.stderrPreview || item.stdoutPreview || "执行失败");
      cards.push({
        title: `执行 ${index + 1}`,
        summary: `workspace=${item.workspacePath}\ncommand=${item.commandPreview}\nmounts=${mounts}\n${output}`,
        meta: `profile=${item.profileId} · ok=${item.ok} · code=${item.returncode ?? "n/a"} · cwd=${item.cwd}`,
      });
    });
  }
  fillList(selector, cards, "当前没有可展示的沙盒信息。");
}

export function syncProviderForm() {
  const provider = S.providers.find((item) => item.id === els.providerConfigSelect.value) ?? S.providers[0];
  if (!provider) {
    return;
  }
  els.providerModelInput.value = provider.model ?? "";
  els.providerBaseUrlInput.value = provider.baseUrl ?? "";
  els.providerApiKeyInput.value = "";
  const hint = provider.apiKeyRequired ? "该厂商需要 API Key。" : "本地模型连接通常不需要 API Key。";
  els.providerTestResult.textContent = provider.lastTestMessage
    ? `最近测试: ${provider.lastTestMessage}`
    : `还没有进行连接测试。${hint}`;
  els.providerTestResult.className = provider.lastTestStatus === "failed" ? "inline-note danger" : "inline-note";
}

function renderProviders(providers) {
  S.providers = providers;
  const currentTask = els.providerSelect.value;
  const currentConfig = els.providerConfigSelect.value;
  els.providerSelect.innerHTML = "";
  els.providerConfigSelect.innerHTML = "";
  providers.forEach((provider) => {
    const taskOption = document.createElement("option");
    taskOption.value = provider.id;
    taskOption.textContent = `${provider.label} (${provider.configured ? "已配置" : "未配置"})`;
    els.providerSelect.append(taskOption);
    const configOption = document.createElement("option");
    configOption.value = provider.id;
    configOption.textContent = provider.label;
    els.providerConfigSelect.append(configOption);
  });
  fillList("#provider-list", providers.map((provider) => ({
    title: provider.label,
    summary: provider.configured ? "已配置，可直接在任务和场景核中选用。" : "尚未配置，真实请求会失败。",
    meta: `id=${provider.id} · type=${provider.type} · model=${provider.model} · lastTest=${provider.lastTestStatus ?? "none"}`,
    detailUrl: `/api/providers/${provider.id}`,
  })), "当前没有 provider。");
  els.providerSelect.value = providers.some((item) => item.id === currentTask)
    ? currentTask
    : (providers.find((item) => item.id === "deepseek")?.id ?? providers[0]?.id ?? "");
  els.providerConfigSelect.value = providers.some((item) => item.id === currentConfig)
    ? currentConfig
    : (providers.find((item) => item.id === "deepseek")?.id ?? providers[0]?.id ?? "");
  syncProviderForm();
}

function renderSceneWelcome(data) {
  fillKv("#scene-welcome-summary", [
    { label: "会话数量", value: String(data.sessions.length) },
    { label: "已发布技能", value: String(data.publishedSkills.length) },
    { label: "当前 provider 数", value: String(data.providers.length) },
    { label: "场景默认 Docker Profile", value: data.sandbox?.sceneProfileId ?? "unknown" },
  ]);
  fillNotes("#scene-welcome-notes", [
    "场景核当前围绕会话、模型路由、技能调用与缺口回流来工作。",
    "已发布技能会直接进入 scene route 可见能力集合，影响 use_skill 与 missing_skill 判断。",
    "场景侧问题和缺口不会单独维护一套系统，而是直接回流到平台核。",
  ]);
}

function renderSessions(sessions) {
  fillList("#sessions", sessions.slice(0, 20).map((session) => {
    const messages = session.messages ?? [];
    const last = messages.slice(-1)[0];
    const capabilities = Array.isArray(session.metadata?.lastAnalysis?.requiredCapabilities)
      ? session.metadata.lastAnalysis.requiredCapabilities.map((item) => typeof item === "object" ? item.label : item).filter(Boolean)
      : [];
    return {
      title: session.title || session.id,
      summary: last
        ? `${last.role}: ${last.content}\n\n上下文摘要：${session.metadata?.sceneContext?.summary ?? "暂无"}\n能力标签：${capabilities.join(", ") || "无"}\n最近回流 intel：${session.metadata?.lastCapturedIntelId ?? "无"}`
        : "还没有消息记录。",
      meta: `${session.platform} · ${session.chatType} · provider=${session.providerId} · lastIntent=${session.metadata?.lastIntent ?? "none"} · handledBy=${session.metadata?.lastHandledBy ?? "unknown"} · lastSkill=${session.metadata?.lastSkill ?? "none"} · updatedAt=${new Date(session.updatedAt).toLocaleString()}`,
      detailUrl: `/api/sessions/${session.id}`,
    };
  }), "还没有场景核会话。");
}

function renderSceneCapabilities(data) {
  fillKv("#scene-capability-summary", [
    { label: "注册能力总数", value: String(data.skills.length) },
    { label: "场景内建能力", value: String(data.skills.filter((item) => item.owner === "scene_core").length) },
    { label: "已发布技能数", value: String(data.publishedSkills.length) },
    { label: "当前会话数", value: String(data.sessions.length) },
  ]);
  fillList("#scene-capabilities-list", data.skills.map((item) => ({
    title: item.id,
    summary: item.description,
    meta: `owner=${item.owner} · kind=${item.kind} · defaultProfile=${item.defaultProfile ?? "host"} · approvalRequired=${item.approvalRequired}`,
  })), "当前没有可展示的 capability。");
}

function renderPublished(selector, skills, compact = false) {
  fillList(selector, skills.slice(0, compact ? 6 : 20).map((skill) => ({
    title: skill.title || skill.label,
    summary: compact
      ? (skill.purpose || "未提供用途说明")
      : `${skill.purpose || "未提供用途说明"}\n能力标签：${(skill.capabilityLabels ?? []).join(", ") || "无"}\n触发示例：${(skill.triggerExamples ?? []).join(" / ") || "无"}\n协议：${skill.protocolVersion ?? "unknown"}\n来源：${skill.sourceKind ?? "unknown"}`,
    meta: `label=${skill.label} · runtime=${skill.runtimeKind ?? "unknown"} · protocol=${skill.protocolVersion ?? "unknown"} · phase=${skill.lifecycle?.phase ?? skill.status} · source=${skill.sourceKind ?? "unknown"}`,
    detailUrl: `/api/published-skills/${skill.id ?? skill.label}`,
  })), "当前还没有已发布技能。");
}

function renderPlatformOverview(data) {
  fillKv("#platform-overview-summary", [
    { label: "情报数量", value: String(data.intel.length) },
    { label: "任务数量", value: String(data.tasks.length) },
    { label: "运行数量", value: String(data.runs.length) },
    { label: "待审批数量", value: String(data.approvals.filter((item) => isPendingApproval(item)).length) },
    { label: "生成技能数量", value: String(data.generatedSkills.length) },
    { label: "动作审计", value: String((data.actionAudits ?? []).length) },
    { label: "任务图", value: String((data.taskGraphs ?? []).length) },
    { label: "提案数量", value: String((data.proposals ?? []).length) },
    { label: "待 Bridge", value: String((data.pendingHostBridge ?? []).length) },
  ]);
  const cards = [
    ...(data.pendingHostBridge ?? []).slice(0, 3).map((audit) => ({
      title: `待 Bridge ${audit.actionId}`,
      summary: `${audit.targetType}/${audit.targetId ?? "none"}\nrequest=${audit.bridgeRequest?.actionId ?? "unknown"}`,
      meta: `status=${audit.status} · executionMode=${audit.executionMode ?? "unknown"}`,
    })),
    ...(data.actionAudits ?? []).slice(0, 3).map((audit) => ({
      title: `审计 ${audit.actionId}`,
      summary: `${audit.targetType}/${audit.targetId ?? "none"}\nstatus=${audit.status}`,
      meta: `executionMode=${audit.executionMode ?? "unknown"} · updatedAt=${new Date(audit.updatedAt).toLocaleString()}`,
    })),
    ...(data.proposals ?? []).slice(0, 2).map((proposal) => ({
      title: `提案 ${proposal.title}`,
      summary: proposal.summary,
      meta: `status=${proposal.status} · run=${proposal.runId ?? "none"}`,
    })),
    ...data.runs.slice(0, 4).map((run) => ({
      title: `运行 ${run.id}`,
      summary: `decision=${getRunState(run).decision ?? run.decision ?? "running"}\nworkspace=${run.workspacePath ?? "未创建"}`,
      meta: `status=${getRunState(run).label ?? run.status} · control=${getRunState(run).control ?? run.controlState} · profile=${run.profileId}`,
    })),
    ...data.approvals.slice(0, 3).map((approval) => ({
      title: `审批 ${approval.id}`,
      summary: approval.summary,
      meta: `status=${getApprovalState(approval).status ?? approval.status} · task=${approval.taskId}`,
    })),
  ];
  fillList("#platform-overview-activity", cards, "平台核当前还没有最近活动。");
}

function renderActionAudits(items) {
  fillList("#action-audits", items.map((audit) => ({
    title: `${audit.actionId} · ${audit.status}`,
    summary: `${audit.targetType}/${audit.targetId ?? "none"}\nexecutionMode=${audit.executionMode ?? "unknown"}\nbridge=${audit.bridgeRequest ? "yes" : "no"}`,
    meta: `actor=${audit.actor ?? "unknown"} · updatedAt=${new Date(audit.updatedAt).toLocaleString()}`,
    detailUrl: `/api/action-audits/${audit.id}`,
  })), "当前还没有动作审计记录。");
}

function renderTaskGraphs(items) {
  fillList("#task-graphs", items.map((graph) => ({
    title: graph.title || graph.id,
    summary: `status=${graph.status}\nrun=${graph.runId ?? "none"}\nnodes=${(graph.nodes ?? []).length} · edges=${(graph.edges ?? []).length}`,
    meta: `kind=${graph.kind} · updatedAt=${new Date(graph.updatedAt).toLocaleString()}`,
    detailUrl: `/api/task-graphs/${graph.id}`,
  })), "当前还没有任务图记录。");
}

function renderProposals(items) {
  fillList("#proposals", items.map((proposal) => ({
    title: proposal.title || proposal.id,
    summary: `${proposal.summary || "无摘要"}\nworktree=${proposal.worktree?.path ?? "none"}`,
    meta: `status=${proposal.status} · run=${proposal.runId ?? "none"} · updatedAt=${new Date(proposal.updatedAt).toLocaleString()}`,
    detailUrl: `/api/proposals/${proposal.id}`,
  })), "当前还没有 proposal 记录。");
}

function renderHostBridgePending(items, actions) {
  fillList("#host-bridge-pending", items.map((audit) => ({
    title: `${audit.actionId} · ${audit.targetType}/${audit.targetId ?? "none"}`,
    summary: `request=${audit.bridgeRequest?.actionId ?? "unknown"}\nexecutionMode=${audit.executionMode ?? "unknown"}`,
    meta: `status=${audit.status} · createdAt=${new Date(audit.createdAt).toLocaleString()}`,
    detailUrl: `/api/action-audits/${audit.id}`,
    actions: [
      {
        label: "回填成功",
        onClick: async () => {
          await actions.runAction(async () => {
            await actions.request("/api/host-bridge/complete", {
              method: "POST",
              body: JSON.stringify({
                auditId: audit.id,
                ok: true,
                summary: "由 WebUI 验证面回填为成功。",
                payload: { source: "webui-validation" },
              }),
            });
          }, `已回填 bridge 成功：${audit.actionId}。`);
        },
      },
      {
        label: "回填失败",
        className: "danger-button",
        onClick: async () => {
          await actions.runAction(async () => {
            await actions.request("/api/host-bridge/complete", {
              method: "POST",
              body: JSON.stringify({
                auditId: audit.id,
                ok: false,
                summary: "由 WebUI 验证面回填为失败。",
                payload: { source: "webui-validation" },
              }),
            });
          }, `已回填 bridge 失败：${audit.actionId}。`);
        },
      },
    ],
  })), "当前没有待处理的 host bridge 请求。");
  fillNotes("#host-bridge-notes", [
    "这里展示 executionMode=host_bridge 且尚未回填结果的动作。",
    "当前 WebUI 仍是验证面，可以显式调用回填接口模拟宿主机控制器回传结果。",
    "后续桌面端接入后，应由宿主机控制器自动消费 pending 请求并完成回填。",
  ]);
}

function renderIntel(items, actions) {
  fillList("#intel", items.map((item) => ({
    title: item.title,
    summary: item.summary,
    meta: `${item.category} · ${item.relevance}相关 · ${item.state?.status ?? item.status} · ${item.source}`,
    detailUrl: `/api/intel/${item.id}`,
    actions: [
      (item.state?.promoted ?? item.status === "promoted")
        ? { label: "已转任务", disabled: true, className: "secondary-button" }
        : {
            label: "转成任务",
            onClick: async () => {
                await actions.runAction(async () => {
                await actions.executeAction("intel.promote", "intel", item.id, {});
              }, `已将情报“${item.title}”转成任务。`);
            },
          },
      {
        label: "删除",
        className: "danger-button",
        onClick: async () => {
          if (!window.confirm(`确认删除情报“${item.title}”吗？`)) {
            return;
          }
          await actions.runAction(async () => {
            await actions.executeAction("intel.delete", "intel", item.id, {});
          }, `已删除情报“${item.title}”。`);
        },
      },
    ],
  })), "还没有情报事件，可以先手动录入几条关注方向。");
}

function renderTasks(tasks, actions) {
  fillList("#tasks", tasks.map((task) => ({
    title: task.title,
    summary: `${task.goal}`,
    meta: `${task.riskLevel} 风险 · ${getTaskState(task).status ?? task.status} · provider=${task.preferredProvider} · taskType=${task.taskType ?? "analysis"}${task.metadata?.debugPlanner ? " · debugPlanner=on" : ""}`,
    detailUrl: `/api/tasks/${task.id}`,
    actions: [
      {
        label: "运行",
        disabled: !(getTaskState(task).runnable ?? !["archived", "adopted"].includes(task.status)),
        onClick: async () => {
          await actions.runAction(async () => {
            await actions.executeAction("task.run", "task", task.id, {
              providerId: task.preferredProvider,
            });
          }, `已启动任务“${task.title}”。`);
        },
      },
      {
        label: "归档",
        disabled: getTaskState(task).status === "archived",
        className: "secondary-button",
        onClick: async () => {
          if (!window.confirm(`确认归档任务“${task.title}”吗？`)) {
            return;
          }
          await actions.runAction(async () => {
            await actions.executeAction("task.archive", "task", task.id, {});
          }, `已归档任务“${task.title}”。`);
        },
      },
      {
        label: "删除",
        disabled: (getTaskState(task).hasActiveRun ?? false) || (getTaskState(task).hasPendingApproval ?? false),
        className: "danger-button",
        onClick: async () => {
          if (!window.confirm(`确认删除任务“${task.title}”吗？这不会删除已有运行记录。`)) {
            return;
          }
          await actions.runAction(async () => {
            await actions.executeAction("task.delete", "task", task.id, {});
          }, `已删除任务“${task.title}”。`);
        },
      },
    ],
  })), "还没有任务，先创建一个实验目标。");
}

function renderRuns(runs, tasks, actions) {
  fillList("#runs", runs.map((run) => {
    const task = tasks.find((item) => item.id === run.taskId);
    const state = getRunState(run);
    const inactive = state.terminal ?? ["completed", "failed", "canceled"].includes(run.status);
    const decision = state.label === "canceled" ? "已取消" : state.label === "paused" ? "已暂停" : (state.decision ?? run.decision ?? "运行中");
    return {
      title: task?.title ?? run.taskId,
      summary: `run=${run.id}\ndecision=${decision}\nworkspace=${run.workspacePath ?? "未创建"}\nstages=${(run.stages ?? []).map((stage) => stage.name).join(" -> ") || "无"}`,
      meta: `${run.providerId} · ${run.profileId} · ${state.control ?? run.controlState ?? "active"} · ${new Date(run.updatedAt).toLocaleString()}`,
      detailUrl: `/api/runs/${run.id}`,
      actions: [
        { label: "查看日志", onClick: () => actions.openLogStream(run.id) },
        {
          label: "暂停",
          disabled: inactive || (state.control ?? run.controlState) === "paused",
          onClick: async () => {
            await actions.runAction(async () => {
              await actions.executeAction("run.pause", "run", run.id, {});
            }, `已暂停运行 ${run.id}。`);
          },
        },
        {
          label: "继续",
          disabled: inactive || (state.control ?? run.controlState) !== "paused",
          onClick: async () => {
            await actions.runAction(async () => {
              await actions.executeAction("run.resume", "run", run.id, {});
            }, `已继续运行 ${run.id}。`);
          },
        },
        {
          label: "取消",
          disabled: inactive || (state.control ?? run.controlState) === "canceled",
          onClick: async () => {
            await actions.runAction(async () => {
              await actions.executeAction("run.cancel", "run", run.id, {});
            }, `已取消运行 ${run.id}。`);
          },
        },
        {
          label: "删除",
          disabled: !inactive,
          className: "secondary-button",
          onClick: async () => {
          if (!window.confirm(`确认删除运行记录 ${run.id} 吗？`)) {
            return;
          }
          await actions.runAction(async () => {
              await actions.executeAction("run.delete", "run", run.id, {});
            }, `已删除运行记录 ${run.id}。`);
          },
        },
      ],
    };
  }), "还没有运行记录。");
}

function renderApprovals(items, actions) {
  fillList("#approvals", items.map((approval) => {
    const pending = isPendingApproval(approval);
    const handled = approval.handledAt ? ` · handledAt=${new Date(approval.handledAt).toLocaleString()}` : "";
    return {
      title: approval.title,
      summary: approval.summary,
      meta: `${getApprovalState(approval).status ?? approval.status} · run=${approval.runId} · task=${approval.taskId}${handled}`,
      detailUrl: `/api/approvals/${approval.id}`,
      actions: [
        {
          label: "批准",
          disabled: !pending,
          onClick: async () => {
            await actions.runAction(async () => {
              const result = await actions.executeAction("approval.approve", "approval", approval.id, {});
              const publishedSkill = result.data?.publishedSkill;
              const extra = publishedSkill ? `，并发布技能 ${publishedSkill}` : "";
              actions.showFeedback(result.message ? `${result.message}${extra}` : `已批准审批项 ${approval.id}${extra}。`);
            }, null, true);
          },
        },
        {
          label: "拒绝",
          disabled: !pending,
          className: "secondary-button",
          onClick: async () => {
            await actions.runAction(async () => {
              await actions.executeAction("approval.reject", "approval", approval.id, {});
            }, `已拒绝审批项 ${approval.id}。`);
          },
        },
        {
          label: "删除记录",
          disabled: pending,
          className: "danger-button",
          onClick: async () => {
          if (!window.confirm(`确认删除审批记录 ${approval.id} 吗？`)) {
            return;
          }
          await actions.runAction(async () => {
              await actions.executeAction("approval.delete", "approval", approval.id, {});
            }, `已删除审批记录 ${approval.id}。`);
          },
        },
      ],
    };
  }), "当前没有审批记录。");
}

function renderGenerated(items) {
  fillList("#generated-skills", items.map((skill) => ({
    title: skill.title || skill.label,
    summary: `${skill.purpose || "未提供用途说明"}\n能力标签：${(skill.capabilityLabels ?? []).join(", ") || "无"}\n验证：${skill.validation?.report?.ok ? "通过" : (skill.status === "validation_failed" ? "未通过" : "待查看")}\n来源：${skill.sourceKind ?? "unknown"}`,
    meta: `phase=${skill.lifecycle?.phase ?? skill.status} · sourceTask=${skill.sourceTaskId ?? "unknown"} · sourceRun=${skill.sourceRunId ?? "unknown"} · runtime=${skill.runtimeKind ?? "unknown"} · protocol=${skill.protocolVersion ?? "unknown"}`,
    detailUrl: `/api/generated-skills/${skill.id}`,
  })), "当前还没有自动生成的 skill package。");
}

function renderExternalSkills(items) {
  fillList("#external-skills", items.map((skill) => ({
    title: skill.title || skill.id,
    summary: `${skill.description || "未提供说明"}\nentry=${skill.entry || "unknown"}`,
    meta: `runtime=${skill.runtime || "custom"} · cwd=${skill.cwd}`,
    detailUrl: `/api/external-skills/${skill.id}`,
  })), "当前还没有发现外部 skill。");
}

function renderToolApprovalRequests(items, actions) {
  fillList("#tool-approval-requests", items.map((item) => ({
    title: `${item.title || item.skillId || item.id} · ${item.status}`,
    summary: `${item.riskReason || "unknown"}\nentry=${item.entry || "unknown"}\ncwd=${item.cwd || "unknown"}`,
    meta: `kind=${item.kind} · runtime=${item.runtime || "custom"} · requestedAt=${item.requestedAt || item.createdAt || "unknown"}`,
    detailUrl: `/api/tool-approval-requests/${item.id}`,
    actions: item.status === "pending"
      ? [
          {
            label: "批准并运行",
            onClick: async () => {
              await actions.runAction(async () => {
                await actions.request(`/api/tool-approval-requests/${item.id}/approve`, { method: "POST" });
              }, `已批准外部 skill 请求 ${item.id}。`);
            },
          },
          {
            label: "拒绝",
            className: "danger-button",
            onClick: async () => {
              await actions.runAction(async () => {
                await actions.request(`/api/tool-approval-requests/${item.id}/reject`, { method: "POST" });
              }, `已拒绝外部 skill 请求 ${item.id}。`);
            },
          },
        ]
      : [],
  })), "当前没有待处理的外部 skill 运行审批请求。");
}

function renderCapabilityRegistry(items) {
  fillList("#capability-registry", items.map((item) => ({
    title: item.id,
    summary: item.description,
    meta: `owner=${item.owner} · kind=${item.kind} · source=${item.sourceType ?? "builtin"} · sourceKind=${item.sourceKind ?? "builtin"} · defaultProfile=${item.defaultProfile ?? "host"} · approvalRequired=${item.approvalRequired} · risk=${item.riskLevel ?? "low"} · readOnly=${item.readOnly ?? true}`,
  })), "当前没有注册能力。");
}

function renderProfiles(items) {
  fillList("#profile-list", items.map((profile) => ({
    title: profile.label,
    summary: `${profile.description}\nallowedCapabilities=${(profile.allowedCapabilities ?? []).join(", ") || "无"}`,
    meta: `id=${profile.id} · network=${profile.network} · writes=${profile.writes}`,
  })), "当前没有 profile。");
  fillNotes("#permission-notes", [
    "开发期执行默认走本机进程，不再依赖 Neo profile。",
    "capability request 仍作为工具与技能调用的统一入口保留。",
  ]);
}

function renderChatAccess(data) {
  const access = data.chatAccess ?? {};
  fillKv("#chat-access-summary", [
    { label: "模式", value: access.mode ?? "lan_guest" },
    { label: "设备绑定", value: access.bindingRequired === true ? "启用" : "关闭" },
    { label: "入口", value: "/chat" },
  ]);
}

function syncMemorySessionOptions(sessions) {
  const current = els.memoryTraceSession.value;
  els.memoryTraceSession.innerHTML = "";
  const empty = document.createElement("option");
  empty.value = "";
  empty.textContent = "不指定会话";
  els.memoryTraceSession.append(empty);
  (sessions ?? []).slice(0, 50).forEach((session) => {
    const option = document.createElement("option");
    option.value = session.id;
    option.textContent = `${session.title || session.id} (${session.id})`;
    els.memoryTraceSession.append(option);
  });
  els.memoryTraceSession.value = (sessions ?? []).some((item) => item.id === current) ? current : "";
}

function renderMemory(data) {
  const memoryStatus = data.memory?.status ?? {};
  const events = data.memory?.events ?? [];
  fillKv("#memory-summary", [
    { label: "后端", value: memoryStatus.backend ?? "unknown" },
    { label: "启用状态", value: memoryStatus.enabled ? "已启用" : "未启用" },
    { label: "Ready", value: memoryStatus.ready ? "true" : "false" },
  ]);
  fillList("#memory-health", [
    {
      title: "长期记忆关闭",
      summary: memoryStatus.reason || "开发期不启用外部长期记忆后端。",
      meta: `backend=${memoryStatus.backend ?? "disabled"}`,
    },
  ], "当前没有长期记忆探测信息。");
  fillList("#memory-events", events.map((item) => ({
    title: `${item.type} · ${item.entity?.id ?? "unknown"}`,
    summary: toPrettyJson(item.payload ?? {}),
    meta: item.timestamp ? new Date(item.timestamp).toLocaleString() : item.eventId,
  })), "当前还没有记忆事件。");
  $("#memory-status-raw").textContent = toPrettyJson(memoryStatus);
  syncMemorySessionOptions(data.sessions ?? []);
}

function renderDiagnostics(data) {
  fillKv("#diagnostics", [
    { label: "健康检查", value: S.health.ok ? "ok" : "failed" },
    { label: "Dashboard 接口", value: "GET /api/dashboard" },
    { label: "Provider 配置", value: "GET /api/actions + POST /api/actions/execute" },
    { label: "Docker 驱动", value: data.sandbox?.driver ?? "unknown" },
    { label: "长期记忆后端", value: data.memory?.status?.backend ?? "unknown" },
    { label: "长期记忆监控", value: data.memory?.status?.dashboard?.url ?? "未配置" },
  ]);
  fillKv("#paths", [
    { label: "rootDir", value: data.paths.rootDir },
    { label: "dataDir", value: data.paths.dataDir },
    { label: "runtimeDir", value: data.paths.runtimeDir },
    { label: "longTermMemoryDir", value: data.paths.longTermMemoryDir ?? "unknown" },
  ]);
}

export function appendLog(entry) {
  const stage = entry.payload?.stage ?? entry.type ?? "event";
  const line = `[${new Date(entry.timestamp).toLocaleTimeString()}] ${stage}: ${entry.message}`;
  if (els.logOutput.textContent.includes("还没有选中的运行。")) {
    els.logOutput.textContent = line;
    return;
  }
  els.logOutput.textContent += `\n${line}`;
  els.logOutput.scrollTop = els.logOutput.scrollHeight;
}

export function renderRunTrace(run) {
  const stages = Array.isArray(run?.stages) ? run.stages : [];
  const traces = stages
    .map((stage) => {
      const output = stage?.output ?? {};
      const trace = output?.meta?.trace ?? output?.trace ?? null;
      if (!trace) {
        return null;
      }
      return {
        stage: stage.name,
        status: stage.status,
        providerId: output.providerId ?? null,
        model: output.model ?? null,
        error: output.error ?? null,
        tokenUsage: output?.meta?.tokenUsage ?? output?.meta?.files?.tokenUsage ?? null,
        trace,
      };
    })
    .filter(Boolean);
  if (!traces.length) {
    els.logTraceMeta.textContent = "当前运行没有可展示的 planner trace。";
    els.logTraceOutput.textContent = "当前运行没有可展示的 planner trace。";
    return;
  }
  els.logTraceMeta.textContent = `已载入 ${traces.length} 个 planner trace 阶段。`;
  els.logTraceOutput.textContent = toPrettyJson(traces);
}

export function renderAll(data, actions) {
  renderStats(data);
  renderHealth(data);
  renderRunningRuns("#running-runs", data.runningRuns ?? []);
  renderDashboardAttention(data);
  renderDashboardSessions(data.sessions ?? []);
  renderSandbox("#dashboard-sandbox", data.sandbox, 4);
  renderSceneWelcome(data);
  renderSessions(data.sessions ?? []);
  renderSceneCapabilities(data);
  renderPublished("#published-skills", data.publishedSkills ?? []);
  renderPublished("#published-skills-compact", data.publishedSkills ?? [], true);
  renderProviders(data.providers ?? []);
  renderPlatformOverview(data);
  renderIntel(data.intel ?? [], actions);
  renderTasks(data.tasks ?? [], actions);
  renderRunningRuns("#runs-active", data.runningRuns ?? []);
  renderRuns(data.runs ?? [], data.tasks ?? [], actions);
  renderApprovals(data.approvals ?? [], actions);
  renderGenerated(data.generatedSkills ?? []);
  renderExternalSkills(data.externalSkills ?? []);
  renderToolApprovalRequests(data.toolApprovalRequests ?? [], actions);
  renderActionAudits(data.actionAudits ?? []);
  renderTaskGraphs(data.taskGraphs ?? []);
  renderProposals(data.proposals ?? []);
  renderCapabilityRegistry(data.skills ?? []);
  renderProfiles(data.profiles ?? []);
  renderSandbox("#sandbox-runtime", data.sandbox, 8);
  renderHostBridgePending(data.pendingHostBridge ?? [], actions);
  renderChatAccess(data, actions);
  renderMemory(data);
  renderDiagnostics(data);
}
