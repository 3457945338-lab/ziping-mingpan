const language = document.querySelector('#language');
const labels = [...document.querySelectorAll('[data-en]')].map(el => [el, el.textContent]);
let lang;
try { lang = localStorage.getItem('ziping_lang'); } catch {}
if (!['en', 'zh'].includes(lang)) {
  lang = document.body.dataset.entry === 'gh-en'
    ? 'en'
    : (navigator.language.toLowerCase().startsWith('zh') ? 'zh' : 'en');
}

function display() {
  const en = lang === 'en';
  document.documentElement.lang = en ? 'en' : 'zh-CN';
  document.title = en ? 'Ziping · Four Pillars' : '子平命盘 · 四柱排盘与解读';
  language.textContent = en ? '中文' : 'English';
  labels.forEach(([el, zh]) => { el.textContent = en ? el.dataset.en : zh; });
  document.querySelectorAll('a[href^="/app/"]').forEach(a => {
    const url = new URL(a.href, location.origin);
    url.searchParams.set('lang', lang);
    a.href = url.pathname + url.search;
  });
}

language.onclick = () => {
  lang = lang === 'en' ? 'zh' : 'en';
  try { localStorage.setItem('ziping_lang', lang); } catch {}
  display();
};

const exampleBtn = document.querySelector('#example');
const exampleCard = document.querySelector('#example-card');
let focusTimer;
if (exampleBtn && exampleCard) {
  exampleBtn.onclick = () => {
    exampleCard.focus({ preventScroll: true });
    exampleCard.scrollIntoView({ behavior: 'smooth', block: 'center' });
    exampleCard.classList.add('is-focused');
    clearTimeout(focusTimer);
    focusTimer = setTimeout(() => exampleCard.classList.remove('is-focused'), 1200);
  };
}

display();

const install = document.querySelector('#install');
const add = document.querySelector('#add');
if (install && location.pathname.startsWith('/go/app')) install.open = true;
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js');
window.addEventListener('beforeinstallprompt', e => {
  e.preventDefault();
  if (!add) return;
  add.hidden = false;
  add.onclick = async () => {
    add.hidden = true;
    await e.prompt();
  };
});
