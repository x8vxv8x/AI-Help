import { executeAction, request } from "./api.js";
import { META, S, els, setView, showFeedback } from "./context.js";
import { appendLog, renderAll, renderRunTrace, syncProviderForm } from "./renderers.js";

async function loadHealth() {
  try {
    S.health = await request("/api/health");
  } catch {
    S.health = { ok: false };
  }
}

async function loadDashboard() {
  await loadHealth();
  S.dashboard = await request("/api/dashboard");
  renderAll(S.dashboard, {
    openLogStream,
    request,
    executeAction,
    runAction,
    showFeedback,
  });
}

async function runMemoryTrace() {
  els.memoryTraceResult.textContent = "正在执行 trace ...";
  els.memoryTraceResult.className = "inline-note";
  try {
    const payload = await request("/api/memory/trace", {
      method: "POST",
      body: JSON.stringify({
        query: els.memoryTraceQuery.value.trim(),
        sessionId: els.memoryTraceSession.value || null,
        limit: 8,
      }),
    });
    els.memoryTraceOutput.textContent = JSON.stringify(payload ?? {}, null, 2);
    els.memoryTraceResult.textContent = payload.ok ? "trace 执行成功。" : `trace 执行失败：${payload.payload?.error ?? payload.reason ?? "unknown"}`;
    els.memoryTraceResult.className = payload.ok ? "inline-note success" : "inline-note danger";
  } catch (error) {
    els.memoryTraceResult.textContent = `trace 执行失败：${error.message}`;
    els.memoryTraceResult.className = "inline-note danger";
  }
}

async function saveProviderConfig() {
  const result = await executeAction("provider.save_config", "provider", els.providerConfigSelect.value, {
    model: els.providerModelInput.value.trim(),
    baseUrl: els.providerBaseUrlInput.value.trim(),
    apiKey: els.providerApiKeyInput.value,
  });
  els.providerApiKeyInput.value = "";
  els.providerTestResult.textContent = result.message || "配置已保存。";
  els.providerTestResult.className = "inline-note";
  await loadDashboard();
}

async function testProviderConnection() {
  els.providerTestButton.disabled = true;
  els.providerTestResult.textContent = "正在测试连接...";
  els.providerTestResult.className = "inline-note";
  try {
    const result = await executeAction("provider.test", "provider", els.providerConfigSelect.value, {
      model: els.providerModelInput.value.trim(),
      baseUrl: els.providerBaseUrlInput.value.trim(),
      apiKey: els.providerApiKeyInput.value,
    });
    const test = result.data?.test ?? {};
    const latency = test.latencyMs ? `，耗时 ${test.latencyMs}ms` : "";
    els.providerTestResult.textContent = `${test.ok ? "连接成功" : "连接失败"}: ${test.message ?? result.message}${latency}`;
    els.providerTestResult.className = test.ok ? "inline-note success" : "inline-note danger";
    await loadDashboard();
  } catch (error) {
    els.providerTestResult.textContent = `连接失败: ${error.message}`;
    els.providerTestResult.className = "inline-note danger";
  } finally {
    els.providerTestButton.disabled = false;
  }
}

async function openLogStream(runId) {
  S.selectedRunId = runId;
  setView("platform-logs");
  window.location.hash = "platform-logs";
  if (S.stream) {
    S.stream.close();
  }
  const detail = await request(`/api/runs/${runId}`);
  const run = detail?.entity ?? {};
  const runState = run?.state ?? {};
  els.logMeta.textContent = `当前查看运行：${runId} · status=${runState.label ?? run.status} · profile=${run.profileId} · provider=${run.providerId}`;
  els.logOutput.textContent = "";
  renderRunTrace(run);
  const logs = run.logs ?? [];
  logs.forEach((entry) => appendLog(entry));
  if (runState.terminal || logs.some((entry) => entry.final)) {
    S.stream = null;
    return;
  }
  S.stream = new EventSource(`/api/runs/${runId}/events`);
  S.stream.onmessage = (event) => {
    const entry = JSON.parse(event.data);
    appendLog(entry);
    request(`/api/runs/${runId}`).then((detailPayload) => {
      renderRunTrace(detailPayload?.entity ?? {});
    }).catch(() => {});
    if (entry.final || entry.state?.terminal) {
      S.stream.close();
      S.stream = null;
      loadDashboard().catch(() => {});
    }
  };
  S.stream.onerror = () => {
    if (!S.stream) {
      return;
    }
    S.stream.close();
    S.stream = null;
  };
}

async function runAction(action, successMessage = null, reload = true) {
  try {
    await action();
    if (reload) {
      await loadDashboard();
    }
    if (successMessage) {
      showFeedback(successMessage);
    }
  } catch (error) {
    showFeedback(error.message, "danger");
    throw error;
  }
}

async function cleanupIntel() {
  els.intelCleanupButton.disabled = true;
  try {
    const result = await executeAction("intel.cleanup", "intel_collection", null, {
      mode: els.intelCleanupMode.value,
    });
    els.intelCleanupResult.textContent = result.message || `已移除 ${result.data?.removed ?? 0} 条情报，模式：${result.data?.mode ?? els.intelCleanupMode.value}`;
    els.intelCleanupResult.className = "inline-note success";
    await loadDashboard();
  } catch (error) {
    els.intelCleanupResult.textContent = error.message;
    els.intelCleanupResult.className = "inline-note danger";
  } finally {
    els.intelCleanupButton.disabled = false;
  }
}

function bindEvents() {
  els.taskForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(els.taskForm).entries());
    data.metadata = {
      debugPlanner: Boolean(els.taskPlannerDebug?.checked),
    };
    await runAction(async () => {
      await request("/api/tasks", { method: "POST", body: JSON.stringify(data) });
      els.taskForm.reset();
      if (els.taskPlannerDebug) {
        els.taskPlannerDebug.checked = false;
      }
    }, "任务已创建。");
  });
  els.intelForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(els.intelForm).entries());
    await runAction(async () => {
      await request("/api/intel", { method: "POST", body: JSON.stringify(data) });
      els.intelForm.reset();
    }, "情报事件已加入情报池。");
  });

  els.providerConfigSelect.addEventListener("change", syncProviderForm);
  els.providerConfigForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    await runAction(saveProviderConfig, "模型配置已保存。", false);
  });
  els.providerTestButton.addEventListener("click", testProviderConnection);
  els.intelCleanupButton.addEventListener("click", cleanupIntel);
  els.memoryTraceForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    await runMemoryTrace();
  });
  els.refresh.addEventListener("click", () => {
    runAction(loadDashboard, "已刷新控制台。", false).catch(() => {});
  });

  els.nav.forEach((item) => item.addEventListener("click", () => {
    setView(item.dataset.view);
    window.location.hash = item.dataset.view;
  }));

  window.addEventListener("hashchange", () => {
    const view = window.location.hash.replace("#", "");
    if (META[view]) {
      setView(view);
    }
  });
}

export function bootstrapApp() {
  bindEvents();
  const initialView = window.location.hash.replace("#", "");
  setView(META[initialView] ? initialView : "dashboard");
  loadDashboard().catch((error) => showFeedback(error.message, "danger"));
}
