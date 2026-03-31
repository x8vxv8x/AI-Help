import { $, els } from "./context.js";

async function fetchJson(url) {
  const response = await fetch(url);
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(error.detail ?? error.error ?? "Request failed");
  }
  return response.json();
}

export function makeCard({ title, summary = "", meta = "", actions = [], detailUrl = "", detailData = null }) {
  const node = els.template.content.firstElementChild.cloneNode(true);
  const titleNode = node.querySelector('[data-field="title"]');
  const summaryNode = node.querySelector('[data-field="summary"]');
  const metaNode = node.querySelector('[data-field="meta"]');
  titleNode.textContent = title;
  summaryNode.textContent = summary;
  metaNode.textContent = meta;
  titleNode.title = title || "";
  summaryNode.title = summary || "";
  metaNode.title = meta || "";
  const actionsRoot = node.querySelector('[data-field="actions"]');
  if (summary || meta || detailUrl || detailData) {
    const detailNode = document.createElement("pre");
    detailNode.className = "entity-detail";
    detailNode.hidden = true;
    node.append(detailNode);
    const detailButton = document.createElement("button");
    detailButton.type = "button";
    detailButton.textContent = "详情";
    detailButton.className = "secondary-button";
    let loaded = Boolean(detailData);
    if (loaded) {
      detailNode.textContent = JSON.stringify(detailData, null, 2);
    }
    detailButton.addEventListener("click", async () => {
      const expanded = node.classList.toggle("expanded");
      detailButton.textContent = expanded ? "收起" : "详情";
      detailNode.hidden = !expanded;
      if (!expanded || loaded || !detailUrl) {
        return;
      }
      detailNode.textContent = "正在加载详情...";
      try {
        const payload = await fetchJson(detailUrl);
        detailNode.textContent = JSON.stringify(payload ?? {}, null, 2);
        loaded = true;
      } catch (error) {
        detailNode.textContent = `详情加载失败: ${error.message}`;
      }
    });
    actionsRoot.append(detailButton);
  }
  actions.forEach((action) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = action.label;
    if (action.className) button.className = action.className;
    if (action.disabled) button.disabled = true;
    if (action.onClick) button.addEventListener("click", action.onClick);
    actionsRoot.append(button);
  });
  if (!actionsRoot.children.length) actionsRoot.remove();
  return node;
}

export function fillList(selector, cards, emptyText) {
  const root = $(selector);
  root.innerHTML = "";
  if (!cards.length) {
    root.append(makeCard({ title: "暂无数据", summary: emptyText }));
    return;
  }
  cards.forEach((card) => root.append(makeCard(card)));
}

export function fillKv(selector, items) {
  const root = $(selector);
  root.innerHTML = "";
  items.forEach((item) => {
    const node = document.createElement("div");
    node.className = "kv-item";
    node.innerHTML = `<strong>${item.label}</strong><span>${item.value}</span>`;
    root.append(node);
  });
}

export function fillNotes(selector, items) {
  const root = $(selector);
  root.innerHTML = "";
  items.forEach((text) => {
    const node = document.createElement("div");
    node.className = "note-item";
    node.textContent = text;
    root.append(node);
  });
}

export function toPrettyJson(value) {
  return JSON.stringify(value ?? {}, null, 2);
}

export function getRunState(run) {
  return run?.state ?? {};
}

export function getApprovalState(approval) {
  return approval?.state ?? {};
}

export function getTaskState(task) {
  return task?.state ?? {};
}

export function isPendingApproval(approval) {
  return getApprovalState(approval).pending ?? approval?.status === "pending";
}
