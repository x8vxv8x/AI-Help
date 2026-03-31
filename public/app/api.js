export async function request(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(error.detail ?? error.error ?? "Request failed");
  }
  return response.json();
}

export async function uploadForm(url, formData) {
  const response = await fetch(url, {
    method: "POST",
    body: formData,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(error.detail ?? error.error ?? "Request failed");
  }
  return response.json();
}

export async function executeAction(actionId, targetType, targetId = null, payload = {}) {
  return request("/api/actions/execute", {
    method: "POST",
    body: JSON.stringify({
      actionId,
      targetType,
      targetId,
      payload,
    }),
  });
}
