const G805 = {
  busy: false,
  completed: new Set(),
};

const G805_CITIES = [
  ["beijing", "北京"],
  ["shanghai", "上海"],
  ["guangzhou", "广州"],
  ["shenzhen", "深圳"],
  ["hangzhou", "杭州"],
  ["chengdu", "成都"],
  ["chongqing", "重庆"],
  ["tianjin", "天津"],
  ["nanjing", "南京"],
  ["wuhan", "武汉"],
  ["xian", "西安"],
  ["suzhou", "苏州"],
  ["qingdao", "青岛"],
  ["dalian", "大连"],
  ["xiamen", "厦门"],
  ["fuzhou", "福州"],
  ["jinan", "济南"],
  ["zhengzhou", "郑州"],
  ["changsha", "长沙"],
  ["kunming", "昆明"],
  ["harbin", "哈尔滨"],
  ["shenyang", "沈阳"],
  ["changchun", "长春"],
  ["shijiazhuang", "石家庄"],
  ["taiyuan", "太原"],
  ["hefei", "合肥"],
  ["nanchang", "南昌"],
  ["nanning", "南宁"],
  ["guiyang", "贵阳"],
  ["lanzhou", "兰州"],
  ["xining", "西宁"],
  ["yinchuan", "银川"],
  ["urumqi", "乌鲁木齐"],
  ["hohhot", "呼和浩特"],
  ["lhasa", "拉萨"],
  ["haikou", "海口"],
  ["sanya", "三亚"],
  ["ningbo", "宁波"],
  ["wenzhou", "温州"],
  ["wuxi", "无锡"],
  ["changzhou", "常州"],
  ["nantong", "南通"],
  ["xuzhou", "徐州"],
  ["yantai", "烟台"],
  ["weifang", "潍坊"],
  ["zibo", "淄博"],
  ["tangshan", "唐山"],
  ["luoyang", "洛阳"],
  ["kaifeng", "开封"],
  ["guilin", "桂林"],
  ["zhuhai", "珠海"],
  ["dongguan", "东莞"],
  ["foshan", "佛山"],
  ["zhongshan", "中山"],
  ["huizhou", "惠州"],
  ["shantou", "汕头"],
  ["quanzhou", "泉州"],
  ["yangzhou", "扬州"],
  ["zhenjiang", "镇江"],
  ["huzhou", "湖州"],
  ["jiaxing", "嘉兴"],
  ["shaoxing", "绍兴"],
  ["jinhua", "金华"],
  ["taizhou", "台州"],
  ["wuhu", "芜湖"],
  ["anshan", "鞍山"],
  ["jilin", "吉林"],
  ["daqing", "大庆"],
  ["baotou", "包头"],
  ["yichang", "宜昌"],
  ["xiangyang", "襄阳"],
  ["zhuzhou", "株洲"],
  ["liuzhou", "柳州"],
  ["beihai", "北海"],
  ["mianyang", "绵阳"],
  ["zunyi", "遵义"],
  ["dali", "大理"],
  ["lijiang", "丽江"],
  ["hong kong", "香港"],
  ["macau", "澳门"],
  ["taipei", "台北"],
  ["tokyo", "东京"],
  ["new york", "纽约"],
  ["los angeles", "洛杉矶"],
  ["london", "伦敦"],
  ["sydney", "悉尼"],
];

const G805_SAMPLES = {
  a: {
    d: "1992-09-12",
    t: "10:00",
    c: "beijing",
    timezone: "Asia/Shanghai",
    gender: "female",
  },
  b: {
    d: "1990-05-20",
    t: "10:00",
    c: "shanghai",
    timezone: "Asia/Shanghai",
    gender: "male",
  },
};

const byId = (id) => document.getElementById(id);
const I18N = () => window.__G6C_I18N__;
const isEn = () => Boolean(I18N()?.isEn());
const curLang = () => (isEn() ? "en" : "zh");
const tr = (zh, en) => (isEn() ? en : zh);
const tgEn = (v) => (isEn() ? (I18N()?.tenGodEn(v) || v || "N/A") : (v || "未提供"));
const elEn = (v) => (isEn() ? (I18N()?.elementEn(v) || v) : v);

function node(tag, className = "", text = "") {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== "") element.textContent = String(text);
  return element;
}

function append(parent, ...children) {
  children.filter(Boolean).forEach((child) => parent.append(child));
  return parent;
}

function readSession(key) {
  try {
    return JSON.parse(sessionStorage.getItem(key) || "null");
  } catch {
    return null;
  }
}

function writeSession(key, value) {
  try {
    sessionStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Course progress is optional; private browsing can deny storage.
  }
}

function loadProgress() {
  try {
    const values = JSON.parse(localStorage.getItem("g8_05_completed") || "[]");
    G805.completed = new Set(Array.isArray(values) ? values : []);
  } catch {
    G805.completed = new Set();
  }
}

function saveProgress() {
  try {
    localStorage.setItem(
      "g8_05_completed",
      JSON.stringify([...G805.completed]),
    );
  } catch {
    // The academy remains usable without browser progress.
  }
}

function defaultMethod(timezone = "Asia/Shanghai") {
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

const G805_EMPTY = {
  a: {
    d: "",
    t: "",
    c: "beijing",
    timezone: "Asia/Shanghai",
    gender: "female",
  },
  b: {
    d: "",
    t: "",
    c: "shanghai",
    timezone: "Asia/Shanghai",
    gender: "male",
  },
};

function normalizeBirth(value, fallback) {
  if (
    !value
    || !/^\d{4}-\d{2}-\d{2}$/.test(String(value.d || ""))
    || !/^([01]\d|2[0-3]):[0-5]\d$/.test(String(value.t || ""))
  ) {
    return { ...fallback };
  }
  return {
    d: value.d,
    t: value.t,
    c: value.c || fallback.c,
    timezone: value.timezone || fallback.timezone,
    gender: value.gender || fallback.gender,
  };
}

function currentBirth() {
  if (readSession("g6c_single_sample")) return { ...G805_EMPTY.a };
  return normalizeBirth(readSession("g6c_birth"), G805_EMPTY.a);
}

function currentPair() {
  if (readSession("g6c_pair_sample")) {
    return { a: { ...G805_EMPTY.a }, b: { ...G805_EMPTY.b } };
  }
  const pair = readSession("g6c_pair_birth");
  return {
    a: normalizeBirth(pair?.a, G805_EMPTY.a),
    b: normalizeBirth(pair?.b, G805_EMPTY.b),
  };
}

function methodFor(birth, pairPrefix = "") {
  const pairMethod = pairPrefix
    ? readSession("g6c_pair_birth")?.[pairPrefix]?.method
    : null;
  const cached = pairMethod
    || readSession("g6c_birth")?.method
    || readSession("g6c_pair_birth")?.a?.method
    || defaultMethod(birth.timezone);
  return {
    ...cached,
    timezone: birth.timezone,
    tz_offset_minutes: null,
  };
}

function pageRoot(which) {
  return byId(which === "academy" ? "g805-academy-root" : "g805-tools-root");
}

function intro(root, kicker, title, lead) {
  const header = node("header", "g805-intro");
  append(
    header,
    node("span", "app-kicker", kicker),
    node("h1", "app-title", title),
    node("p", "app-lead", lead),
    node(
      "p",
      "g805-free-note",
      tr(
        "免登录、全免费 ¥0。传统命理结构阅读工具，不是科学预测、医疗、投资或法律建议。",
        "No login required · Free ($0). Traditional Bazi structure study tool — not scientific prediction, medical, financial, or legal advice.",
      ),
    ),
  );
  root.append(header);
  return header;
}

function crumbs(root, items) {
  const nav = node("nav", "g805-crumbs");
  nav.setAttribute("aria-label", "面包屑");
  items.forEach((item, index) => {
    if (index) nav.append(node("span", "", "/"));
    if (item.href) {
      const link = node("a", "", item.label);
      link.href = item.href;
      nav.append(link);
    } else {
      nav.append(node("span", "", item.label));
    }
  });
  root.append(nav);
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    method: options.method || "GET",
    headers: {
      Accept: "application/json",
      ...(options.body
        ? { "Content-Type": "application/json; charset=utf-8" }
        : {}),
    },
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok || !payload.ok) {
    const error = new Error(payload.error || `请求失败（${response.status}）`);
    error.status = response.status;
    error.code = payload.code || "";
    throw error;
  }
  return payload;
}

function setBusy(button, busy, busyText) {
  G805.busy = busy;
  if (!button) return;
  if (busy) {
    button.dataset.originalText = button.textContent;
    button.textContent = busyText;
    button.disabled = true;
  } else {
    button.textContent = button.dataset.originalText || button.textContent;
    button.disabled = false;
  }
}

function g805LocationCatalog() {
  const catalog = window.__G6C_LOCATIONS__;
  if (!catalog) return null;
  const groups = [
    { group: "常用快捷", groupEn: "Popular", items: catalog.quick || [] },
    ...(catalog.china || []),
    ...(catalog.world || []),
  ];
  const cityToTz = {};
  groups.forEach((sec) => {
    sec.items.forEach(([val, _lbl, tz]) => {
      if (val && tz) cityToTz[val] = tz;
    });
  });
  return { groups, cityToTz, timezones: catalog.timezones || [] };
}

function populateG805CityOptions(select, catalog, query = "", prefer = "beijing") {
  if (!catalog) {
    select.replaceChildren();
    G805_CITIES.forEach(([key, label]) => {
      const option = node("option", "", label);
      option.value = key;
      select.append(option);
    });
    select.value = prefer || "beijing";
    return select.options.length;
  }
  const current = prefer ?? select.value ?? "beijing";
  const en = isEn();
  const tokens = String(query || "").trim().toLowerCase().split(/\s+/).filter(Boolean);
  const compactQuery = tokens.join("").replace(/[（）()·\s]+/g, "");
  const frag = document.createDocumentFragment();
  const matched = [];
  const seen = new Set();

  catalog.groups.forEach((sec) => {
    const picked = [];
    const grpLabel = en ? (sec.groupEn || sec.group) : sec.group;
    sec.items.forEach(([val, zhLabel, tz, kw, enLabel]) => {
      const shown = en ? (enLabel || zhLabel) : zhLabel;
      if (!tokens.length) {
        picked.push([val, shown]);
        return;
      }
      const hay = `${sec.group} ${sec.groupEn || ""} ${zhLabel} ${enLabel || ""} ${val} ${kw || ""}`.toLowerCase();
      const compactHay = hay.replace(/[（）()·\s]+/g, "");
      if (!(tokens.every((t) => hay.includes(t)) || (compactQuery && compactHay.includes(compactQuery)))) return;
      const key = `${zhLabel}|${tz}`;
      if (seen.has(key)) return;
      seen.add(key);
      const norm = shown.toLowerCase().replace(/[（）()·\s]+/g, "");
      const zhNorm = zhLabel.toLowerCase().replace(/[（）()·\s]+/g, "");
      const enNorm = String(enLabel || "").toLowerCase().replace(/[（）()·\s]+/g, "");
      const score = norm === compactQuery || zhNorm === compactQuery || enNorm === compactQuery || val.toLowerCase() === compactQuery
        ? 4 : norm.startsWith(compactQuery) || zhNorm.startsWith(compactQuery) || enNorm.startsWith(compactQuery) ? 3 : norm.includes(compactQuery) || zhNorm.includes(compactQuery) || enNorm.includes(compactQuery) ? 2 : 1;
      picked.push([val, shown]);
      matched.push({ val, score });
    });
    if (picked.length) {
      const og = document.createElement("optgroup");
      og.label = grpLabel;
      picked.forEach(([val, label]) => {
        const opt = node("option", "", label);
        opt.value = val;
        og.append(opt);
      });
      frag.append(og);
    }
  });

  if (!frag.childNodes.length) return 0;
  select.replaceChildren(frag);
  if (tokens.length) {
    matched.sort((a, b) => b.score - a.score);
    select.value = matched[0].val;
    return matched.length;
  }
  const vals = new Set([...select.options].map((o) => o.value));
  select.value = vals.has(current) ? current : "beijing";
  return select.options.length;
}

function birthFields(birth, prefix) {
  const catalog = g805LocationCatalog();
  const en = isEn();
  const grid = node("div", "g805-form-grid");
  const dateLabel = node("label", "g805-field", tr("出生日期（必填）", "Birth Date (Required)"));
  const date = node("input");
  date.type = "date";
  date.value = birth.d || "";
  date.id = `g805-${prefix}-date`;
  date.required = true;
  dateLabel.append(date);

  const timeLabel = node("label", "g805-field", tr("出生时间（必填）", "Birth Time (Required)"));
  const time = node("input");
  time.type = "time";
  time.value = birth.t || "";
  time.id = `g805-${prefix}-time`;
  time.required = true;
  timeLabel.append(time);

  const cityLabel = node("label", "g805-field", tr("出生地", "Birthplace"));
  const search = node("input", "city-search");
  search.type = "search";
  search.id = `g805-${prefix}-city-search`;
  search.placeholder = tr(
    "搜国内地级市或国外国家，如：哈尔滨、日本、美国西部",
    "Search country or China city, e.g. France, US West, Harbin",
  );
  search.autocomplete = "off";
  const city = node("select");
  city.id = `g805-${prefix}-city`;
  populateG805CityOptions(city, catalog, "", birth.c || "beijing");
  append(cityLabel, search, city);

  const zoneLabel = node("label", "g805-field", tr("出生时区", "Birth Timezone"));
  const zone = node("select");
  const tzList = catalog?.timezones?.length
    ? catalog.timezones
    : [
        ["Asia/Shanghai", "UTC+08:00 · 中国标准时", "UTC+08:00 · China Standard Time"],
        ["Asia/Hong_Kong", "UTC+08:00 · 香港", "UTC+08:00 · Hong Kong"],
        ["Asia/Taipei", "UTC+08:00 · 台北", "UTC+08:00 · Taipei"],
        ["Asia/Tokyo", "UTC+09:00 · 日本（东京）", "UTC+09:00 · Japan (Tokyo)"],
        ["America/New_York", "UTC-05:00 · 美国东部（纽约）", "UTC-05:00 · US East (New York)"],
        ["America/Los_Angeles", "UTC-08:00 · 美国西部（洛杉矶）", "UTC-08:00 · US West (Los Angeles)"],
        ["Europe/London", "UTC+00:00 · 英国（伦敦）", "UTC+00:00 · United Kingdom (London)"],
        ["Australia/Sydney", "UTC+10:00 · 澳大利亚东部（悉尼）", "UTC+10:00 · Australia East (Sydney)"],
      ];
  tzList.forEach(([key, zhLabel, enLabel]) => {
    const option = node("option", "", en ? (enLabel || zhLabel) : zhLabel);
    option.value = key;
    zone.append(option);
  });
  zone.value = birth.timezone || "Asia/Shanghai";
  zone.id = `g805-${prefix}-timezone`;
  zoneLabel.append(zone);

  const syncTz = () => {
    const tz = catalog?.cityToTz?.[city.value];
    if (tz && [...zone.options].some((o) => o.value === tz)) {
      zone.value = tz;
    }
  };
  city.addEventListener("change", syncTz);
  search.addEventListener("input", () => {
    const cnt = populateG805CityOptions(city, catalog, search.value, city.value);
    if (search.value.trim() && cnt > 0) syncTz();
  });

  append(grid, dateLabel, timeLabel, cityLabel, zoneLabel);
  return grid;
}

function readBirth(prefix, fallbackGender) {
  return {
    d: byId(`g805-${prefix}-date`).value,
    t: byId(`g805-${prefix}-time`).value,
    c: byId(`g805-${prefix}-city`).value,
    timezone: byId(`g805-${prefix}-timezone`).value,
    gender: fallbackGender,
  };
}

function localInputNow() {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60_000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 16);
}

function zonedLocalToIso(value, timezone) {
  if (!value) return "";
  const match = String(value).match(
    /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/,
  );
  if (!match) throw new Error("查询时间格式无效。");
  const [, year, month, day, hour, minute] = match.map(Number);
  const wallClock = Date.UTC(year, month - 1, day, hour, minute);
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: timezone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date(wallClock));
  const fields = Object.fromEntries(
    parts
      .filter((part) => part.type !== "literal")
      .map((part) => [part.type, Number(part.value)]),
  );
  const represented = Date.UTC(
    fields.year,
    fields.month - 1,
    fields.day,
    fields.hour,
    fields.minute,
  );
  const offset = represented - wallClock;
  return new Date(wallClock - offset).toISOString();
}

function statusLine() {
  const status = node("p", "g805-status");
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  return status;
}

function setStatus(status, text, error = false) {
  status.textContent = text || "";
  status.dataset.state = error ? "error" : "";
}

function factGrid(pillars) {
  const grid = node("dl", "g805-pillars");
  [
    [tr("年柱", "Year Pillar"), pillars.year],
    [tr("月柱", "Month Pillar"), pillars.month],
    [tr("日柱", "Day Pillar"), pillars.day],
    [tr("时柱", "Hour Pillar"), pillars.hour || tr("时辰未提供", "Hour N/A")],
  ].forEach(([label, value]) => {
    const item = node("div");
    append(item, node("dt", "", label), node("dd", "", value));
    grid.append(item);
  });
  return grid;
}

function renderCitationList(citations, mode = "single") {
  const list = node("div", "g805-citation-list");
  citations.forEach((citation) => {
    const link = node(
      "a",
      "g805-citation",
      `${citation.label} · ${citation.kind === "claim" ? tr("结论", "Reading") : tr("证据", "Source")}`,
    );
    link.href =
      `/preview/g6c/evidence?mode=${encodeURIComponent(mode)}`
      + `&dim=${encodeURIComponent(citation.dimension)}`;
    list.append(link);
  });
  return list;
}

function formatRemaining(seconds) {
  const total = Math.max(0, Number(seconds) || 0);
  const days = Math.floor(total / 86400);
  const hours = Math.floor((total % 86400) / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const rest = total % 60;
  return isEn()
    ? `${days}d ${hours}h ${minutes}m ${rest}s`
    : `${days} 天 ${hours} 小时 ${minutes} 分 ${rest} 秒`;
}

function renderRhythmResult(root, result) {
  const en = isEn();
  const section = node("section", "g805-result");
  section.id = "g805-rhythm-result";
  const head = node("header", "g805-result-head");
  append(
    head,
    node("span", "app-kicker", tr("真实四柱与精确节令", "Four Pillars & Exact Solar Terms")),
    node("h2", "", tr("当前节律速查", "Current Rhythm Snapshot")),
    node("p", "", `${tr("查询时刻：", "Query time: ")}${result.query_at.replace("T", " ")} · ${result.timezone.replaceAll("_", " ")}`),
  );
  section.append(head, factGrid(result.pillars));

  const structure = node("div", "g805-structure-strip");
  append(
    structure,
    node(
      "span",
      "",
      `${tr("五行：", "Elements: ")}${Object.entries(result.elements).map(([key, value]) => `${elEn(key)} ${value}`).join(" · ")}`,
    ),
    node(
      "span",
      "",
      `${tr("十神：", "Ten Gods: ")}${tr("年", "Y")} ${tgEn(result.ten_gods.year)} · ${tr("月", "M")} ${tgEn(result.ten_gods.month)} · ${tr("时", "H")} ${tgEn(result.ten_gods.hour)}`,
    ),
  );
  section.append(structure);

  const term = node("article", "g805-term-card");
  append(
    term,
    node("span", "", tr("下一节令", "Next Solar Term")),
    node("strong", "", en ? (result.next_term.name_en || result.next_term.name) : result.next_term.name),
    node("b", "", result.next_term.at.replace("T", " ")),
    node("p", "", `${tr("还有 ", "In ")}${formatRemaining(result.next_term.remaining_seconds)}`),
  );
  section.append(term);

  const luck = node("div", "g805-luck");
  [
    [tr("当前大运", "Current Luck Cycle"), result.current_luck.dayun || tr("尚未进入大运", "Pre-Cycle")],
    [tr("流年", "Annual Pillar"), result.current_luck.liunian || tr("未提供", "N/A")],
  ].forEach(([label, value]) => {
    const item = node("div");
    append(item, node("span", "", label), node("strong", "", value));
    luck.append(item);
  });
  section.append(luck);

  const observations = node("div", "g805-observation-grid");
  result.observations.forEach((item) => {
    const card = node("article", "g805-observation");
    append(
      card,
      node("span", "", item.title),
      node("p", "", item.text),
    );
    observations.append(card);
  });
  section.append(observations);

  const evidence = node("section", "g805-evidence");
  append(
    evidence,
    node("h3", "", tr("回到当前报告核对", "Verify in Full Report")),
    renderCitationList(result.citations),
  );
  section.append(evidence);

  const boundaries = node("ul", "g805-boundaries");
  result.boundaries.forEach((text) => boundaries.append(node("li", "", text)));
  section.append(boundaries);
  root.append(section);
}

function renderRhythm(root) {
  root.replaceChildren();
  intro(
    root,
    tr("节律速查 · 工具", "Rhythm Tool"),
    tr("节气节律速查", "Solar Term Rhythm Lookup"),
    tr(
      "用真实四柱、精确节令、大运和流年，回答此刻该观察什么。不给吉凶分数，不保证事件。",
      "Check current solar-term pillars, Luck Cycle, and annual rhythm — no luck scores, no event guarantees.",
    ),
  );
  crumbs(root, [
    { label: tr("工具与课程", "Tools & Academy"), href: "/preview/g6c/tools" },
    { label: tr("节气节律", "Solar Term Rhythm") },
  ]);

  const birth = currentBirth();
  const form = node("form", "g805-card g805-form");
  form.id = "g805-rhythm-form";
  const formHead = node("header");
  append(
    formHead,
    node("h2", "", tr("查询当前命盘", "Birth Information")),
    node("p", "", tr(
      "请完整填写出生日期、出生时间与出生地点；若当前会话已排过真实单盘会自动带入。",
      "Enter solar birth date, birth time, and birthplace; auto-filled if you already ran a single chart in this session.",
    )),
  );
  form.append(formHead, birthFields(birth, "rhythm"));

  const atLabel = node("label", "g805-field g805-field--wide", tr("查询时间", "Query Date & Time"));
  const at = node("input");
  at.type = "datetime-local";
  at.id = "g805-rhythm-at";
  at.value = localInputNow();
  at.required = true;
  atLabel.append(at);

  const submit = node("button", "btn btn--primary", tr("计算节律", "Calculate Rhythm"));
  submit.type = "submit";
  const sampleBtn = node("button", "btn btn--secondary", tr("填入示例生辰", "Use Example Details"));
  sampleBtn.type = "button";
  sampleBtn.id = "g805-rhythm-sample";
  const actions = node("div", "g805-actions");
  actions.append(submit, sampleBtn);
  const status = statusLine();
  append(form, atLabel, actions, status);
  root.append(form);

  sampleBtn.addEventListener("click", () => {
    const s = byId("g805-rhythm-city-search");
    if (s) s.value = "";
    populateG805CityOptions(byId("g805-rhythm-city"), g805LocationCatalog(), "", G805_SAMPLES.a.c);
    byId("g805-rhythm-date").value = G805_SAMPLES.a.d;
    byId("g805-rhythm-time").value = G805_SAMPLES.a.t;
    byId("g805-rhythm-timezone").value = G805_SAMPLES.a.timezone;
    setStatus(status, tr(
      "已填入示例生辰（非本人真实生辰），可直接修改或点击计算节律。",
      "Example details added (not your birth details). Edit freely or click Calculate Rhythm.",
    ));
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (G805.busy) return;
    const inputBirth = readBirth("rhythm", birth.gender);
    if (!inputBirth.d) {
      setStatus(status, tr("请填写出生日期（公历年月日）。", "Please enter birth date."), true);
      byId("g805-rhythm-date").focus();
      return;
    }
    if (!inputBirth.t) {
      setStatus(status, tr("请填写出生时间（八字须年、月、日、时四柱齐全）。", "Please enter birth time (all four pillars required)."), true);
      byId("g805-rhythm-time").focus();
      return;
    }
    setStatus(status, tr("正在用精确节令重新计算…", "Calculating with exact solar terms..."));
    setBusy(submit, true, tr("计算中…", "Calculating..."));
    try {
      const result = await requestJson("/api/g8-05/rhythm", {
        method: "POST",
        body: {
          birth: inputBirth,
          method: methodFor(inputBirth),
          at: zonedLocalToIso(at.value, inputBirth.timezone),
          lang: curLang(),
        },
      });
      const old = byId("g805-rhythm-result");
      if (old) old.remove();
      renderRhythmResult(root, result);
      setStatus(status, tr("已按精确节令计算。", "Calculated with exact solar terms."));
      byId("g805-rhythm-result").scrollIntoView({
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "auto"
          : "smooth",
        block: "start",
      });
    } catch (error) {
      setStatus(status, error.message, true);
    } finally {
      setBusy(submit, false);
    }
  });
}

function patternList(title, values, className) {
  const section = node("section", `g805-pattern ${className}`);
  section.append(node("h3", "", title));
  const list = node("ul");
  values.forEach((value) => list.append(node("li", "", value)));
  section.append(list);
  return section;
}

function renderPairResult(root, result) {
  const en = isEn();
  const section = node("section", "g805-result");
  section.id = "g805-pair-result";
  const head = node("header", "g805-result-head");
  append(
    head,
    node("span", "app-kicker", tr("结构事实 · 不做关系判决", "Structural Facts · No Verdicts")),
    node("h2", "", tr("双方命盘同频卡", "Two-Chart Sync Card")),
    node("p", "", tr(
      "同频只表示结构相似、互补或摩擦，不代表关系结果。",
      "Highlights structural alignment, complement, and friction — never a compatibility score.",
    )),
  );
  section.append(head);

  const columns = node("div", "g805-pair-columns");
  [
    ["A", result.pillars.a, result.day_master.a],
    ["B", result.pillars.b, result.day_master.b],
  ].forEach(([label, pillars, dayMaster]) => {
    const card = node("article", "g805-person-card");
    const dmText = en
      ? `Day Master ${I18N()?.stemEn(dayMaster) || dayMaster || "N/A"}`
      : `日主 ${dayMaster || "未提供"}`;
    append(
      card,
      node("span", "", en ? `Person ${label}` : `${label} 方`),
      node("strong", "", dmText),
      node(
        "p",
        "",
        [
          pillars["年"],
          pillars["月"],
          pillars["日"],
          pillars["时"] || tr("时柱未提供", "Hour N/A"),
        ].join(" · "),
      ),
      node(
        "small",
        "",
        `${tr("五行：", "Elements: ")}${Object.entries(result.elements[label.toLowerCase()]).map(([key, value]) => `${elEn(key)} ${value}`).join(" · ")}`,
      ),
      node(
        "small",
        "",
        `${tr("十神：", "Ten Gods: ")}${tr("年", "Y")} ${tgEn(result.ten_gods[label.toLowerCase()]["年"])} · ${tr("月", "M")} ${tgEn(result.ten_gods[label.toLowerCase()]["月"])} · ${tr("时", "H")} ${tgEn(result.ten_gods[label.toLowerCase()]["时"])}`,
      ),
    );
    columns.append(card);
  });
  section.append(columns);

  const patterns = node("div", "g805-pattern-grid");
  append(
    patterns,
    patternList(tr("相似", "Shared Patterns"), result.shared_patterns, "is-shared"),
    patternList(tr("互补", "Complementary"), result.complementary_patterns, "is-complementary"),
    patternList(tr("摩擦条件", "Friction Points"), result.friction_patterns, "is-friction"),
    patternList(tr("可执行沟通动作", "Practical Communication Steps"), result.communication_actions, "is-action"),
  );
  section.append(patterns);

  const facts = node("section", "g805-facts");
  facts.append(node("h3", "", tr("可回查的命盘事实", "Verifiable Chart Facts")));
  const factGridNode = node("div", "g805-fact-grid");
  ["A", "B"].forEach((label) => {
    const item = node("article");
    const fact = result.facts[label.toLowerCase()] || {};
    const strengthLabel = en
      ? ({ strong: "Strong", weak: "Yielding", balanced: "Balanced" }[fact.strength] || "N/A")
      : ({ strong: "偏旺", weak: "偏弱", balanced: "中和" }[fact.strength] || "未提供");
    append(
      item,
      node("strong", "", en ? `Person ${label}` : `${label} 方`),
      node("p", "", `${tr("日柱：", "Day Pillar: ")}${fact.day_pillar || tr("未提供", "N/A")}`),
      node("p", "", `${tr("结构强弱：", "Chart Balance: ")}${strengthLabel}`),
      node(
        "p",
        "",
        `${tr("三刑：", "Three Punishments: ")}${fact.three_punishment ? tr("出现条件", "Present") : tr("未出现", "None")}`,
      ),
    );
    factGridNode.append(item);
  });
  facts.append(factGridNode);
  section.append(facts);

  const evidence = node("section", "g805-evidence");
  append(
    evidence,
    node("h3", "", tr("双方报告证据", "Report Citations")),
    renderCitationList(result.citations, "pair"),
  );
  section.append(evidence);

  const actions = node("div", "g805-actions");
  const full = node("button", "btn btn--primary", tr("打开完整双盘 13 维报告", "Open Full 13-Dimension Pair Report"));
  full.type = "button";
  full.id = "g805-open-pair";
  actions.append(full);
  section.append(actions);

  const boundaries = node("ul", "g805-boundaries");
  result.boundaries.forEach((text) => {
    const message = text.startsWith("不提供婚配评分")
      ? "只解释相处差异，不给关系打分，也不把改善关系的责任归给某一方。"
      : text;
    boundaries.append(node("li", "", message));
  });
  section.append(boundaries);
  root.append(section);

  full.addEventListener("click", async () => {
    if (G805.busy) return;
    const status = byId("g805-pair-status");
    setStatus(status, tr("正在生成完整双盘报告…", "Generating full two-chart report..."));
    setBusy(full, true, tr("生成中…", "Generating..."));
    try {
      const a = { ...result.restore_payload.a.birth, method: result.restore_payload.a.method };
      const b = { ...result.restore_payload.b.birth, method: result.restore_payload.b.method };
      const report = await requestJson("/api/pair13", {
        method: "POST",
        body: { a, b, method: a.method, lang: curLang() },
      });
      const bridge = window.__G6C_G801_BRIDGE__;
      if (!bridge?.restoreCloudReport) {
        location.href = "/preview/g6c/pair";
        return;
      }
      await bridge.restoreCloudReport(
        "pair",
        report,
        { a: result.restore_payload.a.birth, b: result.restore_payload.b.birth },
        { a: result.restore_payload.a.method, b: result.restore_payload.b.method },
      );
    } catch (error) {
      setStatus(status, error.message, true);
    } finally {
      setBusy(full, false);
    }
  });
}

function renderPair(root) {
  root.replaceChildren();
  intro(
    root,
    tr("同频对照 · 工具", "Two-Chart Sync Tool"),
    tr("双人干支同频速查", "Two-Chart Sync Lookup"),
    tr("只解释相处差异，不给关系打分", "Compare structural alignment and differences without compatibility scores."),
  );
  crumbs(root, [
    { label: tr("工具与课程", "Tools & Academy"), href: "/preview/g6c/tools" },
    { label: tr("双人同频", "Two-Chart Sync") },
  ]);

  const current = currentPair();
  const form = node("form", "g805-card g805-form g805-form--pair");
  form.id = "g805-pair-form";
  const head = node("header");
  append(
    head,
    node("h2", "", tr("双方出生信息", "Birth Details for Both People")),
    node("p", "", tr(
      "请完整填写双方出生日期、出生时间与出生地点；若当前会话已排过真实双盘会自动带入。",
      "Enter solar birth date, birth time, and birthplace for both people; auto-filled if you already ran a pair report in this session.",
    )),
  );
  form.append(head);
  ["a", "b"].forEach((prefix) => {
    const fieldset = node("fieldset", "g805-person-fields");
    fieldset.append(node("legend", "", isEn() ? `Person ${prefix.toUpperCase()}` : `${prefix.toUpperCase()} 方`));
    fieldset.append(
      birthFields(current[prefix], `pair-${prefix}`),
    );
    form.append(fieldset);
  });
  const submit = node("button", "btn btn--primary", tr("查看同频事实", "Compare Charts"));
  submit.type = "submit";
  const sampleBtn = node("button", "btn btn--secondary", tr("填入示例生辰", "Use Example Details"));
  sampleBtn.type = "button";
  sampleBtn.id = "g805-pair-sample";
  const actions = node("div", "g805-actions");
  actions.append(submit, sampleBtn);
  const status = statusLine();
  status.id = "g805-pair-status";
  append(form, actions, status);
  root.append(form);

  sampleBtn.addEventListener("click", () => {
    const catalog = g805LocationCatalog();
    ["a", "b"].forEach((prefix) => {
      const sample = G805_SAMPLES[prefix];
      const s = byId(`g805-pair-${prefix}-city-search`);
      if (s) s.value = "";
      populateG805CityOptions(byId(`g805-pair-${prefix}-city`), catalog, "", sample.c);
      byId(`g805-pair-${prefix}-date`).value = sample.d;
      byId(`g805-pair-${prefix}-time`).value = sample.t;
      byId(`g805-pair-${prefix}-timezone`).value = sample.timezone;
    });
    setStatus(status, tr(
      "已填入示例生辰（非本人真实生辰），可直接修改或点击查看同频事实。",
      "Example details added (not real birth details). Edit freely or click Compare Charts.",
    ));
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (G805.busy) return;
    const a = readBirth("pair-a", "female");
    const b = readBirth("pair-b", "male");
    if (!a.d || !a.t) {
      setStatus(status, tr("请完整填写 A 方的出生日期与出生时间（八字须四柱齐全）。", "Please enter Person A's birth date and birth time (all four pillars required)."), true);
      byId(!a.d ? "g805-pair-a-date" : "g805-pair-a-time").focus();
      return;
    }
    if (!b.d || !b.t) {
      setStatus(status, tr("请完整填写 B 方的出生日期与出生时间（八字须四柱齐全）。", "Please enter Person B's birth date and birth time (all four pillars required)."), true);
      byId(!b.d ? "g805-pair-b-date" : "g805-pair-b-time").focus();
      return;
    }
    setStatus(status, tr("正在核对双方四柱与报告证据…", "Comparing both charts and report citations..."));
    setBusy(submit, true, tr("核对中…", "Comparing..."));
    try {
      const result = await requestJson("/api/g8-05/pair-sync", {
        method: "POST",
        body: {
          a: { birth: a, method: methodFor(a, "a") },
          b: { birth: b, method: methodFor(b, "b") },
          lang: curLang(),
        },
      });
      byId("g805-pair-result")?.remove();
      renderPairResult(root, result);
      setStatus(status, tr("已生成事实型同频卡。", "Fact-based sync card generated."));
      byId("g805-pair-result").scrollIntoView({
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "auto"
          : "smooth",
        block: "start",
      });
    } catch (error) {
      setStatus(status, error.message, true);
    } finally {
      setBusy(submit, false);
    }
  });
}

function renderTools(root) {
  root.replaceChildren();
  intro(
    root,
    tr("免费工具与课程", "Free Tools & Academy"),
    tr("把命盘事实用在日常阅读里", "Apply Chart Facts to Everyday Reading"),
    tr(
      "三项免费工具共用同一套真实排盘、十三维报告和证据链。没有登录墙、次数墙或付费解锁。",
      "Three free tools powered by the same Four Pillars engine, 13-dimension report, and classical citation chain. No login walls or paywalls.",
    ),
  );

  const grid = node("div", "g805-tool-grid");
  [
    {
      href: "/preview/g6c/tools/rhythm",
      number: "01",
      title: tr("节气节律速查", "Solar Term Rhythm"),
      text: tr(
        "查看此刻四柱、当前大运、流年与下一节令，回到报告核对观察线索。",
        "Check query-time Four Pillars, current Luck Cycle, annual pillar, and countdown to the next solar term.",
      ),
      meta: tr("精确节令 · 不输出吉凶分数", "Exact Solar Terms · No Luck Scores"),
    },
    {
      href: "/preview/g6c/tools/pair-sync",
      number: "02",
      title: tr("双人干支同频", "Two-Chart Sync"),
      text: tr(
        "并排查看双方日主、四柱、相似、互补与摩擦条件，再进入完整双盘报告。",
        "Compare two charts side by side across Day Masters, Five Elements, alignment, friction, and practical communication steps.",
      ),
      meta: tr("事实对照 · 不做关系判决", "Structural Comparison · No Verdicts"),
    },
    {
      href: "/preview/g6c/academy",
      number: "03",
      title: tr("子平实战学院", "Ziping Academy (Chinese)"),
      text: tr(
        "24 节原创课程，从看懂四柱、读懂报告到证据审计，每节都有练习和答案。",
        "24 original long-form Bazi study lessons with exercises and source audits (currently written in Simplified Chinese).",
      ),
      meta: tr("三阶段 · 14,000+ 原创中文字", "3 Stages · Currently Chinese Edition"),
    },
  ].forEach((item) => {
    const card = node("a", "g805-tool-card");
    card.href = item.href;
    append(
      card,
      node("span", "g805-tool-number", item.number),
      node("h2", "", item.title),
      node("p", "", item.text),
      node("small", "", item.meta),
      node("b", "", tr("进入 →", "Open →")),
    );
    grid.append(card);
  });
  root.append(grid);

  const route = node("section", "g805-route-strip");
  append(
    route,
    node("strong", "", tr("推荐学习路线", "Suggested Study Path")),
    node("p", "", tr(
      "先看四柱与十神，再学习正文解读和古籍依据，最后用单盘、双盘案例做独立复核。",
      "Start with Four Pillars & Ten Gods, explore classical citations, then compare single and two-chart readings.",
    )),
    node("a", "", tr("从第 1 课开始", "Start Lesson 1 (ZH)")),
  );
  route.querySelector("a").href = "/preview/g6c/academy/four-pillars-map";
  root.append(route);
}

function lessonCard(item) {
  const card = node("a", "g805-lesson-card");
  card.href = `/preview/g6c/academy/${encodeURIComponent(item.slug)}`;
  const state = G805.completed.has(item.slug);
  append(
    card,
    node("span", "g805-lesson-order", String(item.order).padStart(2, "0")),
    node("h3", "", item.title),
    node("p", "", item.summary),
    node("small", "", state ? "已标记读完" : "约 8 分钟"),
  );
  if (state) card.classList.add("is-complete");
  return card;
}

async function renderCatalog(root) {
  root.replaceChildren();
  intro(
    root,
    "实战课程",
    "从四柱事实走到独立复核",
    "24 节原创课程，每节包含目标、案例、术语、练习、答案、证据链接和安全边界。进度只保存在当前浏览器。",
  );
  const status = statusLine();
  status.textContent = "正在读取课程目录…";
  root.append(status);
  try {
    const catalog = await requestJson("/api/g8-05/courses");
    root.replaceChildren();
    intro(
      root,
      tr("实战课程", "Ziping Academy (Chinese Edition)"),
      tr("从四柱事实走到独立复核", "24 Original Four Pillars Lessons (Chinese)"),
      tr(
        "24 节原创课程，每节包含目标、案例、术语、练习、答案、证据链接和安全边界。进度只保存在当前浏览器。",
        "These 24 long-form study lessons are currently published in Simplified Chinese. All charting, 13-dimension reports, rhythm, and sync tools above are fully bilingual.",
      ),
    );
    const summary = node("div", "g805-academy-summary");
    append(
      summary,
      node("strong", "", `${catalog.lesson_count} 节`),
      node("span", "", `${catalog.total_cjk.toLocaleString("zh-CN")} 个原创中文字`),
      node("span", "", `已读完 ${G805.completed.size} 节`),
    );
    root.append(summary);

    catalog.stages.forEach((stage) => {
      const section = node("section", "g805-stage");
      const head = node("header", "g805-stage-head");
      append(
        head,
        node("span", "", `第 ${stage.stage} 阶`),
        node("h2", "", stage.title),
      );
      section.append(head);
      const grid = node("div", "g805-lesson-grid");
      stage.lessons.forEach((item) => grid.append(lessonCard(item)));
      section.append(grid);
      root.append(section);
    });
  } catch (error) {
    status.textContent = error.message;
    status.dataset.state = "error";
  }
}

function renderParagraphs(text) {
  const container = node("div", "g805-prose");
  String(text || "")
    .split(/\n{2,}/)
    .map((part) => part.trim())
    .filter(Boolean)
    .forEach((part) => {
      part.split("\n").filter(Boolean).forEach((line) => {
        container.append(node("p", "", line));
      });
    });
  return container;
}

async function renderLesson(root, slug) {
  root.replaceChildren();
  const status = statusLine();
  status.textContent = "正在读取课程正文…";
  root.append(status);
  try {
    const payload = await requestJson(
      `/api/g8-05/courses/${encodeURIComponent(slug)}`,
    );
    const lesson = payload.lesson;
    root.replaceChildren();
    crumbs(root, [
      { label: "工具与课程", href: "/preview/g6c/tools" },
      { label: "实战学院", href: "/preview/g6c/academy" },
      { label: lesson.title },
    ]);

    const layout = node("div", "g805-lesson-layout");
    const article = node("article", "g805-lesson");
    const head = node("header", "g805-lesson-head");
    append(
      head,
      node("span", "app-kicker", `第 ${lesson.stage} 阶 · 第 ${lesson.order} 课`),
      node("h1", "app-title", lesson.title),
      node("p", "app-lead", lesson.summary),
    );
    article.append(head);

    const objectives = node("section", "g805-lesson-block");
    objectives.append(node("h2", "", "学习目标"));
    const objectiveList = node("ul");
    lesson.objectives.forEach((value) => objectiveList.append(node("li", "", value)));
    objectives.append(objectiveList);
    article.append(objectives);

    const body = node("section", "g805-lesson-block");
    body.append(node("h2", "", "正文"));
    body.append(renderParagraphs(lesson.body));
    article.append(body);

    const example = node("section", "g805-lesson-block");
    example.append(node("h2", "", "本课案例"));
    const exampleCard = node("blockquote", "g805-example");
    exampleCard.append(node("p", "", lesson.example));
    example.append(exampleCard);
    article.append(example);

    const terms = node("section", "g805-lesson-block");
    terms.append(node("h2", "", "术语表"));
    const termGrid = node("dl", "g805-term-grid");
    Object.entries(lesson.terms || {}).forEach(([term, definition]) => {
      const item = node("div");
      append(item, node("dt", "", term), node("dd", "", definition));
      termGrid.append(item);
    });
    terms.append(termGrid);
    article.append(terms);

    const exercise = node("section", "g805-exercise");
    append(
      exercise,
      node("span", "", "练习"),
      node("p", "", lesson.exercise),
    );
    const answer = node("details");
    append(
      answer,
      node("summary", "", "查看参考答案与解释"),
      node("p", "", lesson.answer),
    );
    exercise.append(answer);
    article.append(exercise);

    const safety = node("aside", "g805-safety");
    append(
      safety,
      node("strong", "", "不要怎样误读"),
      node("p", "", lesson.safety),
    );
    article.append(safety);

    const references = node("section", "g805-lesson-block");
    references.append(node("h2", "", "证据与延伸阅读"));
    const links = node("div", "g805-reference-list");
    lesson.references.forEach((reference) => {
      const link = node("a", "", reference.label);
      link.href = reference.href;
      link.append(node("small", "", "回到报告核对"));
      links.append(link);
    });
    references.append(links);
    article.append(references);

    const complete = node(
      "button",
      "btn btn--primary g805-complete",
      G805.completed.has(slug) ? "已标记读完" : "标记本课读完",
    );
    complete.type = "button";
    complete.setAttribute(
      "aria-pressed",
      String(G805.completed.has(slug)),
    );
    complete.addEventListener("click", () => {
      if (G805.completed.has(slug)) G805.completed.delete(slug);
      else G805.completed.add(slug);
      saveProgress();
      const done = G805.completed.has(slug);
      complete.textContent = done ? "已标记读完" : "标记本课读完";
      complete.setAttribute("aria-pressed", String(done));
    });
    article.append(complete);

    const aside = node("aside", "g805-lesson-rail");
    aside.append(node("span", "", "课程导航"));
    [
      ["返回课程目录", "/preview/g6c/academy"],
      ["节气节律工具", "/preview/g6c/tools/rhythm"],
      ["双人同频工具", "/preview/g6c/tools/pair-sync"],
    ].forEach(([label, href]) => {
      const link = node("a", "", label);
      link.href = href;
      aside.append(link);
    });
    append(layout, article, aside);
    root.append(layout);
  } catch (error) {
    root.replaceChildren();
    intro(
      root,
      "实战课程",
      "课程读取失败",
      error.message,
    );
    const back = node("a", "btn btn--secondary", "返回课程目录");
    back.href = "/preview/g6c/academy";
    root.append(back);
  }
}

function closeMobileNav() {
  const nav = document.querySelector(".nav");
  if (!nav?.classList.contains("is-open")) return;
  nav.classList.remove("is-open");
  document.body.classList.remove("nav-locked");
  const toggle = nav.querySelector(".nav__toggle");
  if (toggle) {
    toggle.setAttribute("aria-expanded", "false");
    toggle.innerHTML =
      '<svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M2 5h14M2 13h14" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>';
  }
}

function renderCurrent() {
  const path = location.pathname.replace(/\/+$/, "");
  if (path === "/preview/g6c/tools/rhythm") {
    renderRhythm(pageRoot("tools"));
    return;
  }
  if (path === "/preview/g6c/tools/pair-sync") {
    renderPair(pageRoot("tools"));
    return;
  }
  if (path === "/preview/g6c/tools") {
    renderTools(pageRoot("tools"));
    return;
  }
  const lessonMatch = path.match(/^\/preview\/g6c\/academy\/([^/]+)$/);
  if (lessonMatch) {
    renderLesson(pageRoot("academy"), decodeURIComponent(lessonMatch[1]));
    return;
  }
  if (path === "/preview/g6c/academy") {
    renderCatalog(pageRoot("academy"));
  }
}

window.addEventListener("g805:render", renderCurrent);
window.addEventListener("ziping:langchange", renderCurrent);
document.addEventListener("click", (event) => {
  if (event.target.closest('a[href^="/preview/g6c/tools"], a[href^="/preview/g6c/academy"]')) {
    closeMobileNav();
  }
});

loadProgress();
queueMicrotask(renderCurrent);
