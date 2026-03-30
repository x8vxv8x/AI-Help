const taskForm = document.querySelector("#task-form");
const refreshButton = document.querySelector("#refresh-button");
const providerSelect = document.querySelector("#provider-select");
const providerConfigForm = document.querySelector("#provider-config-form");
const providerConfigSelect = document.querySelector("#provider-config-select");
const providerModelInput = document.querySelector("#provider-model-input");
const providerBaseUrlInput = document.querySelector("#provider-base-url-input");
const providerApiKeyInput = document.querySelector("#provider-api-key-input");
const providerTestButton = document.querySelector("#provider-test-button");
const providerTestResult = document.querySelector("#provider-test-result");
const intelForm = document.querySelector("#intel-form");
const statsRoot = document.querySelector("#stats");
const intelRoot = document.querySelector("#intel");
const tasksRoot = document.querySelector("#tasks");
const runsRoot = document.querySelector("#runs");
const providerList = document.querySelector("#provider-list");
const profileList = document.querySelector("#profile-list");
const skillList = document.querySelector("#skill-list");
const logOutput = document.querySelector("#log-output");
const intelTemplate = document.querySelector("#intel-template");
const taskTemplate = document.querySelector("#task-template");
const runTemplate = document.querySelector("#run-template");
let activeLogStream = null;
let currentProviders = [];

async function request(url, options = {}) {
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
    },
    ...options,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ error: "Request failed" }));
    throw new Error(error.error ?? "Request failed");
  }

  return response.json();
}

function renderStats(intel, tasks, runs) {
  const reviewing = runs.filter((run) => run.decision === "needs_human_review").length;
  const archived = runs.filter((run) => run.decision === "archive").length;
  const queued = tasks.filter((task) => task.status === "queued").length;

  statsRoot.innerHTML = "";
  [
    ["情报事件", intel.length],
    ["任务总数", tasks.length],
    ["待运行", queued],
    ["待人工复核", reviewing],
    ["归档", archived],
  ].forEach(([label, value]) => {
    const card = document.createElement("div");
    card.className = "stat";
    card.innerHTML = `<strong>${value}</strong><span>${label}</span>`;
    statsRoot.append(card);
  });
}

function renderProviders(providers) {
  currentProviders = providers;
  const currentTaskProvider = providerSelect.value;
  const currentConfigProvider = providerConfigSelect.value;
  providerSelect.innerHTML = "";
  providerConfigSelect.innerHTML = "";
  providerList.innerHTML = "";

  providers.forEach((provider) => {
    const taskOption = document.createElement("option");
    taskOption.value = provider.id;
    taskOption.textContent = `${provider.label} (${provider.configured ? "已配置" : "未配置"})`;
    providerSelect.append(taskOption);

    const configOption = document.createElement("option");
    configOption.value = provider.id;
    configOption.textContent = provider.label;
    providerConfigSelect.append(configOption);

    const item = document.createElement("li");
    const tested = provider.lastTestedAt ? `最近测试: ${provider.lastTestStatus ?? "未知"} / ${provider.lastTestedAt}` : "还没有测试记录";
    item.innerHTML = `
      <strong>${provider.label}</strong>
      <div class="status">${provider.model}</div>
      <p>${provider.configured ? "已配置，可尝试真实调用。" : "未配置，运行时会直接报错。"}</p>
      <small>${tested}</small>
    `;
    providerList.append(item);
  });

  providerSelect.value = providers.some((item) => item.id === currentTaskProvider)
    ? currentTaskProvider
    : (providers.find((item) => item.id === "deepseek")?.id ?? providers[0]?.id ?? "");
  providerConfigSelect.value = providers.some((item) => item.id === currentConfigProvider)
    ? currentConfigProvider
    : (providers.find((item) => item.id === "deepseek")?.id ?? providers[0]?.id ?? "");

  syncProviderConfigForm();
}

function renderProfiles(profiles) {
  profileList.innerHTML = "";
  profiles.forEach((profile) => {
    const item = document.createElement("li");
    item.innerHTML = `
      <strong>${profile.label}</strong>
      <p>${profile.description}</p>
      <small>${profile.network} / ${profile.writes ? "可写" : "只读"}</small>
    `;
    profileList.append(item);
  });
}

function renderSkills(skills) {
  skillList.innerHTML = "";
  skills.forEach((skill) => {
    const item = document.createElement("li");
    item.innerHTML = `
      <strong>${skill.name}</strong>
      <p>${skill.description}</p>
      <small>${skill.permissionLevel}</small>
    `;
    skillList.append(item);
  });
}

function renderIntel(intel) {
  intelRoot.innerHTML = "";
  if (intel.length === 0) {
    intelRoot.innerHTML = "<p>还没有情报事件，可以先手动录入几条关注方向。</p>";
    return;
  }

  intel.forEach((item) => {
    const node = intelTemplate.content.firstElementChild.cloneNode(true);
    node.querySelector('[data-field="title"]').textContent = item.title;
    node.querySelector('[data-field="summary"]').textContent = item.summary;
    node.querySelector('[data-field="meta"]').textContent = `${item.category} · ${item.relevance}相关 · ${item.status} · ${item.source}`;

    const button = node.querySelector('[data-action="promote"]');
    if (item.status === "promoted") {
      button.disabled = true;
      button.textContent = "已转任务";
    } else {
      button.addEventListener("click", async () => {
        await request(`/api/intel/${item.id}/promote`, {
          method: "POST",
          body: JSON.stringify({}),
        });
        await loadDashboard();
      });
    }
    intelRoot.append(node);
  });
}

function renderTasks(tasks) {
  tasksRoot.innerHTML = "";
  if (tasks.length === 0) {
    tasksRoot.innerHTML = "<p>还没有任务，先创建一个实验目标。</p>";
    return;
  }

  tasks.forEach((task) => {
    const node = taskTemplate.content.firstElementChild.cloneNode(true);
    node.querySelector('[data-field="title"]').textContent = task.title;
    node.querySelector('[data-field="goal"]').textContent = task.goal;
    node.querySelector('[data-field="meta"]').textContent = `${task.riskLevel} 风险 · ${task.status} · 提供商 ${task.preferredProvider}`;
    node.querySelector('[data-action="run"]').addEventListener("click", async () => {
      await request("/api/runs", {
        method: "POST",
        body: JSON.stringify({
          taskId: task.id,
          providerId: task.preferredProvider,
          profileId: "restricted",
        }),
      });
      await loadDashboard();
    });
    tasksRoot.append(node);
  });
}

function renderRuns(runs, tasks) {
  runsRoot.innerHTML = "";
  if (runs.length === 0) {
    runsRoot.innerHTML = "<p>还没有运行记录。</p>";
    return;
  }

  runs.forEach((run) => {
    const task = tasks.find((item) => item.id === run.taskId);
    const node = runTemplate.content.firstElementChild.cloneNode(true);
    node.querySelector('[data-field="title"]').textContent = task?.title ?? run.taskId;
    node.querySelector('[data-field="decision"]').textContent = run.decision ?? "运行中";
    const latestStage = run.stages?.find((stage) => stage.name === "evaluation");
    const mode = latestStage?.output?.mode ? ` · ${latestStage.output.mode}` : "";
    node.querySelector('[data-field="meta"]').textContent = `${run.providerId}${mode} · ${run.profileId} · ${new Date(run.updatedAt).toLocaleString()}`;
    node.querySelector('[data-field="stages"]').textContent = JSON.stringify(run.stages, null, 2);
    node.querySelector('[data-action="logs"]').addEventListener("click", () => {
      openLogStream(run.id);
    });
    runsRoot.append(node);
  });
}

function syncProviderConfigForm() {
  const provider = currentProviders.find((item) => item.id === providerConfigSelect.value) ?? currentProviders[0];
  if (!provider) {
    return;
  }
  providerModelInput.value = provider.model ?? "";
  providerBaseUrlInput.value = provider.baseUrl ?? "";
  providerApiKeyInput.value = "";
  const keyHint = provider.apiKeyRequired ? "该厂商需要 API Key。" : "本地模型连接通常不需要 API Key。";
  providerTestResult.textContent = provider.lastTestMessage
    ? `最近测试: ${provider.lastTestMessage}`
    : `还没有进行连接测试。${keyHint}`;
  providerTestResult.className = provider.lastTestStatus === "failed" ? "inline-note danger" : "inline-note";
}

async function saveProviderConfig() {
  const payload = {
    providerId: providerConfigSelect.value,
    model: providerModelInput.value.trim(),
    baseUrl: providerBaseUrlInput.value.trim(),
    apiKey: providerApiKeyInput.value,
  };
  await request("/api/provider-config", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  providerApiKeyInput.value = "";
  providerTestResult.textContent = "配置已保存。";
  providerTestResult.className = "inline-note";
  await loadDashboard();
}

async function testProviderConnection() {
  providerTestButton.disabled = true;
  providerTestResult.textContent = "正在测试连接...";
  providerTestResult.className = "inline-note";
  try {
    const result = await request("/api/provider-test", {
      method: "POST",
      body: JSON.stringify({
        providerId: providerConfigSelect.value,
        model: providerModelInput.value.trim(),
        baseUrl: providerBaseUrlInput.value.trim(),
        apiKey: providerApiKeyInput.value,
      }),
    });
    const latency = result.latencyMs ? `，耗时 ${result.latencyMs}ms` : "";
    providerTestResult.textContent = `${result.ok ? "连接成功" : "连接失败"}: ${result.message}${latency}`;
    providerTestResult.className = result.ok ? "inline-note success" : "inline-note danger";
    await loadDashboard();
  } catch (error) {
    providerTestResult.textContent = `连接失败: ${error.message}`;
    providerTestResult.className = "inline-note danger";
  } finally {
    providerTestButton.disabled = false;
  }
}

function appendLogLine(entry) {
  const line = `[${new Date(entry.timestamp).toLocaleTimeString()}] ${entry.stage}: ${entry.message}`;
  if (logOutput.textContent.includes("还没有选中的运行。")) {
    logOutput.textContent = line;
    return;
  }
  logOutput.textContent += `\n${line}`;
  logOutput.scrollTop = logOutput.scrollHeight;
}

async function openLogStream(runId) {
  if (activeLogStream) {
    activeLogStream.close();
  }

  const run = await request(`/api/runs/${runId}`);
  logOutput.textContent = "";
  (run.logs ?? []).forEach((entry) => appendLogLine(entry));

  activeLogStream = new EventSource(`/api/runs/${runId}/events`);
  activeLogStream.onmessage = (event) => {
    const entry = JSON.parse(event.data);
    appendLogLine(entry);
    if (entry.final) {
      activeLogStream.close();
      activeLogStream = null;
      loadDashboard().catch(() => {});
    }
  };
  activeLogStream.onerror = () => {
    if (activeLogStream) {
      activeLogStream.close();
      activeLogStream = null;
    }
  };
}

async function loadDashboard() {
  const data = await request("/api/dashboard");
  renderStats(data.intel, data.tasks, data.runs);
  renderIntel(data.intel);
  renderProviders(data.providers);
  renderProfiles(data.profiles);
  renderSkills(data.skills);
  renderTasks(data.tasks);
  renderRuns(data.runs, data.tasks);
}

taskForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(taskForm);
  const payload = Object.fromEntries(formData.entries());
  await request("/api/tasks", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  taskForm.reset();
  await loadDashboard();
});

intelForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(intelForm);
  const payload = Object.fromEntries(formData.entries());
  await request("/api/intel", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  intelForm.reset();
  await loadDashboard();
});

providerConfigForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  await saveProviderConfig();
});

providerConfigSelect.addEventListener("change", () => {
  syncProviderConfigForm();
});

providerTestButton.addEventListener("click", () => {
  testProviderConnection();
});

refreshButton.addEventListener("click", () => loadDashboard());

loadDashboard().catch((error) => {
  runsRoot.innerHTML = `<p class="danger">${error.message}</p>`;
});
