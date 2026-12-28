// Bilingual ZH/EN auto-detection, manual toggle, and static/term translator for Ziping Mingpan.
(() => {
  const STORAGE_KEY = "ziping_lang";

  const STEMS_EN = {
    甲: "Jia Wood", 乙: "Yi Wood", 丙: "Bing Fire", 丁: "Ding Fire", 戊: "Wu Earth",
    己: "Ji Earth", 庚: "Geng Metal", 辛: "Xin Metal", 壬: "Ren Water", 癸: "Gui Water",
  };
  const BRANCHES_EN = {
    子: "Zi", 丑: "Chou", 寅: "Yin", 卯: "Mao", 辰: "Chen", 巳: "Si",
    午: "Wu", 未: "Wei", 申: "Shen", 酉: "You", 戌: "Xu", 亥: "Hai",
  };
  const TEN_GODS_EN = {
    比肩: "Peer", 劫财: "Rob Wealth", 食神: "Eating God", 伤官: "Hurting Officer",
    偏财: "Indirect Wealth", 正财: "Direct Wealth", 七杀: "Seven Killings",
    正官: "Direct Officer", 偏印: "Indirect Resource", 正印: "Direct Resource",
    日主: "Day Master",
  };
  const ELEMENTS_EN = { 木: "Wood", 火: "Fire", 土: "Earth", 金: "Metal", 水: "Water" };
  const PILLAR_POS_EN = { 年: "Year", 月: "Month", 日: "Day", 时: "Hour" };
  const JIE_EN = {
    立春: "Lichun", 惊蛰: "Jingzhe", 清明: "Qingming", 立夏: "Lixia",
    芒种: "Mangzhong", 小暑: "Xiaoshu", 立秋: "Liqiu", 白露: "Bailu",
    寒露: "Hanlu", 立冬: "Lidong", 大雪: "Daxue", 小寒: "Xiaohan",
  };

  const HOME_PREVIEW_EN = {
    overview: {
      label: "Life Overview",
      summary: "See what you instinctively protect — and what you are willing to adapt — when time, resources, and opinions are under pressure.",
    },
    personality: {
      label: "Personality & Patterns",
      summary: "Under pressure, standards can silently turn into pass-or-fail tests; spot the earliest tension signal before over-tightening.",
    },
    love: {
      label: "Love & Intimacy",
      summary: "Focus on steady expression of care, honest refusals, and repair after friction; one peak or argument never defines the pattern.",
    },
    career: {
      label: "Work & Career",
      summary: "Weigh deliverables, decision authority, and compounding skills; watch for roles that expand load without expanding authority.",
    },
    wealth: {
      label: "Money & Resources",
      summary: "Start from downside limits, time horizon, and exit paths; closeness never replaces clear budgets, contracts, and cash flow.",
    },
    health: {
      label: "Health & Vitality",
      summary: "Observes workload, sleep, and recovery rhythms only — never medical diagnosis; take persistent or urgent symptoms to clinicians.",
    },
    family: {
      label: "Family & Siblings",
      summary: "Split family duties into time, money, decision rights, and backup support so invisible labor does not fall on one person.",
    },
    children: {
      label: "Children & Caregiving",
      summary: "Separate real support from taking over; break responsibilities into learnable steps while protecting the caregiver's capacity.",
    },
    relocation: {
      label: "Relocation & Change",
      summary: "Before relocating, verify income, cost of living, healthcare, local support, and a workable fallback route.",
    },
    friends: {
      label: "Friends & Networks",
      summary: "Check confidentiality, room for disagreement, fact-checking, and respect for boundaries; step back from relationships that exploit privacy.",
    },
    home: {
      label: "Home & Environment",
      summary: "Turn recurring domestic friction into clear agreements on space, quiet hours, and upkeep; address safety first if control or threats appear.",
    },
    inner_life: {
      label: "Inner Life & Meaning",
      summary: "Separate facts, interpretations, and one small next step so real action replaces endless mental loops.",
    },
    parents: {
      label: "Parents & Authority",
      summary: "Confirm facts, authority boundaries, and consequences first; use calm repeatable limits instead of exhausting one-time arguments.",
    },
  };

  const DIM_SHORT_EN = {
    overview: "Overview", personality: "Personality", love: "Love", career: "Career",
    wealth: "Wealth", health: "Health", family: "Family", children: "Children",
    relocation: "Relocation", friends: "Friends", home: "Home", inner_life: "Inner Life",
    parents: "Parents",
  };

  function detectInitialLang() {
    try {
      const q = new URLSearchParams(location.search).get("lang");
      if (q && q.toLowerCase().startsWith("en")) {
        localStorage.setItem(STORAGE_KEY, "en");
        return "en";
      }
      if (q && q.toLowerCase().startsWith("zh")) {
        localStorage.setItem(STORAGE_KEY, "zh");
        return "zh";
      }
    } catch {}
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved === "en" || saved === "zh") return saved;
    } catch {}
    const langs = Array.isArray(navigator.languages) && navigator.languages.length
      ? navigator.languages
      : [navigator.language || "zh-CN"];
    const primary = String(langs[0] || "zh-CN").toLowerCase();
    return primary.startsWith("zh") ? "zh" : "en";
  }

  let currentLang = detectInitialLang();

  function setText(el, enText) {
    if (!el) return;
    if (el.dataset.zhText === undefined) el.dataset.zhText = el.textContent;
    el.textContent = currentLang === "en" ? enText : el.dataset.zhText;
  }

  function setHtml(el, enHtml) {
    if (!el) return;
    if (el.dataset.zhHtml === undefined) el.dataset.zhHtml = el.innerHTML;
    el.innerHTML = currentLang === "en" ? enHtml : el.dataset.zhHtml;
  }

  function setAttr(el, attr, enVal) {
    if (!el) return;
    const key = "zhAttr" + attr.replace(/[^a-zA-Z0-9]/g, "");
    if (el.dataset[key] === undefined) el.dataset[key] = el.getAttribute(attr) || "";
    el.setAttribute(attr, currentLang === "en" ? enVal : el.dataset[key]);
  }

  function applyStaticI18n() {
    const en = currentLang === "en";
    document.documentElement.lang = en ? "en" : "zh-CN";
    document.documentElement.dataset.lang = currentLang;
    document.title = en
      ? "Ziping Mingpan · 13-Dimension Four Pillars Chart & Classical Evidence"
      : "子平命盘 · 十三维综合报告与古籍证据";

    // Language button
    const langBtn = document.querySelector("#lang-toggle");
    if (langBtn) {
      langBtn.textContent = en ? "中文" : "EN";
      langBtn.setAttribute("aria-label", en ? "切换到简体中文" : "Switch to English");
      langBtn.setAttribute("title", en ? "切换到简体中文" : "Switch to English");
    }

    // Topbar
    const logo = document.querySelector(".nav__logo");
    if (logo) {
      setHtml(logo, '<span class="mark mark--initial" aria-hidden="true">子</span>Ziping Mingpan');
    }
    setText(document.querySelector(".skip-link"), "Skip to main content");
    setText(document.querySelector('.nav__link[data-route="home"]'), "Home");
    setText(document.querySelector('.nav__link[data-route="single"]'), "Single");
    setText(document.querySelector('.nav__link[data-route="pair"]'), "Pair");
    setText(document.querySelector('.nav__link[data-route="evidence"]'), "Evidence");
    setText(document.querySelector('.nav__link[data-route="tools"]'), "Tools");
    setText(document.querySelector('#tool-shortcuts a[href="/preview/g6c/tools/rhythm"]'), "Solar Term Rhythm");
    setText(document.querySelector('#tool-shortcuts a[href="/preview/g6c/tools/pair-sync"]'), "Two-Chart Sync");
    setText(document.querySelector('#tool-shortcuts a[href="/preview/g6c/academy"]'), "Ziping Academy (ZH)");
    const themeSpan = document.querySelector("#theme span");
    if (themeSpan) {
      const isPaper = document.documentElement.dataset.theme === "paper";
      themeSpan.textContent = en ? (isPaper ? "Ink" : "Paper") : (isPaper ? "深墨" : "宣纸");
    }
    setText(document.querySelector("#g801-open"), window.__G801_LOGGED_IN__ ? "Account" : "Sign In / History");
    setText(document.querySelector('.nav__actions a[data-route="form"]'), "Start Chart");

    // Home hero
    setText(document.querySelector(".home-hero__copy .app-kicker"), "Four Pillars · Classical Bazi");
    setHtml(document.querySelector(".home-hero__copy h1"), 'Ziping Mingpan<br><span class="home-h1__keep">13-Dimension</span> Chart');
    setText(document.querySelector(".home-thesis"), "A chart is not only about romance — it maps a whole way of living.");
    setText(document.querySelector(".home-lead"), "Calculate your Four Pillars from birth time to read career, relationships, and life rhythms. Every reading links back to chart facts and classical Chinese sources.");
    setText(document.querySelector('.home-actions a[data-route="form"]'), "Start Free Chart");
    setText(document.querySelector('.home-actions a[href="/preview/g6b/"]'), "Chart Fact Map (Chinese)");
    const factDds = document.querySelectorAll(".home-facts dd");
    setText(factDds[0], "Life Dimensions");
    setText(factDds[1], "Reading Sections (Chinese edition)");
    setText(factDds[2], "Rule References (Chinese edition)");
    setText(document.querySelector(".home-proof"), "Free Single & Two-Chart Reports · Cultural Study Only");

    // Home sample plate
    const topSpans = document.querySelectorAll(".home-preview__top > *");
    setText(topSpans[0], "Sample Chart");
    setText(topSpans[1], "Single · 13 Dims");
    setText(topSpans[2], "Source-Backed");
    setText(document.querySelector(".home-preview__seal"), "Bazi");
    const pillarDts = document.querySelectorAll(".home-pillars dt");
    ["Year", "Month", "Day", "Hour"].forEach((lbl, idx) => setText(pillarDts[idx], lbl));
    setText(document.querySelector(".home-preview__axis"), "Pillars · Elements · Ten Gods · Cycles");
    const headingEls = document.querySelectorAll(".home-preview__heading > *");
    setText(headingEls[0], "Current Dimension");
    setText(headingEls[2], "Verifiable");
    setText(document.querySelector("#home-preview-fact"), "Chart Basis · Pillars & Balance");
    setText(document.querySelector("#home-preview-rule"), "Rule Basis · Classical Texts");
    setText(document.querySelector("#home-preview-evidence"), "Original Text · Traceable");
    document.querySelectorAll("[data-preview-dim]").forEach((btn) => {
      const k = btn.dataset.previewDim;
      const num = btn.querySelector("span")?.textContent || "";
      setHtml(btn, `<span>${num}</span>${DIM_SHORT_EN[k] || k}`);
    });
    const activePreviewBtn = document.querySelector("[data-preview-dim].is-on");
    if (activePreviewBtn) {
      const k = activePreviewBtn.dataset.previewDim;
      const previewEn = HOME_PREVIEW_EN[k];
      if (previewEn) {
        setText(document.querySelector("#home-preview-label"), previewEn.label);
        setText(document.querySelector("#home-preview-summary"), previewEn.summary);
      }
    }

    // Home mode cards
    const modeCards = document.querySelectorAll(".home-modes article");
    if (modeCards.length >= 3) {
      setText(modeCards[0].querySelector("b"), "Single Chart");
      setText(modeCards[0].querySelector("p"), "Full 13-dimension reading with chart facts, Luck Cycles, and classical source references.");
      setText(modeCards[1].querySelector("b"), "Two-Chart Pair");
      setText(modeCards[1].querySelector("p"), "Preserves both charts' own mechanisms while mapping shared interaction, friction, actions, and boundaries.");
      setText(modeCards[2].querySelector("b"), "Classical Evidence");
      setText(modeCards[2].querySelector("p"), "Every reading traces back to chart fields, matched rules, and authentic classical Chinese quotations.");
    }

    // Birth form view
    setText(document.querySelector(".form-intro .app-kicker"), "Birth Information");
    setText(document.querySelector(".form-intro .app-title"), "Enter Birth Details");
    setText(document.querySelector(".form-intro .app-lead"), "Enter solar birth date, birth time, and birthplace to generate your Four Pillars report.");
    setText(document.querySelector(".privacy-note strong"), "Session-Only · Cultural Reference");
    setHtml(document.querySelector(".privacy-note span"), 'Inputs stay in your current browser session only and can be cleared anytime. For cultural study and self-reflection only — see <a class="g6c-footer__link" href="/preview/g6c/privacy">Privacy & Disclaimer</a>.');
    setText(document.querySelector('[data-mode="single"]'), "Single Chart");
    setText(document.querySelector('[data-mode="pair"]'), "Two-Chart Pair");
    const formH2s = document.querySelectorAll("#birth-form h2");
    setText(formH2s[0], "Your Birth Information");
    setText(formH2s[1], "Partner's Birth Information");
    setText(document.querySelector('label[for="a-date"]'), "Birth Date (Required)");
    setText(document.querySelector('label[for="a-time"]'), "Birth Time (Required)");
    setText(document.querySelector('label[for="a-city"]'), "Birthplace (Required)");
    setText(document.querySelector('label[for="a-timezone"]'), "Birth Timezone");
    setAttr(document.querySelector("#a-city-search"), "placeholder", "Search country or China city, e.g. Japan, United States West, Harbin");
    setText(document.querySelector("#a-city-hint"), "Includes 195 countries (multi-timezone nations grouped by zone) & all 389 China prefecture cities");
    setText(document.querySelector('label[for="b-date"]'), "Partner Birth Date (Required)");
    setText(document.querySelector('label[for="b-time"]'), "Partner Birth Time (Required)");
    setText(document.querySelector('label[for="b-city"]'), "Partner Birthplace (Required)");
    setText(document.querySelector('label[for="b-timezone"]'), "Partner Timezone");
    setAttr(document.querySelector("#b-city-search"), "placeholder", "Search country or city, e.g. France, Canada West, Chengdu");
    setText(document.querySelector("#b-city-hint"), "Includes 195 countries (multi-timezone nations grouped by zone) & all 389 China prefecture cities");
    const legends = document.querySelectorAll("#birth-form fieldset legend");
    setText(legends[0], "Gender");
    setText(legends[1], "Partner Gender");
    setText(document.querySelector('[data-gender="female"]'), "Female");
    setText(document.querySelector('[data-gender="male"]'), "Male");
    setText(document.querySelector('[data-partner-gender="male"]'), "Male");
    setText(document.querySelector('[data-partner-gender="female"]'), "Female");

    // Method panel
    setText(document.querySelector("#method-panel > summary > span"), "Calculation Settings");
    setText(document.querySelector("#method-summary"), "Default · True Solar Time");
    setText(document.querySelector(".method-panel__head p"), "Changing any setting switches to custom calculation; any pillar changes are shown at the top of the report.");
    setText(document.querySelector("[data-method-default]"), "Reset Default");
    const methodOptionLabels = [
      ["#m-time-basis", "Time Basis", { true_solar: "True Solar Time", solar_longitude: "Longitude Mean Solar", clock_time: "Local Clock Time" }],
      ["#m-dst", "Daylight Saving", { auto: "Historical Timezone", force_off: "Always Off", force_on: "Force On" }],
      ["#m-zi", "Midnight Day Split", { "00:00": "00:00 Midnight", "23:00": "23:00 Early Zi" }],
      ["#m-year", "Year Boundary", { lichun: "Exact Lichun Solar Term", lunar_new_year: "Lunar New Year" }],
      ["#m-month", "Month Boundary", { jieqi: "Exact Solar Terms", lunar_month: "Lunar Month" }],
      ["#m-luck-direction", "Luck Cycle Order", { traditional: "Traditional (Yin/Yang)", forward: "Always Forward", reverse: "Always Reverse" }],
      ["#m-luck-start", "Luck Start Age", { current_three_year: "Standard 3-Day Rule", exact_jie_minutes: "Exact Solar Term Minutes" }],
      ["#m-strength", "Strength Weighting", { current_ratio: "Full-Chart Ratio", month_command_weighted: "Month-Branch Weighted" }],
      ["#m-useful", "Useful Element Priority", { current: "Balanced Default", seasonal_adjust: "Seasonal Climate First", channeling: "Mediating Flow First" }],
    ];
    for (const [sel, labelEn, opts] of methodOptionLabels) {
      const selEl = document.querySelector(sel);
      if (!selEl) continue;
      const lblEl = selEl.parentElement;
      if (lblEl && lblEl.firstChild && lblEl.firstChild.nodeType === 3) {
        if (lblEl.dataset.zhLbl === undefined) lblEl.dataset.zhLbl = lblEl.firstChild.textContent;
        lblEl.firstChild.textContent = en ? labelEn : lblEl.dataset.zhLbl;
      }
      for (const opt of selEl.options) {
        if (opts[opt.value]) setText(opt, opts[opt.value]);
      }
    }
    setText(document.querySelector(".form-note"), "Birth date, birth time, and birthplace are all required so all four pillars (Year, Month, Day, Hour) are calculated accurately.");
    setText(document.querySelector('#birth-form button[type="submit"]'), "Generate Free Report");
    setText(document.querySelector("#fill-sample-birth"), "Use Example Details");

    // Report rail kickers & back links
    setText(document.querySelector('[data-view="single"] .report-rail .app-kicker'), "Single · 13 Dims");
    setText(document.querySelector('[data-view="single"] .rail-link'), "Edit Birth Info");
    setText(document.querySelector('[data-view="pair"] .report-rail .app-kicker'), "Pair · 13 Dims");
    setText(document.querySelector('[data-view="pair"] .rail-link'), "Edit Both Charts");
    setText(document.querySelector('[data-view="evidence"] .report-rail .app-kicker'), "Evidence");
    const evBack = document.querySelector("#evidence-back");
    if (evBack && evBack.dataset.route !== "form") setText(evBack, "Back to Report");

    // Follow-up AI Drawer
    setText(document.querySelector("#g7ai-panel .g7ai-head .app-kicker"), "In-Report Q&A");
    setText(document.querySelector("#g7ai-title"), "Follow-up Q&A");
    setText(document.querySelector("#g7ai-close"), "Close");
    setText(document.querySelector("#g8ai-local"), "Local Evidence Engine");
    setText(document.querySelector("#g8ai-byok"), "Bring Your Own Model");
    setText(document.querySelector(".g7ai-boundary summary"), "Grounded Evidence Q&A");
    setText(document.querySelector(".g7ai-boundary span"), "Uses local report evidence by default. In BYOK mode, inputs are scrubbed before sending: only your question, 1-3 matched dimensions, and limited claims/citations are sent — never names, birth dates, clock times, cities, or full reports.");
    setText(document.querySelector("#g8ai-privacy-confirm strong"), "First-Time BYOK Privacy Notice");
    const byokPs = document.querySelectorAll("#g8ai-privacy-confirm p");
    setText(byokPs[0], "Will send: your question, 1-3 matched dimensions, and limited claims/citations.");
    setText(byokPs[1], "Never sent: names, solar birth dates, birth times, cities, phone numbers, emails, IDs, or the full report.");
    setText(document.querySelector(".g8ai-consent span"), "I understand and agree to send only the minimal scrubbed scope to my selected official provider.");
    setText(document.querySelector("#g8ai-consent-confirm"), "Confirm & Continue");
    const provField = document.querySelector("#g8ai-provider")?.parentElement;
    if (provField && provField.firstChild?.nodeType === 3) {
      if (provField.dataset.zhLbl === undefined) provField.dataset.zhLbl = provField.firstChild.textContent;
      provField.firstChild.textContent = en ? "Provider" : provField.dataset.zhLbl;
    }
    const modelField = document.querySelector("#g8ai-model")?.parentElement;
    if (modelField && modelField.firstChild?.nodeType === 3) {
      if (modelField.dataset.zhLbl === undefined) modelField.dataset.zhLbl = modelField.firstChild.textContent;
      modelField.firstChild.textContent = en ? "Model" : modelField.dataset.zhLbl;
    }
    setAttr(document.querySelector("#g8ai-key"), "placeholder", "Session memory only — never saved");
    setText(document.querySelector(".g8ai-privacy span"), "Model usage is billed directly by your chosen provider; this tool charges nothing.");
    setText(document.querySelector("#g8ai-clear-key"), "Clear Key Now");
    const firstMsgSpan = document.querySelector("#g7ai-messages .g7ai-message--assistant span");
    const firstMsgP = document.querySelector("#g7ai-messages .g7ai-message--assistant p");
    if (firstMsgSpan && firstMsgSpan.closest("#g7ai-messages")?.children.length === 1) {
      setText(firstMsgSpan, "Report Assistant");
      setText(firstMsgP, 'Ask about facts, classical evidence, or practical steps in this 13-dimension report. Example: "What should I focus on in my career?"');
    }
    setText(document.querySelector('label[for="g7ai-question"]'), "Ask a Follow-up");
    setAttr(document.querySelector("#g7ai-question"), "placeholder", "Ask about your report");
    setText(document.querySelector("#g7ai-send"), "Send");
    setText(document.querySelector("#g7ai-regenerate"), "Regenerate");
    setText(document.querySelector("#g7ai-clear"), "Clear Session & Key");

    // Account panel
    setText(document.querySelector("#g801-account-panel .g801-head .app-kicker"), "Optional Account · Cloud History");
    setText(document.querySelector("#g801-title"), "Account & History");
    setText(document.querySelector("#g801-close"), "Close");
    setText(document.querySelector('[data-g801-tab="login"]'), "Sign In");
    setText(document.querySelector('[data-g801-tab="register"]'), "Register");
    setText(document.querySelector('#g801-login-form button[type="submit"]'), "Sign In");
    setText(document.querySelector("#g801-register-submit"), "Register & Sign In");
    setText(document.querySelector("#g801-logout"), "Sign Out Device");
    setText(document.querySelector("#g801-save-panel"), "Save Current Report");
    setText(document.querySelector("#g801-logout-all"), "Sign Out All Devices");

    // Reading dialog & footer
    setText(document.querySelector("#reading-title"), "Classical Evidence");
    setText(document.querySelector("#reading button"), "Close");
    const footerSpans = document.querySelectorAll(".g6c-footer .wrap > span");
    setText(footerSpans[0], "Ziping Mingpan · 13-Dimension Four Pillars Analysis (Cultural Study & Reflection)");
    setText(footerSpans[1], "Not medical, legal, financial, relationship, or safety advice. Unsigned inputs stay in this browser session only.");
    document.querySelectorAll(".g6c-footer__link").forEach(link => setText(link, "Privacy & Disclaimer"));
  }

  function placeLabel(value) {
    const raw = String(value || "").trim();
    if (!raw) return "";
    const data = window.__G6C_LOCATIONS__;
    if (data) {
      const pools = [
        ...(data.quick || []),
        ...(data.china || []).flatMap((g) => g.items || []),
        ...(data.world || []).flatMap((g) => g.items || []),
      ];
      const hit = pools.find((it) => it[0] === raw || it[1] === raw || it[0].toLowerCase() === raw.toLowerCase());
      if (hit) return currentLang === "en" ? (hit[4] || hit[1]) : hit[1];
    }
    return raw;
  }

  function tzLabel(tzValue) {
    const raw = String(tzValue || "").trim();
    const list = window.__G6C_LOCATIONS__?.timezones || [];
    const hit = list.find((t) => t[0] === raw);
    if (hit) return currentLang === "en" ? (hit[2] || hit[1]) : hit[1];
    return raw;
  }

  function pillarEn(text) {
    const s = String(text || "");
    if (!s) return "—";
    return [...s].map((ch) => STEMS_EN[ch] || BRANCHES_EN[ch] || ch).join(" ");
  }

  const api = {
    STORAGE_KEY,
    HOME_PREVIEW_EN,
    STEMS_EN,
    BRANCHES_EN,
    TEN_GODS_EN,
    ELEMENTS_EN,
    PILLAR_POS_EN,
    JIE_EN,
    getLang: () => currentLang,
    isEn: () => currentLang === "en",
    t: (zh, en) => (currentLang === "en" ? en : zh),
    stemEn: (ch) => STEMS_EN[ch] || ch,
    tenGodEn: (tg) => TEN_GODS_EN[tg] || tg,
    elementEn: (el) => ELEMENTS_EN[el] || el,
    pillarPosEn: (pos) => PILLAR_POS_EN[pos] || pos,
    jieEn: (name) => JIE_EN[name] || name,
    pillarEn,
    placeLabel,
    tzLabel,
    applyStaticI18n,
    setLang(lang, silent = false) {
      const next = String(lang || "").toLowerCase().startsWith("en") ? "en" : "zh";
      currentLang = next;
      const url = new URL(location.href);
      if (url.searchParams.has("lang")) {
        url.searchParams.set("lang", next);
        history.replaceState(history.state, "", url);
      }
      try { localStorage.setItem(STORAGE_KEY, next); } catch {}
      applyStaticI18n();
      if (!silent) {
        window.dispatchEvent(new CustomEvent("ziping:langchange", { detail: { lang: next } }));
      }
      return next;
    },
    toggleLang() {
      return api.setLang(currentLang === "en" ? "zh" : "en");
    },
  };

  window.__G6C_I18N__ = api;
})();
