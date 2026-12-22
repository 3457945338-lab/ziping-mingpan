const SAMPLE = {
  birth: {
    d: "1992-09-12",
    t: "10:00",
    c: "beijing",
    gender: "female",
  },
};

const ELEMENT_TONES = {
  木: "#4d6a4a",
  火: "#a74433",
  土: "#946b3d",
  金: "#625d58",
  水: "#3e6177",
};

const ELEMENT_DIMENSIONS = {
  木: ["wealth", "personality"],
  火: ["wealth", "health"],
  土: ["family", "home"],
  金: ["career", "personality"],
  水: ["relocation", "inner_life"],
};

const PILLAR_DIMENSIONS = {
  年: ["family", "parents", "overview"],
  月: ["career", "home", "overview"],
  日: ["personality", "love", "home"],
  时: ["children", "relocation", "overview"],
};

const GROUP_DIMENSIONS = {
  比劫: ["friends", "family"],
  食伤: ["children", "friends", "personality"],
  财: ["wealth"],
  官杀: ["career", "parents"],
  印: ["parents", "inner_life"],
};

const state = {
  data: null,
  dimension: "overview",
};

const qs = (selector, root = document) => root.querySelector(selector);
const qsa = (selector, root = document) => [...root.querySelectorAll(selector)];
const esc = (value) =>
  String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");

function setPressed(root, target) {
  qsa("button[aria-pressed]", root).forEach((button) => {
    button.setAttribute("aria-pressed", String(button === target));
  });
}

function dimension(key) {
  return state.data?.chart.dimensions.find((item) => item.key === key);
}

function chooseClaim(item) {
  if (!item) return null;
  return (
    item.claims.find((claim) => claim.evidence_refs?.length) ||
    item.claims.find((claim) => claim.basis === "fact") ||
    item.claims.find((claim) => claim.kind === "chart_fact") ||
    item.claims.find((claim) => claim.basis === "rule") ||
    item.claims[0] ||
    null
  );
}

function evidenceFor(item, claim) {
  if (!item || !claim) return [];
  const ids = new Set(claim.evidence_refs || []);
  return item.evidence.filter((evidence) => ids.has(evidence.evidence_id)).slice(0, 2);
}

function missingLabel(key) {
  if (key.startsWith("current_dayun")) return "当前大运起止年龄";
  if (key.endsWith(".时") || key.endsWith(".has_hour")) return "出生时辰";
  return "部分排盘信息";
}

function renderDetail({ title, value, source, dimensions, missing = [] }) {
  const key = dimensions?.[0] || state.dimension || "overview";
  state.dimension = key;
  const item = dimension(key);
  const claim = chooseClaim(item);
  const evidence = evidenceFor(item, claim);

  qs("[data-detail-title]").textContent = title;
  qs("[data-detail-value]").textContent = value;
  qs("[data-detail-dimension]").textContent = item?.label || "十三维报告";
  qs("[data-detail-claim]").textContent =
    claim?.text || "当前维度没有可回查的正文段。";
  qs("[data-detail-source]").textContent = source || "暂无资料";

  const evidenceBox = qs("[data-detail-evidence]");
  evidenceBox.innerHTML = evidence.length
    ? evidence
        .map(
          (entry) => `
            <article data-evidence-id="${esc(entry.evidence_id)}">
              <b>${esc(entry.source_work || "古籍引文")}</b>
              <span>${esc(entry.source_section || "篇章未详")}</span>
              <q>${esc(entry.quote)}</q>
            </article>`,
        )
        .join("")
    : `<p>${claim?.basis === "fact" ? "本段为命盘事实；当前维度没有附加规则证据。" : "当前维度没有可展开的规则证据。"}</p>`;

  const missingBox = qs("[data-detail-missing]");
  const allMissing = [...new Set([...(state.data?.chart.missing_fields || []), ...missing])];
  missingBox.hidden = allMissing.length === 0;
  missingBox.textContent = allMissing.length
    ? `暂无资料：${[...new Set(allMissing.map(missingLabel))].join("、")}`
    : "";

  qsa("[data-dimension-key]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.dimensionKey === key));
  });
}

function addSelect(button, payload) {
  button.dataset.select = "1";
  button.addEventListener("click", () => {
    setPressed(document, button);
    renderDetail(payload);
  });
}

function renderDimensions() {
  const listRoot = qs("#dimension-nav");
  const mobileRoot = qs("#mobile-dimension-nav");
  const markup = state.data.chart.dimensions
    .map(
      (item, index) => `
        <li>
          <button type="button" class="app-list__button" data-dimension-key="${esc(item.key)}" aria-pressed="${item.key === "overview"}">
            <span>${String(index + 1).padStart(2, "0")} · ${esc(item.label)}</span>
            <small>${item.claims.length}</small>
          </button>
        </li>`,
    )
    .join("");
  listRoot.innerHTML = markup;
  mobileRoot.innerHTML = state.data.chart.dimensions
    .map(
      (item) =>
        `<button type="button" data-dimension-key="${esc(item.key)}" aria-pressed="${item.key === "overview"}">${esc(item.label)}</button>`,
    )
    .join("");
  qsa("[data-dimension-key]").forEach((button) => {
    button.addEventListener("click", () => {
      const item = dimension(button.dataset.dimensionKey);
      const claim = chooseClaim(item);
      renderDetail({
        title: item.label,
        value: "下方列出这项解读和对应依据。",
        source: "十三维报告正文",
        dimensions: [item.key],
        missing: [],
      });
      qs("[data-detail-claim]").textContent = claim?.text || "当前维度没有可回查的正文段。";
    });
  });
}

function renderPillars() {
  const root = qs("#pillars-chart");
  root.innerHTML = state.data.chart.pillars
    .map((pillar) => {
      if (pillar.empty) {
        return `<button class="pillar-chart" type="button" data-empty="${esc(pillar.position)}"><span class="pillar-chart__label">${esc(pillar.position)}柱</span><strong>${esc(pillar.empty)}</strong></button>`;
      }
      return `
        <button class="pillar-chart" type="button" data-position="${esc(pillar.position)}">
          <span class="pillar-chart__label">${esc(pillar.position)}柱</span>
          <span class="pillar-chart__god">${esc(pillar.gender || "十神暂无资料")}</span>
          <div class="pillar-chart__chars"><span>${esc(pillar.stem)}</span><span>${esc(pillar.branch)}</span></div>
          <div class="pillar-chart__facts">
            <span><em>阴阳</em><b>${esc(pillar.stem_yin_yang)}干 · ${esc(pillar.branch_yin_yang)}支</b></span>
            <span><em>五行</em><b>${esc(pillar.stem_wuxing)} · ${esc(pillar.branch_wuxing)}</b></span>
            <span><em>藏干</em><b>${pillar.hidden.map((item) => `${item.stem}${item.ten_god}`).join(" ") || "—"}</b></span>
          </div>
        </button>`;
    })
    .join("");
  qsa("[data-position]", root).forEach((button) => {
    const pillar = state.data.chart.pillars.find((item) => item.position === button.dataset.position);
    addSelect(button, {
      title: `${pillar.position}柱 · ${pillar.stem}${pillar.branch}`,
      value: `${pillar.gender || "十神暂无资料"}；${pillar.stem_yin_yang}干、${pillar.branch_yin_yang}支。`,
      source: "四柱干支与十神",
      dimensions: PILLAR_DIMENSIONS[pillar.position] || ["overview"],
    });
  });
  qsa("[data-empty]", root).forEach((button) => {
    const position = button.dataset.empty;
    button.addEventListener("click", () => {
      setPressed(document, button);
      renderDetail({
        title: `${position}柱 · 未提供`,
        value: "因为出生时辰缺失，依赖时柱的项目暂不判定。",
        source: "四柱排盘",
        dimensions: PILLAR_DIMENSIONS[position] || ["overview"],
        missing: ["bazi_self.pillars.时", "bazi_self.has_hour"],
      });
    });
  });
}

function renderElements() {
  const root = qs("#element-chart");
  const max = Math.max(...Object.values(state.data.chart.wuxing_distribution), 1);
  root.innerHTML = Object.entries(state.data.chart.wuxing_distribution)
    .map(([label, count]) => `
      <button class="element-row" type="button" data-element="${esc(label)}">
        <span class="element-row__name">${esc(label)}</span>
        <span class="element-row__track"><i class="element-row__fill" style="--bar:${(count / max) * 100}%;--tone:${ELEMENT_TONES[label]}"></i></span>
        <span class="element-row__count">${count}</span>
      </button>`)
    .join("");
  qsa("[data-element]", root).forEach((button) => {
    const label = button.dataset.element;
    addSelect(button, {
      title: `五行 · ${label}`,
      value: `${label}在四柱可见八字中出现 ${state.data.chart.wuxing_distribution[label]} 次。`,
      source: "四柱天干与地支的五行分布",
      dimensions: ELEMENT_DIMENSIONS[label] || ["overview"],
    });
  });
  qs("[data-wang-score]").textContent = `旺衰 ${state.data.chart.wang_score.score}/10`;
  qs("#direction-grid").innerHTML = `
    <button class="direction-item" type="button" data-direction="yongshen"><span>喜用方向</span><b>${esc(state.data.chart.yongshen.value)}</b></button>
    <button class="direction-item" type="button" data-direction="jishen"><span>忌神条件</span><b>${esc(state.data.chart.jishen.value)}</b></button>`;
  qsa("[data-direction]", qs("#direction-grid")).forEach((button) => {
    const isUse = button.dataset.direction === "yongshen";
    const item = isUse ? state.data.chart.yongshen : state.data.chart.jishen;
    addSelect(button, {
      title: isUse ? "喜用方向" : "忌神条件",
      value: item.value,
      source: "日主旺衰与五行分布",
      dimensions: isUse ? ["wealth", "overview"] : ["wealth"],
    });
  });
}

function renderGodGroups(title, groups) {
  return `
    <section class="god-section">
      <h3>${title}</h3>
      <div class="god-rows">
        ${Object.entries(groups)
          .map(
            ([label, value]) => `
              <button class="god-row" type="button" data-god-group="${esc(label)}">
                <b>${esc(label)}</b><strong>${value.count}</strong>
                <span>${esc(value.positions.join(" · ") || "无")}</span>
              </button>`,
          )
          .join("")}
      </div>
    </section>`;
}

function bindGodGroups(root) {
  qsa("[data-god-group]", root).forEach((button) => {
    const group = button.dataset.godGroup;
    const kind = button.closest(".god-section")?.querySelector("h3")?.textContent.includes("藏干") ? "藏干" : "可见";
    const value = kind === "藏干"
      ? state.data.chart.ten_god_groups.hidden[group]
      : state.data.chart.ten_god_groups.visible[group];
    addSelect(button, {
      title: `${group} · ${kind} ${value.count}`,
      value: value.positions.join("、") || "本组无位置。",
      source: kind === "藏干" ? "地支藏干与日主" : "天干与日主",
      dimensions: GROUP_DIMENSIONS[group] || ["overview"],
    });
  });
}

function renderTenGods() {
  const root = qs("#ten-god-chart");
  root.innerHTML =
    renderGodGroups("可见十神", state.data.chart.ten_god_groups.visible) +
    renderGodGroups("藏干十神", state.data.chart.ten_god_groups.hidden);
  bindGodGroups(root);
}

function drawRelationPaths() {
  const map = qs("#relation-map");
  const svg = qs(".relation-svg", map);
  if (!map || !svg || getComputedStyle(svg).display === "none") return;
  const box = map.getBoundingClientRect();
  const centers = Object.fromEntries(
    qsa("[data-relation-position]", map).map((node) => {
      const rect = node.getBoundingClientRect();
      return [
        node.dataset.relationPosition,
        { x: rect.left - box.left + rect.width / 2, y: rect.top - box.top + rect.height / 2 },
      ];
    }),
  );
  svg.setAttribute("viewBox", `0 0 ${box.width} ${box.height}`);
  const paths = [];
  state.data.chart.relations.hits.forEach((relation, index) => {
    if (relation.positions.length < 2) return;
    const start = centers[relation.positions[0]];
    const end = centers[relation.positions.at(-1)];
    if (!start || !end) return;
    const lift = index % 2 === 0 ? 54 : 72;
    paths.push(
      `<path d="M ${start.x} ${start.y - 52} C ${start.x + 80} ${start.y - lift}, ${end.x - 80} ${end.y - lift}, ${end.x} ${end.y - 52}" fill="none" stroke="#9a3c4c" stroke-width="1.5" stroke-dasharray="${index % 2 ? "5 5" : "0"}"></path>`,
    );
  });
  svg.innerHTML = paths.join("");
}

function renderRelations() {
  const root = qs("#relation-nodes");
  root.innerHTML = state.data.chart.pillars
    .map((pillar) => {
      if (pillar.empty) return `<div class="relation-node"><span>${esc(pillar.position)}柱</span><b>未提供</b></div>`;
      return `<button class="relation-node" type="button" data-relation-position="${esc(pillar.position)}"><span>${esc(pillar.position)}柱</span><b>${esc(pillar.stem + pillar.branch)}</b><small>${esc(pillar.branch)}支</small></button>`;
    })
    .join("");
  qsa("[data-relation-position]", root).forEach((button) => {
    const position = button.dataset.relationPosition;
    const related = state.data.chart.relations.hits.filter((item) => item.positions.includes(position));
    addSelect(button, {
      title: `${position}柱关系`,
      value: related.length ? related.map((item) => `${item.kind} ${item.value}`).join("；") : "本柱没有显示的关联。",
      source: "四柱干支关系",
      dimensions: PILLAR_DIMENSIONS[position] || ["overview"],
    });
  });
  drawRelationPaths();

  qs("#relation-hits").innerHTML = state.data.chart.relations.hits
    .map((item) => `
      <button class="relation-row" type="button" data-relation-kind="${esc(item.kind)}">
        <span><b>${esc(item.kind)} · ${esc(item.value)}</b><br>${esc(item.positions.join(" ↔ ") || "柱位暂无资料")}</span>
        <span class="state-chip" data-state="hit">已有依据</span>
      </button>`)
    .join("") || `<p class="muted">当前没有可连线的柱间关系。</p>`;
  qsa("[data-relation-kind]", qs("#relation-hits")).forEach((button) => {
    const item = state.data.chart.relations.hits.find((entry) => entry.kind === button.dataset.relationKind);
    addSelect(button, {
      title: item.kind,
      value: `${item.value}；${item.positions.join(" ↔ ")}`,
      source: "四柱干支关系",
      dimensions: ["love", "family", "home", "relocation"],
    });
  });

  qs("#relation-coverage").innerHTML = state.data.chart.relations.coverage
    .map((item) => {
      const label = item.state === "hit" ? "本盘有此关系" : item.state === "not_hit" ? "本盘未见" : "暂无资料";
      const detail = item.state === "hit" ? item.detail.replace("命中", "共")
        : item.state === "not_hit" ? "四柱之间未见这种关系" : "本次排盘未单独分析此项";
      return `<div class="relation-row"><span><b>${esc(item.kind)}</b><br>${esc(detail)}</span><span class="state-chip" data-state="${esc(item.state)}">${label}</span></div>`;
    })
    .join("");
  qs("[data-relation-count]").textContent = `${state.data.chart.relations.hits.length} 条关系 · ${state.data.chart.relations.markers.length} 个标记`;
}

function renderLuck() {
  const root = qs("#dayun-track");
  root.innerHTML = state.data.chart.dayun
    .map((item) => `<button class="dayun-step" type="button" data-dayun-index="${item.index}"><span>第 ${item.index} 步</span><b>${esc(item.value)}</b></button>`)
    .join("");
  qsa("[data-dayun-index]", root).forEach((button) => {
    const item = state.data.chart.dayun.find((entry) => String(entry.index) === button.dataset.dayunIndex);
    addSelect(button, {
      title: `第 ${item.index} 步大运 · ${item.value}`,
      value: "当前大运年龄不详，不能据此判断正在哪一步。",
      source: "大运顺序",
      dimensions: ["career", "health", "relocation", "parents"],
      missing: ["current_dayun.start_age", "current_dayun.end_age"],
    });
  });
  qs("[data-current-dayun]").textContent =
    state.data.chart.current_dayun
      ? "已确定当前大运"
      : "缺少起止年龄，暂时无法确定当前大运。";
  qs("#future-years").innerHTML = state.data.chart.timeline_future
    .map((item, index) => `<button class="year-card" type="button" data-year-index="${index}"><b>${item.year}</b><span>${esc(item.label)}</span></button>`)
    .join("");
  qsa("[data-year-index]", qs("#future-years")).forEach((button) => {
    const item = state.data.chart.timeline_future[Number(button.dataset.yearIndex)];
    addSelect(button, {
      title: `${item.year} 年度触发`,
      value: item.label,
      source: "流年干支",
      dimensions: ["love", "overview"],
    });
  });
}

function renderHeader() {
  const chart = state.data.chart;
  const birth = chart.display.birth;
  const gender =
    { female: "女", woman: "女", f: "女", male: "男", man: "男", m: "男" }[
      String(birth.gender || "").toLowerCase()
    ] || birth.gender || "性别未提供";
  qs("[data-birth-line]").textContent =
    `${birth.y}年${birth.m}月${birth.d}日${birth.h ? `${birth.h}时` : " · 时辰未提供"} · ${birth.地点 || "地点未提供"}`;
  qs("[data-day-master]").textContent = `${chart.display.day_master}日主 · ${gender}`;
  const status = qs("[data-engine-status]");
  status.textContent = "命盘已生成";
  status.dataset.state = "ready";
}

async function loadChart() {
  const error = qs("[data-chart-error]");
  try {
    let birth = SAMPLE.birth;
    try {
      const saved = JSON.parse(sessionStorage.getItem("g6c_birth") || "null");
      if (saved?.d && saved?.c) birth = saved;
    } catch {
      birth = SAMPLE.birth;
    }
    const response = await fetch("/api/g6b/chart", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ birth }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = await response.json();
    if (!payload.ok) throw new Error(payload.error || "chart");
    state.data = payload;
    renderHeader();
    renderDimensions();
    renderPillars();
    renderElements();
    renderTenGods();
    renderRelations();
    renderLuck();
    qs("[data-chart-grid]").hidden = false;
    requestAnimationFrame(drawRelationPaths);
    document.documentElement.dataset.ready = "1";
  } catch (cause) {
    error.hidden = false;
    error.textContent = `命盘暂时无法加载，请重试。`;
    qs("[data-engine-status]").textContent = "读取失败";
    document.documentElement.dataset.ready = "1";
  }
}

let resizeTimer;
window.addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(drawRelationPaths, 120);
});

loadChart();
