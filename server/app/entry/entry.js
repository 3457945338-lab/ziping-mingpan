const install = document.querySelector('#install'), add = document.querySelector('#add');
if(location.pathname.startsWith('/app')) install.open=true;
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js');
window.addEventListener('beforeinstallprompt', e=>{
 e.preventDefault(); add.hidden=false;
 add.onclick=async()=>{add.hidden=true;await e.prompt();};
});

(() => {
  const KEY = 'ziping_lang';
  const chMap = { '网站直达': 'Direct Web', '主屏入口': 'Home Screen', '图文卡片': 'Card Entry', '线下海报': 'Poster Entry' };
  function detect() {
    try {
      const q = new URLSearchParams(location.search).get('lang');
      if (q && q.toLowerCase().startsWith('en')) { localStorage.setItem(KEY, 'en'); return 'en'; }
      if (q && q.toLowerCase().startsWith('zh')) { localStorage.setItem(KEY, 'zh'); return 'zh'; }
    } catch {}
    try {
      const s = localStorage.getItem(KEY);
      if (s === 'en' || s === 'zh') return s;
    } catch {}
    const langs = (navigator.languages && navigator.languages.length) ? navigator.languages : [navigator.language || 'zh-CN'];
    return String(langs[0] || 'zh-CN').toLowerCase().startsWith('zh') ? 'zh' : 'en';
  }
  const origChannel = document.getElementById('channel')?.textContent || '';
  let lang = detect();
  function apply() {
    const en = lang === 'en';
    document.documentElement.lang = en ? 'en' : 'zh-CN';
    document.title = en ? 'Ziping Mingpan · Read From the Four Pillars' : '子平命盘 · 从四柱读起';
    const set = (id, zh, e) => { const el = document.getElementById(id); if (el) el.textContent = en ? e : zh; };
    set('brand', '子平命盘', 'Ziping Mingpan');
    set('channel', origChannel, chMap[origChannel] || 'Direct Web');
    set('entry-lang', 'EN', '中文');
    set('hero-title', '看懂八字，先找日主', 'Read Bazi Starting From Your Day Master');
    set('hero-lead', '先看一张示例盘，了解日主；正式排盘需填写出生日期、时间和地点。', 'Start with a teaching example to spot the Day Master; real charts require your birth date, time, and birthplace.');
    const pls = document.querySelectorAll('.pl');
    ['Year', 'Month', 'Day', 'Hour'].forEach((e, i) => {
      if (pls[i]) { pls[i].style.fontStyle = 'normal'; pls[i].textContent = en ? e : ['年柱', '月柱', '日柱', '时柱'][i]; }
    });
    const note = document.getElementById('sample-note');
    if (note) {
      note.innerHTML = en
        ? 'The Day Pillar is Jia-Shen (甲申). The Heavenly Stem <strong>甲 (Jia Wood)</strong> is the Day Master. The Month Stem 乙 (Yi Wood) shares Wood with opposite polarity — known as Rob Wealth (劫财).'
        : '日柱是甲申。上面的天干 <strong>甲</strong> 就是日主。月干乙与甲同属木，阴阳不同，称为劫财。';
    }
    set('cta-app', '进入新版', 'Open App');
    set('cta-form', '开始排盘', 'Start Free Chart');
    set('install-sum', '如何添加到手机主屏？', 'How to add to your phone home screen?');
    set('install-body', 'iPhone 请用 Safari 打开，轻点分享，再选“添加到主屏幕”。安卓请在浏览器菜单中选择“安装应用”或“添加到主屏幕”。如果没有该选项，可收藏网页继续使用。排盘需要连接服务。', 'On iPhone, open in Safari, tap Share, then "Add to Home Screen". On Android, open the browser menu and select "Install app" or "Add to Home screen".');
    set('add', '添加到主屏', 'Add to Home Screen');
    set('f-privacy', '隐私说明', 'Privacy');
    set('f-legacy', '旧版演示', 'Legacy Preview');
    set('f-gh', 'GitHub 开源', 'Open Source on GitHub');
    set('f-note', '传统文化学习参考', 'Cultural Study Reference Only');
  }
  document.getElementById('entry-lang')?.addEventListener('click', () => {
    lang = lang === 'en' ? 'zh' : 'en';
    try { localStorage.setItem(KEY, lang); } catch {}
    apply();
  });
  apply();
})();
