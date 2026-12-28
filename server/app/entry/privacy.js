(() => {
  const $ = selector => document.querySelector(selector);
  const lang = $("#language");
  const translations = new Map();
  function add(selector, text) {
    const el = $(selector);
    translations.set(el, [el.textContent, text]);
  }
  add(".privacy-brand", "Ziping · Four Pillars");
  add(".privacy-nav a", "Home");
  add(".privacy-btn--primary", "Start Your Chart");
  add(".privacy-kicker", "Your information and choices");
  add("h1", "Privacy & Disclaimer");
  add(".privacy-hero p", "Learn how to use your chart, what we retain and how you can delete your data.");
  add(".privacy-meta", "Updated December 15, 2026");
  add(".privacy-foot span", "Ziping · For cultural study and reflection · December 15, 2026");
  add(".privacy-foot a", "Return home");
  const contact = $(".privacy-card:last-of-type li span")?.textContent;
  const sections = [
    ["1. Cultural interpretation, not prediction",
      "These readings draw on classical Chinese texts and published rules. Use them for study, reflection and conversation. They cannot establish your fate or guarantee an outcome.",
      "Do not use a reading as a diagnosis, therapy, legal or financial advice, or as the basis for relationship or safety decisions. Seek qualified professional help for real risks.",
      "If you feel overwhelmed or in crisis, pause and reach out to someone you trust or a health professional. Call or text 988 in the US or Canada. Elsewhere use a local crisis line. In immediate danger call local emergency services or go to the nearest emergency department."],
    ["2. Using the site without an account",
      "No sign-in is required to read individual or paired charts, explore evidence or view chart diagrams.",
      "The server calculates your chart. Without sign-in, your birth date, time, city and calculation options stay in this browser session for navigation and display. Ending the session or clearing browser data removes them. They are not saved to cloud history by default."],
    ["3. Optional account and cloud history",
      "Creating an account is optional and requires your explicit consent.",
      "Our database stores your login identifier, birth inputs you choose to save, calculation settings, summaries and notes. Cloud history excludes full reports and full Q&A transcripts.",
      "We do not sell personal information or share birth details or history with unrelated third parties.",
      "In your account you can delete individual entries or clear all history. To remove your account, history and sessions permanently, re-enter your password and confirm deletion."],
    ["4. Your own model key",
      "The default Q&A uses local report evidence without sending information to external models.",
      "If you opt into an external model, we filter the request first. Only the question, selected dimensions, limited summaries and classical evidence are sent. Names, dates and times of birth, specific locations and contact details are excluded.",
      "The key stays in page memory for forwarding individual requests. It is not saved to server files, databases or logs. You can clear it at any time."],
    ["5. Sharing and access logs",
      "Creating a link produces a redacted copy without full birth details. Links expire after 24 hours and can be revoked earlier.",
      "Access logs retain redacted route templates and status codes, excluding share tokens, query values, birth details, passwords and model keys."],
    ["6. Requests and updates",
      contact ? "For deletion requests or feedback, contact " + contact : "Use the contact channel published on this site for deletion requests or feedback.",
      "Changes to this notice take effect when posted here with an updated date."]
  ];
  document.querySelectorAll(".privacy-card").forEach((card, i) => {
    card.querySelectorAll("h2,li").forEach((el, j) => {
      const original = Array.from(el.childNodes);
      translations.set(el, [original, [sections[i][j]]]);
    });
  });
  const originalTitle = document.title;
  function show(en) {
    document.documentElement.lang = en ? "en" : "zh-CN";
    document.title = en ? "Privacy & Disclaimer · Ziping" : originalTitle;
    $(".privacy-nav").setAttribute("aria-label", en ? "Navigation" : "快捷返回");
    for (const [el, pair] of translations) {
      const value = pair[Number(en)];
      if (Array.isArray(value)) el.replaceChildren(...value);
      else el.textContent = value;
    }
    lang.textContent = en ? "中文" : "EN";
    lang.onclick = () => {
      try { localStorage.setItem("ziping_lang", en ? "zh" : "en"); } catch {}
      show(!en);
    };
  }
  let saved;
  try { saved = localStorage.getItem("ziping_lang"); } catch {}
  show(saved ? saved === "en" : !navigator.language.startsWith("zh"));
})();
