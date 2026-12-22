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
      "免登录、全免费 ¥0。传统命理结构阅读工具，不是科学预测、医疗、投资或法律建议。",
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
    { group: "常用快捷", items: catalog.quick || [] },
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
  const tokens = String(query || "").trim().toLowerCase().split(/\s+/).filter(Boolean);
  const compactQuery = tokens.join("").replace(/[（）()·\s]+/g, "");
  const frag = document.createDocumentFragment();
  const matched = [];
  const seen = new Set();

  catalog.groups.forEach((sec) => {
    const picked = [];
    sec.items.forEach(([val, label, tz, kw]) => {
      if (!tokens.length) {
        picked.push([val, label]);
        return;
      }
      const hay = `${sec.group} ${label} ${val} ${kw || ""}`.toLowerCase();
      const compactHay = hay.replace(/[（）()·\s]+/g, "");
      if (!(tokens.every((t) => hay.includes(t)) || (compactQuery && compactHay.includes(compactQuery)))) return;
      const key = `${label}|${tz}`;
      if (seen.has(key)) return;
      seen.add(key);
      const norm = label.toLowerCase().replace(/[（）()·\s]+/g, "");
      const score = norm === compactQuery || val.toLowerCase() === compactQuery
        ? 4 : norm.startsWith(compactQuery) ? 3 : norm.includes(compactQuery) ? 2 : 1;
      picked.push([val, label]);
      matched.push({ val, score });
    });
    if (picked.length) {
      const og = document.createElement("optgroup");
      og.label = sec.group;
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
  const grid = node("div", "g805-form-grid");
  const dateLabel = node("label", "g805-field", "出生日期（必填）");
  const date = node("input");
  date.type = "date";
  date.value = birth.d || "";
  date.id = `g805-${prefix}-date`;
  date.required = true;
  dateLabel.append(date);

  const timeLabel = node("label", "g805-field", "出生时间（必填）");
  const time = node("input");
  time.type = "time";
  time.value = birth.t || "";
  time.id = `g805-${prefix}-time`;
  time.required = true;
  timeLabel.append(time);

  const cityLabel = node("label", "g805-field", "出生地");
  const search = node("input", "city-search");
  search.type = "search";
  search.id = `g805-${prefix}-city-search`;
  search.placeholder = "搜国内地级市或国外国家，如：哈尔滨、日本、美国西部";
  search.autocomplete = "off";
  const city = node("select");
  city.id = `g805-${prefix}-city`;
  populateG805CityOptions(city, catalog, "", birth.c || "beijing");
  append(cityLabel, search, city);

  const zoneLabel = node("label", "g805-field", "出生时区");
  const zone = node("select");
  const tzList = catalog?.timezones?.length
    ? catalog.timezones
    : [
        ["Asia/Shanghai", "UTC+08:00 · 中国标准时"],
        ["Asia/Hong_Kong", "UTC+08:00 · 香港"],
        ["Asia/Taipei", "UTC+08:00 · 台北"],
        ["Asia/Tokyo", "UTC+09:00 · 日本（东京）"],
        ["America/New_York", "UTC-05:00 · 美国东部（纽约）"],
        ["America/Los_Angeles", "UTC-08:00 · 美国西部（洛杉矶）"],
        ["Europe/London", "UTC+00:00 · 英国（伦敦）"],
        ["Australia/Sydney", "UTC+10:00 · 澳大利亚东部（悉尼）"],
      ];
  tzList.forEach(([key, label]) => {
    const option = node("option", "", label);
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
    ["年柱", pillars.year],
    ["月柱", pillars.month],
    ["日柱", pillars.day],
    ["时柱", pillars.hour || "时辰未提供"],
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
      `${citation.label} · ${citation.kind === "claim" ? "结论" : "证据"}`,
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
  return `${days} 天 ${hours} 小时 ${minutes} 分 ${rest} 秒`;
}

function renderRhythmResult(root, result) {
  const section = node("section", "g805-result");
  section.id = "g805-rhythm-result";
  const head = node("header", "g805-result-head");
  append(
    head,
    node("span", "app-kicker", "真实四柱与精确节令"),
    node("h2", "", "当前节律速查"),
    node("p", "", `查询时刻：${result.query_at.replace("T", " ")} · ${result.timezone.replaceAll("_", " ")}`),
  );
  section.append(head, factGrid(result.pillars));

  const structure = node("div", "g805-structure-strip");
  append(
    structure,
    node(
      "span",
      "",
      `五行：${Object.entries(result.elements).map(([key, value]) => `${key}${value}`).join(" · ")}`,
    ),
    node(
      "span",
      "",
      `十神：年 ${result.ten_gods.year || "未提供"} · 月 ${result.ten_gods.month || "未提供"} · 时 ${result.ten_gods.hour || "未提供"}`,
    ),
  );
  section.append(structure);

  const term = node("article", "g805-term-card");
  append(
    term,
    node("span", "", "下一节令"),
    node("strong", "", result.next_term.name),
    node("b", "", result.next_term.at.replace("T", " ")),
    node("p", "", `还有 ${formatRemaining(result.next_term.remaining_seconds)}`),
  );
  section.append(term);

  const luck = node("div", "g805-luck");
  [
    ["当前大运", result.current_luck.dayun || "尚未进入大运"],
    ["流年", result.current_luck.liunian || "未提供"],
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
    node("h3", "", "回到当前报告核对"),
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
    "节律速查 · 工具",
    "节气节律速查",
    "用真实四柱、精确节令、大运和流年，回答此刻该观察什么。不给吉凶分数，不保证事件。",
  );
  crumbs(root, [
    { label: "工具与课程", href: "/preview/g6c/tools" },
    { label: "节气节律" },
  ]);

  const birth = currentBirth();
  const form = node("form", "g805-card g805-form");
  form.id = "g805-rhythm-form";
  const formHead = node("header");
  append(
    formHead,
    node("h2", "", "查询当前命盘"),
    node("p", "", "请完整填写出生日期、出生时间与出生地点；若当前会话已排过真实单盘会自动带入。"),
  );
  form.append(formHead, birthFields(birth, "rhythm"));

  const atLabel = node("label", "g805-field g805-field--wide", "查询时间");
  const at = node("input");
  at.type = "datetime-local";
  at.id = "g805-rhythm-at";
  at.value = localInputNow();
  at.required = true;
  atLabel.append(at);

  const submit = node("button", "btn btn--primary", "计算节律");
  submit.type = "submit";
  const actions = node("div", "g805-actions");
  actions.append(submit);
  const status = statusLine();
  append(form, atLabel, actions, status);
  root.append(form);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (G805.busy) return;
    const inputBirth = readBirth("rhythm", birth.gender);
    if (!inputBirth.d) {
      setStatus(status, "请填写出生日期（公历年月日）。", true);
      byId("g805-rhythm-date").focus();
      return;
    }
    if (!inputBirth.t) {
      setStatus(status, "请填写出生时间（八字须年、月、日、时四柱齐全）。", true);
      byId("g805-rhythm-time").focus();
      return;
    }
    setStatus(status, "正在用精确节令重新计算…");
    setBusy(submit, true, "计算中…");
    try {
      const result = await requestJson("/api/g8-05/rhythm", {
        method: "POST",
        body: {
          birth: inputBirth,
          method: methodFor(inputBirth),
          at: zonedLocalToIso(at.value, inputBirth.timezone),
        },
      });
      const old = byId("g805-rhythm-result");
      if (old) old.remove();
      renderRhythmResult(root, result);
      setStatus(status, "已按精确节令计算。");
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
  const section = node("section", "g805-result");
  section.id = "g805-pair-result";
  const head = node("header", "g805-result-head");
  append(
    head,
    node("span", "app-kicker", "结构事实 · 不做关系判决"),
    node("h2", "", "双方命盘同频卡"),
    node("p", "", "同频只表示结构相似、互补或摩擦，不代表关系结果。"),
  );
  section.append(head);

  const columns = node("div", "g805-pair-columns");
  [
    ["A", result.pillars.a, result.day_master.a],
    ["B", result.pillars.b, result.day_master.b],
  ].forEach(([label, pillars, dayMaster]) => {
    const card = node("article", "g805-person-card");
    append(
      card,
      node("span", "", `${label} 方`),
      node("strong", "", `日主 ${dayMaster || "未提供"}`),
      node(
        "p",
        "",
        [
          pillars["年"],
          pillars["月"],
          pillars["日"],
          pillars["时"] || "时柱未提供",
        ].join(" · "),
      ),
      node(
        "small",
        "",
        `五行：${Object.entries(result.elements[label.toLowerCase()]).map(([key, value]) => `${key}${value}`).join(" · ")}`,
      ),
      node(
        "small",
        "",
        `十神：年 ${result.ten_gods[label.toLowerCase()]["年"] || "未提供"} · 月 ${result.ten_gods[label.toLowerCase()]["月"] || "未提供"} · 时 ${result.ten_gods[label.toLowerCase()]["时"] || "未提供"}`,
      ),
    );
    columns.append(card);
  });
  section.append(columns);

  const patterns = node("div", "g805-pattern-grid");
  append(
    patterns,
    patternList("相似", result.shared_patterns, "is-shared"),
    patternList("互补", result.complementary_patterns, "is-complementary"),
    patternList("摩擦条件", result.friction_patterns, "is-friction"),
    patternList("可执行沟通动作", result.communication_actions, "is-action"),
  );
  section.append(patterns);

  const facts = node("section", "g805-facts");
  facts.append(node("h3", "", "可回查的命盘事实"));
  const factGridNode = node("div", "g805-fact-grid");
  ["A", "B"].forEach((label) => {
    const item = node("article");
    const fact = result.facts[label.toLowerCase()] || {};
    const strengthLabel = {
      strong: "偏旺",
      weak: "偏弱",
      balanced: "中和",
    }[fact.strength] || "未提供";
    append(
      item,
      node("strong", "", `${label} 方`),
      node("p", "", `日柱：${fact.day_pillar || "未提供"}`),
      node("p", "", `结构强弱：${strengthLabel}`),
      node(
        "p",
        "",
        `三刑：${fact.three_punishment ? "出现条件" : "未出现"}`,
      ),
    );
    factGridNode.append(item);
  });
  facts.append(factGridNode);
  section.append(facts);

  const evidence = node("section", "g805-evidence");
  append(
    evidence,
    node("h3", "", "双方报告证据"),
    renderCitationList(result.citations, "pair"),
  );
  section.append(evidence);

  const actions = node("div", "g805-actions");
  const full = node("button", "btn btn--primary", "打开完整双盘 13 维报告");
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
    setStatus(status, "正在生成完整双盘报告…");
    setBusy(full, true, "生成中…");
    try {
      const a = { ...result.restore_payload.a.birth, method: result.restore_payload.a.method };
      const b = { ...result.restore_payload.b.birth, method: result.restore_payload.b.method };
      const report = await requestJson("/api/pair13", {
        method: "POST",
        body: { a, b, method: a.method, lang: "zh" },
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
    "同频对照 · 工具",
    "双人干支同频速查",
    "只解释相处差异，不给关系打分",
  );
  crumbs(root, [
    { label: "工具与课程", href: "/preview/g6c/tools" },
    { label: "双人同频" },
  ]);

  const current = currentPair();
  const form = node("form", "g805-card g805-form g805-form--pair");
  form.id = "g805-pair-form";
  const head = node("header");
  append(
    head,
    node("h2", "", "双方出生信息"),
    node("p", "", "请完整填写双方出生日期、出生时间与出生地点；若当前会话已排过真实双盘会自动带入。"),
  );
  form.append(head);
  ["a", "b"].forEach((prefix) => {
    const fieldset = node("fieldset", "g805-person-fields");
    fieldset.append(node("legend", "", `${prefix.toUpperCase()} 方`));
    fieldset.append(
      birthFields(current[prefix], `pair-${prefix}`),
    );
    form.append(fieldset);
  });
  const submit = node("button", "btn btn--primary", "查看同频事实");
  submit.type = "submit";
  const actions = node("div", "g805-actions");
  actions.append(submit);
  const status = statusLine();
  status.id = "g805-pair-status";
  append(form, actions, status);
  root.append(form);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (G805.busy) return;
    const a = readBirth("pair-a", "female");
    const b = readBirth("pair-b", "male");
    if (!a.d || !a.t) {
      setStatus(status, "请完整填写 A 方的出生日期与出生时间（八字须四柱齐全）。", true);
      byId(!a.d ? "g805-pair-a-date" : "g805-pair-a-time").focus();
      return;
    }
    if (!b.d || !b.t) {
      setStatus(status, "请完整填写 B 方的出生日期与出生时间（八字须四柱齐全）。", true);
      byId(!b.d ? "g805-pair-b-date" : "g805-pair-b-time").focus();
      return;
    }
    setStatus(status, "正在核对双方四柱与报告证据…");
    setBusy(submit, true, "核对中…");
    try {
      const result = await requestJson("/api/g8-05/pair-sync", {
        method: "POST",
        body: {
          a: { birth: a, method: methodFor(a, "a") },
          b: { birth: b, method: methodFor(b, "b") },
        },
      });
      byId("g805-pair-result")?.remove();
      renderPairResult(root, result);
      setStatus(status, "已生成事实型同频卡。");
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
    "免费工具与课程",
    "把命盘事实用在日常阅读里",
    "三项免费工具共用同一套真实排盘、十三维报告和证据链。没有登录墙、次数墙或付费解锁。",
  );

  const grid = node("div", "g805-tool-grid");
  [
    {
      href: "/preview/g6c/tools/rhythm",
      number: "01",
      title: "节气节律速查",
      text: "查看此刻四柱、当前大运、流年与下一节令，回到报告核对观察线索。",
      meta: "精确节令 · 不输出吉凶分数",
    },
    {
      href: "/preview/g6c/tools/pair-sync",
      number: "02",
      title: "双人干支同频",
      text: "并排查看双方日主、四柱、相似、互补与摩擦条件，再进入完整双盘报告。",
      meta: "事实对照 · 不做关系判决",
    },
    {
      href: "/preview/g6c/academy",
      number: "03",
      title: "子平实战学院",
      text: "24 节原创课程，从看懂四柱、读懂报告到证据审计，每节都有练习和答案。",
      meta: "三阶段 · 14,000+ 原创中文字",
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
      node("b", "", "进入 →"),
    );
    grid.append(card);
  });
  root.append(grid);

  const route = node("section", "g805-route-strip");
  append(
    route,
    node("strong", "", "推荐学习路线"),
    node("p", "", "先看四柱与十神，再学习正文解读和古籍依据，最后用单盘、双盘案例做独立复核。"),
    node("a", "", "从第 1 课开始"),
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
      "实战课程",
      "从四柱事实走到独立复核",
      "24 节原创课程，每节包含目标、案例、术语、练习、答案、证据链接和安全边界。进度只保存在当前浏览器。",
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
document.addEventListener("click", (event) => {
  if (event.target.closest('a[href^="/preview/g6c/tools"], a[href^="/preview/g6c/academy"]')) {
    closeMobileNav();
  }
});

loadProgress();
queueMicrotask(renderCurrent);
