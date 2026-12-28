const KEYS = {
  birth: "g6c_birth",
  single: "g6c_single",
  chart: "g6c_chart",
  pair: "g6c_pair",
  pairBirth: "g6c_pair_birth",
  mode: "g6c_mode",
  singleSample: "g6c_single_sample",
  pairSample: "g6c_pair_sample",
  aiKey: "g8_03_api_key",
  aiProvider: "g8_03_provider",
  aiModel: "g8_03_model",
  aiConsent: "g8_03_byok_consent",
};

const AI_PROVIDER_MODELS = {
  openai: ["gpt-5", "gpt-5-mini"],
  anthropic: ["claude-sonnet-4-5", "claude-haiku-4-5"],
  google: ["gemini-2.5-pro", "gemini-2.5-flash"],
  deepseek: ["deepseek-chat", "deepseek-reasoner"],
};

const SAMPLE_A = {
  d: "1992-09-12",
  t: "10:00",
  c: "beijing",
  gender: "female",
};

const SAMPLE_B = {
  d: "1990-05-20",
  t: "10:00",
  c: "shanghai",
  gender: "male",
};

const DIMENSION_LABELS = {
  overview: "命格总览",
  personality: "性格与行为",
  love: "感情与亲密",
  career: "事业与职业",
  wealth: "财富与资源",
  health: "健康与节律",
  family: "家庭与手足",
  children: "子女与照护",
  relocation: "迁移与变化",
  friends: "人际与网络",
  home: "居家与环境",
  inner_life: "内在与意义",
  parents: "父母与权威",
};

const HOME_DIMENSION_PREVIEW = {
  overview: {
    label: "命格总览",
    summary: "先看你在资源有限、意见冲突和时间被挤压时，习惯守住什么，又愿意为什么改变。",
  },
  personality: {
    label: "性格与行为",
    summary: "压力升高时，你容易把标准提高成必须通过的考试；先找最早的紧张信号，再决定停一下。",
  },
  love: {
    label: "感情与亲密",
    summary: "关系里先看能否稳定表达在意、说出拒绝并完成修复；单次浪漫或争吵都不能代表长期模式。",
  },
  career: {
    label: "事业与职业",
    summary: "职业选择先看交付、权限、责任和可积累能力；只增加任务却不增加决定权时要警惕。",
  },
  wealth: {
    label: "财富与资源",
    summary: "资源安排先看最坏损失、资金期限和退出方式；亲密关系不能替代合同、账目和现金流。",
  },
  health: {
    label: "健康与节律",
    summary: "健康维度只观察负荷、睡眠和恢复，不作诊断；持续或急重症状交给医疗人员。",
  },
  family: {
    label: "家庭与手足",
    summary: "家庭责任要拆成时间、费用、决定权和替补，避免一个人长期承担看不见的劳动。",
  },
  children: {
    label: "子女与照护",
    summary: "照护先区分支持与代替，把任务拆成可练习步骤，照护者也要有自己的容量。",
  },
  relocation: {
    label: "迁移与变化",
    summary: "迁移前核对收入、支出、医疗、支持网络和退出路线，再决定是否长期投入。",
  },
  friends: {
    label: "人际与网络",
    summary: "看对方能否保密、接受不同意见、核对事实和尊重边界；长期利用隐私的关系要减少接触。",
  },
  home: {
    label: "居家与环境",
    summary: "居家冲突把空间、时段和清理成本写成规则；出现控制或威胁时先处理安全。",
  },
  inner_life: {
    label: "内在与意义",
    summary: "把念头分成事实、解释和下一步动作，减少反复搜索，让现实行动回到判断中心。",
  },
  parents: {
    label: "父母与权威",
    summary: "面对父母或权威，先确认事实、权限和后果，用可重复的边界替代一次长篇解释。",
  },
};

const state = {
  mode: "single",
  genderA: "female",
  genderB: "male",
  methodPreset: "current",
  single: null,
  chart: null,
  pair: null,
  share: null,
  ai: {
    sessionId: null,
    mode: null,
    channel: "local",
    providerId: sessionStorage.getItem(KEYS.aiProvider) || "openai",
    model: sessionStorage.getItem(KEYS.aiModel) || "gpt-5",
    key: sessionStorage.getItem(KEYS.aiKey) || "",
    consent: sessionStorage.getItem(KEYS.aiConsent) === "1",
    trigger: null,
    messages: [],
    lastQuestion: "",
    busy: false,
  },
};

const qs = (selector, root = document) => root.querySelector(selector);
const qsa = (selector, root = document) => [...root.querySelectorAll(selector)];
const I18N = () => window.__G6C_I18N__;
const currentLang = () => (I18N()?.isEn() ? "en" : "zh");
const isEn = () => currentLang() === "en";
const tr = (zh, en) => (isEn() ? en : zh);
const esc = (value) =>
  String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");

function displayText(value) {
  return String(value ?? "")
    .replaceAll("命中条件", "生效前提")
    .replaceAll("来源定位", "出处")
    .replaceAll("规则链", "古籍依据")
    .replace(/\b(?:fact_refs|evidence_refs|chart_fact|surpass_review)\b\s*[:：]?/gi, "")
    .replace(/\bD\d{2}-C\d{2}\b/g, "命盘依据")
    .replace(/\bR-[单双]-[^-]+-\d{3}\b/g, "古籍依据")
    .replace(/\bss_has:[^\s，。；;]+/g, "命盘条件")
    .replace(/\bwang>=?\d+/g, "旺衰条件")
    .replace(/\belem:[^\s，。；;]+/g, "五行条件")
    .replace(/\s{2,}/g, " ")
    .trim();
}

function readJson(key) {
  try {
    return JSON.parse(sessionStorage.getItem(key) || "null");
  } catch {
    return null;
  }
}

function writeJson(key, value) {
  sessionStorage.setItem(key, JSON.stringify(value));
}

function routeView() {
  const tail = location.pathname.replace(/\/+$/, "").split("/").at(-1);
  if (location.pathname.endsWith("/preview/g6c/")) return "home";
  if (location.pathname.includes("/preview/g6c/tools")) return "tools";
  if (location.pathname.includes("/preview/g6c/academy")) return "academy";
  return ["form", "single", "pair", "evidence"].includes(tail) ? tail : "home";
}

function setLoading(active, text = "正在生成真实报告…") {
  const overlay = qs("[data-loading]");
  overlay.hidden = !active;
  qs("b", overlay).textContent = text;
}

async function postJson(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json; charset=utf-8" },
    body: JSON.stringify(body),
  });
  const payload = await response.json();
  if (!response.ok || !payload.ok) {
    throw new Error(payload.error || `HTTP ${response.status}`);
  }
  return payload;
}

async function postAiJson(url, body, apiKey = "") {
  const headers = { "Content-Type": "application/json; charset=utf-8" };
  if (apiKey) headers.Authorization = `Bearer ${apiKey}`;
  const response = await fetch(url, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
  });
  const payload = await response.json();
  if (!response.ok || !payload.ok) {
    const error = new Error(payload.error || `HTTP ${response.status}`);
    error.code = payload.code || "";
    error.status = response.status;
    throw error;
  }
  return payload;
}

let aiBottomFrame;
function syncAiViewport() {
  const root = document.documentElement, vv = window.visualViewport;
  const body = qs("#g7ai-panel .g8ai-body");
  const h = Math.round(vv?.height ?? window.innerHeight);
  const shrinking = h < (parseFloat(root.style.getPropertyValue("--g7ai-vh")) || h);
  const atEnd = body.scrollHeight - body.clientHeight - body.scrollTop <= 2;
  root.style.setProperty("--g7ai-vh", h + "px");
  root.style.setProperty("--g7ai-vtop", Math.round(vv?.offsetTop ?? 0) + "px");
  root.classList.toggle("ai-kb-compact", h <= 440);
  if (state.ai.messages.length && (atEnd || (shrinking && document.activeElement === qs("#g7ai-question")))) {
    cancelAnimationFrame(aiBottomFrame);
    aiBottomFrame = requestAnimationFrame(() => { body.scrollTop = body.scrollHeight; });
  }
}

function aiPanelOpen(open) {
  const listen = open ? "addEventListener" : "removeEventListener";
  window[listen]("resize", syncAiViewport);
  window.visualViewport?.[listen]("resize", syncAiViewport);
  window.visualViewport?.[listen]("scroll", syncAiViewport);
  qs("#g7ai-panel").hidden = !open;
  qs("#g7ai-scrim").hidden = !open;
  document.documentElement.classList.toggle("ai-panel-open", open);
  if (!open) {
    cancelAnimationFrame(aiBottomFrame);
    document.documentElement.style.removeProperty("--g7ai-vh");
    document.documentElement.style.removeProperty("--g7ai-vtop");
    document.documentElement.classList.remove("ai-kb-compact");
  }
  if (open) {
    syncAiViewport();
    window.dispatchEvent(new CustomEvent("g801:close-request"));
    qs("#g7ai-question").focus({ preventScroll: true });
  } else if (state.ai.trigger?.isConnected) {
    state.ai.trigger.focus({ preventScroll: true });
  }
}

function aiStatus(text) {
  qs("#g7ai-status").textContent = text || "";
}

function setAiBusy(busy) {
  state.ai.busy = busy;
  qs("#g7ai-send").disabled =
    busy || (state.ai.channel === "byok" && !state.ai.consent);
  qs("#g7ai-regenerate").disabled = busy || !state.ai.lastQuestion;
  qs("#g7ai-question").disabled = busy;
  qs("#g8ai-local").disabled = busy;
  qs("#g8ai-byok").disabled = busy;
  qs("#g8ai-provider").disabled = busy;
  qs("#g8ai-model").disabled = busy;
  qs("#g8ai-key").disabled = busy;
  qs("#g8ai-clear-key").disabled = busy;
  qs("#g8ai-consent").disabled = busy;
  qs("#g8ai-consent-confirm").disabled =
    busy || !qs("#g8ai-consent").checked;
}

let homePreviewTimer = 0;

function setHomePreview(dimensionKey) {
  const item = isEn()
    ? (I18N()?.HOME_PREVIEW_EN?.[dimensionKey] || HOME_DIMENSION_PREVIEW[dimensionKey])
    : HOME_DIMENSION_PREVIEW[dimensionKey];
  if (!item) return;
  const preview = qs(".home-preview");
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (homePreviewTimer) {
    window.clearTimeout(homePreviewTimer);
    homePreviewTimer = 0;
  }
  const update = () => {
    qs("#home-preview-label").textContent = item.label;
    qs("#home-preview-summary").textContent = item.summary;
    qs("#home-preview-fact").textContent = tr("命盘依据 · 四柱与旺衰", "Chart Basis · Pillars & Balance");
    qs("#home-preview-rule").textContent = tr("解读依据 · 古籍规则", "Rule Basis · Classical Texts");
    qs("#home-preview-evidence").textContent = tr("原文溯源 · 可回查", "Original Text · Traceable");
    qsa("[data-preview-dim]").forEach((button) => {
      const active = button.dataset.previewDim === dimensionKey;
      button.classList.toggle("is-on", active);
      button.setAttribute("aria-pressed", String(active));
    });
    preview.classList.remove("is-changing");
    homePreviewTimer = 0;
  };
  preview.classList.add("is-changing");
  if (reduceMotion) update();
  else homePreviewTimer = window.setTimeout(update, 120);
}

function aiChannelLabel(payload = null) {
  if (payload?.channel === "byok") {
    return `${tr("用户自带模型", "BYOK")} · ${payload.provider || state.ai.providerId}`;
  }
  return tr("本地证据引擎", "Local Evidence Engine");
}

function syncProviderModels() {
  const provider = qs("#g8ai-provider").value || state.ai.providerId;
  const models = AI_PROVIDER_MODELS[provider] || [];
  state.ai.providerId = provider;
  if (!models.includes(state.ai.model)) state.ai.model = models[0] || "";
  qs("#g8ai-model").innerHTML = models
    .map(
      (model) =>
        `<option value="${esc(model)}"${model === state.ai.model ? " selected" : ""}>${esc(model)}</option>`,
    )
    .join("");
  sessionStorage.setItem(KEYS.aiProvider, state.ai.providerId);
  sessionStorage.setItem(KEYS.aiModel, state.ai.model);
}

function syncAiControls() {
  const local = state.ai.channel === "local";
  qs("#g8ai-local").classList.toggle("is-on", local);
  qs("#g8ai-byok").classList.toggle("is-on", !local);
  qs("#g8ai-local").setAttribute("aria-pressed", String(local));
  qs("#g8ai-byok").setAttribute("aria-pressed", String(!local));
  qs("#g8ai-byok-config").hidden = local;
  qs("#g8ai-privacy-confirm").hidden = local || state.ai.consent;
  qs("#g8ai-byok-form").hidden = local || !state.ai.consent;
  qs("#g8ai-consent").checked = state.ai.consent;
  qs("#g8ai-consent-confirm").disabled =
    !qs("#g8ai-consent").checked;
  qs("#g8ai-provider").value = state.ai.providerId;
  syncProviderModels();
  qs("#g8ai-model").value = state.ai.model;
  qs("#g8ai-key").value = state.ai.key;
  qs("#g7ai-send").disabled =
    state.ai.busy || (!local && !state.ai.consent);
}

function clearAiKey(switchLocal = true) {
  state.ai.key = "";
  sessionStorage.removeItem(KEYS.aiKey);
  qs("#g8ai-key").value = "";
  if (switchLocal) state.ai.channel = "local";
  syncAiControls();
}

async function applyAiChannel(channel) {
  if (!["local", "byok"].includes(channel) || channel === state.ai.channel) return;
  await discardAiSession({ clearKey: false });
  state.ai.channel = channel;
  syncAiControls();
  if (channel === "byok") {
    requestAnimationFrame(() => {
      const focusTarget = state.ai.consent
        ? qs("#g8ai-key")
        : qs("#g8ai-consent");
      focusTarget.scrollIntoView({
        block: "center",
        behavior: "auto",
      });
      focusTarget.focus({ preventScroll: true });
    });
  }
  aiStatus(
    channel === "byok"
      ? tr("填写供应商 Key 后发送；回答前会先做隐私脱敏。", "Enter your provider API key before sending; sensitive fields are scrubbed automatically.")
      : tr("已切换到本地证据引擎。", "Switched to Local Evidence Engine."),
  );
}

function aiUsageText(payload) {
  const usage = payload?.usage;
  if (!usage) return tr("等待建立会话", "Ready to start session");
  const daily =
    usage.daily_remaining === null || usage.daily_remaining === undefined
      ? tr("自带模型额度由供应商账户决定", "BYOK usage billed by your provider")
      : tr(`今日剩余 ${usage.daily_remaining} 轮`, `${usage.daily_remaining} turns left today`);
  return tr(
    `${aiChannelLabel(payload)} · 第 ${usage.turn}/${usage.turn_limit} 轮 · ${daily}`,
    `${aiChannelLabel(payload)} · Turn ${usage.turn}/${usage.turn_limit} · ${daily}`,
  );
}

function aiCitations(payload) {
  const citations = payload.citations || [
    ...(payload.claims || []).map((item) => ({
      ...item,
      kind: "claim",
      id: item.id || item.claim_id,
    })),
    ...(payload.evidence || []).map((item) => ({
      ...item,
      kind: "evidence",
      id: item.id || item.evidence_id,
    })),
  ];
  if (!citations.length) return "";
  return `
    <div class="g7ai-citations">
      <span>${tr("逐句回查", "Citations")}</span>
      <div>
        ${citations
          .map(
            (item, index) => `
              <button
                class="g8ai-citation"
                type="button"
                data-citation-kind="${esc(item.kind)}"
                data-citation-id="${esc(item.id)}"
                data-citation-dimension="${esc(item.dimension)}"
                data-citation-side="${esc(item.side || "single")}"
                aria-label="${tr("查看", "View ")}${item.kind === "evidence" ? tr("证据", "Evidence") : tr("正文", "Reading")} ${index + 1}: ${esc(item.label)}" title="${esc(item.label)}">
                ${item.kind === "evidence" ? tr("证据", "Source") : tr("正文", "Reading")} ${index + 1}
              </button>`,
          )
          .join("")}
      </div>
    </div>`;
}

function renderAiMessages() {
  const root = qs("#g7ai-messages");
  root.innerHTML = state.ai.messages.length
    ? state.ai.messages
        .map(
          (message) => `
            <article class="g7ai-message g7ai-message--${message.role}">
              <span>${message.role === "user" ? tr("你", "You") : tr("报告助手", "Report Assistant")}</span>
              <p>${esc(message.role === "assistant" ? displayText(message.text) : message.text).replaceAll("\n", "<br>")}</p>
              ${message.payload?.degraded ? `<p class="g8ai-message-note">${tr("外部模型暂时不可用，这条回答已切回本地证据引擎。", "External model unavailable; fell back to Local Evidence Engine.")}</p>` : ""}
              ${message.payload?.privacy_blocked ? `<p class="g8ai-message-note">${tr("隐私保护校验未通过，本次没有向外部模型发送数据。", "Privacy check blocked outbound sending.")}</p>` : ""}
              ${message.role === "assistant" ? aiCitations(message.payload || {}) : ""}
            </article>`,
        )
        .join("")
    : `<article class="g7ai-message g7ai-message--assistant"><span>${tr("报告助手", "Report Assistant")}</span><p>${tr("可以问当前 13 维报告里的事实、规则依据或现实落点。会话只保存在服务器内存中。", 'Ask about facts, classical evidence, or practical steps in this 13-dimension report. Example: "What should I focus on in my career?"')}</p></article>`;
  const body = root.closest(".g8ai-body");
  if (body) {
    const last = root.lastElementChild;
    const start = last.getBoundingClientRect().top - body.getBoundingClientRect().top + body.scrollTop;
    const jump = qs("#answer-start");
    jump.hidden = !state.ai.messages.length || last.offsetHeight + 20 <= body.clientHeight;
    jump.textContent = tr("从头读", "↑ Start");
    const behavior = matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth";
    jump.setAttribute("aria-label", tr("从最新回答开头阅读", "Read the latest reply from the start"));
    jump.onclick = () => body.scrollTo({
      top: last.getBoundingClientRect().top - body.getBoundingClientRect().top + body.scrollTop - 8, behavior,
    });
    body.scrollTo({
      top: state.ai.messages.length ? (innerWidth <= 480 ? body.scrollHeight : Math.max(0, start - 10)) : 0,
      behavior: state.ai.messages.length ? behavior : "instant",
    });
  }
}

function appendAiMessage(role, text, payload = null) {
  state.ai.messages.push({ role, text, payload });
  renderAiMessages();
}

async function discardAiSession({ clearKey = false } = {}) {
  const sessionId = state.ai.sessionId;
  state.ai.sessionId = null;
  state.ai.mode = null;
  state.ai.messages = [];
  state.ai.lastQuestion = "";
  setAiBusy(false);
  aiStatus("");
  qs("#g7ai-usage").textContent = tr("等待建立会话", "Ready to start");
  if (clearKey) clearAiKey(true);
  renderAiMessages();
  if (!sessionId) return;
  try {
    await postAiJson("/api/g8-03/clear", {
      session_id: sessionId,
    });
  } catch {
    // The server-side session also expires on its own.
  }
}

async function loadAiPolicy() {
  try {
    const response = await fetch("/api/g8-03/policy", {
      headers: { Accept: "application/json" },
    });
    const payload = await response.json();
    if (!response.ok || !payload.ok) return;
    for (const provider of payload.providers || []) {
      if (Array.isArray(provider.models) && provider.models.length) {
        AI_PROVIDER_MODELS[provider.id] = provider.models;
      }
    }
    if (!AI_PROVIDER_MODELS[state.ai.providerId]) {
      state.ai.providerId = "openai";
    }
    syncProviderModels();
  } catch {
    // The fixed local fallback config above remains usable.
  }
}

function aiSessionIdentity(mode) {
  return JSON.stringify([
    mode,
    state.ai.channel,
    state.ai.channel === "byok" ? state.ai.providerId : "",
    state.ai.channel === "byok" ? state.ai.model : "",
  ]);
}

async function ensureAiSession(mode) {
  const identity = aiSessionIdentity(mode);
  if (state.ai.sessionId && state.ai.mode === mode && state.ai.identity === identity) {
    return;
  }
  await discardAiSession({ clearKey: false });
  const report = mode === "pair" ? state.pair : state.single;
  if (!report) throw new Error(tr("当前报告还没有生成。", "Generate a report first."));
  if (state.ai.channel === "byok") {
    if (!state.ai.consent) {
      throw new Error(tr("首次启用用户自带模型前，请先阅读并确认隐私说明。", "Review and accept the privacy notice before using your own model."));
    }
    state.ai.key = qs("#g8ai-key").value.trim();
    if (!state.ai.key) throw new Error(tr("请先填写用户自带模型的 API Key。", "Enter your model provider’s API key first."));
    sessionStorage.setItem(KEYS.aiKey, state.ai.key);
  }
  const payload = await postAiJson("/api/g8-03/session", {
    mode,
    report,
    channel: state.ai.channel,
    ...(state.ai.channel === "byok"
      ? {
          provider_id: state.ai.providerId,
          model: state.ai.model,
        }
      : {}),
  });
  state.ai.sessionId = payload.session_id;
  state.ai.mode = mode;
  state.ai.identity = identity;
  qs("#g7ai-usage").textContent = tr("会话已建立", "Session ready");
}

async function openAiDrawer(mode) {
  state.ai.trigger = qs(`[data-open-ai="${mode}"]`);
  syncAiControls();
  aiPanelOpen(true);
  aiStatus("");
  await loadAiPolicy();
  // A preview of the drawer must not consume a server session.
  if (!state.ai.sessionId) qs("#g7ai-usage").textContent = tr("发送问题后开始会话", "Send a question to start.");
}

window.addEventListener("pagehide", () => {
  const id = state.ai.sessionId;
  if (!id) return;
  state.ai.sessionId = null;
  fetch("/api/g8-03/clear", {
    method: "POST", keepalive: true, headers: {"Content-Type": "application/json"},
    body: JSON.stringify({session_id: id}),
  }).catch(() => {}); // Server expiration still applies if offline.
});

let startingQuestion = false;
async function askAi(question, regenerate = false) {
  if (state.ai.busy || startingQuestion) return;
  const mode = state.mode === "pair" ? "pair" : "single";
  const text = question.trim();
  if (!regenerate && !text) return;
  aiStatus("");
  let placeholderAdded = false;
  try {
    startingQuestion = true;
    await ensureAiSession(mode);
    if (!regenerate) {
      state.ai.lastQuestion = text;
      appendAiMessage("user", text);
      qs("#g7ai-question").value = "";
    }
    setAiBusy(true);
    appendAiMessage("assistant", tr("正在核对报告与证据……", "Checking the report and citations…"));
    placeholderAdded = true;
    const payload = await postAiJson(
      "/api/g8-03/ask",
      {
        session_id: state.ai.sessionId,
        question: state.ai.lastQuestion,
        channel: state.ai.channel,
        ...(state.ai.channel === "byok"
          ? {
              provider_id: state.ai.providerId,
              model: state.ai.model,
            }
          : {}),
        regenerate,
      },
      state.ai.channel === "byok" ? state.ai.key : "",
    );
    state.ai.messages.pop();
    placeholderAdded = false;
    appendAiMessage("assistant", payload.reply, payload);
    qs("#g7ai-usage").textContent = aiUsageText(payload);
  } catch (error) {
    if (placeholderAdded) state.ai.messages.pop();
    const reason = error.status === 429 && !state.ai.sessionId
      ? tr("当前网络的问答会话已满。请在仍打开的旧页面中清空自己的会话，或稍后再试。仍可阅读和下载报告。",
           "This network has reached its session limit. Clear your own session in an earlier tab or try later. Reading and downloads are still available.")
      : error.message;
    if (!regenerate) qs("#g7ai-question").value = text;
    appendAiMessage("assistant", tr("回答失败：", "Unable to reply: ") + reason);
    aiStatus(tr("问题已保留，可重试。", "Question retained. Try again."));
    if (
      error.status === 410 ||
      error.code === "session_not_found"
    ) {
      await discardAiSession({ clearKey: false });
    }
  } finally {
    startingQuestion = false;
    setAiBusy(false);
  }
}

async function revealCitation(button) {
  const kind = button.dataset.citationKind;
  const id = button.dataset.citationId;
  const dimension = button.dataset.citationDimension;
  const mode = state.ai.mode || (state.mode === "pair" ? "pair" : "single");
  if (!id || !dimension) return;
  aiStatus("");
  if (window.matchMedia("(max-width: 819px)").matches) aiPanelOpen(false);
  const view = kind === "evidence" ? "evidence" : mode;
  const query =
    kind === "evidence"
      ? `mode=${encodeURIComponent(mode)}&dim=${encodeURIComponent(dimension)}`
      : `dim=${encodeURIComponent(dimension)}`;
  const path =
    view === "evidence"
      ? `/preview/g6c/evidence?${query}`
      : `/preview/g6c/${view}?${query}`;
  history.replaceState({ view }, "", path);
  await render();
  const targetRoot = kind === "evidence" ? "#evidence-main" : `#${mode}-main`;
  const root = document.querySelector(targetRoot);
  let lookupId = id;
  let citationSide = button.dataset.citationSide || (mode === "pair" ? "joint" : "single");
  if (kind === "evidence") {
    const prefixed = /^([AB]):(.+)$/.exec(id);
    if (prefixed) {
      citationSide = prefixed[1];
      lookupId = prefixed[2];
    }
  } else if (mode === "pair" && !["A", "B", "joint"].includes(citationSide)) {
    citationSide = pairClaimSide({ claim_id: id });
  }
  const target =
    root &&
    [...root.querySelectorAll(
      kind === "evidence" ? "[data-evidence-id]" : "[data-claim-id]",
    )].find((node) => {
      const nodeId =
        kind === "evidence"
          ? String(node.dataset.evidenceId || "").replace(/^[AB]:/, "")
          : String(node.dataset.claimId || "");
      return nodeId === lookupId && node.dataset.side === citationSide;
    });
  if (!target) {
    aiStatus(`没有找到引用 ${id} 对应的正文位置。`);
    aiPanelOpen(true);
    return;
  }
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  target.scrollIntoView({
    behavior: reduceMotion ? "auto" : "smooth",
    block: "center",
  });
  target.classList.add("is-citation-target");
  if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
  target.focus({ preventScroll: true });
  history.replaceState(
    history.state,
    "",
    `${location.pathname}${location.search}#${kind}-${encodeURIComponent(id)}`,
  );
  window.setTimeout(() => target.classList.remove("is-citation-target"), 2000);
}

function setView(view) {
  qsa("section[data-view]").forEach((section) => {
    section.hidden = section.dataset.view !== view;
  });
  qsa("[data-route]").forEach((link) => {
    if (link.dataset.route === view) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  document.documentElement.hidden = false;
  document.documentElement.dataset.view = view;
  const english = {
    home: "Four Pillars", form: "Birth Details", single: "Single Chart",
    pair: "Two-Chart Report", evidence: "Classical Evidence",
    tools: location.pathname.endsWith("/rhythm") ? "Solar Term Rhythm" :
      location.pathname.endsWith("/pair-sync") ? "Two-Chart Sync" : "Tools",
    academy: "Ziping Academy",
  };
  document.title = isEn() ? (english[view] || "Four Pillars") + " · Ziping Mingpan" : {
    home: "子平命盘 · 十三维综合报告",
    form: "出生信息 · 子平命盘",
    single: "单盘报告 · 子平命盘",
    pair: "双盘报告 · 子平命盘",
    evidence: "证据回查 · 子平命盘",
    tools: "工具与课程 · 子平命盘",
    academy: "子平实战学院 · 子平命盘",
  }[view] || "子平命盘";
}

function navigate(view, query = "", replace = false) {
  const path =
    view === "home"
      ? "/preview/g6c/"
      : `/preview/g6c/${view}${query ? `?${query}` : ""}`;
  history[replace ? "replaceState" : "pushState"]({ view }, "", path);
  render();
  qs("#app").focus({ preventScroll: true });
  window.scrollTo(0, 0);
}

function dimensionItems(report) {
  const source = report?.report?.dimensions || report?.dimensions || {};
  return Object.values(source);
}

function renderNav(root, report, selected, onSelect) {
  root.innerHTML = dimensionItems(report)
    .map(
      (item, index) => `
        <button type="button" data-dim="${esc(item.key)}" aria-pressed="${item.key === selected}">
          <span>${String(index + 1).padStart(2, "0")} · ${esc(item.label)}</span>
          <small>${item.claims?.length || ""}</small>
        </button>`,
    )
    .join("");
  qsa("[data-dim]", root).forEach((button) => {
    button.addEventListener("click", () => onSelect(button.dataset.dim));
  });
}

function genderLabel(value) {
  if (isEn()) {
    return { female: "Female", male: "Male", f: "Female", m: "Male", 女: "Female", 男: "Male" }[value] || "N/A";
  }
  return { female: "女", male: "男", f: "女", m: "男", 女: "女", 男: "男" }[value] || "未提供";
}

function formatBirthHour(value) {
  if (value === null || value === undefined || value === "") return "";
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return String(value);
  const totalMinutes = Math.round(numeric * 60) % 1440;
  const hour = Math.floor(totalMinutes / 60);
  const minute = totalMinutes % 60;
  if (isEn()) return `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
  return minute ? `${hour}时${String(minute).padStart(2, "0")}分` : `${hour}时`;
}

function birthLine(birth) {
  if (!birth) return tr("真实排盘", "Four Pillars Chart");
  const place = I18N()?.placeLabel(birth.地点 || birth.c || "") || birth.地点 || tr("地点未提供", "N/A");
  if (isEn()) {
    const mm = String(birth.m).padStart(2, "0");
    const dd = String(birth.d).padStart(2, "0");
    const tm = birth.h !== null && birth.h !== undefined ? formatBirthHour(birth.h) : "Time N/A";
    return `${birth.y}-${mm}-${dd} ${tm} · ${place} · ${genderLabel(birth.gender)}`;
  }
  return `${birth.y}年${birth.m}月${birth.d}日${birth.h !== null && birth.h !== undefined ? formatBirthHour(birth.h) : " · 时辰未提供"} · ${place} · ${genderLabel(birth.gender)}`;
}

const METHOD_FIELDS = {
  time_basis: "#m-time-basis",
  dst_mode: "#m-dst",
  zi_day_boundary: "#m-zi",
  year_boundary: "#m-year",
  month_boundary: "#m-month",
  luck_direction: "#m-luck-direction",
  luck_start: "#m-luck-start",
  strength_profile: "#m-strength",
  useful_god_profile: "#m-useful",
};

const METHOD_DEFAULTS = {
  time_basis: "true_solar",
  dst_mode: "auto",
  zi_day_boundary: "00:00",
  year_boundary: "lichun",
  month_boundary: "jieqi",
  luck_direction: "traditional",
  luck_start: "current_three_year",
  strength_profile: "current_ratio",
  useful_god_profile: "current",
};

const TIMEZONE_CITY = {
  "Asia/Shanghai": "beijing",
  "Asia/Hong_Kong": "hong kong",
  "Asia/Taipei": "taipei",
  "Asia/Tokyo": "tokyo",
  "America/New_York": "new york",
  "America/Los_Angeles": "los angeles",
  "Europe/London": "london",
  "Australia/Sydney": "sydney",
};

const CITY_TIMEZONE = {
  beijing: "Asia/Shanghai",
  shanghai: "Asia/Shanghai",
  guangzhou: "Asia/Shanghai",
  shenzhen: "Asia/Shanghai",
  hangzhou: "Asia/Shanghai",
  chengdu: "Asia/Shanghai",
  "hong kong": "Asia/Hong_Kong",
  taipei: "Asia/Taipei",
  tokyo: "Asia/Tokyo",
  "new york": "America/New_York",
  "los angeles": "America/Los_Angeles",
  london: "Europe/London",
  sydney: "Australia/Sydney",
};

const LOCATION_CATALOG = window.__G6C_LOCATIONS__ || null;
const LOCATION_GROUPS = (() => {
  if (!LOCATION_CATALOG) return [];
  const groups = [
    { group: "常用快捷", groupEn: "Popular", items: LOCATION_CATALOG.quick || [] },
    ...(LOCATION_CATALOG.china || []),
    ...(LOCATION_CATALOG.world || []),
  ];
  groups.forEach((section) => {
    section.items.forEach(([value, _label, tz]) => {
      if (value && tz) {
        CITY_TIMEZONE[value] = tz;
        if (!TIMEZONE_CITY[tz]) TIMEZONE_CITY[tz] = value;
      }
    });
  });
  return groups;
})();

const LOCATION_DEFAULT_HINT = () =>
  tr(
    "含全国地级市/港澳台与全球国家（美/加/澳/俄/巴/墨/印尼按时区分区）",
    "Includes 195 countries (multi-timezone nations grouped by zone) & all 389 China prefecture cities",
  );

function populateTimezoneSelect(prefix) {
  const select = qs(`#${prefix}-timezone`);
  if (!select || !LOCATION_CATALOG?.timezones?.length) return;
  const current = select.value || "Asia/Shanghai";
  const en = isEn();
  select.innerHTML = LOCATION_CATALOG.timezones
    .map(([value, zhLabel, enLabel]) => `<option value="${esc(value)}">${esc(en ? (enLabel || zhLabel) : zhLabel)}</option>`)
    .join("");
  select.value = current;
}

function renderCityOptions(prefix, query = "", preferValue = null) {
  const select = qs(`#${prefix}-city`);
  const hint = qs(`#${prefix}-city-hint`);
  if (!select || !LOCATION_GROUPS.length) return 0;
  const fallback = "";
  const current = preferValue ?? select.value ?? fallback;
  const en = isEn();
  const tokens = String(query || "")
    .trim()
    .toLowerCase()
    .split(/\s+/)
    .filter(Boolean);
  const compactQuery = tokens.join("");

  const html = [];
  const matched = [];
  const seenWhenSearching = new Set();

  LOCATION_GROUPS.forEach((section) => {
    const picked = [];
    const grpLabel = en ? (section.groupEn || section.group) : section.group;
    section.items.forEach(([value, zhLabel, tz, keywords, enLabel]) => {
      const shownLabel = en ? (enLabel || zhLabel) : zhLabel;
      if (!tokens.length) {
        picked.push([value, shownLabel]);
        return;
      }
      const haystack = `${section.group} ${section.groupEn || ""} ${zhLabel} ${enLabel || ""} ${value} ${keywords || ""}`.toLowerCase();
      const compactHay = haystack.replace(/[（）()·\s]+/g, "");
      const ok =
        tokens.every((token) => haystack.includes(token)) ||
        (compactQuery && compactHay.includes(compactQuery));
      if (!ok) return;
      const dedupKey = `${zhLabel}|${tz}`;
      if (seenWhenSearching.has(dedupKey)) return;
      seenWhenSearching.add(dedupKey);
      const labelNorm = shownLabel.toLowerCase().replace(/[（）()·\s]+/g, "");
      const zhNorm = zhLabel.toLowerCase().replace(/[（）()·\s]+/g, "");
      const enNorm = String(enLabel || "").toLowerCase().replace(/[（）()·\s]+/g, "");
      const queryNorm = compactQuery.replace(/[（）()·\s]+/g, "");
      const score =
        labelNorm === queryNorm || zhNorm === queryNorm || enNorm === queryNorm || value.toLowerCase() === queryNorm
          ? 4
          : labelNorm.startsWith(queryNorm) || zhNorm.startsWith(queryNorm) || enNorm.startsWith(queryNorm)
            ? 3
            : labelNorm.includes(queryNorm) || zhNorm.includes(queryNorm) || enNorm.includes(queryNorm)
              ? 2
              : 1;
      picked.push([value, shownLabel]);
      matched.push({ value, label: shownLabel, score });
    });
    if (picked.length) {
      html.push(
        `<optgroup label="${esc(grpLabel)}">${picked
          .map(([value, label]) => `<option value="${esc(value)}">${esc(label)}</option>`)
          .join("")}</optgroup>`,
      );
    }
  });

  if (!html.length) {
    if (hint) {
      hint.textContent = tr(
        "未找到匹配地名，请改搜省名、地级市或国家名（清空可恢复全部）",
        "No matching place found — try a country or prefecture city name (clear to show all)",
      );
    }
    return 0;
  }

  const placeholderOpt = !tokens.length
    ? `<option value="">${esc(tr("请选择出生地", "Select Birthplace"))}</option>`
    : "";
  select.innerHTML = placeholderOpt + html.join("");
  if (tokens.length) {
    matched.sort((a, b) => b.score - a.score);
    const chosen = matched[0];
    select.value = chosen.value;
    if (hint) {
      hint.textContent = tr(
        `已匹配 ${matched.length} 项，当前已选：${chosen.label}`,
        `Matched ${matched.length} · Selected: ${chosen.label}`,
      );
    }
    return matched.length;
  }

  const values = new Set([...select.options].map((opt) => opt.value));
  select.value = values.has(current) ? current : fallback;
  if (hint) hint.textContent = LOCATION_DEFAULT_HINT();
  return select.options.length;
}

function filterCityOptions(prefix) {
  const input = qs(`#${prefix}-city-search`);
  const query = input ? input.value : "";
  const count = renderCityOptions(prefix, query);
  if (query.trim() && count > 0) {
    syncCityToTimezone(prefix);
  }
}

function initLocationSelectors() {
  ["a", "b"].forEach((prefix) => {
    populateTimezoneSelect(prefix);
    renderCityOptions(prefix, "", "");
    const search = qs(`#${prefix}-city-search`);
    if (search) {
      search.addEventListener("input", () => filterCityOptions(prefix));
    }
  });
}

function setMethodPreset(preset) {
  state.methodPreset = preset;
  const custom = preset === "custom";
  Object.entries(METHOD_FIELDS).forEach(([key, selector]) => {
    qs(selector).value = METHOD_DEFAULTS[key];
  });
  qs("#method-summary").textContent = custom
    ? tr("自定义口径 · 将重排四柱与运程", "Custom · Recalculates pillars & luck")
    : tr("当前默认 · 精确节气与时区", "Default · Exact Solar Terms & Timezone");
  if (!custom) {
    ["a", "b"].forEach((prefix) => {
      const search = qs(`#${prefix}-city-search`);
      if (search) search.value = "";
      renderCityOptions(prefix, "", prefix === "b" ? "shanghai" : "beijing");
    });
    qs("#a-city").value = "beijing";
    qs("#a-timezone").value = "Asia/Shanghai";
    qs("#b-city").value = "shanghai";
    qs("#b-timezone").value = "Asia/Shanghai";
  }
}

function selectCustomMethod() {
  state.methodPreset = "custom";
  qs("#method-summary").textContent = tr(
    "自定义口径 · 将重排四柱与运程",
    "Custom · Recalculates pillars & luck",
  );
}

function syncCityToTimezone(prefix) {
  const select = qs(`#${prefix}-city`);
  const city = select.value;
  const timezone = CITY_TIMEZONE[city];
  if (timezone) {
    const tzSelect = qs(`#${prefix}-timezone`);
    if (tzSelect && [...tzSelect.options].some((opt) => opt.value === timezone)) {
      tzSelect.value = timezone;
    }
  }
  const hint = qs(`#${prefix}-city-hint`);
  const search = qs(`#${prefix}-city-search`);
  if (hint && (!search || !search.value.trim())) {
    const label = select.selectedOptions?.[0]?.textContent || city;
    hint.textContent = `当前已选：${label}（已自动联动时区）`;
  }
  selectCustomMethod();
}

function syncTimezoneToCity(prefix) {
  const timezone = qs(`#${prefix}-timezone`).value;
  const citySelect = qs(`#${prefix}-city`);
  if (CITY_TIMEZONE[citySelect.value] === timezone) {
    selectCustomMethod();
    return;
  }
  const city = TIMEZONE_CITY[timezone];
  if (city) {
    const search = qs(`#${prefix}-city-search`);
    if (search && search.value.trim()) {
      search.value = "";
      renderCityOptions(prefix, "", city);
    } else if ([...citySelect.options].some((opt) => opt.value === city)) {
      citySelect.value = city;
    }
  }
  selectCustomMethod();
}

function methodPayload(prefix) {
  if (state.methodPreset !== "custom") {
    return {
      version: "g8-06-v1",
      preset: "current-default",
      time_basis: "true_solar",
      timezone_mode: "auto",
      timezone: qs(`#${prefix}-timezone`).value,
      dst_mode: "auto",
      zi_day_boundary: "00:00",
      year_boundary: "lichun",
      month_boundary: "jieqi",
      luck_direction: "traditional",
      luck_start: "current_three_year",
      strength_profile: "current_ratio",
      useful_god_profile: "current",
    };
  }
  return {
    version: "g8-06-v1",
    preset: "custom",
    time_basis: qs("#m-time-basis").value,
    timezone_mode: "auto",
    timezone: qs(`#${prefix}-timezone`).value,
    dst_mode: qs("#m-dst").value,
    zi_day_boundary: qs("#m-zi").value,
    year_boundary: qs("#m-year").value,
    month_boundary: qs("#m-month").value,
    luck_direction: qs("#m-luck-direction").value,
    luck_start: qs("#m-luck-start").value,
    strength_profile: qs("#m-strength").value,
    useful_god_profile: qs("#m-useful").value,
  };
}

function pillarCompare(changes, label) {
  if (!changes) return "";
  const positions = ["年", "月", "日", "时"];
  const changed = new Set(changes.changed_pillars || []);
  const cells = positions
    .map((position) => {
      const before = changes.default_pillars?.[position] || "未提供";
      const after = changes.selected_pillars?.[position] || "未提供";
      const delta = changed.has(position)
        ? `默认 ${before} → ${after}`
        : `默认 ${before}`;
      return `<div><small>${esc(position)}柱${changed.has(position) ? " · 已变化" : ""}</small><b>${esc(after)}</b><span>${esc(delta)}</span></div>`;
    })
    .join("");
  const summary = changed.size
    ? `与当前默认相比：${[...changed].join("、")}柱变化`
    : "四柱与当前默认一致";
  return `<details class="method-trace"><summary>${esc(label)}口径与四柱差异</summary><p class="muted">${esc(summary)}</p><div class="method-compare">${cells}</div></details>`;
}

function methodBadge(report, mode = "single") {
  if (mode === "pair") {
    const methods = report?.methods || {};
    const a = methods.a?.label || tr("当前默认", "Default");
    const b = methods.b?.label || tr("当前默认", "Default");
    const changes = report?.method_changes || {};
    return `<details class="method-badge pair-method"><summary>${tr("排盘口径", "Calculation Settings")}</summary><span>${tr("你", "You")}: ${esc(a)}</span><span>${tr("对方", "Partner")}: ${esc(b)}</span>${pillarCompare(changes.a, tr("你", "You"))}${pillarCompare(changes.b, tr("对方", "Partner"))}</details>`;
  }
  const method = report?.method_used;
  return `<div class="method-badge"><b>${tr("排盘口径", "Calculation Settings")}</b><span>${esc(isEn() ? (method?.preset === "custom" ? "Custom Calculation" : "Default · Exact Solar Terms & Timezone") : (method?.label || "当前默认 · 精确节气与时区"))}</span>${method ? pillarCompare(report?.method_changes, tr("本盘", "Chart")) : ""}</div>`;
}

function exportPanel(mode) {
  return `
    <details class="export-panel" data-export-panel="${mode}">
      <summary><span>${tr("导出与分享", "Export & Share")}</span><small>${tr("HTML · 打印 PDF · 命盘 PNG · 24 小时脱敏链接", "HTML · Print PDF · Chart PNG · 24h Scrubbed Link")}</small></summary>
      <div class="export-panel__body">
        <p>${tr("下载文件可离线打开；PNG 在本机生成；分享只保存脱敏副本，24 小时后自动失效。", "Downloads open offline; PNG renders locally; shared links store a scrubbed copy that expires after 24 hours.")}</p>
        <div class="export-panel__actions">
          <button class="btn btn--secondary" type="button" data-export-action="html">${tr("下载离线报告", "Download HTML")}</button>
          <button class="btn btn--secondary" type="button" data-export-action="print">${tr("打印 / 保存 PDF", "Print / Save PDF")}</button>
          <button class="btn btn--secondary" type="button" data-export-action="png">${tr("下载命盘 PNG", "Download Chart PNG")}</button>
          <label class="export-panel__mode">${tr("分享范围", "Share Scope")}
            <select data-share-mode>
              <option value="full">${tr("完整脱敏版", "Full Scrubbed")}</option>
              <option value="summary">${tr("仅文字摘要", "Summary Only")}</option>
            </select>
          </label>
          <button class="btn btn--secondary" type="button" data-export-action="share">${tr("生成脱敏分享", "Create Share Link")}</button>
          <button class="btn btn--secondary" type="button" data-export-action="revoke" hidden>${tr("撤销当前分享", "Revoke Link")}</button>
        </div>
        <div class="export-panel__result" data-share-result hidden>
          <span>${tr("分享链接", "Share Link")}</span>
          <a href="#" target="_blank" rel="noopener noreferrer" data-share-url></a>
          <button type="button" data-export-action="copy">${tr("复制链接", "Copy Link")}</button>
        </div>
        <p class="export-panel__status" role="status" aria-live="polite"></p>
      </div>
    </details>`;
}

function evidenceLink(mode, dim, claim) {
  return `/preview/g6c/evidence?mode=${mode}&dim=${encodeURIComponent(dim)}&claim=${encodeURIComponent(claim)}`;
}

function pairClaimSide(claim) {
  const claimId = String(claim?.claim_id || claim?.id || "");
  const matched = /-([AB])\d+$/.exec(claimId);
  if (matched) return matched[1];
  if (claim?.kind === "a_mechanism") return "A";
  if (claim?.kind === "b_mechanism") return "B";
  return "joint";
}

function evidenceCards(items, defaultSide = "single", dimension = "") {
  const en = isEn();
  return items.length
    ? items
        .map((item) => {
          const evidenceId = String(item.evidence_id || "");
          const side =
            item.owner ||
            item._side ||
            (/^([AB]):/.exec(evidenceId)?.[1] || defaultSide);
          const interpretation = en
            ? String(item.plain_en || item.mapping_note_en || "Matched classical Bazi rule for this chart dimension.").trim()
            : String(item.claim || item.reading || item.logic || "").trim();
          const readableInterpretation =
            interpretation ||
            tr(
              "这条古籍线索提示一种可能的结构，是否成立还要结合整盘与其他证据。",
              "This classical cue highlights a conditional structural pattern to verify against the full chart.",
            );
          const readableInterpretationText = en
            ? readableInterpretation.replace(/\s*\(R-[单双]-[^)]+\)/g, "")
            : displayText(readableInterpretation);
          const sourceWork = en
            ? String(item.source_work_en || item.source_work || item.source || "").trim()
            : String(item.source_work || item.source || "").trim();
          const sourceSection = String(item.source_section || "").trim();
          const sourceLabel = !en && sourceSection && sourceSection !== "原表未细分篇章"
            ? `${sourceWork}·${sourceSection}`
            : sourceWork;
          return `
            <article class="evidence-card" data-evidence-id="${esc(evidenceId)}" data-dimension="${esc(dimension)}" data-side="${esc(side)}" data-source-locator="${esc(item.source_locator || item.source || "")}">
              <span class="evidence-card__eyebrow">${tr("这段在说什么", "What This Cites")}</span>
              <p class="evidence-card__claim">${esc(readableInterpretationText)}</p>
              <span class="evidence-card__quote-label">${tr("古籍原文", "Classical Chinese Original")}</span>
              <q>${esc(item.quote)}</q>
              <span class="evidence-card__source">${tr("出处：", "Source: ")}${esc(sourceLabel)}</span>
            </article>`;
        })
        .join("")
    : `<p class="muted">${tr("当前维度没有可展开的规则证据。", "No expandable classical citations in this dimension.")}</p>`;
}

function miniChart() {
  if (!state.chart?.chart) return "";
  const en = isEn();
  const tg = (v) => (en ? (I18N()?.tenGodEn(v) || v) : v);
  return `
    <div class="mini-chart" aria-label="${tr("四柱摘要", "Four Pillars Summary")}">
      ${state.chart.chart.pillars
        .map((item) => {
          const hasPillar = Boolean(item.stem && item.branch);
          const role = !hasPillar
            ? item.position === "时" ? tr("时辰未知", "Hour N/A") : tr("未提供", "N/A")
            : item.position === "日" ? tr("日主", "Day Master") : tg(item.gender || tr("十神未返回", "N/A"));
          const posLabel = en ? `${I18N()?.pillarPosEn(item.position) || item.position}` : `${item.position}柱`;
          return `
            <div class="mini-pillar">
              <span>${esc(posLabel)}</span>
              <em>${esc(role)}</em>
              <div class="mini-pillar__chars">
                <b class="${item.position==="日"?"self-stem":""}">${esc(hasPillar ? item.stem : tr("未", "—"))}</b>
                <b>${esc(hasPillar ? item.branch : tr("提供", "—"))}</b>
              </div>
              <small>${hasPillar ? `${tr("藏干", "Hidden")}<br>${(item.hidden||[]).map(h=>esc(h.stem+" "+tg(h.ten_god))).join("<br>")}` : tr("输入完整出生信息后显示", "Enter complete birth info")}</small>
            </div>`;
        })
        .join("")}
    </div>`;
}

function selectedDimension(report, key) {
  const dimensions = report.dimensions || report.report?.dimensions || {};
  return dimensions[key] || Object.values(dimensions)[0];
}

// UTC seconds from chart_method.solar_term_utc(y + (i === 11), i), 1900–2199.
// Each row starts at Lichun and ends with next January's Xiaohan.
const jieSeconds = [
  [-2206030108, -2203457886, -2200846032, -2198189075, -2195493649, -2192777375, -2190064150, -2187376991, -2184731208, -2182130416, -2179566250, -2177021199],
  [-2174473208, -2171900944, -2169288931, -2166631765, -2163936198, -2161219930, -2158506820, -2155819775, -2153174007, -2150573130, -2148008845, -2145463710],
  [-2142915713, -2140343546, -2137731746, -2135074861, -2132379598, -2129663605, -2126950651, -2124263606, -2121617686, -2119016533, -2116451941, -2113906581],
  [-2111358526, -2108786467, -2106174839, -2103518067, -2100822759, -2098106589, -2095393439, -2092706250, -2090060292, -2087459196, -2084894685, -2082349382],
  [-2079801355, -2077229300, -2074617664, -2071960876, -2069265528, -2066549284, -2063836077, -2061148913, -2058503062, -2055902101, -2053337682, -2050792375],
  [-2048244252, -2045672063, -2043060326, -2040403546, -2037708373, -2034992387, -2032279371, -2029592285, -2026946420, -2024345415, -2021780956, -2019235596],
  [-2016687368, -2014115032, -2011503156, -2008846280, -2006151051, -2003435069, -2000722093, -1998035018, -1995389101, -1992787984, -1990223436, -1987678118],
  [-1985130072, -1982557973, -1979946306, -1977289573, -1974594409, -1971878436, -1969165428, -1966478268, -1963832235, -1961231023, -1958666436, -1956121136],
  [-1953573167, -1951001183, -1948389606, -1945732889, -1943037643, -1940321505, -1937608383, -1934921252, -1932275343, -1929674276, -1927109784, -1924564489],
  [-1922016449, -1919444350, -1916832628, -1914175740, -1911480349, -1908764147, -1906051038, -1903363994, -1900718206, -1898117214, -1895552712, -1893007326],
  [-1890459158, -1887887006, -1885275415, -1882618829, -1879923805, -1877207923, -1874494957, -1871807858, -1869161927, -1866560794, -1863996188, -1861450749],
  [-1858902584, -1856330467, -1853718921, -1851062372, -1848367314, -1845651289, -1842938122, -1840250794, -1837604700, -1835003579, -1832439149, -1829893954],
  [-1827345990, -1824773940, -1822162299, -1819505565, -1816810334, -1814094181, -1811380953, -1808693649, -1806047592, -1803446481, -1800882068, -1798336928],
  [-1795789044, -1793217062, -1790605442, -1787948709, -1785253580, -1782537652, -1779824639, -1777137448, -1774491377, -1771890138, -1769325541, -1766780231],
  [-1764232246, -1761660251, -1759048684, -1756391986, -1753696788, -1750980751, -1748267673, -1745580443, -1742934308, -1740332937, -1737768177, -1735222786],
  [-1732674877, -1730103104, -1727491840, -1724835425, -1722140378, -1719424321, -1716711127, -1714023766, -1711377542, -1708776140, -1706211369, -1703665936],
  [-1701117963, -1698546157, -1695934924, -1693278602, -1690583645, -1687867571, -1685154290, -1682466891, -1679820725, -1677219464, -1674654832, -1672109435],
  [-1669561348, -1666989310, -1664377800, -1661721248, -1659026194, -1656310172, -1653596980, -1650909630, -1648263466, -1645662185, -1643097544, -1640552139],
  [-1638004016, -1635431942, -1632820481, -1630164098, -1627469327, -1624753656, -1622040742, -1619353464, -1616707178, -1614105667, -1611540812, -1608995315],
  [-1606447238, -1603875270, -1601263871, -1598607469, -1595912588, -1593196752, -1590483704, -1587796332, -1585149996, -1582548509, -1579983735, -1577438356],
  [-1574890416, -1572318538, -1569707100, -1567050512, -1564355362, -1561639267, -1558926091, -1556238798, -1553592645, -1550991303, -1548426585, -1545881183],
  [-1543333192, -1540761292, -1538149873, -1535493332, -1532798299, -1530082391, -1527369382, -1524682213, -1522036162, -1519434870, -1516870116, -1514324588],
  [-1511776419, -1509204370, -1506592913, -1503936418, -1501241369, -1498525336, -1495812158, -1493124811, -1490478630, -1487877287, -1485312565, -1482767164],
  [-1480219186, -1477647334, -1475036048, -1472379695, -1469684727, -1466968653, -1464255319, -1461567763, -1458921395, -1456319980, -1453755330, -1451210071],
  [-1448662229, -1446090466, -1443479206, -1440822849, -1438127894, -1435411822, -1432698453, -1430010859, -1427364466, -1424763049, -1422198425, -1419653210],
  [-1417105398, -1414533610, -1411922248, -1409265719, -1406570603, -1403854490, -1401141162, -1398453588, -1395807153, -1393205627, -1390640866, -1388095545],
  [-1385547706, -1382976019, -1380364898, -1377708691, -1375013889, -1372298050, -1369584934, -1366897439, -1364250906, -1361649139, -1359084084, -1356538526],
  [-1353990600, -1351418983, -1348808029, -1346152008, -1343457303, -1340741390, -1338028103, -1335340465, -1332693889, -1330092185, -1327527225, -1324981734],
  [-1322433821, -1319862165, -1317251123, -1314594982, -1311900158, -1309184130, -1306470737, -1303783085, -1301136604, -1298535029, -1295970166, -1293424683],
  [-1290876680, -1288304882, -1285693721, -1283037571, -1280342937, -1277627286, -1274914266, -1272226818, -1269580375, -1266978754, -1264413820, -1261868253],
  [-1259320137, -1256748207, -1254136953, -1251480772, -1248786104, -1246070404, -1243357368, -1240669888, -1238023348, -1235421588, -1232856568, -1230311069],
  [-1227763165, -1225191474, -1222580371, -1219924218, -1217229483, -1214513652, -1211800493, -1209112954, -1206466385, -1203864611, -1201299590, -1198754101],
  [-1196206243, -1193634641, -1191023616, -1188367482, -1185672723, -1182956851, -1180243679, -1177556221, -1174909820, -1172308220, -1169743301, -1167197804],
  [-1164649848, -1162078117, -1159466968, -1156810688, -1154115748, -1151399729, -1148686457, -1145998944, -1143352564, -1140751023, -1138186138, -1135640615],
  [-1133092585, -1130520820, -1127909776, -1125253748, -1122559106, -1119843322, -1117130170, -1114442625, -1111796098, -1109194399, -1106629412, -1104083865],
  [-1101535882, -1098964190, -1096353216, -1093697270, -1091002693, -1088286854, -1085573519, -1082885746, -1080239056, -1077637348, -1075072513, -1072527208],
  [-1069979448, -1067407854, -1064796792, -1062140603, -1059445748, -1056729690, -1054016199, -1051328356, -1048681649, -1046079921, -1043515070, -1040969781],
  [-1038422071, -1035850537, -1033239513, -1030583357, -1027888618, -1025172831, -1022459667, -1019772029, -1017125341, -1014523484, -1011958426, -1009412936],
  [-1006865106, -1004293576, -1001682679, -999026683, -996331990, -993616105, -990902827, -988215104, -985568312, -982966301, -980401086, -977855532],
  [-975307776, -972736429, -970125752, -967469928, -964775290, -962059288, -959345781, -956657870, -954011000, -951408990, -948843783, -946298185],
  [-943750352, -941178963, -938568321, -935912615, -933218145, -930502306, -927788899, -925101040, -922454255, -919852393, -917287330, -914741768],
  [-912193819, -909622197, -907011301, -904355401, -901660834, -898945001, -896231636, -893543764, -890896903, -888294956, -885729844, -883184266],
  [-880636291, -878064641, -875453766, -872797981, -870103635, -867388080, -864674970, -861987225, -859340295, -856738132, -854172796, -851627114],
  [-849079199, -846507688, -843896924, -841241191, -838546851, -835831258, -833118079, -830430282, -827783364, -825181275, -822616033, -820070449],
  [-817522628, -814951174, -812340358, -809684408, -806989734, -804273825, -801560459, -798872660, -796225872, -793623920, -791058744, -788513137],
  [-785965241, -783393720, -780782888, -778126995, -775432464, -772716782, -770003685, -767316104, -764669448, -762067550, -759502344, -756956625],
  [-754408570, -751836923, -749226084, -746570304, -743875867, -741160139, -738446893, -735759147, -733112350, -730510371, -727945193, -725399624],
  [-722851782, -720280324, -717669588, -715013814, -712319317, -709603439, -706889937, -704201929, -701554961, -698952938, -696387832, -693842392],
  [-691294685, -688723329, -686112637, -683456859, -680762368, -678046579, -675333211, -672645296, -669998384, -667396410, -664831347, -662285936],
  [-659738234, -657166845, -654556081, -651900198, -649205579, -646489692, -643776293, -641088345, -638441337, -635839216, -633274001, -630728482],
  [-628180759, -625609476, -622998931, -620343313, -617648929, -614933190, -612219877, -609531973, -606884899, -604282579, -601717105, -599171383],
  [-596623598, -594052400, -591442038, -588786637, -586092435, -583376757, -580663343, -577975303, -575328214, -572726006, -570160667, -567615021],
  [-565067232, -562495965, -559885496, -557229952, -554535569, -551819709, -549106130, -546417971, -543770854, -541168708, -538603471, -536057883],
  [-533510051, -530938655, -528328038, -525672452, -522978223, -520262693, -517549514, -514861631, -512214573, -509612345, -507046986, -504501288],
  [-501953363, -499381889, -496771247, -494115703, -491421539, -488706035, -485992842, -483304921, -480657760, -478055367, -475489894, -472944252],
  [-470396547, -467825343, -465214872, -462559314, -459864983, -457149236, -454435787, -451747687, -449100469, -446498091, -443932637, -441386988],
  [-438839289, -436268134, -433657726, -431002193, -428307839, -425592107, -422878777, -420190858, -417543843, -414941645, -412376277, -409830579],
  [-407282727, -404711395, -402100869, -399445290, -396750904, -394035097, -391321666, -388633661, -385986600, -383384401, -380819049, -378273343],
  [-375725452, -373154108, -370543657, -367888243, -365194058, -362478383, -359764958, -357076864, -354429650, -351827289, -349261829, -346716106],
  [-344168274, -341597005, -338986614, -336331269, -333637185, -330921596, -328208144, -325519919, -322872610, -320270279, -317704968, -315159458],
  [-312611816, -310040635, -307430184, -304774640, -302080276, -299364430, -296650805, -293962470, -291315078, -288712681, -286147341, -283601850],
  [-281054260, -278483123, -275872670, -273217117, -270522829, -267807192, -265093890, -262405844, -259758544, -257156032, -254590452, -252044711],
  [-249496965, -246925832, -244315543, -241660225, -238966115, -236250523, -233537169, -230849072, -228201722, -225599106, -223033407, -220487619],
  [-217939940, -215368971, -212758877, -210103675, -207409525, -204693734, -201980067, -199291685, -196644225, -194041663, -191476049, -188930266],
  [-186382509, -183811441, -181201296, -178546131, -175852086, -173136463, -170423022, -167734827, -165087506, -162485095, -159919621, -157373887],
  [-154826038, -152254764, -149644396, -146989102, -144295064, -141579509, -138866116, -136177924, -133530530, -130928010, -128362472, -125816742],
  [-123268935, -120697719, -118087408, -115432166, -112738214, -110022769, -107309452, -104621272, -101973795, -99371087, -96805339, -94259506],
  [-91711755, -89140688, -86530517, -83875349, -81181412, -78465990, -75752698, -73064531, -70417127, -67814560, -65248958, -62703236],
  [-60155562, -57584536, -54974344, -52319047, -49624846, -46909092, -44195559, -41507310, -38859935, -36257444, -33691910, -31146197],
  [-28598473, -26027368, -23417106, -20761807, -18067700, -15352097, -12638745, -9950671, -7303399, -4700923, -2135327, 410495],
  [2958338, 5529505, 8139706, 10794833, 13488744, 16204243, 18917655, 21605879, 24253295, 26855861, 29421433, 31967100],
  [34514720, 37085682, 39695762, 42350895, 45044941, 47760677, 50474421, 53163017, 55810713, 58413391, 60978935, 63524503],
  [66072006, 68642883, 71252935, 73908079, 76602130, 79317783, 82031318, 84719711, 87367308, 89969962, 92535519, 95081114],
  [97628646, 100199552, 102809633, 105464789, 108158820, 110874451, 113587977, 116276368, 118924034, 121526856, 124092620, 126638392],
  [129185999, 131756824, 134366702, 137021639, 139715510, 142431076, 145144640, 147833110, 150480880, 153083876, 155649871, 158195844],
  [160743546, 163314345, 165924091, 168578836, 171272530, 173987973, 176701502, 179390002, 182037725, 184640554, 187206364, 189752236],
  [192299962, 194870884, 197480788, 200135671, 202829484, 205545062, 208258710, 210947297, 213595083, 216197911, 218763650, 221309456],
  [223857198, 226428246, 229038346, 231693366, 234387133, 237102484, 239815822, 242504145, 245151837, 247754746, 250320642, 252866586],
  [255414412, 257985488, 260595561, 263250518, 265944196, 268659428, 271372669, 274060948, 276708654, 279311638, 281877595, 284423486],
  [286971132, 289541975, 292151879, 294806837, 297500721, 300216287, 302929862, 305618390, 308266203, 310869164, 313435062, 315980925],
  [318528560, 321099387, 323709285, 326364276, 329058234, 331773846, 334487320, 337175611, 339823155, 342425891, 344991670, 347537552],
  [350085317, 352656304, 355266304, 357921294, 360615169, 363330722, 366044238, 368732597, 371380172, 373982906, 376548669, 379094549],
  [381642322, 384213273, 386823163, 389478006, 392171764, 394887286, 397600914, 400289507, 402937329, 405540242, 408106078, 410651915],
  [413199577, 415770431, 418380264, 421035056, 423728751, 426444203, 429157786, 431846408, 434494265, 437097127, 439662813, 442208444],
  [444755919, 447326676, 449936540, 452591463, 455285327, 458000957, 460714681, 463403395, 466051357, 468654329, 471220077, 473765699],
  [476313101, 478883778, 481493616, 484148559, 486842406, 489557927, 492271465, 494959986, 497607873, 500210965, 502776975, 505322877],
  [507870457, 510441126, 513050768, 515705441, 518399071, 521114456, 523827947, 526516483, 529164405, 531767564, 534333649, 536879574],
  [539427095, 541997617, 544607050, 547261541, 549955147, 552670730, 555384564, 558073451, 560721579, 563324737, 565890727, 568436603],
  [570984164, 573554791, 576164348, 578818910, 581512504, 584227985, 586941624, 589630294, 592278270, 594881332, 597447263, 599993150],
  [602540824, 605111647, 607721396, 610376042, 613069524, 615784777, 618498242, 621186839, 623834840, 626438008, 629004050, 631549989],
  [634097636, 636668356, 639277977, 641932532, 644625987, 647341239, 650054742, 652743453, 655391628, 657995004, 660561243, 663107281],
  [665654900, 668225534, 670835085, 673489620, 676183109, 678898389, 681611843, 684300446, 686948469, 689551668, 692117755, 694663704],
  [697211290, 699781924, 702391510, 705046127, 707739749, 710455224, 713168850, 715857503, 718505487, 721108618, 723674646, 726220586],
  [728768224, 731338950, 733948632, 736603309, 739296923, 742012332, 744725886, 747414471, 750062401, 752665527, 755231621, 757777679],
  [760325449, 762896258, 765505909, 768160450, 770853900, 773569171, 776282669, 778971310, 781619344, 784222532, 786788566, 789334437],
  [791881965, 794452562, 797062088, 799716609, 802410156, 805125668, 807839512, 810528518, 813176831, 815780130, 818346126, 820891877],
  [823439265, 826009775, 828619322, 831273965, 833967656, 836683208, 839396934, 842085746, 844733922, 847337189, 849903233, 852449060],
  [854996510, 857567043, 860176576, 862831171, 865524760, 868240171, 870953786, 873642532, 876290708, 878894072, 881460285, 884006282],
  [886553805, 889124232, 891733498, 894387796, 897081211, 899796634, 902510397, 905199358, 907847743, 910451297, 913017687, 915563820],
  [918111416, 920681859, 923291079, 925945267, 928638557, 931353907, 934067654, 936756603, 939404902, 942008268, 944574441, 947120432],
  [949668014, 952238555, 954847920, 957502216, 960195523, 962910845, 965624586, 968313553, 970961892, 973565279, 976131414, 978677347],
  [981224921, 983795546, 986405065, 989059497, 991752826, 994468014, 997181549, 999870374, 1002518701, 1005122208, 1007688525, 1010234602],
  [1012782238, 1015352848, 1017962296, 1020616641, 1023309895, 1026024981, 1028738367, 1031427066, 1034075358, 1036678903, 1039245245, 1041791255],
  [1044338714, 1046909091, 1049518351, 1052172636, 1054865993, 1057581348, 1060295065, 1062984019, 1065632434, 1068235987, 1070802301, 1073348303],
  [1075895764, 1078466134, 1081075400, 1083729753, 1086423235, 1089138686, 1091852384, 1094541178, 1097189357, 1099792708, 1102358930, 1104904973],
  [1107452576, 1110023107, 1112632456, 1115286775, 1117980121, 1120695404, 1123409010, 1126097804, 1128745997, 1131349341, 1133915553, 1136461609],
  [1139009226, 1141579713, 1144188929, 1146843044, 1149536228, 1152251498, 1154965257, 1157654345, 1160302881, 1162906485, 1165472800, 1168018800],
  [1170566284, 1173136675, 1175745879, 1178400028, 1181093233, 1183808512, 1186522282, 1189211373, 1191859889, 1194463435, 1197029637, 1199575480],
  [1202122815, 1204693123, 1207302350, 1209956610, 1212649913, 1215365220, 1218078977, 1220768050, 1223416596, 1226020229, 1228586529, 1231132438],
  [1233679779, 1236250047, 1238859226, 1241513455, 1244206753, 1246922020, 1249635677, 1252324659, 1254973202, 1257576969, 1260143525, 1262689718],
  [1265237263, 1267807576, 1270416628, 1273070646, 1275763773, 1278478954, 1281192556, 1283881484, 1286529988, 1289133743, 1291700295, 1294246469],
  [1296793969, 1299364194, 1301973118, 1304626999, 1307320050, 1310035331, 1312749215, 1315438457, 1318087144, 1320690890, 1323257333, 1325803427],
  [1328350935, 1330921258, 1333530336, 1336184385, 1338877562, 1341592853, 1344306641, 1346995745, 1349644303, 1352247953, 1354814329, 1357360411],
  [1359907999, 1362478487, 1365087748, 1367741896, 1370435009, 1373150086, 1375863630, 1378552579, 1381201108, 1383804829, 1386371306, 1388917444],
  [1391464988, 1394035331, 1396644399, 1399298371, 1401991391, 1404706497, 1407420159, 1410109291, 1412758050, 1415361996, 1417928639, 1420474824],
  [1423022301, 1425592537, 1428201548, 1430855560, 1433548699, 1436263944, 1438977692, 1441666778, 1444315370, 1446919113, 1449485593, 1452031694],
  [1454579155, 1457149409, 1459758451, 1462412517, 1465105719, 1467821012, 1470534790, 1473223870, 1475872402, 1478476056, 1481042460, 1483588536],
  [1486136035, 1488706359, 1491315439, 1493969468, 1496662606, 1499377852, 1502091608, 1504780720, 1507429327, 1510033063, 1512599550, 1515145716],
  [1517693302, 1520263686, 1522872767, 1525526726, 1528219756, 1530934920, 1533648647, 1536337785, 1538986481, 1541590298, 1544156746, 1546702728],
  [1549250052, 1551820180, 1554429086, 1557082970, 1559775991, 1562491239, 1565205190, 1567894614, 1570543535, 1573147455, 1575713899, 1578259797],
  [1580806991, 1583377008, 1585985889, 1588639887, 1591333112, 1594048475, 1596762376, 1599451683, 1602100513, 1604704430, 1607270962, 1609816995],
  [1612364318, 1614934415, 1617543304, 1620197233, 1622890331, 1625605534, 1628319243, 1631008377, 1633657139, 1636261118, 1638827813, 1641374032],
  [1643921436, 1646491419, 1649100011, 1651753558, 1654446352, 1657161486, 1659875354, 1662564740, 1665213745, 1667817922, 1670384765, 1672931079],
  [1675478543, 1678048568, 1680657180, 1683310726, 1686003506, 1688718646, 1691432578, 1694122004, 1696770931, 1699374925, 1701941565, 1704487750],
  [1707035216, 1709605358, 1712214133, 1714867805, 1717560596, 1720275607, 1722989359, 1725678681, 1728327593, 1730931595, 1733498209, 1736044353],
  [1738591815, 1741162027, 1743770909, 1746424632, 1749117394, 1751832304, 1754545897, 1757235114, 1759884064, 1762488231, 1765055062, 1767601375],
  [1770148914, 1772719129, 1775327993, 1777981722, 1780674503, 1783389420, 1786102965, 1788792074, 1791440951, 1794045112, 1796611938, 1799158181],
  [1801705562, 1804275561, 1806884243, 1809537909, 1812230748, 1814945825, 1817659605, 1820348901, 1822997816, 1825601902, 1828168645, 1830714861],
  [1833262257, 1835832276, 1838440978, 1841094728, 1843787760, 1846503019, 1849216868, 1851906123, 1854554902, 1857158822, 1859725464, 1862271697],
  [1864819229, 1867389442, 1869998293, 1872652061, 1875344997, 1878060143, 1880773902, 1883463107, 1886111878, 1888715791, 1891282410, 1893828616],
  [1896376090, 1898946183, 1901554849, 1904208373, 1906901068, 1909616128, 1912330038, 1915019564, 1917668705, 1920272908, 1922839639, 1925385770],
  [1927933081, 1930503047, 1933111691, 1935765305, 1938458139, 1941173328, 1943887373, 1946577004, 1949226167, 1951830323, 1954396954, 1956942945],
  [1959490117, 1962059996, 1964668644, 1967322346, 1970015275, 1972730451, 1975444358, 1978133865, 1980783011, 1983387239, 1985953980, 1988500066],
  [1991047274, 1993617123, 1996225673, 1998879218, 2001572001, 2004287094, 2007000940, 2009690413, 2012339622, 2014944046, 2017511074, 2020057448],
  [2022604848, 2025174725, 2027783159, 2030436538, 2033129194, 2035844253, 2038558138, 2041247627, 2043896813, 2046501201, 2049068187, 2051614518],
  [2054161870, 2056731678, 2059340015, 2061993285, 2064685843, 2067400864, 2070114851, 2072804537, 2075453845, 2078058211, 2080625107, 2083171383],
  [2085718769, 2088288688, 2090897159, 2093550551, 2096243212, 2098958245, 2101672124, 2104361685, 2107010921, 2109615257, 2112182136, 2114728417],
  [2117275872, 2119845948, 2122454623, 2125108154, 2127800800, 2130515700, 2133229373, 2135918719, 2138567849, 2141172220, 2143739213, 2146285581],
  [2148833000, 2151402904, 2154011347, 2156664657, 2159357127, 2162071942, 2164785667, 2167475162, 2170124474, 2172729027, 2175296156, 2177842571],
  [2180389947, 2182959758, 2185568126, 2188221473, 2190914116, 2193629157, 2196343073, 2199032626, 2201681816, 2204286148, 2206853078, 2209399387],
  [2211946764, 2214516648, 2217125109, 2219778544, 2222471268, 2225186341, 2227900189, 2230589628, 2233238708, 2235842930, 2238409773, 2240956057],
  [2243503478, 2246073444, 2248681932, 2251335252, 2254027771, 2256742697, 2259456506, 2262145995, 2264795195, 2267399558, 2269966516, 2272512876],
  [2275060341, 2277630320, 2280238814, 2282892150, 2285584676, 2288299621, 2291013512, 2293703107, 2296352409, 2298956827, 2301523721, 2304069887],
  [2306617094, 2309186838, 2311795191, 2314448504, 2317141072, 2319856054, 2322570027, 2325259790, 2327909239, 2330513719, 2333080608, 2335626716],
  [2338173822, 2340743463, 2343351757, 2346005106, 2348697821, 2351412938, 2354126897, 2356816567, 2359465970, 2362070487, 2364637478, 2367183717],
  [2369730945, 2372300670, 2374909009, 2377562348, 2380255001, 2382970067, 2385683961, 2388373503, 2391022809, 2393627357, 2396194500, 2398740924],
  [2401288229, 2403857834, 2406465868, 2409118816, 2411811113, 2414525998, 2417239979, 2419929771, 2422579314, 2425184016, 2427751242, 2430297705],
  [2432845045, 2435414686, 2438022733, 2440675687, 2443368031, 2446083009, 2448797131, 2451487064, 2454136631, 2456741205, 2459308225, 2461854524],
  [2464401840, 2466971613, 2469579886, 2472233044, 2474925476, 2477640388, 2480354308, 2483044057, 2485693573, 2488298175, 2490865210, 2493411483],
  [2495958764, 2498528540, 2501136831, 2503789932, 2506482201, 2509196908, 2511910652, 2514600305, 2517249869, 2519854667, 2522421959, 2524968433],
  [2527515789, 2530085527, 2532693761, 2535346890, 2538039264, 2540754087, 2543467923, 2546157612, 2548807178, 2551411982, 2553979266, 2556525689],
  [2559072927, 2561642487, 2564250550, 2566903600, 2569596017, 2572310943, 2575024885, 2577714650, 2580364194, 2582968891, 2585536079, 2588082472],
  [2590629737, 2593199335, 2595807405, 2598460459, 2601152941, 2603867975, 2606581968, 2609271699, 2611921154, 2614525753, 2617092889, 2619639326],
  [2622186742, 2624756560, 2627364836, 2630017986, 2632710432, 2635425403, 2638139374, 2640829087, 2643478531, 2646083131, 2648650271, 2651196692],
  [2653744032, 2656313692, 2658921748, 2661574640, 2664266821, 2666981602, 2669695591, 2672385543, 2675035298, 2677640138, 2680207363, 2682753711],
  [2685300906, 2687870447, 2690478458, 2693131401, 2695823727, 2698538688, 2701252834, 2703942902, 2706592708, 2709197525, 2711764666, 2714310896],
  [2716857985, 2719427487, 2722035562, 2724688646, 2727381112, 2730096114, 2732810136, 2735500007, 2738149711, 2740754560, 2743321812, 2745868160],
  [2748415309, 2750984782, 2753592721, 2756245568, 2758937750, 2761652518, 2764366407, 2767056215, 2769705934, 2772310926, 2774878435, 2777425069],
  [2779972428, 2782541954, 2785149804, 2787802530, 2790494656, 2793209464, 2795923487, 2798613449, 2801263237, 2803868187, 2806435584, 2808982107],
  [2811529395, 2814098885, 2816706713, 2819359408, 2822051508, 2824766302, 2827480335, 2830170363, 2832820201, 2835425099, 2837992374, 2840538787],
  [2843086047, 2845655606, 2848263547, 2850916336, 2853608464, 2856323210, 2859037120, 2861727005, 2864376775, 2866981693, 2869549012, 2872095463],
  [2874642780, 2877212459, 2879820586, 2882473557, 2885165768, 2887880498, 2890594342, 2893284121, 2895933811, 2898538752, 2901106180, 2903652717],
  [2906199978, 2908769442, 2911377288, 2914030013, 2916722057, 2919436677, 2922150505, 2924840391, 2927490236, 2930095310, 2932662824, 2935209388],
  [2937756625, 2940326021, 2942933776, 2945586467, 2948278626, 2950993500, 2953707576, 2956397578, 2959047375, 2961652283, 2964219601, 2966766031],
  [2969313244, 2971882719, 2974490621, 2977143477, 2979835778, 2982550749, 2985264830, 2987954748, 2990604439, 2993209254, 2995776511, 2998322926],
  [3000870174, 3003439705, 3006047596, 3008700291, 3011392300, 3014106982, 3016820927, 3019510881, 3022160714, 3024765711, 3027333126, 3029879639],
  [3032426914, 3034996403, 3037604225, 3040256885, 3042948921, 3045663684, 3048377785, 3051067964, 3053718011, 3056323111, 3058890464, 3061436777],
  [3063983793, 3066553068, 3069160797, 3071813496, 3074505649, 3077220519, 3079934671, 3082624899, 3085275016, 3087880183, 3090447591, 3092993918],
  [3095540895, 3098110092, 3100717743, 3103370400, 3106062541, 3108777382, 3111491435, 3114181513, 3116831543, 3119436759, 3122004324, 3124550851],
  [3127098005, 3129667311, 3132275000, 3134927647, 3137619766, 3140334625, 3143048727, 3145738801, 3148388780, 3150994003, 3153561693, 3156108402],
  [3158655660, 3161224900, 3163832347, 3166484653, 3169176449, 3171891093, 3174605162, 3177295390, 3179945559, 3182550888, 3185118598, 3187665306],
  [3190212601, 3192781908, 3195389394, 3198041678, 3200733445, 3203448135, 3206162315, 3208852640, 3211502835, 3214108074, 3216675598, 3219222128],
  [3221769371, 3224338810, 3226946580, 3229599186, 3232291162, 3235005878, 3237719926, 3240410070, 3243060154, 3245665383, 3248232939, 3250779481],
  [3253326716, 3255896158, 3258503915, 3261156431, 3263848205, 3266562619, 3269276379, 3271966359, 3274616432, 3277221798, 3279789575, 3282336314],
  [3284883628, 3287453013, 3290060667, 3292713152, 3295405026, 3298119626, 3300833558, 3303523657, 3306173791, 3308779135, 3311346815, 3313893420],
  [3316440587, 3319009836, 3321617418, 3324269943, 3326961968, 3329676776, 3332390866, 3335080996, 3337731042, 3340336247, 3342903817, 3345450373],
  [3347997544, 3350566809, 3353174378, 3355826865, 3358518838, 3361233591, 3363947637, 3366637703, 3369287650, 3371892760, 3374460278, 3377006858],
  [3379554138, 3382123564, 3384731282, 3387383847, 3390075838, 3392790618, 3395504755, 3398194950, 3400845002, 3403450167, 3406017697, 3408564234],
  [3411111391, 3413680627, 3416288124, 3418940460, 3421632250, 3424346893, 3427061013, 3429751380, 3432401716, 3435007114, 3437574715, 3440121157],
  [3442668141, 3445237212, 3447844602, 3450496901, 3453188719, 3455903469, 3458617724, 3461308177, 3463958561, 3466563978, 3469131551, 3471677924],
  [3474224828, 3476793863, 3479401320, 3482053801, 3484745831, 3487460705, 3490174953, 3492865307, 3495515616, 3498121069, 3500688779, 3503235308],
  [3505782305, 3508351315, 3510958590, 3513610758, 3516302435, 3519016978, 3521730986, 3524421236, 3527071547, 3529677116, 3532245054, 3534791863],
  [3537339082, 3539908162, 3542515344, 3545167339, 3547858895, 3550573471, 3553287643, 3555978115, 3558628605, 3561234206, 3563802042, 3566348716],
  [3568895851, 3571464925, 3574072173, 3576724256, 3579415883, 3582130516, 3584844734, 3587535230, 3590185724, 3592791292, 3595359056, 3597905649],
  [3600452747, 3603021856, 3605629183, 3608281337, 3610972928, 3613687375, 3616401344, 3619091621, 3621741988, 3624347563, 3626915419, 3629462126],
  [3632009340, 3634578581, 3637186055, 3639838344, 3642530039, 3645244545, 3647958531, 3650648809, 3653299183, 3655904808, 3658472773, 3661019565],
  [3663566732, 3666135785, 3668743015, 3671395096, 3674086683, 3676801169, 3679515169, 3682205505, 3684855980, 3687461694, 3690029701, 3692576501],
  [3695123659, 3697692670, 3700299827, 3702951844, 3705643435, 3708358046, 3711072223, 3713762621, 3716413005, 3719018543, 3721586370, 3724133063],
  [3726680236, 3729249373, 3731856723, 3734508964, 3737200765, 3739915522, 3742629779, 3745320198, 3747970537, 3750575994, 3753143751, 3755690419],
  [3758237626, 3760806830, 3763414180, 3766066271, 3768757795, 3771472231, 3774186243, 3776876599, 3779527032, 3782132638, 3784700525, 3787247268],
  [3789794483, 3792363640, 3794970926, 3797622963, 3800314461, 3803028958, 3805743129, 3808433711, 3811084379, 3813690111, 3816257937, 3818804462],
  [3821351395, 3823920328, 3826527563, 3829179744, 3831871491, 3834586217, 3837300530, 3839991164, 3842641840, 3845247592, 3847815458, 3850361992],
  [3852908876, 3855477707, 3858084828, 3860736936, 3863428626, 3866143220, 3868857322, 3871547731, 3874198252, 3876804001, 3879372010, 3881918768],
  [3884465862, 3887034813, 3889641928, 3892293937, 3894985557, 3897700202, 3900414425, 3903104942, 3905755517, 3908361298, 3910929385, 3913476242],
  [3916023369, 3918592236, 3921199155, 3923850902, 3926542280, 3929256804, 3931971059, 3934661722, 3937312472, 3939918353, 3942486433, 3945033248],
  [3947580371, 3950149270, 3952756207, 3955407914, 3958099187, 3960813626, 3963527882, 3966218567, 3968869304, 3971475110, 3974043044, 3976589703],
  [3979136758, 3981705739, 3984312898, 3986964899, 3989656428, 3992370961, 3995085167, 3997775777, 4000426475, 4003032303, 4005600298, 4008147000],
  [4010694068, 4013263049, 4015870169, 4018522052, 4021213386, 4023927647, 4026641537, 4029331933, 4031982608, 4034588581, 4037156813, 4039703732],
  [4042250887, 4044819790, 4047426751, 4050078492, 4052769766, 4055484104, 4058198153, 4060888679, 4063539429, 4066145391, 4068713523, 4071260304],
  [4073807318, 4076376107, 4078983040, 4081634902, 4084326428, 4087041066, 4089755374, 4092446007, 4095096684, 4097702507, 4100270543, 4102817303],
  [4105364363, 4107933222, 4110540181, 4113192014, 4115883449, 4118597907, 4121312006, 4124002476, 4126653025, 4129258753, 4131826752, 4134373556],
  [4136920741, 4139489761, 4142096835, 4144748665, 4147440045, 4150154530, 4152868749, 4155559403, 4158210146, 4160816003, 4163384038, 4165930773],
  [4168477791, 4171046608, 4173653520, 4176305246, 4178996561, 4181711035, 4184425332, 4187116158, 4189767144, 4192373220, 4194941343, 4197488021],
  [4200034895, 4202603549, 4205210332, 4207861994, 4210553281, 4213267738, 4215982041, 4218672852, 4221323804, 4223929859, 4226497969, 4229044629],
  [4231591484, 4234160136, 4236766973, 4239418780, 4242110287, 4244824923, 4247539284, 4250230085, 4252881017, 4255487109, 4258055342, 4260602168],
  [4263149169, 4265717879, 4268324612, 4270976155, 4273667340, 4276381692, 4279095827, 4281786491, 4284437404, 4287043588, 4289612011, 4292159076],
  [4294706269, 4297275042, 4299881704, 4302533073, 4305224054, 4307938316, 4310652544, 4313343396, 4315994462, 4318600646, 4321168916, 4323715787],
  [4326262852, 4328831616, 4331438394, 4334089978, 4336781201, 4339495655, 4342210024, 4344900962, 4347552046, 4350158204, 4352726413, 4355273203],
  [4357820219, 4360389009, 4362995873, 4365647549, 4368338767, 4371053025, 4373767050, 4376457662, 4379108552, 4381714675, 4384282963, 4386829868],
  [4389376988, 4391945864, 4394552794, 4397204490, 4399895713, 4402610022, 4405324115, 4408014773, 4410665715, 4413271918, 4415840308, 4418387262],
  [4420934291, 4423502950, 4426109649, 4428761217, 4431452451, 4434166883, 4436881151, 4439571963, 4442223009, 4444829264, 4447397652, 4449944578],
  [4452491575, 4455060169, 4457666758, 4460318218, 4463009396, 4465723836, 4468438151, 4471128950, 4473779865, 4476385915, 4478954111, 4481500935],
  [4484047955, 4486616675, 4489223423, 4491875031, 4494566363, 4497280951, 4499995383, 4502686299, 4505337299, 4507943361, 4510511520, 4513058302],
  [4515605316, 4518174062, 4520780789, 4523432246, 4526123311, 4528837623, 4531551857, 4534242705, 4536893797, 4539500044, 4542068372, 4544615240],
  [4547162232, 4549730872, 4552337479, 4554988830, 4557679771, 4560393995, 4563108273, 4565799289, 4568450582, 4571056954, 4573625266, 4576171986],
  [4578718760, 4581287205, 4583893746, 4586545226, 4589236451, 4591950952, 4594665414, 4597356528, 4600007860, 4602614274, 4605182651, 4607729422],
  [4610276196, 4612844589, 4615451046, 4618102448, 4620793599, 4623507956, 4626222140, 4628912932, 4631564044, 4634170419, 4636738937, 4639285962],
  [4641833000, 4644401565, 4647008032, 4649659275, 4652350213, 4655064496, 4657778762, 4660469666, 4663120851, 4665727277, 4668295865, 4670842959],
  [4673390005, 4675958489, 4678564815, 4681215910, 4683906746, 4686621024, 4689335437, 4692026580, 4694677974, 4697284488, 4699853035, 4702400051],
  [4704947073, 4707515596, 4710121972, 4712773077, 4715463853, 4718177998, 4720892260, 4723583279, 4726234571, 4728840978, 4731409396, 4733956295],
  [4736503286, 4739071911, 4741678495, 4744329838, 4747020815, 4749735062, 4752449305, 4755140288, 4757791599, 4760398075, 4762966577, 4765513524],
  [4768060520, 4770629132, 4773235689, 4775886970, 4778577836, 4781291930, 4784005989, 4786696805, 4789348065, 4791954652, 4794523367, 4797070522],
  [4799617604, 4802186142, 4804792546, 4807443694, 4810134470, 4812848543, 4815562670, 4818253574, 4820904863, 4823511383, 4826079964, 4828626976],
  [4831173941, 4833742399, 4836348789, 4839000056, 4841691123, 4844405561, 4847120011, 4849811106, 4852462402, 4855068813, 4857637273, 4860184216],
  [4862731191, 4865299724, 4867906194, 4870557492, 4873248515, 4875962828, 4878677072, 4881367952, 4884019101, 4886625436, 4889193881, 4891740873],
  [4894287953, 4896856611, 4899463158, 4902114405, 4904805275, 4907519498, 4910233810, 4912924860, 4915576198, 4918182680, 4920751177, 4923298082],
  [4925844946, 4928413341, 4931019687, 4933670871, 4936361805, 4939076161, 4941790687, 4944482022, 4947133647, 4949740339, 4952308911, 4954855763],
  [4957402499, 4959970743, 4962576964, 4965228085, 4967919012, 4970633350, 4973347782, 4976038981, 4978690497, 4981297131, 4983865689, 4986412551],
  [4988959299, 4991527547, 4994133769, 4996784904, 4999475889, 5002190324, 5004904826, 5007596044, 5010247573, 5012854269, 5015422955, 5017969979],
  [5020516873, 5023085179, 5025691313, 5028342232, 5031032948, 5033747166, 5036461562, 5039152755, 5041804318, 5044411126, 5046980005, 5049527262],
  [5052074336, 5054642697, 5057248747, 5059899466, 5062589914, 5065303889, 5068018200, 5070709482, 5073361157, 5075967939, 5078536646, 5081083693],
  [5083630629, 5086198974, 5088805124, 5091456027, 5094146712, 5096860909, 5099575369, 5102266744, 5104918481, 5107525294, 5110093986, 5112640975],
  [5115187873, 5117756268, 5120362559, 5123013615, 5125704334, 5128418380, 5131132517, 5133823508, 5136474988, 5139081756, 5141650561, 5144197715],
  [5146744742, 5149313202, 5151919499, 5154570498, 5157261111, 5159975066, 5162689177, 5165380175, 5168031664, 5170638475, 5173207359, 5175754553],
  [5178301497, 5180869753, 5183475822, 5186126720, 5188817434, 5191531624, 5194246020, 5196937280, 5199588928, 5202195773, 5204764612, 5207311757],
  [5209858687, 5212426934, 5215032965, 5217683805, 5220374498, 5223088713, 5225803084, 5228494227, 5231145689, 5233752307, 5236320939, 5238867970],
  [5241414919, 5243983296, 5246589488, 5249240433, 5251931160, 5254645408, 5257359860, 5260051108, 5262702663, 5265309324, 5267877940, 5270424928],
  [5272971854, 5275540236, 5278146415, 5280797291, 5283487878, 5286201973, 5288916365, 5291607674, 5294259386, 5296866260, 5299435061, 5301982130],
  [5304529007, 5307097251, 5309703290, 5312354061, 5315044552, 5317758527, 5320472853, 5323164235, 5325816080, 5328423018, 5330991763, 5333538674],
  [5336085337, 5338653389, 5341259339, 5343910186, 5346600928, 5349315223, 5352029778, 5354721275, 5357373198, 5359980226, 5362549069, 5365096048],
  [5367642728, 5370210755, 5372816674, 5375467504, 5378158212, 5380872432, 5383586820, 5386278046, 5388929733, 5391536704, 5394105689, 5396652933],
  [5399199885, 5401768073, 5404373969, 5407024596, 5409715018, 5412429024, 5415143383, 5417834694, 5420486449, 5423093452, 5425662476, 5428209755],
  [5430756697, 5433324809, 5435930571, 5438581073, 5441271468, 5443985570, 5446700157, 5449391805, 5452043866, 5454651001, 5457219967, 5459767122],
  [5462313996, 5464882134, 5467487983, 5470138557, 5472828967, 5475543018, 5478257445, 5480948870, 5483600756, 5486207778, 5488776652, 5491323727],
  [5493870577, 5496438794, 5499044810, 5501695558, 5504386050, 5507100075, 5509814438, 5512505819, 5515157712, 5517764813, 5520333805, 5522880971],
  [5525427845, 5527996009, 5530601917, 5533252559, 5535942978, 5538656943, 5541371266, 5544062634, 5546714564, 5549321786, 5551890967, 5554438316],
  [5556985268, 5559553372, 5562159144, 5564809653, 5567499988, 5570213908, 5572928208, 5575619582, 5578271491, 5580878603, 5583447626, 5585994839],
  [5588541714, 5591109793, 5593715574, 5596366139, 5599056631, 5601770816, 5604485388, 5607176926, 5609828870, 5612435932, 5615004864, 5617552002],
  [5620098865, 5622667009, 5625272903, 5627923567, 5630614063, 5633328160, 5636042601, 5638733984, 5641385799, 5643992806, 5646561756, 5649108970],
  [5651655946, 5654224203, 5656830149, 5659480743, 5662171056, 5664884936, 5667599272, 5670290713, 5672942663, 5675549797, 5678118805, 5680665942],
  [5683212705, 5685780689, 5688386399, 5691036886, 5693727263, 5696441333, 5699155918, 5701847675, 5704499955, 5707107318, 5709676395, 5712223473],
  [5714770113, 5717337970, 5719943609, 5722594102, 5725284541, 5727998677, 5730713199, 5733404731, 5736056790, 5738664046, 5741233123, 5743780265],
  [5746326978, 5748894881, 5751500531, 5754151002, 5756841381, 5759555439, 5762269924, 5764961436, 5767613460, 5770220725, 5772789902, 5775337207],
  [5777884083, 5780452051, 5783057595, 5785707845, 5788398013, 5791111941, 5793826431, 5796518060, 5799170219, 5801777598, 5804346897, 5806894341],
  [5809441336, 5812009369, 5814614911, 5817265070, 5819955076, 5822668831, 5825383190, 5828074811, 5830727025, 5833334360, 5835903476, 5838450689],
  [5840997519, 5843565519, 5846171153, 5848821468, 5851511635, 5854225547, 5856940030, 5859631703, 5862283953, 5864891343, 5867460478, 5870007641],
  [5872554400, 5875122389, 5877728128, 5880378629, 5883068922, 5885782800, 5888497112, 5891188538, 5893840586, 5896447939, 5899017205, 5901564569],
  [5904111487, 5906679541, 5909285246, 5911935650, 5914625829, 5917339580, 5920053786, 5922745169, 5925397204, 5928004567, 5930573868, 5933121233],
  [5935668053, 5938235898, 5940841347, 5943491579, 5946181801, 5948895817, 5951610375, 5954302089, 5956954357, 5959561796, 5962131044, 5964678334],
  [5967225124, 5969792984, 5972398468, 5975048736, 5977739014, 5980453135, 5983167754, 5985859384, 5988511469, 5991118701, 5993687776, 5996234975],
  [5998781782, 6001349745, 6003955352, 6006605679, 6009295896, 6012009881, 6014724441, 6017416123, 6020068282, 6022675559, 6025244637, 6027791816],
  [6030338609, 6032906552, 6035512089, 6038162301, 6040852401, 6043566305, 6046280889, 6048972751, 6051625195, 6054232767, 6056802071, 6059349342],
  [6061896086, 6064463907, 6067069342, 6069719490, 6072409537, 6075123371, 6077837866, 6080529706, 6083182208, 6085789822, 6088359085, 6090906229],
  [6093452787, 6096020427, 6098625760, 6101275929, 6103966105, 6106680124, 6109394771, 6112086659, 6114739172, 6117346855, 6119916236, 6122463494],
  [6125010127, 6127577786, 6130183112, 6132833286, 6135523466, 6138237453, 6140952020, 6143643754, 6146296095, 6148903720, 6151473227, 6154020753],
  [6156567680, 6159135537, 6161740867, 6164390848, 6167080747, 6169794478, 6172508894, 6175200618, 6177852994, 6180460624, 6183030114, 6185577608],
  [6188124482, 6190692261, 6193297478, 6195947329, 6198637157, 6201350956, 6204065579, 6206757596, 6209410267, 6212018054, 6214587509, 6217134873],
  [6219681658, 6222249453, 6224854797, 6227504822, 6230194780, 6232908620, 6235623162, 6238314973, 6240967425, 6243575072, 6246144457, 6248691786],
  [6251238570, 6253806430, 6256411903, 6259062068, 6261752070, 6264465783, 6267180127, 6269871791, 6272524157, 6275131798, 6277701256, 6280248684],
  [6282795525, 6285363344, 6287968674, 6290618670, 6293308583, 6296022304, 6298736696, 6301428445, 6304080943, 6306688739, 6309258356, 6311805908],
  [6314352786, 6316920554, 6319525803, 6322175741, 6324865644, 6327579417, 6330293864, 6332985608, 6335638025, 6338245658, 6340815069, 6343362438],
  [6345909197, 6348476915, 6351082165, 6353732149, 6356422139, 6359136045, 6361850666, 6364542531, 6367194961, 6369802538, 6372371861, 6374919155],
  [6377465893, 6380033652, 6382638988, 6385289057, 6387979086, 6390692972, 6393407563, 6396099414, 6398751838, 6401359423, 6403928781, 6406476132],
  [6409022942, 6411590774, 6414196134, 6416846136, 6419536024, 6422249741, 6424964192, 6427656038, 6430308580, 6432916309, 6435485735, 6438033001],
  [6440579579, 6443147109, 6445752198, 6448402034, 6451091899, 6453805754, 6456520460, 6459212613, 6461865478, 6464473457, 6467042987, 6469590226],
  [6472136688, 6474704070, 6477309064, 6479958922, 6482648912, 6485362916, 6488077669, 6490769698, 6493422372, 6496030241, 6498599794, 6501147149],
  [6503693751, 6506261233, 6508866249, 6511516056, 6514205932, 6516919757, 6519634357, 6522326312, 6524978938, 6527586801, 6530156446, 6532703982],
  [6535250778, 6537818338, 6540423218, 6543072710, 6545762262, 6548475916, 6551190533, 6553882667, 6556535545, 6559143615, 6561713390, 6564261009],
  [6566807865, 6569375489, 6571980443, 6574629969, 6577319477, 6580033056, 6582747619, 6585439740, 6588092626, 6590700650, 6593270285, 6595817718],
  [6598364437, 6600932044, 6603537106, 6606186804, 6608876440, 6611590038, 6614304555, 6616996604, 6619649443, 6622257486, 6624827160, 6627374596],
  [6629921288, 6632488888, 6635094016, 6637743844, 6640433598, 6643147219, 6645861643, 6648553547, 6651206272, 6653814307, 6656384109, 6658931746],
  [6661478614, 6664046312, 6666651452, 6669301237, 6671990945, 6674704513, 6677418839, 6680110633, 6682763287, 6685371310, 6687941127, 6690488746],
  [6693035513, 6695603017, 6698207912, 6700857503, 6703547162, 6706260884, 6708975509, 6711667602, 6714320444, 6716928506, 6719498251, 6722045785],
  [6724592516, 6727160032, 6729764975, 6732414651, 6735104456, 6737818358, 6740533116, 6743225205, 6745877907, 6748485764, 6751055334, 6753602787],
  [6756149560, 6758717220, 6761322330, 6763972098, 6766661855, 6769375587, 6772090174, 6774782208, 6777434932, 6780042814, 6782612379, 6785159807],
  [6787706548, 6790274144, 6792879122, 6795528690, 6798218240, 6800931859, 6803646481, 6806338701, 6808991731, 6811599933, 6814169715, 6816717191],
  [6819263827, 6821831269, 6824436168, 6827085766, 6829775394, 6832489074, 6835203734, 6837895980, 6840549025, 6843157220, 6845726958, 6848274338],
  [6850820827, 6853388111, 6855992900, 6858642493, 6861332210, 6864045974, 6866760647, 6869452831, 6872105797, 6874713982, 6877283791, 6879831280],
  [6882377862, 6884945177, 6887549928, 6890199436, 6892889073, 6895602807, 6898317461, 6901009602, 6903662512, 6906270685, 6908840597, 6911388306],
  [6913935150, 6916502671, 6919107481, 6921756879, 6924446318, 6927159877, 6929874438, 6932566567, 6935219510, 6937827702, 6940397577, 6942945187],
  [6945491899, 6948059279, 6950663948, 6953313215, 6956002540, 6958716063, 6961430742, 6964123107, 6966776297, 6969384629, 6971954484, 6974501979],
  [6977048588, 6979615946, 6982220697, 6984870127, 6987559651, 6990273314, 6992988006, 6995680280, 6998333342, 7000941584, 7003511410, 7006058906],
  [7008605533, 7011172948, 7013777801, 7016427336, 7019116887, 7021830435, 7024544901, 7027236968, 7029889917, 7032498146, 7035068045, 7037615653],
  [7040162347, 7042729702, 7045334356, 7047983625, 7050672952, 7053386422, 7056100943, 7058793128, 7061446250, 7064054688, 7066624784, 7069172533],
  [7071719278, 7074286607, 7076891217, 7079540483, 7082229867, 7084943444, 7087658110, 7090350392, 7093003473, 7095611748, 7098181644, 7100729226],
  [7103275881, 7105843199, 7108447844, 7111097172, 7113786633, 7116500262, 7119214948, 7121907231, 7124560277, 7127168482, 7129738291, 7132285814],
  [7134832474, 7137399863, 7140004604, 7142653970, 7145343386, 7148056955, 7150771601, 7153463893, 7156117012, 7158725315, 7161295215, 7163842809],
  [7166389528, 7168956975, 7171561765, 7174211148, 7176900532, 7179614037, 7182328632, 7185020929, 7187674135, 7190282575, 7192852555, 7195400073],
  [7197946557, 7200513691, 7203118201, 7205767430, 7208456788, 7211170352, 7213885083, 7216577578, 7219230997, 7221839607, 7224409678, 7226957216],
  [7229503653, 7232070688, 7234675103, 7237324320, 7240013812, 7242727581, 7245442427, 7248134880, 7250788165, 7253396669, 7255966748, 7258514403]
];
const stems = "甲乙丙丁戊己庚辛壬癸";
const branches = "子丑寅卯辰巳午未申酉戌亥";
const gods = {"甲": {"甲": "比肩", "乙": "劫财", "丙": "食神", "丁": "伤官", "戊": "偏财", "己": "正财", "庚": "七杀", "辛": "正官", "壬": "偏印", "癸": "正印"}, "乙": {"甲": "劫财", "乙": "比肩", "丙": "伤官", "丁": "食神", "戊": "正财", "己": "偏财", "庚": "正官", "辛": "七杀", "壬": "正印", "癸": "偏印"}, "丙": {"甲": "偏印", "乙": "正印", "丙": "比肩", "丁": "劫财", "戊": "食神", "己": "伤官", "庚": "偏财", "辛": "正财", "壬": "七杀", "癸": "正官"}, "丁": {"甲": "正印", "乙": "偏印", "丙": "劫财", "丁": "比肩", "戊": "伤官", "己": "食神", "庚": "正财", "辛": "偏财", "壬": "正官", "癸": "七杀"}, "戊": {"甲": "七杀", "乙": "正官", "丙": "偏印", "丁": "正印", "戊": "比肩", "己": "劫财", "庚": "食神", "辛": "伤官", "壬": "偏财", "癸": "正财"}, "己": {"甲": "正官", "乙": "七杀", "丙": "正印", "丁": "偏印", "戊": "劫财", "己": "比肩", "庚": "伤官", "辛": "食神", "壬": "正财", "癸": "偏财"}, "庚": {"甲": "偏财", "乙": "正财", "丙": "七杀", "丁": "正官", "戊": "偏印", "己": "正印", "庚": "比肩", "辛": "劫财", "壬": "食神", "癸": "伤官"}, "辛": {"甲": "正财", "乙": "偏财", "丙": "正官", "丁": "七杀", "戊": "正印", "己": "偏印", "庚": "劫财", "辛": "比肩", "壬": "伤官", "癸": "食神"}, "壬": {"甲": "食神", "乙": "伤官", "丙": "偏财", "丁": "正财", "戊": "七杀", "己": "正官", "庚": "偏印", "辛": "正印", "壬": "比肩", "癸": "劫财"}, "癸": {"甲": "伤官", "乙": "食神", "丙": "正财", "丁": "偏财", "戊": "正官", "己": "七杀", "庚": "正印", "辛": "偏印", "壬": "劫财", "癸": "比肩"}};
const hiddenStems = {"子": ["癸"], "丑": ["己", "癸", "辛"], "寅": ["甲", "丙", "戊"], "卯": ["乙"], "辰": ["戊", "乙", "癸"], "巳": ["丙", "庚", "戊"], "午": ["丁", "己"], "未": ["己", "丁", "乙"], "申": ["庚", "壬", "戊"], "酉": ["辛"], "戌": ["戊", "辛", "丁"], "亥": ["壬", "甲"]};
const jieNames = "立春 惊蛰 清明 立夏 芒种 小暑 立秋 白露 寒露 立冬 大雪 小寒".split(" ");
const yearName = y => stems[(y-4)%10] + branches[(y-4)%12];
const monthName = (y,i) => stems[((y-4)*2+2+i)%10] + branches[(i+2)%12];

function renderLuck(report) {
  const root = qs("#luck");
  if (!root) return;
  const {birth,bazi} = report;
  const luck = bazi?.dayun;
  const pillars = state.chart?.chart?.pillars;
  if (!luck?.length || !pillars) return;
  const exact = birth._chart_method?.luck_start === "exact_jie_minutes" ||
    report.method?.luck_start === "exact_jie_minutes";
  const age = report.method_changes?.selected_luck_start_age ?? (exact ? null : 3);
  if (!Number.isFinite(age)) {
    root.textContent = tr("未返回起运年龄 · ", "Start age unavailable · ") + luck.join(" ");
    return;
  }
  const en = isEn();
  const god = s => {
    const g = gods[bazi.pillars.日[0]]?.[s] || "";
    return en ? (I18N()?.tenGodEn(g) || g) : g;
  };
  const now = Date.now()/1000;
  const civil = new Date(now*1000).getUTCFullYear();
  const current = now < jieSeconds[civil-1900]?.[0] ? civil-1 : civil;
  // Same integer year grouping as g8_05_rhythm._current_dayun, without clamping current labels.
  const first = Number(birth.y) + Math.ceil(age);
  const active = Math.floor((current-first)/10);
  let step = Math.max(0,Math.min(active,luck.length-1));
  let year = step === active ? current : first+10*step;
  const range = (n,fn) => Array.from({length:n},(_,i)=>fn(i)).join("");
  const card = (kind,id,label,name,isNow,isSelected) =>
    `<button type="button" data-${kind}="${id}" aria-pressed="${isSelected}">
      ${label}<b>${esc(name)}</b>${esc(god(name[0]))}
      <small>${[isNow?tr("当前","Now"):"",isSelected?tr("选中","Active"):""].filter(Boolean).join("·")}</small></button>`;
  root.innerHTML = `<h3>${tr("大运","Luck Cycles")} <small>${en ? `Starts age ${age} · ${exact ? "Exact Solar Terms" : "Standard"}` : `${age} 岁起运 · ${exact?"按交节时差":"固定起运"}`}</small></h3>
    <div class="cycles"></div><h3>${tr("流年","Annual Cycles")} <small></small></h3><div class="years"></div>
    <h3>${tr("流月","Monthly Cycles")} <small></small></h3><div class="months"></div>
    <details><summary>${tr("展开细盘 · 大运、流年与四柱","Expand Full Grid · Luck, Annual & Pillars")}</summary><div class="six"></div></details>
    <p>${tr("按整年归组，起运年龄向上取整列首年，不代表实际交运日。立春换年，交节换月，日期为北京时间。切换仅更新盘面。","Grouped by solar year from Lichun (Start of Spring). Switching updates the cycle view only.")}</p>`;
  function draw() {
    const start = first+step*10;
    root.querySelector(".cycles").innerHTML = range(luck.length,i=>{
      const y = first+10*i;
      return card("step",i,`${y}–${y+9}<br>${en ? `Age ${+(age+i*10).toFixed(2)}` : `${+(age+i*10).toFixed(4)}岁起`}`,luck[i],i===active,i===step);
    });
    root.querySelector(".years").previousElementSibling.lastElementChild.textContent = en
      ? `${luck[step]} Cycle · ${active<0?"Pre-Cycle":active>=luck.length?"Beyond 8th Cycle":"Selected "+year}`
      : luck[step]+"运 · "+(active<0?"尚未起运":active>=luck.length?"当前超出八运":"选中 "+year);
    root.querySelector(".years").innerHTML = range(10,i=>
      card("year",start+i,start+i,yearName(start+i),start+i===current,start+i===year));
    const terms = jieSeconds[year-1900];
    const months = root.querySelector(".months");
    months.previousElementSibling.lastElementChild.textContent = en
      ? `${year} ${yearName(year)} · Lichun to Lichun`
      : year+" "+yearName(year)+" · 立春至次年立春";
    months.innerHTML = range(12,i=>{
      const date = terms ? new Date((terms[i]+28800)*1000).toISOString().slice(5,10) : "—";
      const live = year===current && terms && now>=terms[i] && (i===11 || now<terms[i+1]);
      const name = monthName(year,i);
      const termLabel = en ? (I18N()?.jieEn(jieNames[i]) || jieNames[i]) : jieNames[i];
      return card("month",i,`${termLabel}<br>${date}`,name,live,false);
    });
    const columns = [
      [tr("大运","Luck"),luck[step],"大运"],
      [tr("流年","Year"),yearName(year),"流年"],
      ...pillars.map(p=>[en ? (I18N()?.pillarPosEn(p.position) || p.position) : p.position+"柱", p.stem?p.stem+p.branch:"", p.position+"柱"]),
    ];
    root.querySelector(".six").innerHTML = columns.map(([title,name,rawTitle])=>
      `<div>${esc(title)}<br>${rawTitle==="日柱"?tr("日主","Day Master"):esc(en ? (I18N()?.tenGodEn(bazi.shishen?.[rawTitle[0]] || gods[bazi.pillars.日[0]]?.[name[0]] || "") || "") : (bazi.shishen?.[rawTitle[0]] || god(name[0])))}
      <b class="${rawTitle==="日柱"?"self-stem":""}">${esc(name[0]||"—")}</b><b>${esc(name[1]||"—")}</b>
      ${(hiddenStems[name[1]]||[]).map(s=>esc(s+" "+god(s))).join("<br>")}</div>`).join("");
  }
  root.onclick = event => {
    const button = event.target.closest("[data-step],[data-year]");
    if (!button) return;
    const key = button.hasAttribute("data-step")?"step":"year";
    const value = Number(button.dataset[key]);
    if (key==="step") {
      if (step!==value) year = value===active?current:first+10*value;
      step=value;
    } else year=value;
    draw();
    root.querySelector(`[data-${key}="${value}"]`).focus({preventScroll:true});
  };
  draw();
}

function sampleBanner(mode) {
  const isSample = mode === "pair"
    ? Boolean(readJson(KEYS.pairSample))
    : Boolean(readJson(KEYS.singleSample));
  if (!isSample) return "";
  return `
    <div class="sample-banner" role="note" data-sample-banner="${mode}">
      <div>
        <strong>${tr("演示样例 · 非本人命盘", "Example chart · Not your birth details")}</strong>
        <span>${tr("排盘须填写完整公历出生日期与出生时间，确保四柱齐全。", "Enter your solar birth date, birth time, and birthplace to generate all four pillars.")}</span>
      </div>
      <a class="btn btn--primary" href="/preview/g6c/form" data-route="form">${tr("填写我的真实生辰", "Enter My Birth Info")}</a>
    </div>`;
}

function renderSingle(dimKey) {
  if (!state.single) return;
  const report = state.single;
  const en = isEn();
  const dimensions = report.dimensions;
  const selected = dimKey && dimensions[dimKey] ? dimKey : Object.keys(dimensions)[0];
  const item = dimensions[selected];
  const claims = item.claims || [];
  const evItems = item.evidence?.items || [];
  const dmLabel = en ? `${I18N()?.stemEn(report.day_master) || report.day_master} Day Master` : `${report.day_master}日主`;
  const unitLabel = en ? "words" : "字";
  qs("#single-person").innerHTML = `<b>${esc(birthLine(report.birth))}</b><span>${esc(dmLabel)} · ${esc(report.metadata.word_count)} ${unitLabel} · ${esc(report.metadata.evidence_items ?? evItems.length)} ${tr("条证据", "citations")}</span>`;
  renderNav(qs("#single-nav"), report, selected, (key) =>
    navigate("single", `dim=${encodeURIComponent(key)}`, true),
  );
  qs("#single-main").innerHTML = `
    ${sampleBanner("single")}
    ${selected==="overview"?`<div class="luck-birth">${tr("命格总览","Life Overview")} · ${esc(birthLine(report.birth))}</div>${miniChart()}<section id="luck"></section>`:""}
    <div class="report-head">
      <div>
        <span class="app-kicker">${tr("十三维综合报告", "13-Dimension Report")}</span>
        <h1>${esc(item.label)}</h1>
        <p>${tr(`本维共 ${claims.length} 个正文段；每一段保留命盘事实、规则依据或编辑边界。`, `${claims.length} structured sections in this dimension — each grounded in chart facts, classical rules, or clear boundaries.`)}</p>
        <div class="report-actions">
          <a class="btn btn--primary" href="/preview/g6b/">${tr("打开完整命盘事实图", "Chart Fact Map (Chinese)")}</a>
          <button class="btn btn--secondary" type="button" data-open-ai="single">${tr("连续追问", "Follow-up Q&A")}</button>
          <button class="btn btn--secondary" type="button" data-g801-save="single">${window.__G801_LOGGED_IN__ ? tr("保存当前报告", "Save Report") : tr("登录后保存到云端", "Sign In to Save")}</button>
          <a class="btn btn--secondary" href="${evidenceLink("single", selected, "")}" data-route="evidence">${tr("查看本维证据", "View Citations")}</a>
          <a class="btn btn--secondary" href="/preview/g6c/form" data-route="form">${tr("返回修改", "Edit Birth Info")}</a>
          ${exportPanel("single")}
        </div>
      </div>
      <span class="status-chip">${item.character_count ?? item.word_count} ${unitLabel}</span>
    </div>
    ${methodBadge(report)}
    ${selected==="overview"?"":miniChart()}
    <div class="claim-stack">
      ${claims
        .map(
          (claim) => `
            <article class="claim-card" data-claim-id="${esc(claim.claim_id)}" data-dimension="${esc(selected)}" data-side="single">
              <div class="claim-card__meta"><span>${esc(claim.basis_label || tr("正文解读", "Reading"))}</span><span>${tr("可回查依据", "Source-Backed")}</span></div>
              <p>${esc(displayText(claim.text))}</p>
              <a class="evidence-link" href="${evidenceLink("single", selected, claim.claim_id)}" data-route="evidence">${tr("查看这一段证据", "Inspect Citations")}</a>
            </article>`,
        )
        .join("")}
    </div>`;
  renderLuck(report);
  qs("#single-main").querySelectorAll("#luck .months").forEach(group => {
    group.onclick = event => {
      const button = event.target.closest("button");
      if (!button) return;
      const open = button.getAttribute("aria-pressed") !== "true";
      button.focus({preventScroll:true});
      button.setAttribute("aria-pressed",String(open));
    };
    group.addEventListener("focusout", event => event.target.setAttribute("aria-pressed","false"));
    group.onkeydown = event => {
      if (event.key === "Escape") event.target.setAttribute("aria-pressed","false");
    };
  });
  qs("#single-evidence").innerHTML = `
    <span class="app-kicker">${tr("本维证据", "Dimension Citations")}</span>
    <h2>${esc(item.label)}</h2>
    <p class="muted">${tr(`本维 ${evItems.length} 条可回查依据（全盘共 ${report.metadata.evidence_items} 条），先看白话解读，再核古籍原文与出处。`, `${evItems.length} verifiable citations here (${report.metadata.evidence_items ?? evItems.length} total) — classical Chinese source paired with English notes.`)}</p>
    <div class="evidence-cards">${evidenceCards(evItems, "single", selected)}</div>`;
}

function pairOverviewText(item) {
  if (isEn()) {
    const sentences = displayText(item.interaction).match(/[^.!?]+[.!?]?/gu) || [];
    const outlook = (sentences.at(-1) || "").trim();
    const caution = displayText(item.friction);
    return {
      summary: [outlook, caution].filter(Boolean).join(" "),
      shared: displayText(item.action),
      complement: sentences.at(-2)?.trim() || outlook,
      caution,
    };
  }
  const sentences = displayText(item.interaction).match(/[^。！？]+[。！？]?/gu) || [];
  const outlook = (sentences.at(-1) || "").trim()
    .replace(/^(?:你们需要的|关键)不是[^。！？]+?，而是/, "")
    .replace(/^(?:真正需要商量的是|关系要分清)[：:]/, "先商量")
    .replace("可执行的动作", "具体做法");
  const caution = displayText(item.friction);
  const shortCaution = caution.replace(/^最常见的误伤不是[^。！？]+?，而是/, "");
  return {
    summary: [outlook, shortCaution].filter(Boolean).join(""),
    shared: displayText(item.action),
    complement: sentences.at(-2)?.trim() || outlook,
    caution,
  };
}

function pairPillars(person, label) {
  const pillars = person?.report?.bazi?.pillars || {};
  const en = isEn();
  const dm = person?.day_master ? (en ? (I18N()?.stemEn(person.day_master) || person.day_master) : `${person.day_master}日主`) : "";
  return `<div class="pair-structure__person">
    <h3>${label}<small>${esc(dm)}</small></h3>
    <div class="pair-structure__pillars">
      ${["年", "月", "日", "时"].map((position) => {
        const chars = [...String(pillars[position] || "")];
        const posLabel = en ? (I18N()?.pillarPosEn(position) || position) : `${position}柱`;
        return `<div class="pair-structure__pillar"><small>${esc(posLabel)}</small>${
          chars.length === 2
            ? `<b>${esc(chars[0])}</b><b>${esc(chars[1])}</b>`
            : `<span aria-label="${tr("未提供", "N/A")}">—</span>`
        }</div>`;
      }).join("")}
    </div>
  </div>`;
}

function pairStructure(report, overview) {
  const people = report.people || {};
  const countsA = elementCounts(people.a?.report?.bazi);
  const countsB = elementCounts(people.b?.report?.bazi);
  const hasA = Object.values(countsA).some(Boolean);
  const hasB = Object.values(countsB).some(Boolean);
  const en = isEn();
  const elementBar = (count, hasData, element, who) => {
    const label = who === "you" ? tr("你", "You") : tr("对方", "Partner");
    const elName = en ? (I18N()?.elementEn(element) || element) : element;
    return hasData
      ? `<span class="pair-elements__${who}"><span><span class="pair-elements__label">${en ? `${label} ${elName} ` : `${label}的${element}有`}</span>${count}</span><i aria-hidden="true" style="--count:${count}"></i></span>`
      : `<span class="pair-elements__${who}" aria-label="${label} N/A">—</span>`;
  };
  return `
    <section class="pair-structure" aria-labelledby="pair-structure-title">
      <h2 id="pair-structure-title">${tr("两张命盘对照", "Side-by-Side Chart Comparison")}</h2>
      <div class="pair-structure__people">${pairPillars(people.a, tr("你", "You"))}${pairPillars(people.b, tr("对方", "Partner"))}</div>
      <figure class="pair-elements">
        <figcaption><b>${tr("五行分布", "Five Elements Balance")}</b><small>${tr("按四柱天干、地支所属的五行计数", "Counted across visible Heavenly Stems and Earthly Branches")}</small></figcaption>
        ${Object.entries(countsA).map(([element, count]) => `
          <div class="pair-elements__row">
            ${elementBar(count, hasA, element, "you")}
            <b>${esc(en ? (I18N()?.elementEn(element) || element) : element)}</b>
            ${elementBar(countsB[element], hasB, element, "other")}
          </div>`).join("")}
      </figure>
      <dl class="pair-structure__notes">
        <div><dt>${tr("同步点", "Alignment")}</dt><dd>${esc(overview.shared)}</dd></div>
        <div><dt>${tr("互补点", "Complement")}</dt><dd>${esc(overview.complement)}</dd></div>
        <div><dt>${tr("摩擦留意点", "Friction Watch")}</dt><dd>${esc(overview.caution)}</dd></div>
      </dl>
    </section>`;
}

function renderPair(dimKey) {
  if (!state.pair) return;
  const report = state.pair;
  const en = isEn();
  const dimensions = report.dimensions;
  const selected = dimKey && dimensions[dimKey] ? dimKey : Object.keys(dimensions)[0];
  const item = dimensions[selected];
  const overview = pairOverviewText(item);
  const dmA = en ? (I18N()?.stemEn(report.people.a.day_master) || report.people.a.day_master) : `${report.people.a.day_master}日主`;
  const dmB = en ? (I18N()?.stemEn(report.people.b.day_master) || report.people.b.day_master) : `${report.people.b.day_master}日主`;
  qs("#pair-person").innerHTML = `<b>${esc(dmA)} × ${esc(dmB)}</b><span>${esc(report.metadata.word_count)} ${tr("字共同互动", "words")} · ${report.metadata.dimension_count} ${tr("维", "dims")}</span>`;
  renderNav(qs("#pair-nav"), report, selected, (key) =>
    navigate("pair", `dim=${encodeURIComponent(key)}`, true),
  );
  const evA = item.evidence?.a?.items || [];
  const evB = item.evidence?.b?.items || [];
  qs("#pair-main").innerHTML = `
    ${sampleBanner("pair")}
    <div class="report-head pair-head">
      <div><span class="app-kicker">${tr("双盘关系报告", "Two-Chart Relationship Report")}</span><h1>${esc(item.label)}</h1></div>
    </div>
    <p class="pair-summary">${esc(overview.summary)}</p>
    ${pairStructure(report, overview)}
    ${methodBadge(report, "pair")}
    <div class="report-actions"><button class="btn btn--secondary" type="button" data-open-ai="pair">${tr("连续追问", "Follow-up Q&A")}</button><button class="btn btn--secondary" type="button" data-g801-save="pair">${window.__G801_LOGGED_IN__ ? tr("保存当前报告", "Save Report") : tr("登录后保存到云端", "Sign In to Save")}</button><a class="btn btn--secondary" href="${evidenceLink("pair", selected, "")}" data-route="evidence">${tr("查看双方证据", "View Citations")}</a><a class="btn btn--secondary" href="/preview/g6c/form" data-route="form">${tr("返回修改", "Edit Both Charts")}</a>${exportPanel("pair")}</div>
    <div class="pair-grid">
      <article class="pair-card"><span class="pair-owner">${tr("你的机制", "Your Mechanism")}</span><h3>${esc(dmA)}</h3><p>${esc(displayText(item.a_mechanism || item.a_signal))}</p></article>
      <article class="pair-card"><span class="pair-owner">${tr("对方的机制", "Partner's Mechanism")}</span><h3>${esc(dmB)}</h3><p>${esc(displayText(item.b_mechanism || item.b_signal))}</p></article>
      <article class="pair-card pair-card--wide"><span class="pair-owner">${tr("共同互动", "Shared Interaction")}</span><h3>${tr("两套机制怎么碰在一起", "How Both Charts Interact")}</h3><p>${esc(displayText(item.interaction))}</p></article>
      <article class="pair-card"><span class="pair-owner">${tr("摩擦", "Friction")}</span><p>${esc(displayText(item.friction))}</p></article>
      <article class="pair-card"><span class="pair-owner">${tr("共同行动", "Shared Action")}</span><p>${esc(displayText(item.action))}</p></article>
      <article class="pair-card pair-card--wide"><span class="pair-owner">${tr("共同复盘", "Joint Review")}</span><p>${esc(displayText(item.joint_review || ""))}</p></article>
      <article class="pair-card pair-card--wide"><span class="pair-owner">${tr("边界", "Boundary")}</span><p>${esc(displayText(item.boundary))}</p></article>
    </div>
    <div class="claim-stack">
      ${(item.claims || [])
        .map(
          (claim) => `
            <article class="claim-card" data-claim-id="${esc(claim.claim_id)}" data-dimension="${esc(selected)}" data-side="${esc(pairClaimSide(claim))}">
              <div class="claim-card__meta"><span>${esc(claim.basis_label || tr("正文解读", "Reading"))}</span><span>${tr("可回查依据", "Source-Backed")}</span></div>
              <p>${esc(displayText(claim.text))}</p>
            </article>`,
        )
        .join("")}
    </div>
    <div class="evidence-cards">${evidenceCards([
      ...evA.slice(0, 2).map((entry) => ({ ...entry, _side: "A" })),
      ...evB.slice(0, 2).map((entry) => ({ ...entry, _side: "B" })),
    ], "A", selected)}</div>`;
}

function renderEvidence() {
  const params = new URLSearchParams(location.search);
  const requestedMode = params.get("mode") || readJson(KEYS.mode) || state.mode || "single";
  let mode = requestedMode === "pair" ? "pair" : "single";
  let report = mode === "pair" ? state.pair : state.single;
  if (!report) {
    if (state.pair) {
      mode = "pair";
      report = state.pair;
    } else if (state.single) {
      mode = "single";
      report = state.single;
    }
  }
  const backLink = qs("#evidence-back");
  if (!report) {
    qs("#evidence-person").innerHTML = `<b>${tr("暂无命盘证据", "No Report Citations Yet")}</b><span>${tr("当前会话还没有可回查的命盘报告", "Generate a report first to inspect citations")}</span>`;
    qs("#evidence-nav").innerHTML = "";
    if (backLink) {
      backLink.dataset.route = "form";
      backLink.href = "/preview/g6c/form";
      backLink.textContent = tr("去填写出生信息", "Enter Birth Info");
    }
    qs("#evidence-main").innerHTML = `
      <div class="report-head">
        <div>
          <span class="app-kicker">${tr("原文与出处回查", "Classical Source Verification")}</span>
          <h1>${tr("证据回查", "Evidence & Citations")}</h1>
          <p>${tr("先生成单盘或双盘报告，再在这里逐条核对每段判断的古籍原文与出处。", "Generate a single or two-chart report first, then verify every claim against classical sources here.")}</p>
        </div>
        <span class="status-chip">${tr("等待生成", "Pending")}</span>
      </div>
      <article class="evidence-empty" id="evidence-empty">
        <h2>${tr("当前会话还没有可回查的命盘报告", "No Chart Report in This Session Yet")}</h2>
        <p>${tr("你可以点击下方按钮加载一份示例命盘体验证据回查，或者去填写出生信息生成自己的报告。", "Explore citations with an example chart, or enter your birth details to generate your own.")}</p>
        <div class="report-actions">
          <button class="btn btn--primary" type="button" data-evidence-sample="single">${tr("加载示例命盘并查看证据", "Explore Example Citations")}</button>
          <a class="btn btn--secondary" href="/preview/g6c/form" data-route="form">${tr("去填写出生信息", "Enter Birth Info")}</a>
        </div>
        <p class="form-status" id="evidence-empty-status" role="status" aria-live="polite"></p>
      </article>`;
    return;
  }
  state.mode = mode;
  const dimensions = report.dimensions;
  const selected = params.get("dim") && dimensions[params.get("dim")] ? params.get("dim") : Object.keys(dimensions)[0];
  const item = dimensions[selected];
  const targetClaim = params.get("claim") || "";
  const back = mode === "pair" ? "pair" : "single";
  qs("#evidence-person").innerHTML = `<b>${mode === "pair" ? tr("双盘证据", "Pair Citations") : tr("单盘证据", "Single Citations")}</b><span>${esc(item.label)} · ${tr("原文与出处可回查", "Source-Backed")}</span>`;
  if (backLink) {
    backLink.dataset.route = back;
    backLink.href = `/preview/g6c/${back}?dim=${encodeURIComponent(selected)}`;
    backLink.textContent = tr("返回报告正文", "Back to Report");
  }
  renderNav(qs("#evidence-nav"), report, selected, (key) =>
    navigate("evidence", `mode=${mode}&dim=${encodeURIComponent(key)}`, true),
  );
  const claims =
    mode === "pair"
      ? (item.claims || [])
      : (item.claims || []).filter((claim) => !targetClaim || claim.claim_id === targetClaim);
  const evidence =
    mode === "pair"
      ? [
          ...(item.evidence?.a?.items || []).map((entry) => ({ ...entry, _side: "A" })),
          ...(item.evidence?.b?.items || []).map((entry) => ({ ...entry, _side: "B" })),
        ]
      : (item.evidence?.items || []);
  qs("#evidence-main").innerHTML = `
    <div class="report-head"><div><span class="app-kicker">${tr("原文与出处回查", "Classical Source Verification")}</span><h1>${esc(item.label)}</h1><p>${tr("先看正文，再看每段判断的命盘依据、古籍原文和干净出处。", "Review each reading alongside its classical Chinese quotation and source reference.")}</p><div class="report-actions"><a class="btn btn--secondary" href="/preview/g6c/${back}?dim=${encodeURIComponent(selected)}" data-route="${back}">${tr("返回报告正文", "Back to Report")}</a></div></div><span class="status-chip">${evidence.length} ${tr("条依据", "citations")}</span></div>
    <div class="claim-stack">
      ${claims
        .map(
          (claim) => `
            <article class="claim-card" data-claim-id="${esc(claim.claim_id)}" data-dimension="${esc(selected)}" data-side="${esc(mode === "pair" ? pairClaimSide(claim) : "single")}">
              <div class="claim-card__meta"><span>${esc(claim.basis_label || tr("正文解读", "Reading"))}</span><span>${tr("可回查依据", "Source-Backed")}</span></div>
              <p>${esc(displayText(claim.text))}</p>
            </article>`,
        )
        .join("")}
    </div>
    <div class="evidence-cards">${evidenceCards(evidence, mode === "pair" ? "A" : "single", selected)}</div>`;
}

function hydrateCachedReports() {
  if (!state.single) state.single = readJson(KEYS.single);
  if (!state.chart) state.chart = readJson(KEYS.chart);
  if (!state.pair) state.pair = readJson(KEYS.pair);
  const savedMode = readJson(KEYS.mode);
  if (savedMode === "pair" || savedMode === "single") {
    state.mode = savedMode;
  }
}

async function loadSampleEvidence(button) {
  if (button.disabled) return;
  button.disabled = true;
  const status = qs("#evidence-empty-status");
  if (status) status.textContent = tr("正在加载示例命盘并准备证据…", "Loading the example and its sources…");
  try {
    await loadSampleSingle();
    history.replaceState({ view: "evidence" }, "", "/preview/g6c/evidence?mode=single");
    renderEvidence();
  } catch {
    if (status) status.textContent = tr("示例命盘加载失败，请稍后再试或先去填写出生信息。", "Could not load the example. Try again or enter birth details.");
    button.disabled = false;
  }
}

async function loadSampleSingle() {
  setLoading(true, tr("正在读取示例命盘…", "Loading example chart..."));
  try {
    const [report, chart] = await Promise.all([
      postJson("/api/report13", { birth: SAMPLE_A, lang: currentLang() }),
      postJson("/api/g6b/chart", { birth: SAMPLE_A }),
    ]);
    state.single = report;
    state.chart = chart;
    writeJson(KEYS.single, report);
    writeJson(KEYS.chart, chart);
    writeJson(KEYS.birth, SAMPLE_A);
    writeJson(KEYS.singleSample, true);
    writeJson(KEYS.mode, "single");
    state.mode = "single";
    await discardAiSession();
  } finally {
    setLoading(false);
  }
}

async function loadSamplePair() {
  setLoading(true, tr("正在读取示例双盘…", "Loading example pair..."));
  try {
    state.pair = await postJson("/api/pair13", { a: SAMPLE_A, b: SAMPLE_B, lang: currentLang() });
    writeJson(KEYS.pair, state.pair);
    writeJson(KEYS.pairBirth, { a: SAMPLE_A, b: SAMPLE_B });
    writeJson(KEYS.pairSample, true);
    writeJson(KEYS.mode, "pair");
    state.mode = "pair";
    await discardAiSession();
  } finally {
    setLoading(false);
  }
}

function reportMatchesLang(report) {
  const rLang = String(report?.language || "zh").toLowerCase();
  return isEn() ? rLang.startsWith("en") : rLang.startsWith("zh");
}

async function syncSingleReportLanguage() {
  if (!state.single || reportMatchesLang(state.single)) return;
  const saved = readJson(KEYS.birth) || reportBirthToForm(state.single.birth || {});
  setLoading(true, tr("正在切换报告语言…", "Switching report language..."));
  try {
    const report = await postJson("/api/report13", {
      birth: saved,
      method: saved.method,
      lang: currentLang(),
    });
    state.single = report;
    writeJson(KEYS.single, report);
    await discardAiSession();
  } finally {
    setLoading(false);
  }
}

async function syncPairReportLanguage() {
  if (!state.pair || reportMatchesLang(state.pair)) return;
  const saved = readJson(KEYS.pairBirth);
  const a = saved?.a || reportBirthToForm(state.pair.people?.a?.birth || {});
  const b = saved?.b || reportBirthToForm(state.pair.people?.b?.birth || {});
  setLoading(true, tr("正在切换双盘报告语言…", "Switching pair report language..."));
  try {
    state.pair = await postJson("/api/pair13", {
      a,
      b,
      method: a.method,
      lang: currentLang(),
    });
    writeJson(KEYS.pair, state.pair);
    await discardAiSession();
  } finally {
    setLoading(false);
  }
}

function renderEmptyReport(mode) {
  const isPair = mode === "pair";
  qs(`#${mode}-person`).innerHTML = `<b>${isPair ? tr("尚未生成双盘报告", "No Pair Report Yet") : tr("尚未生成单盘报告", "No Single Report Yet")}</b><span>${tr("请先填写完整出生信息", "Enter complete birth details first")}</span>`;
  qs(`#${mode}-nav`).innerHTML = "";
  qs(`#${mode}-main`).innerHTML = `
    <article class="evidence-empty">
      <h2>${isPair ? tr("当前会话还没有双盘报告", "No Two-Chart Report in This Session") : tr("当前会话还没有单盘报告", "No Single-Chart Report in This Session")}</h2>
      <p>${tr("为了保持八字排盘严谨，系统不会自动捏造示例生辰。请填写公历出生日期、出生时间和出生地点后生成报告。", "To keep Bazi charting rigorous, this app never fabricates sample birth charts automatically. Enter solar birth date, time, and birthplace to generate your report.")}</p>
      <div class="report-actions">
        <a class="btn btn--primary" href="/preview/g6c/form" data-route="form">${tr("填写出生信息开始排盘", "Enter Birth Details")}</a>
      </div>
    </article>`;
  if (!isPair && qs("#single-evidence")) {
    qs("#single-evidence").innerHTML = "";
  }
}

async function ensureSingle() {
  if (state.single) return true;
  state.single = readJson(KEYS.single);
  state.chart = readJson(KEYS.chart);
  if (!state.single) return false;
  if (!state.chart?.chart) {
    const rawHour = Number(state.single.birth.h);
    const fallbackMinutes = Number.isFinite(rawHour) ? Math.round(rawHour * 60) % 1440 : 600;
    const savedBirth = readJson(KEYS.birth) || {
      d: `${state.single.birth.y}-${String(state.single.birth.m).padStart(2, "0")}-${String(state.single.birth.d).padStart(2, "0")}`,
      t: `${String(Math.floor(fallbackMinutes / 60)).padStart(2, "0")}:${String(fallbackMinutes % 60).padStart(2, "0")}`,
      c: "beijing",
      gender: state.single.birth.gender,
    };
    state.chart = await postJson("/api/g6b/chart", { birth: savedBirth });
    writeJson(KEYS.chart, state.chart);
  }
  return true;
}

async function ensurePair() {
  if (state.pair) return true;
  state.pair = readJson(KEYS.pair);
  return Boolean(state.pair);
}

function currentReport(mode) {
  return mode === "pair" ? state.pair : state.single;
}

function exportPanelFor(mode) {
  return qs(`[data-export-panel="${mode}"]`);
}

function exportStatus(mode, text, isError = false) {
  const panel = exportPanelFor(mode);
  if (!panel) return;
  const status = qs(".export-panel__status", panel);
  status.textContent = text || "";
  status.dataset.state = isError ? "error" : "ok";
}

function setExportBusy(mode, busy) {
  const panel = exportPanelFor(mode);
  if (!panel) return;
  qsa("[data-export-action]", panel).forEach((button) => {
    if (button.dataset.exportAction !== "revoke") button.disabled = busy;
  });
}

async function responseError(response) {
  const text = await response.text();
  try {
    return JSON.parse(text).error || `HTTP ${response.status}`;
  } catch {
    return text.slice(0, 120) || `HTTP ${response.status}`;
  }
}

async function requestReportHtml(mode) {
  const report = currentReport(mode);
  if (!report) throw new Error(tr("当前报告还没有生成。", "Generate a report first."));
  const response = await fetch("/api/export/report", {
    method: "POST",
    headers: { "Content-Type": "application/json; charset=utf-8" },
    body: JSON.stringify({ report }),
  });
  if (!response.ok) throw new Error(await responseError(response));
  return response.text();
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function reportFilename(mode, extension) {
  const now = new Date();
  const stamp = [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, "0"),
    String(now.getDate()).padStart(2, "0"),
    "-",
    String(now.getHours()).padStart(2, "0"),
    String(now.getMinutes()).padStart(2, "0"),
  ].join("");
  return `子平命盘-${mode === "pair" ? "双盘对照" : "单盘十三维"}-${stamp}.${extension}`;
}

async function downloadReportHtml(mode) {
  setExportBusy(mode, true);
  exportStatus(mode, "正在生成离线报告…");
  try {
    const page = await requestReportHtml(mode);
    downloadBlob(new Blob([page], { type: "text/html;charset=utf-8" }), reportFilename(mode, "html"));
    exportStatus(mode, "离线报告已下载，可直接双击打开。");
  } catch (error) {
    exportStatus(mode, `下载失败：${error.message}`, true);
  } finally {
    setExportBusy(mode, false);
  }
}

async function printReport(mode) {
  setExportBusy(mode, true);
  exportStatus(mode, "正在准备 A4 打印版…");
  try {
    const page = await requestReportHtml(mode);
    const frame = document.createElement("iframe");
    frame.setAttribute("aria-hidden", "true");
    frame.style.cssText = "position:fixed;left:-10000px;top:0;width:1024px;height:1200px;border:0";
    frame.srcdoc = page;
    frame.addEventListener("load", () => {
      try {
        frame.contentWindow.focus();
        frame.contentWindow.print();
        exportStatus(mode, "已打开打印面板，选择“另存为 PDF”即可。");
      } catch {
        exportStatus(mode, "打印面板未能打开，请先下载离线报告再打印。", true);
      }
      window.setTimeout(() => frame.remove(), 120000);
    }, { once: true });
    document.body.append(frame);
  } catch (error) {
    exportStatus(mode, `打印版生成失败：${error.message}`, true);
  } finally {
    setExportBusy(mode, false);
  }
}

function reportBazis(report) {
  if (report?.people) {
    return [
      ["A · 你", report.people.a?.report?.bazi || {}],
      ["B · 对方", report.people.b?.report?.bazi || {}],
    ];
  }
  return [["", report?.bazi || {}]];
}

function canvasPrivateBirths(report) {
  const births = [];
  const walk = (value) => {
    if (!value || typeof value !== "object") return;
    if (value.birth && typeof value.birth === "object") births.push(value.birth);
    Object.values(value).forEach(walk);
  };
  walk(report);
  return births;
}

function privateCanvasText(value, report) {
  let text = String(value || "")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replaceAll("**", "");
  for (const birth of canvasPrivateBirths(report)) {
    const city = String(birth.地点 || birth.city || "");
    if (birth.y && birth.m && birth.d) {
      text = text
        .replaceAll(`${birth.y}年${birth.m}月${birth.d}日`, "出生日期已隐藏")
        .replaceAll(`${birth.y}-${String(birth.m).padStart(2, "0")}-${String(birth.d).padStart(2, "0")}`, "出生日期已隐藏");
    }
    if (birth.h) {
      text = text
        .replaceAll(`${birth.h}时`, "出生时间已隐藏")
        .replaceAll(`${String(birth.h).padStart(2, "0")}:00`, "出生时间已隐藏");
    }
    if (city) text = text.replaceAll(city, "出生地已隐藏");
  }
  return text;
}

function shortCanvasText(value, limit) {
  const text = String(value || "").replace(/\s+/g, " ").trim();
  return text.length > limit ? `${text.slice(0, limit - 1)}…` : text;
}

function wrapCanvasText(ctx, value, x, y, maxWidth, lineHeight, maxLines) {
  if (maxLines <= 0) return;
  const chars = [...String(value || "")];
  const lines = [];
  let line = "";
  for (let index = 0; index < chars.length; index += 1) {
    const char = chars[index];
    const next = line + char;
    if (ctx.measureText(next).width > maxWidth && line) {
      if (lines.length === maxLines - 1) {
        let lastLine = line;
        while (lastLine && ctx.measureText(`${lastLine}…`).width > maxWidth) {
          lastLine = lastLine.slice(0, -1);
        }
        lines.push(`${lastLine}…`);
        line = "";
        break;
      }
      lines.push(line);
      line = char;
    } else {
      line = next;
    }
  }
  if (line && lines.length < maxLines) lines.push(line);
  lines.forEach((item, index) => ctx.fillText(item, x, y + index * lineHeight));
}

const CANVAS_ELEMENTS = new Map([
  ["甲", "木"], ["乙", "木"], ["丙", "火"], ["丁", "火"], ["戊", "土"],
  ["己", "土"], ["庚", "金"], ["辛", "金"], ["壬", "水"], ["癸", "水"],
  ["寅", "木"], ["卯", "木"], ["巳", "火"], ["午", "火"], ["辰", "土"],
  ["戌", "土"], ["丑", "土"], ["未", "土"], ["申", "金"], ["酉", "金"],
  ["亥", "水"], ["子", "水"],
]);
const CANVAS_YIN_YANG = {
  甲: "阳", 乙: "阴", 丙: "阳", 丁: "阴", 戊: "阳",
  己: "阴", 庚: "阳", 辛: "阴", 壬: "阳", 癸: "阴",
  子: "阳", 丑: "阴", 寅: "阳", 卯: "阴", 辰: "阳", 巳: "阴",
  午: "阳", 未: "阴", 申: "阳", 酉: "阴", 戌: "阳", 亥: "阴",
};

function elementCounts(bazi) {
  const counts = { 木: 0, 火: 0, 土: 0, 金: 0, 水: 0 };
  Object.values(bazi?.pillars || {}).forEach((pillar) => {
    [...String(pillar || "")].forEach((char) => {
      const element = CANVAS_ELEMENTS.get(char);
      if (element) counts[element] += 1;
    });
  });
  return counts;
}

function drawPersonPanel(ctx, report, bazi, label, x, y, width, height) {
  ctx.fillStyle = "#fffaf5";
  ctx.fillRect(x, y, width, height);
  ctx.strokeStyle = "#d9cdc4";
  ctx.lineWidth = 2;
  ctx.strokeRect(x, y, width, height);
  const day = String((bazi.pillars || {}).日 || "").slice(0, 1) || "日主";
  ctx.fillStyle = "#6f625b";
  ctx.font = '22px "Microsoft YaHei", sans-serif';
  ctx.fillText(label || "单盘命盘", x + 24, y + 34);
  ctx.fillStyle = "#251b17";
  ctx.font = '42px "Songti SC", "SimSun", serif';
  ctx.fillText(`${day}日主`, x + 24, y + 82);

  const pillars = [["年", bazi.pillars?.年], ["月", bazi.pillars?.月], ["日", bazi.pillars?.日], ["时", bazi.pillars?.时]];
  const cell = (width - 60) / 4;
  pillars.forEach(([position, value], index) => {
    const left = x + 20 + index * cell;
    const stem = String(value || "").slice(0, 1);
    const branch = String(value || "").slice(1, 2);
    ctx.fillStyle = "#f3ece6";
    ctx.fillRect(left + 5, y + 108, cell - 10, 154);
    ctx.fillStyle = "#6f625b";
    ctx.font = '17px "Microsoft YaHei", sans-serif';
    ctx.fillText(`${position}柱`, left + 18, y + 136);
    ctx.fillStyle = "#9e2f20";
    ctx.font = '17px "Microsoft YaHei", sans-serif';
    const role = !value
      ? position === "时" ? "时辰未知" : "未提供"
      : position === "日" ? "日主" : bazi.shishen?.[position] || "十神未返回";
    ctx.fillText(role, left + 18, y + 158);
    ctx.fillStyle = "#251b17";
    ctx.font = '38px "Songti SC", "SimSun", serif';
    ctx.fillStyle = position === "日" ? "#b42120" : "#251b17";
    ctx.fillText(stem || "未", left + 18, y + 199);
    ctx.fillStyle = "#251b17";
    ctx.fillText(branch || "提供", left + 18, y + 238);
    if (stem && branch) {
      ctx.fillStyle = "#6f625b";
      ctx.font = '14px "Microsoft YaHei", sans-serif';
      ctx.fillText(
        `${CANVAS_YIN_YANG[stem] || ""}干 · ${CANVAS_YIN_YANG[branch] || ""}支`,
        left + 18,
        y + 256,
      );
    }
  });

  ctx.fillStyle = "#6f625b";
  ctx.font = '18px "Microsoft YaHei", sans-serif';
  ctx.fillText("五行结构", x + 24, y + 292);
  const counts = elementCounts(bazi);
  const max = Math.max(1, ...Object.values(counts));
  Object.entries(counts).forEach(([element, count], index) => {
    const barY = y + 310 + index * 28;
    ctx.fillStyle = "#6f625b";
    ctx.font = '16px "Microsoft YaHei", sans-serif';
    ctx.fillText(element, x + 24, barY + 16);
    ctx.fillStyle = "#e6d9cf";
    ctx.fillRect(x + 58, barY, 230, 12);
    ctx.fillStyle = "#9e2f20";
    ctx.fillRect(x + 58, barY, 230 * (count / max), 12);
    ctx.fillStyle = "#6f625b";
    ctx.fillText(String(count), x + 300, barY + 14);
  });

  ctx.fillStyle = "#6f625b";
  ctx.font = '18px "Microsoft YaHei", sans-serif';
  ctx.fillText("大运", x + 24, y + 470);
  ctx.fillStyle = "#251b17";
  ctx.font = '18px "Microsoft YaHei", sans-serif';
  ctx.fillText((bazi.dayun || []).slice(0, 8).join(" · ") || "未提供", x + 84, y + 470, 580);

  ctx.fillStyle = "#6f625b";
  ctx.font = '18px "Microsoft YaHei", sans-serif';
  ctx.fillText("未来五年", x + 24, y + 512);
  ctx.fillStyle = "#251b17";
  ctx.font = '16px "Microsoft YaHei", sans-serif';
  const future = report?.timeline?.future || report?.report?.timeline?.future || [];
  future.slice(0, 5).forEach((item, index) => {
    const line = `${item.year} · ${shortCanvasText(item.label, 18)}`;
    ctx.fillText(line, x + 24 + (index % 2) * 330, y + 546 + Math.floor(index / 2) * 34);
  });

  ctx.fillStyle = "#6f625b";
  ctx.font = '16px "Microsoft YaHei", sans-serif';
  const yongshen = shortCanvasText(privateCanvasText(bazi.yongshen, report), 62);
  wrapCanvasText(ctx, `喜用提示：${yongshen || "未提供"}`, x + 24, y + 644, width - 48, 24, 2);
}

function downloadChartPng(mode) {
  const report = currentReport(mode);
  if (!report) return Promise.reject(new Error(tr("当前报告还没有生成。", "Generate a report first.")));
  const canvas = document.createElement("canvas");
  canvas.width = 1600;
  canvas.height = 1000;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#efe7e0";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = "#251b17";
  ctx.font = '46px "Songti SC", "SimSun", serif';
  ctx.fillText("子平命盘", 60, 72);
  ctx.fillStyle = "#9e2f20";
  ctx.font = '22px "Microsoft YaHei", sans-serif';
  ctx.fillText(mode === "pair" ? "A / B 双盘对照" : "十三维单盘命盘", 60, 108);
  ctx.fillStyle = "#6f625b";
  ctx.font = '17px "Microsoft YaHei", sans-serif';
  ctx.textAlign = "right";
  ctx.fillText(`本机生成 · ${new Date().toLocaleString("zh-CN", { hour12: false })}`, 1540, 88);
  ctx.textAlign = "left";

  const bazis = reportBazis(report);
  if (bazis.length === 1) {
    drawPersonPanel(ctx, report, bazis[0][1], bazis[0][0], 60, 140, 1480, 730);
  } else {
    drawPersonPanel(ctx, report.people.a?.report || {}, bazis[0][1], bazis[0][0], 60, 140, 720, 690);
    drawPersonPanel(ctx, report.people.b?.report || {}, bazis[1][1], bazis[1][0], 820, 140, 720, 690);
    const overview = Object.values(report.dimensions || {})[0] || {};
    ctx.fillStyle = "#fffaf5";
    ctx.fillRect(60, 850, 1480, 92);
    ctx.strokeStyle = "#d9cdc4";
    ctx.strokeRect(60, 850, 1480, 92);
    ctx.fillStyle = "#9e2f20";
    ctx.font = '18px "Microsoft YaHei", sans-serif';
    ctx.fillText("共同关系摘要", 82, 880);
    ctx.fillStyle = "#251b17";
    ctx.font = '19px "Microsoft YaHei", sans-serif';
    wrapCanvasText(ctx, privateCanvasText(overview.interaction, report), 82, 910, 1436, 24, 2);
  }

  const methodA = report.methods?.a?.label || "当前默认 · 精确节气与时区";
  const methodB = report.methods?.b?.label || "当前默认 · 精确节气与时区";
  const methodText =
    mode === "pair"
      ? methodA === methodB
        ? `A/B 共用：${methodA}`
        : `A：${methodA} · B：${methodB}`
      : report.method_used?.label || "当前默认 · 精确节气与时区";
  ctx.fillStyle = "#6f625b";
  ctx.font = '14px "Microsoft YaHei", sans-serif';
  wrapCanvasText(
    ctx,
    privateCanvasText(
      `排盘口径：${methodText}`,
      report,
    ),
    60,
    958,
    1480,
    19,
    2,
  );

  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (!blob) {
        reject(new Error("浏览器没有生成 PNG。"));
        return;
      }
      downloadBlob(blob, reportFilename(mode, "png"));
      resolve();
    }, "image/png");
  });
}

function renderShareResult() {
  qsa("[data-export-panel]").forEach((panel) => {
    const result = qs("[data-share-result]", panel);
    const link = qs("[data-share-url]", panel);
    const revoke = qs('[data-export-action="revoke"]', panel);
    const mode = panel.dataset.exportPanel;
    const share = state.share?.reportMode === mode ? state.share : null;
    result.hidden = !share;
    revoke.hidden = !share;
    if (!share) return;
    link.href = share.url;
    link.textContent = share.url;
  });
}

async function revokeShare(mode, silent = false) {
  const share = state.share;
  if (!share || share.reportMode !== mode) return;
  const response = await fetch(`/api/share/report/${encodeURIComponent(share.token)}`, {
    method: "DELETE",
    headers: { "Content-Type": "application/json; charset=utf-8" },
    body: JSON.stringify({ revoke_token: share.revoke_token }),
  });
  if (!response.ok && response.status !== 410) {
    throw new Error(await responseError(response));
  }
  state.share = null;
  renderShareResult();
  if (!silent) exportStatus(mode, "当前分享已撤销。");
}

async function createShare(mode) {
  const report = currentReport(mode);
  if (!report) return;
  const panel = exportPanelFor(mode);
  const shareMode = qs("[data-share-mode]", panel).value;
  setExportBusy(mode, true);
  exportStatus(mode, "正在生成脱敏分享…");
  try {
    if (state.share) await revokeShare(mode, true);
    const result = await postJson("/api/share/report", { report, mode: shareMode });
    state.share = {
      ...result,
      url: new URL(result.url, location.origin).href,
      reportMode: mode,
    };
    renderShareResult();
    exportStatus(mode, `分享已生成，24 小时内有效。${shareMode === "summary" ? "当前为仅文字摘要。" : "当前保留四柱和证据。"}`);
  } catch (error) {
    exportStatus(mode, `分享失败：${error.message}`, true);
  } finally {
    setExportBusy(mode, false);
  }
}

async function copyShare(mode) {
  if (!state.share) return;
  try {
    await navigator.clipboard.writeText(state.share.url);
    exportStatus(mode, "分享链接已复制。");
  } catch {
    const link = qs("[data-share-url]", exportPanelFor(mode));
    const range = document.createRange();
    range.selectNodeContents(link);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    exportStatus(mode, "链接已选中，请按 Ctrl+C 复制。");
  }
}

async function handleExportAction(button) {
  const mode = button.closest("[data-export-panel]")?.dataset.exportPanel;
  if (!mode) return;
  const action = button.dataset.exportAction;
  if (action === "html") await downloadReportHtml(mode);
  if (action === "print") await printReport(mode);
  if (action === "png") {
    setExportBusy(mode, true);
    exportStatus(mode, "正在生成 1600 × 1000 命盘图…");
    try {
      await downloadChartPng(mode);
      exportStatus(mode, "命盘 PNG 已下载。");
    } catch (error) {
      exportStatus(mode, `命盘图生成失败：${error.message}`, true);
    } finally {
      setExportBusy(mode, false);
    }
  }
  if (action === "share") await createShare(mode);
  if (action === "copy") await copyShare(mode);
  if (action === "revoke") {
    try {
      await revokeShare(mode);
    } catch (error) {
      exportStatus(mode, `撤销失败：${error.message}`, true);
    }
  }
}

function setMode(mode) {
  state.mode = mode;
  qsa("[data-mode]").forEach((button) => {
    button.classList.toggle("is-on", button.dataset.mode === mode);
  });
  qs(".partner-fields").hidden = mode !== "pair";
  qs("#b-date").required = mode === "pair";
  qs("#b-time").required = mode === "pair";
  qs("#birth-form h2").textContent = tr("你的出生信息", "Your Birth Information");
}

function fillSampleBirth() {
  ["a", "b"].forEach((prefix) => {
    const search = qs(`#${prefix}-city-search`);
    if (search) search.value = "";
    renderCityOptions(prefix, "", prefix === "b" ? SAMPLE_B.c : SAMPLE_A.c);
  });
  qs("#a-date").value = SAMPLE_A.d;
  qs("#a-time").value = SAMPLE_A.t;
  qs("#a-city").value = SAMPLE_A.c;
  qs("#a-timezone").value = "Asia/Shanghai";
  setGender("a", SAMPLE_A.gender);
  if (state.mode === "pair") {
    qs("#b-date").value = SAMPLE_B.d;
    qs("#b-time").value = SAMPLE_B.t;
    qs("#b-city").value = SAMPLE_B.c;
    qs("#b-timezone").value = "Asia/Shanghai";
    setGender("b", SAMPLE_B.gender);
  }
  const status = qs("#form-status");
  if (status) {
    status.textContent = tr("已填入示例生辰，可修改后生成报告。", "Example details added. Edit them or generate a report.");
  }
}

function setGender(which, value) {
  if (which === "a") state.genderA = value;
  else state.genderB = value;
  qsa(`[data-${which === "a" ? "gender" : "partner-gender"}]`).forEach((button) => {
    const own = which === "a" ? button.dataset.gender : button.dataset.partnerGender;
    button.classList.toggle("is-on", own === value);
  });
}

function formPerson(prefix) {
  return {
    d: qs(`#${prefix}-date`).value,
    t: qs(`#${prefix}-time`).value,
    c: qs(`#${prefix}-city`).value,
    timezone: qs(`#${prefix}-timezone`).value,
    gender: prefix === "a" ? state.genderA : state.genderB,
    method: methodPayload(prefix),
  };
}

async function submitForm(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const status = qs("#form-status");
  const a = formPerson("a");
  const b = formPerson("b");
  if (!a.d) {
    status.textContent = tr("请填写你的出生日期（公历年月日）。", "Please enter your solar birth date.");
    qs("#a-date").focus();
    return;
  }
  if (!a.t) {
    status.textContent = tr("请填写你的出生时间（八字须年、月、日、时四柱齐全方可排盘）。", "Please enter your birth time (all four pillars are required).");
    qs("#a-time").focus();
    return;
  }
  if (!a.c) {
    status.textContent = tr("请选择你的出生地点。", "Please select your birthplace.");
    qs("#a-city").focus();
    return;
  }
  if (state.mode === "pair" && !b.d) {
    status.textContent = tr("请填写对方的出生日期（公历年月日）。", "Please enter partner's solar birth date.");
    qs("#b-date").focus();
    return;
  }
  if (state.mode === "pair" && !b.t) {
    status.textContent = tr("请填写对方的出生时间（八字须年、月、日、时四柱齐全方可排盘）。", "Please enter partner's birth time (all four pillars are required).");
    qs("#b-time").focus();
    return;
  }
  if (state.mode === "pair" && !b.c) {
    status.textContent = tr("请选择对方的出生地点。", "Please select partner's birthplace.");
    qs("#b-city").focus();
    return;
  }
  status.textContent = "";
  try {
    if (state.mode === "pair") {
      setLoading(true, tr("正在生成双盘报告和共同互动…", "Generating two-chart report..."));
      state.pair = await postJson("/api/pair13", {
        a,
        b,
        method: a.method,
        lang: currentLang(),
      });
      writeJson(KEYS.pair, state.pair);
      writeJson(KEYS.pairBirth, { a, b });
      writeJson(KEYS.pairSample, false);
      writeJson(KEYS.mode, "pair");
      await discardAiSession();
      navigate("pair");
    } else {
      setLoading(true, tr("正在生成单盘报告、证据和命盘图…", "Generating 13-dimension report & citations..."));
      const [report, chart] = await Promise.all([
        postJson("/api/report13", { birth: a, method: a.method, lang: currentLang() }),
        postJson("/api/g6b/chart", { birth: a, method: a.method }),
      ]);
      state.single = report;
      state.chart = chart;
      writeJson(KEYS.single, report);
      writeJson(KEYS.chart, chart);
      writeJson(KEYS.birth, a);
      writeJson(KEYS.singleSample, false);
      writeJson(KEYS.mode, "single");
      await discardAiSession();
      navigate("single");
    }
  } catch (error) {
    status.textContent = `${tr("生成失败：", "Generation failed: ")}${error.message}`;
  } finally {
    setLoading(false);
  }
}

function defaultCloudMethod(timezone) {
  return {
    version: "g8-06-v1",
    preset: "current-default",
    time_basis: "true_solar",
    timezone_mode: "auto",
    timezone,
    dst_mode: "auto",
    zi_day_boundary: "00:00",
    year_boundary: "lichun",
    month_boundary: "jieqi",
    luck_direction: "traditional",
    luck_start: "current_three_year",
    strength_profile: "current_ratio",
    useful_god_profile: "current",
  };
}

function reportBirthToForm(birth, timezone = "Asia/Shanghai") {
  if (
    !(
      (typeof birth?.d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(birth.d)) ||
      (Number.isInteger(birth?.y) &&
        Number.isInteger(birth?.m) &&
        Number.isInteger(birth?.d))
    )
  ) {
    throw new Error(tr("请先生成单盘或双盘报告后再保存。", "Generate a single or paired report before saving."));
  }
  const date =
    typeof birth?.d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(birth.d)
      ? birth.d
      : `${birth?.y}-${String(birth?.m).padStart(2, "0")}-${String(birth?.d).padStart(2, "0")}`;
  const hour = Number(birth?.h);
  const totalMinutes = Number.isFinite(hour)
    ? Math.round(hour * 60) % 1440
    : null;
  return {
    d: date,
    t:
      birth?.t ||
      (totalMinutes !== null
        ? `${String(Math.floor(totalMinutes / 60)).padStart(2, "0")}:${String(totalMinutes % 60).padStart(2, "0")}`
        : ""),
    c: birth?.c || birth?.地点 || "",
    timezone: birth?.timezone || timezone,
    gender: birth?.gender || "女",
  };
}

function hasCurrentReport(mode) {
  if (mode === "single") {
    return Boolean(
      state.single &&
        (readJson(KEYS.birth) || state.single.birth),
    );
  }
  return Boolean(
    state.pair &&
      (readJson(KEYS.pairBirth) || state.pair.people?.a?.birth),
  );
}

function currentCloudPayload(mode) {
  if (!hasCurrentReport(mode)) {
    throw new Error(tr("请先生成单盘或双盘报告后再保存。", "Generate a single or paired report before saving."));
  }
  if (mode === "single") {
    const saved =
      readJson(KEYS.birth) ||
      reportBirthToForm(state.single?.birth || {}, "Asia/Shanghai");
    return {
      birth_payload: saved,
      method_payload: saved.method || defaultCloudMethod(saved.timezone || "Asia/Shanghai"),
    };
  }
  const saved = readJson(KEYS.pairBirth);
  if (saved?.a && saved?.b) {
    return {
      birth_payload: { a: saved.a, b: saved.b },
      method_payload: {
        a: saved.a.method || defaultCloudMethod(saved.a.timezone || "Asia/Shanghai"),
        b: saved.b.method || defaultCloudMethod(saved.b.timezone || "Asia/Shanghai"),
      },
    };
  }
  const a = reportBirthToForm(state.pair?.people?.a?.birth || {}, "Asia/Shanghai");
  const b = reportBirthToForm(state.pair?.people?.b?.birth || {}, "Asia/Shanghai");
  return {
    birth_payload: { a, b },
    method_payload: {
      a: defaultCloudMethod(a.timezone),
      b: defaultCloudMethod(b.timezone),
    },
  };
}

async function restoreCloudReport(mode, report, birthPayload, methodPayload) {
  state.mode = mode;
  if (mode === "single") {
    state.single = report;
    const chartPayload = await postJson("/api/g6b/chart", {
      birth: birthPayload,
      method: methodPayload,
    });
    state.chart = chartPayload;
    writeJson(KEYS.single, report);
    writeJson(KEYS.chart, state.chart);
    writeJson(KEYS.birth, {
      ...birthPayload,
      method: methodPayload,
    });
  } else {
    state.pair = report;
    writeJson(KEYS.pair, report);
    writeJson(KEYS.pairBirth, {
      a: { ...birthPayload.a, method: methodPayload.a },
      b: { ...birthPayload.b, method: methodPayload.b },
    });
  }
  writeJson(KEYS.mode, mode);
  if (mode === "pair") writeJson(KEYS.pairSample, false);
  else writeJson(KEYS.singleSample, false);
  await discardAiSession();
  navigate(mode);
}

window.__G6C_G801_BRIDGE__ = {
  currentMode: () => (state.mode === "pair" ? "pair" : "single"),
  hasCurrentReport,
  currentCloudPayload,
  restoreCloudReport,
  closeAiPanel: () => aiPanelOpen(false),
  isAiPanelOpen: () => !qs("#g7ai-panel").hidden,
  refreshSaveButtons: (loggedIn) => {
    qsa("[data-g801-save]").forEach((button) => {
      button.textContent = loggedIn ? "保存当前报告" : "登录后保存到云端";
    });
  },
};

async function render() {
  const view = routeView();
  setView(view);
  const params = new URLSearchParams(location.search);
  if (view === "single") {
    const ok = await ensureSingle();
    if (ok) {
      await syncSingleReportLanguage();
      renderSingle(params.get("dim"));
    } else {
      renderEmptyReport("single");
    }
  } else if (view === "pair") {
    const ok = await ensurePair();
    if (ok) {
      await syncPairReportLanguage();
      renderPair(params.get("dim"));
    } else {
      renderEmptyReport("pair");
    }
  } else if (view === "evidence") {
    hydrateCachedReports();
    await syncSingleReportLanguage();
    await syncPairReportLanguage();
    renderEvidence();
  } else if (view === "tools" || view === "academy") {
    window.dispatchEvent(
      new CustomEvent("g805:render", {
        detail: { view, path: location.pathname },
      }),
    );
  }
  renderShareResult();
  document.documentElement.dataset.ready = "1";
}

document.addEventListener("click", (event) => {
  const sampleEvidenceButton = event.target.closest("[data-evidence-sample]");
  if (sampleEvidenceButton) {
    event.preventDefault();
    loadSampleEvidence(sampleEvidenceButton);
    return;
  }
  const citation = event.target.closest(".g8ai-citation");
  if (citation) {
    event.preventDefault();
    revealCitation(citation);
    return;
  }
  const exportButton = event.target.closest("[data-export-action]");
  if (exportButton) {
    event.preventDefault();
    handleExportAction(exportButton);
    return;
  }
  const aiButton = event.target.closest("[data-open-ai]");
  if (aiButton) {
    event.preventDefault();
    openAiDrawer(aiButton.dataset.openAi);
    return;
  }
  const link = event.target.closest("a[data-route]");
  if (!link || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  const route = link.dataset.route;
  if (route === "evidence") {
    event.preventDefault();
    const url = new URL(link.href, location.origin);
    navigate("evidence", url.searchParams.toString());
  } else {
    event.preventDefault();
    navigate(route);
  }
});

window.addEventListener("popstate", render);
qs("#birth-form").addEventListener("submit", submitForm);
qs("#fill-sample-birth")?.addEventListener("click", fillSampleBirth);
qsa("[data-mode]").forEach((button) => button.addEventListener("click", () => setMode(button.dataset.mode)));
qsa("[data-gender]").forEach((button) => button.addEventListener("click", () => setGender("a", button.dataset.gender)));
qsa("[data-partner-gender]").forEach((button) => button.addEventListener("click", () => setGender("b", button.dataset.partnerGender)));
qsa("[data-method-option]").forEach((control) => control.addEventListener("change", selectCustomMethod));
qs("#a-city").addEventListener("change", () => syncCityToTimezone("a"));
qs("#b-city").addEventListener("change", () => syncCityToTimezone("b"));
qs("#a-timezone").addEventListener("change", () => syncTimezoneToCity("a"));
qs("#b-timezone").addEventListener("change", () => syncTimezoneToCity("b"));
qs("[data-method-default]").addEventListener("click", () => setMethodPreset("current"));
qsa("[data-preview-dim]").forEach((button) => {
  button.addEventListener("click", () => setHomePreview(button.dataset.previewDim));
});
qs("#g7ai-close").addEventListener("click", () => aiPanelOpen(false));
qs("#g7ai-scrim").addEventListener("click", () => {
  aiPanelOpen(false);
  window.dispatchEvent(new CustomEvent("g801:close-request"));
});
qs("#g7ai-clear").addEventListener("click", async () => {
  await discardAiSession({ clearKey: true });
  appendAiMessage("assistant", "会话与页面内 Key 已清空。下一条问题会重新建立匿名会话。");
});
qs("#g7ai-regenerate").addEventListener("click", () => {
  if (state.ai.lastQuestion) askAi(state.ai.lastQuestion, true);
});
qs("#g7ai-form").addEventListener("submit", (event) => {
  event.preventDefault();
  askAi(qs("#g7ai-question").value);
});
qs("#g8ai-local").addEventListener("click", () => applyAiChannel("local"));
qs("#g8ai-byok").addEventListener("click", () => applyAiChannel("byok"));
qs("#g8ai-provider").addEventListener("change", async () => {
  await discardAiSession({ clearKey: false });
  syncProviderModels();
});
qs("#g8ai-model").addEventListener("change", async () => {
  state.ai.model = qs("#g8ai-model").value;
  sessionStorage.setItem(KEYS.aiModel, state.ai.model);
  await discardAiSession({ clearKey: false });
});
qs("#g8ai-key").addEventListener("input", () => {
  state.ai.key = qs("#g8ai-key").value.trim();
  if (state.ai.key) sessionStorage.setItem(KEYS.aiKey, state.ai.key);
  else sessionStorage.removeItem(KEYS.aiKey);
});
qs("#g8ai-clear-key").addEventListener("click", async () => {
  await discardAiSession({ clearKey: false });
  clearAiKey(true);
  aiStatus(tr("页面内 Key 已清空，当前使用本地证据引擎。", "Key cleared. Using local evidence."));
});
qs("#g8ai-consent").addEventListener("change", () => {
  qs("#g8ai-consent-confirm").disabled =
    !qs("#g8ai-consent").checked;
});
qs("#g8ai-consent-confirm").addEventListener("click", () => {
  if (!qs("#g8ai-consent").checked) return;
  state.ai.consent = true;
  sessionStorage.setItem(KEYS.aiConsent, "1");
  syncAiControls();
  aiStatus(tr("隐私说明已确认。请填写你自己的官方模型 Key。", "Privacy notice accepted. Enter your own provider key."));
  qs("#g8ai-key").focus({ preventScroll: true });
});
qs("#g7ai-question").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    qs("#g7ai-form").requestSubmit();
  }
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !qs("#g7ai-panel").hidden) {
    event.preventDefault();
    aiPanelOpen(false);
  }
});

qs("#lang-toggle")?.addEventListener("click", () => {
  I18N()?.toggleLang();
});
window.addEventListener("ziping:langchange", async () => {
  ["a", "b"].forEach((prefix) => {
    const savedTz = qs(`#${prefix}-timezone`)?.value;
    const savedCity = qs(`#${prefix}-city`)?.value;
    const searchVal = qs(`#${prefix}-city-search`)?.value || "";
    populateTimezoneSelect(prefix);
    if (savedTz && qs(`#${prefix}-timezone`)) qs(`#${prefix}-timezone`).value = savedTz;
    renderCityOptions(prefix, searchVal, savedCity);
  });
  setMode(state.mode);
  const activePreview = qs("[data-preview-dim].is-on")?.dataset.previewDim || "overview";
  setHomePreview(activePreview);
  renderAiMessages();
  await render();
});
I18N()?.applyStaticI18n();
initLocationSelectors();
setMode(routeView() === "pair" ? "pair" : "single");
render().catch((error) => {
  const status = qs("#form-status");
  if (status) status.textContent = `${tr("页面读取失败：", "Failed to load page: ")}${error.message}`;
  document.documentElement.dataset.ready = "1";
});
