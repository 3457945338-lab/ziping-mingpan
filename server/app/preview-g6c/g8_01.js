const G801 = {
  user: null,
  history: [],
  nextCursor: null,
  pendingSaveMode: null,
  open: false,
  trigger: null,
};
const SESSION_HINT = "g801_session_hint";

const bridge = window.__G6C_G801_BRIDGE__;
const byId = (id) => document.getElementById(id);

class G801RequestError extends Error {
  constructor(message, status, code) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function g801Request(url, options = {}) {
  const method = options.method || "GET";
  const headers = { Accept: "application/json" };
  let body;
  if (method !== "GET") {
    headers["Content-Type"] = "application/json; charset=utf-8";
    headers["X-G8-01-CSRF"] = "1";
    body = JSON.stringify(options.body || {});
  }
  const response = await fetch(url, {
    method,
    headers,
    body,
    credentials: "same-origin",
  });
  const payload = await response.json();
  if (!response.ok || !payload.ok) {
    throw new G801RequestError(
      payload.error || `HTTP ${response.status}`,
      response.status,
      payload.code || "",
    );
  }
  return payload;
}

function setStatus(text, error = false) {
  const node = byId("g801-status");
  node.textContent = text || "";
  node.dataset.state = error ? "error" : "";
}

function setTab(tab) {
  document.querySelectorAll("[data-g801-tab]").forEach((button) => {
    const active = button.dataset.g801Tab === tab;
    button.classList.toggle("is-on", active);
    button.setAttribute("aria-pressed", String(active));
  });
  byId("g801-login-form").hidden = tab !== "login";
  byId("g801-register-form").hidden = tab !== "register";
}

function renderAuthState() {
  const loggedIn = Boolean(G801.user);
  window.__G801_LOGGED_IN__ = loggedIn;
  if (loggedIn) localStorage.setItem(SESSION_HINT, "1");
  else localStorage.removeItem(SESSION_HINT);
  byId("g801-anonymous").hidden = loggedIn;
  byId("g801-authenticated").hidden = !loggedIn;
  if (loggedIn) {
    byId("g801-login-display").textContent = G801.user.login_id;
    const en = Boolean(window.__G6C_I18N__?.isEn());
    byId("g801-open").textContent = en ? `Account · ${G801.user.login_id}` : `账号 · ${G801.user.login_id}`;
  } else {
    const en = Boolean(window.__G6C_I18N__?.isEn());
    byId("g801-open").textContent = en ? "Sign In / History" : "登录 / 历史";
    byId("g801-history").replaceChildren();
    byId("g801-load-more").hidden = true;
    G801.nextCursor = null;
  }
  bridge?.refreshSaveButtons(loggedIn);
}

function panelOpen(mode = null, trigger = null) {
  G801.pendingSaveMode = mode;
  G801.trigger = trigger || document.activeElement;
  bridge?.closeAiPanel();
  const nav = document.querySelector(".nav");
  const toggle = document.querySelector(".nav__toggle");
  nav?.classList.remove("is-open");
  document.body.classList.remove("nav-locked");
  if (toggle) {
    toggle.setAttribute("aria-expanded", "false");
    toggle.innerHTML =
      '<svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M2 5h14M2 13h14" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>';
  }
  byId("g801-account-panel").hidden = false;
  byId("g7ai-scrim").hidden = false;
  document.documentElement.classList.add("g801-panel-open");
  G801.open = true;
  renderAuthState();
  if (G801.user) loadHistory(true).catch(showError);
  else byId("g801-login-id").focus({ preventScroll: true });
}

function panelClose() {
  G801.open = false;
  byId("g801-account-panel").hidden = true;
  document.documentElement.classList.remove("g801-panel-open");
  if (!bridge?.isAiPanelOpen()) byId("g7ai-scrim").hidden = true;
  if (G801.trigger?.isConnected) {
    G801.trigger.focus({ preventScroll: true });
  }
}

function showError(error) {
  setStatus(error?.message || "操作失败。", true);
}

function historyCard(item) {
  const article = document.createElement("article");
  article.className = "g801-history-card";
  article.dataset.recordId = item.id;

  const header = document.createElement("header");
  const title = document.createElement("strong");
  title.textContent = item.title;
  const kind = document.createElement("small");
  kind.textContent = item.kind === "pair" ? "双盘" : "单盘";
  header.append(title, kind);

  const summary = document.createElement("p");
  const dimensions = item.report_summary?.dimension_count || 13;
  const words = item.report_summary?.word_count ?? 0;
  summary.textContent = `${dimensions} 维 · ${words} 字 · ${item.updated_at.replace("T", " ")}`;
  if (item.note) {
    const note = document.createElement("p");
    note.textContent = `备注：${item.note}`;
    article.append(header, summary, note);
  } else {
    article.append(header, summary);
  }

  const actions = document.createElement("div");
  actions.className = "g801-card-actions";
  const load = document.createElement("button");
  load.type = "button";
  load.dataset.action = "load";
  load.textContent = "载入报告";
  const edit = document.createElement("button");
  edit.type = "button";
  edit.dataset.action = "edit";
  edit.textContent = "修改备注";
  const remove = document.createElement("button");
  remove.type = "button";
  remove.dataset.action = "delete";
  remove.textContent = "删除";
  actions.append(load, edit, remove);
  article.append(actions);
  return article;
}

async function loadHistory(reset = true) {
  if (!G801.user) return;
  setStatus("正在读取历史…");
  const cursor = reset ? "" : G801.nextCursor || "";
  const payload = await g801Request(
    `/api/g8-01/history?limit=20${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ""}`,
  );
  G801.history = reset
    ? payload.items || []
    : [...G801.history, ...(payload.items || [])];
  G801.nextCursor = payload.next_cursor || null;
  const root = byId("g801-history");
  root.replaceChildren();
  if (!G801.history.length) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "还没有云端历史。生成报告后可主动保存。";
    root.append(empty);
  } else {
    G801.history.forEach((item) => root.append(historyCard(item)));
  }
  byId("g801-load-more").hidden = !G801.nextCursor;
  setStatus("");
}

async function refreshSession() {
  if (localStorage.getItem(SESSION_HINT) !== "1") {
    G801.user = null;
    renderAuthState();
    return;
  }
  try {
    const payload = await g801Request("/api/g8-01/me");
    G801.user = payload.user;
  } catch (error) {
    if (error.status !== 401) throw error;
    localStorage.removeItem(SESSION_HINT);
    G801.user = null;
  }
  renderAuthState();
}

async function saveCurrentReport(mode = G801.pendingSaveMode || bridge?.currentMode() || "single") {
  if (!G801.user) {
    panelOpen(mode);
    setTab("login");
    setStatus("登录后可把当前报告保存到云端。");
    return;
  }
  if (!bridge) throw new Error("报告页面尚未就绪。");
  if (!bridge.hasCurrentReport(mode)) {
    throw new Error("请先生成单盘或双盘报告后再保存。");
  }
  const data = bridge.currentCloudPayload(mode);
  setStatus("正在保存当前报告…");
  const payload = await g801Request("/api/g8-01/history", {
    method: "POST",
    body: {
      kind: mode,
      title: mode === "pair" ? "我的双盘报告" : "我的单盘报告",
      birth_payload: data.birth_payload,
      method_payload: data.method_payload,
      note: "",
    },
  });
  G801.pendingSaveMode = null;
  await loadHistory();
  setStatus(`当前报告已保存到云端历史，记录 ID：${payload.history.id}`);
  return payload;
}

async function restoreRecord(recordId) {
  setStatus("正在恢复完整报告…");
  const payload = await g801Request(`/api/g8-01/history/${encodeURIComponent(recordId)}`);
  const item = payload.history;
  await bridge.restoreCloudReport(
    item.kind,
    item.report,
    item.birth_payload,
    item.method_payload,
  );
  panelClose();
}

async function editRecord(recordId) {
  const item = G801.history.find((entry) => entry.id === recordId);
  if (!item) return;
  const value = window.prompt("修改备注（最多 2000 字）", item.note || "");
  if (value === null) return;
  await g801Request(`/api/g8-01/history/${encodeURIComponent(recordId)}`, {
    method: "PATCH",
    body: { note: value },
  });
  setStatus("备注已更新。");
  await loadHistory();
}

async function deleteRecord(recordId) {
  if (!window.confirm("删除这条云端历史？此操作不可恢复。")) return;
  await g801Request(`/api/g8-01/history/${encodeURIComponent(recordId)}`, {
    method: "DELETE",
    body: {},
  });
  setStatus("历史记录已删除。");
  await loadHistory();
}

async function logoutAllDevices() {
  await g801Request("/api/g8-01/logout-all", {
    method: "POST",
    body: {},
  });
  G801.user = null;
  G801.history = [];
  renderAuthState();
  setStatus("已退出全部设备。");
}

async function logoutCurrentDevice() {
  await g801Request("/api/g8-01/logout", {
    method: "POST",
    body: {},
  });
  G801.user = null;
  G801.history = [];
  renderAuthState();
  setTab("login");
  setStatus("已退出当前设备。");
}

byId("g801-open").addEventListener("click", (event) => {
  panelOpen(null, event.currentTarget);
});
byId("g801-close").addEventListener("click", panelClose);
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && G801.open) {
    event.preventDefault();
    panelClose();
  }
});
window.addEventListener("g801:close-request", () => {
  if (G801.open) panelClose();
});

document.querySelectorAll("[data-g801-tab]").forEach((button) => {
  button.setAttribute(
    "aria-pressed",
    String(button.classList.contains("is-on")),
  );
  button.addEventListener("click", () => setTab(button.dataset.g801Tab));
});

byId("g801-privacy-consent").addEventListener("change", () => {
  byId("g801-register-submit").disabled =
    !byId("g801-privacy-consent").checked;
});

byId("g801-login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const payload = await g801Request("/api/g8-01/login", {
      method: "POST",
      body: {
        login_id: byId("g801-login-id").value,
        password: byId("g801-login-password").value,
      },
    });
    G801.user = payload.user;
    byId("g801-login-password").value = "";
    renderAuthState();
    await loadHistory();
    setStatus("登录成功。如需上传，请再次点击“保存当前报告”。");
  } catch (error) {
    showError(error);
  }
});

byId("g801-register-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const payload = await g801Request("/api/g8-01/register", {
      method: "POST",
      body: {
        login_id: byId("g801-register-id").value,
        password: byId("g801-register-password").value,
        privacy_consent: byId("g801-privacy-consent").checked,
        privacy_version: "2026-12-06-v1",
      },
    });
    G801.user = payload.user;
    byId("g801-register-password").value = "";
    renderAuthState();
    await loadHistory();
    setStatus("注册成功。如需上传，请再次点击“保存当前报告”。");
  } catch (error) {
    showError(error);
  }
});

document.addEventListener("click", async (event) => {
  const saveButton = event.target.closest("[data-g801-save]");
  if (saveButton) {
    event.preventDefault();
    try {
      await saveCurrentReport(saveButton.dataset.g801Save);
    } catch (error) {
      showError(error);
      panelOpen(saveButton.dataset.g801Save, saveButton);
    }
    return;
  }
  const action = event.target.closest("[data-action]");
  if (!action) return;
  const card = action.closest("[data-record-id]");
  if (!card) return;
  try {
    if (action.dataset.action === "load") await restoreRecord(card.dataset.recordId);
    if (action.dataset.action === "edit") await editRecord(card.dataset.recordId);
    if (action.dataset.action === "delete") await deleteRecord(card.dataset.recordId);
  } catch (error) {
    showError(error);
  }
});

byId("g801-save-panel").addEventListener("click", async () => {
  try {
    await saveCurrentReport(G801.pendingSaveMode || bridge?.currentMode() || "single");
  } catch (error) {
    showError(error);
  }
});
byId("g801-load-more").addEventListener("click", async () => {
  try {
    await loadHistory(false);
  } catch (error) {
    showError(error);
  }
});
byId("g801-logout").addEventListener("click", async () => {
  try {
    await logoutCurrentDevice();
  } catch (error) {
    showError(error);
  }
});
byId("g801-logout-all").addEventListener("click", async () => {
  try {
    await logoutAllDevices();
  } catch (error) {
    showError(error);
  }
});
byId("g801-clear-history").addEventListener("click", async () => {
  if (!window.confirm("清空当前账号的全部历史？此操作不可恢复。")) return;
  try {
    await g801Request("/api/g8-01/history/clear", {
      method: "POST",
      body: {},
    });
    setStatus("全部历史已清空。");
    await loadHistory();
  } catch (error) {
    showError(error);
  }
});
byId("g801-delete-open").addEventListener("click", () => {
  byId("g801-delete-form").hidden = false;
  byId("g801-delete-password").focus();
});
byId("g801-delete-cancel").addEventListener("click", () => {
  byId("g801-delete-form").hidden = true;
});
byId("g801-delete-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await g801Request("/api/g8-01/account/delete", {
      method: "POST",
      body: {
        password: byId("g801-delete-password").value,
        confirmation: byId("g801-delete-confirmation").value,
      },
    });
    G801.user = null;
    G801.history = [];
    byId("g801-delete-form").hidden = true;
    renderAuthState();
    panelClose();
  } catch (error) {
    showError(error);
  }
});

document.querySelectorAll("#g801-account-panel form").forEach((form) => {
  form.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
});

refreshSession().catch(showError);
