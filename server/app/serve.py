# -*- coding: utf-8 -*-
"""本地小服务：托管 H5 + 暴露 /analyze 调引擎。
用法：python serve.py [端口]  # 默认 8000，然后浏览器开 http://127.0.0.1:8000
"""
import html
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import sys
import threading
import time
import http.client
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

sys.path.insert(0, str(Path(__file__).parent))            # 服务器上 skill.py 与 serve.py 同目录
sys.path.append(str(Path(__file__).parent.parent / "S4"))  # 本地开发：../S4
import skill  # noqa: E402
import chart_method  # noqa: E402
import report13  # noqa: E402
import pair13  # noqa: E402
import chart_facts  # noqa: E402
import g7ai  # noqa: E402
import g7ai_guard  # noqa: E402
import g8_03_adapter  # noqa: E402
import g8_03_contracts  # noqa: E402
import g8_01_auth  # noqa: E402
import g8_01_service  # noqa: E402
import g8_01_store  # noqa: E402
import g8_05_academy  # noqa: E402
import g8_05_contracts  # noqa: E402
import g8_05_pair_tool  # noqa: E402
import g8_05_rhythm  # noqa: E402
import g8_04_corpus_adapter  # noqa: E402
import deepseek_provider  # noqa: E402
import report_export  # noqa: E402

HTML = Path(__file__).parent / "index.html"
G6A_PREVIEW = HTML.parent / "preview-g6a"
G6B_PREVIEW = HTML.parent / "preview-g6b"
G6C_PREVIEW = HTML.parent / "preview-g6c"
ACCESS_LOG = Path(os.environ.get("CODEX_ACCESS_LOG", "/home/ubuntu/app/access.log"))
if not ACCESS_LOG.parent.exists():
    ACCESS_LOG = Path(__file__).parent / "access.log"
PUBLIC_BASE_URL = os.environ.get("RELVIEW_PUBLIC_BASE_URL", "https://twocharts.app").rstrip("/")
PUBLIC_INDEXING = os.environ.get("RELVIEW_PUBLIC_INDEXING", "1").strip().lower() in ("1", "true", "yes")
TRUST_PROXY_HEADERS = os.environ.get("TRUST_PROXY_HEADERS", "0") == "1"
DEFAULT_TRUSTED_PROXY_IPS = "127.0.0.1,::1"
TRUSTED_PROXY_IPS = frozenset(
    item.strip()
    for item in os.environ.get("TRUSTED_PROXY_IPS", DEFAULT_TRUSTED_PROXY_IPS).split(",")
    if item.strip()
)
_WEAK_HASH_KEY_MARKERS = (
    "changeme",
    "replace",
    "example",
    "default",
    "test-key",
    "123456",
)
_DEFAULT_HTML_CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "font-src 'self' data:; connect-src 'self'; object-src 'none'; "
    "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)
_PRIVACY_UPDATED_DATE = "2026-12-15"
_PRIVACY_DEFAULT_CONTACT = (
    "如需行使删除权或反馈问题，请通过本站公示的运营联系渠道与我们联系。"
)
_PRIVACY_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<link rel="icon" href="/icon192.png">
<title>隐私与免责声明 · 子平命盘</title>
<style>
:root {
  --bg: #f6f2ea;
  --surface: #fbf9f4;
  --ink: #1b2420;
  --muted: #58635d;
  --accent: #a63426;
  --line: rgba(27, 36, 32, 0.14);
  --serif: "Songti SC", "STSong", "Noto Serif CJK SC", "Source Han Serif SC", "SimSun", Georgia, serif;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font: 400 15px/1.75 -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
}
.privacy-wrap {
  max-width: 820px;
  margin: 0 auto;
  padding: 28px 18px 56px;
}
.privacy-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 18px;
  border-bottom: 1px solid var(--line);
}
.privacy-brand {
  color: var(--ink);
  font-size: 16px;
  font-weight: 600;
  text-decoration: none;
}
.privacy-nav {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.privacy-btn {
  display: inline-flex;
  align-items: center;
  min-height: 40px;
  padding: 6px 14px;
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--ink);
  font-size: 13px;
  text-decoration: none;
}
.privacy-btn--primary {
  border-color: var(--ink);
  background: var(--ink);
  color: var(--bg);
}
.privacy-hero h1, .privacy-card h2, .privacy-brand {
  font-family: var(--serif);
}
.privacy-btn, .privacy-card {
  border-radius: 2px;
}
.privacy-hero {
  margin-top: 24px;
}
.privacy-kicker {
  display: inline-block;
  color: var(--accent);
  font-size: 12px;
  letter-spacing: 0.08em;
}
.privacy-hero h1 {
  margin: 8px 0 10px;
  font-size: clamp(26px, 5vw, 36px);
  line-height: 1.25;
  font-weight: 500;
}
.privacy-hero p {
  margin: 0;
  color: var(--muted);
}
.privacy-meta {
  margin-top: 8px !important;
  font-size: 13px;
}
.privacy-card {
  margin-top: 18px;
  padding: 20px 22px;
  border: 1px solid var(--line);
  background: var(--surface);
}
.privacy-card h2 {
  margin: 0 0 10px;
  font-size: 18px;
  font-weight: 600;
}
.privacy-card ul {
  margin: 0;
  padding-left: 20px;
}
.privacy-card li + li {
  margin-top: 8px;
}
.privacy-alert {
  border-left: 3px solid var(--accent);
}
.privacy-foot {
  margin-top: 28px;
  padding-top: 16px;
  border-top: 1px solid var(--line);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  color: var(--muted);
  font-size: 13px;
}
.privacy-foot a {
  color: var(--accent);
}
</style>
</head>
<body>
<main class="privacy-wrap">
  <header class="privacy-top">
    <a class="privacy-brand" href="/preview/g6c/">子平命盘 · 十三维综合报告</a>
    <nav class="privacy-nav" aria-label="快捷返回">
      <a class="privacy-btn" href="/preview/g6c/">返回首页</a>
      <a class="privacy-btn privacy-btn--primary" href="/preview/g6c/form">开始免费排盘</a>
    </nav>
  </header>

  <section class="privacy-hero">
    <span class="privacy-kicker">使用边界与数据说明</span>
    <h1>隐私与免责声明</h1>
    <p>本页用直白语言说明本产品的文化参考边界、数据留存范围与你可以随时行使的删除权利。</p>
    <p class="privacy-meta">更新日期：2026-12-15</p>
  </section>

  <section class="privacy-card privacy-alert">
    <h2>一、文化参考与非决定论免责声明</h2>
    <ul>
      <li>本产品依据传统子平典籍与公开整理规则生成结构化分析，仅供传统文化研究、自我反思与日常沟通参考，不代表必然命运或确定结果。</li>
      <li>本产品提供的任何内容均<strong>不是</strong>医疗诊断、心理治疗、法律意见、财务投资建议、婚恋决定或人身安全决策依据。涉及真实健康、法律、资金或安全风险时，请以具备资质的专业机构与人员意见为准。</li>
      <li>如果你当前正处于强烈情绪痛苦、绝望或危机状态，请立刻暂停使用命理工具，尽快联系身边可信赖的亲友、前往医院就诊，或拨打心理援助与紧急救助电话（如 12356、110、120）。</li>
    </ul>
  </section>

  <section class="privacy-card">
    <h2>二、未登录使用与当次会话边界</h2>
    <ul>
      <li>无需注册或登录即可完整使用单盘、双盘、证据回查与命盘事实图。</li>
      <li>未登录状态下，你填写的出生日期、时间、城市与排盘口径仅保存在当前浏览器的当次会话中，用于页面切换与报告展示；关闭会话或清空浏览器数据后即随之清除，不会默认写入云端数据库。</li>
    </ul>
  </section>

  <section class="privacy-card">
    <h2>三、可选账号与云端历史保存范围</h2>
    <ul>
      <li>账号功能完全可选，仅在你主动勾选同意隐私说明并完成注册后启用。</li>
      <li>云端历史仅保存在本站自有数据库中，范围限于登录标识、你主动保存的出生参数、排盘口径、报告摘要与备注；不保存完整报告长文，也不保存连续追问对话全文。</li>
      <li>我们不出售你的个人信息，也不向无关第三方共享你的出生信息或历史记录。</li>
      <li>你可以在账号面板中随时删除单条历史、一键清空全部云端记录，或通过密码复验与二次确认彻底注销账号，物理清除账号、全部历史与登录会话。</li>
    </ul>
  </section>

  <section class="privacy-card">
    <h2>四、用户自带模型密钥边界</h2>
    <ul>
      <li>默认问答通道使用本地报告证据引擎，不向外部模型发送你的信息。</li>
      <li>若你主动启用用户自带模型通道，请求发出前会强制脱敏，只发送当前问题、命中的少数维度与有限摘要和古籍依据，不发送姓名、公历生日、出生时钟、具体地名或联系方式。</li>
      <li>你填写的自带模型密钥仅暂存在当前页面会话中，仅用于单次请求转发；服务端不落盘保存、不写入数据库、不记录到日志中，你可随时一键清空。</li>
    </ul>
  </section>

  <section class="privacy-card">
    <h2>五、脱敏分享链接与访问日志保护</h2>
    <ul>
      <li>你主动生成的分享链接采用脱敏副本，隐藏完整出生信息，24 小时后自动失效，并支持随时主动撤销。</li>
      <li>服务端访问日志仅记录脱敏后的路径模板与状态码，不记录分享口令、查询参数、出生信息、密码或模型密钥。</li>
    </ul>
  </section>

  <section class="privacy-card">
    <h2>六、隐私权利受理与问题反馈</h2>
    <ul>
      <li>如需行使删除权或反馈问题，请通过本站公示的运营联系渠道与我们联系。</li>
      <li>本声明如因功能调整或合规要求更新，将在本页同步标注最新更新日期并即时生效。</li>
    </ul>
  </section>

  <footer class="privacy-foot">
    <span>子平命盘 · 传统文化研究与自我反思参考 · 更新日期：2026-12-15</span>
    <a href="/preview/g6c/">返回子平命盘首页</a>
  </footer>
</main>
</body>
</html>
"""


def _render_privacy_html():
    raw_contact = os.environ.get("ZIPING_CONTACT_EMAIL", "").strip()
    if not raw_contact:
        return _PRIVACY_HTML
    escaped_contact = html.escape(raw_contact, quote=True)
    contact_line = (
        "如需行使删除权或反馈问题，请发送邮件至 "
        f"<span>{escaped_contact}</span> 与我们联系。"
    )
    return _PRIVACY_HTML.replace(_PRIVACY_DEFAULT_CONTACT, contact_line, 1)


def _ziping_env():
    return os.environ.get("ZIPING_ENV", "development").strip().lower() or "development"


def _is_production():
    return _ziping_env() == "production"


def _force_secure_cookie():
    return os.environ.get("ZIPING_FORCE_SECURE_COOKIE", "0").strip() == "1"


def _local_bridge_enabled():
    if not _is_production():
        return True
    return os.environ.get("ENABLE_LOCAL_BRIDGE", "0").strip() == "1"


def _trust_proxy_headers_enabled():
    raw = os.environ.get("TRUST_PROXY_HEADERS")
    if raw is not None:
        return raw.strip() == "1"
    return bool(TRUST_PROXY_HEADERS)


def _normalize_ip(raw):
    text = str(raw or "").strip()
    if not text:
        return ""
    if text.startswith("[") and "]" in text:
        text = text[1:text.index("]")]
    elif text.count(":") == 1 and "." in text:
        text = text.split(":", 1)[0].strip()
    try:
        addr = ipaddress.ip_address(text)
    except ValueError:
        return ""
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        return str(addr.ipv4_mapped)
    return str(addr)


def _trusted_proxy_ips():
    raw = os.environ.get("TRUSTED_PROXY_IPS")
    items = (
        TRUSTED_PROXY_IPS
        if raw is None
        else [item.strip() for item in raw.split(",") if item.strip()]
    )
    resolved = set()
    for item in items:
        normalized = _normalize_ip(item)
        if normalized:
            resolved.add(normalized)
    return frozenset(resolved)


def validate_production_config():
    """Fail-Fast startup guard when ZIPING_ENV=production."""
    if not _is_production():
        return
    key = os.environ.get("G8_01_HASH_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "生产环境启动被拒绝：缺少必需的环境变量 G8_01_HASH_KEY。"
        )
    if len(key.encode("utf-8")) < 32:
        raise RuntimeError(
            "生产环境启动被拒绝：G8_01_HASH_KEY 长度不足 32 字节。"
        )
    lowered = key.lower()
    for marker in _WEAK_HASH_KEY_MARKERS:
        if marker in lowered:
            raise RuntimeError(
                "生产环境启动被拒绝：G8_01_HASH_KEY 疑似弱占位密钥，请生成随机强密钥。"
            )

# —— 英文站页面（2026-10-19 出口版）：静态页表 ——
EN_PAGES = {
    "/en": "en.html", "/en.html": "en.html",
    "/en/sample": "sample.html", "/en/sample.html": "sample.html",
    "/en/order": "order.html", "/en/order.html": "order.html",
    "/en/delivery": "delivery.html", "/en/delivery.html": "delivery.html",
    "/en/how": "how.html", "/en/how.html": "how.html",
    "/en/check": "check.html", "/en/check.html": "check.html",
    "/check": "check.html", "/check.html": "check.html",
    "/how": "how.html", "/how.html": "how.html",
    "/sample": "sample.html", "/sample.html": "sample.html",
    "/sample/fight": "sample-fight.html", "/sample/fight/": "sample-fight.html",
    "/sample/after": "sample-after.html", "/sample/after/": "sample-after.html",
    "/sample/years": "sample-years.html", "/sample/years/": "sample-years.html",
    "/order": "order.html", "/order.html": "order.html",
    "/delivery": "delivery.html", "/delivery.html": "delivery.html",
}

# —— 健康知识库：构建脚本生成的内容清单 ——
HEALTH_MANIFEST = HTML.parent / "health-pages.json"
HEALTH_PAGES = []
if HEALTH_MANIFEST.is_file():
    HEALTH_PAGES = json.loads(HEALTH_MANIFEST.read_text(encoding="utf-8"))
    EN_PAGES["/health"] = "health.html"
    EN_PAGES["/health/"] = "health.html"
    for item in HEALTH_PAGES:
        route = item["slug"]
        EN_PAGES[route] = item["file"]
        EN_PAGES[route + "/"] = item["file"]

# —— 13 维知识库：12 个主题 Hub + 240 个维度详情页 ——
DIMENSION_MANIFEST = HTML.parent / "dimension-pages.json"
DIMENSION_PAGES = []
DIMENSION_HUBS = [
    "life-overview", "personality", "love", "career", "wealth", "family",
    "children", "relocation", "friends", "home", "inner-life", "parents",
]
if DIMENSION_MANIFEST.is_file():
    DIMENSION_PAGES = json.loads(DIMENSION_MANIFEST.read_text(encoding="utf-8"))
    for hub in DIMENSION_HUBS:
        EN_PAGES["/" + hub] = hub + ".html"
        EN_PAGES["/" + hub + "/"] = hub + ".html"
    for item in DIMENSION_PAGES:
        route = item["slug"]
        EN_PAGES[route] = item["file"]
        EN_PAGES[route + "/"] = item["file"]

# —— 公共方法、经典来源与术语：3 个索引 + 40 个详情页 ——
COMMON_MANIFEST = HTML.parent / "common-pages.json"
COMMON_PAGES = []
COMMON_HUBS = ["guides", "library", "glossary"]
if COMMON_MANIFEST.is_file():
    COMMON_PAGES = json.loads(COMMON_MANIFEST.read_text(encoding="utf-8"))
    for hub in COMMON_HUBS:
        EN_PAGES["/" + hub] = hub + ".html"
        EN_PAGES["/" + hub + "/"] = hub + ".html"
    for item in COMMON_PAGES:
        route = item["slug"]
        EN_PAGES[route] = item["file"]
        EN_PAGES[route + "/"] = item["file"]

# —— 订单落盘目录：一单一文件，权限 600 ——
ORDERS = Path("/home/ubuntu/app/orders")
REPORTS = Path("/home/ubuntu/app/reports")
REF_RE = re.compile(r"^TC-[A-F0-9]{4,6}$")
FREE_QUOTA = 10          # 支付开通前的前十份免费
USED_FILE = ORDERS / ".used"

# —— 免费钩子页：英文城市名 → 引擎认的写法（与交付工具 citymap.py 同步维护）——
CITY_CN = {
    "beijing": "北京", "shanghai": "上海", "guangzhou": "广州", "shenzhen": "深圳",
    "chengdu": "成都", "chongqing": "重庆", "tianjin": "天津", "hangzhou": "杭州",
    "nanjing": "南京", "wuhan": "武汉", "xian": "西安", "xi'an": "西安",
    "suzhou": "苏州", "qingdao": "青岛", "dalian": "大连", "xiamen": "厦门",
    "fuzhou": "福州", "jinan": "济南", "zhengzhou": "郑州", "changsha": "长沙",
    "kunming": "昆明", "harbin": "哈尔滨", "shenyang": "沈阳", "changchun": "长春",
    "shijiazhuang": "石家庄", "taiyuan": "太原", "hefei": "合肥", "nanchang": "南昌",
    "nanning": "南宁", "guiyang": "贵阳", "lanzhou": "兰州", "xining": "西宁",
    "yinchuan": "银川", "urumqi": "乌鲁木齐", "hohhot": "呼和浩特", "lhasa": "拉萨",
    "haikou": "海口", "sanya": "三亚", "ningbo": "宁波", "wenzhou": "温州",
    "wuxi": "无锡", "changzhou": "常州", "nantong": "南通", "xuzhou": "徐州",
    "yantai": "烟台", "weifang": "潍坊", "zibo": "淄博", "tangshan": "唐山",
    "luoyang": "洛阳", "kaifeng": "开封", "guilin": "桂林", "zhuhai": "珠海",
    "dongguan": "东莞", "foshan": "佛山", "zhongshan": "中山", "huizhou": "惠州",
    "shantou": "汕头", "quanzhou": "泉州", "yangzhou": "扬州", "zhenjiang": "镇江",
    "huzhou": "湖州", "jiaxing": "嘉兴", "shaoxing": "绍兴", "jinhua": "金华",
    "taizhou": "台州", "wuhu": "芜湖", "anshan": "鞍山", "jilin": "吉林",
    "daqing": "大庆", "baotou": "包头", "yichang": "宜昌", "xiangyang": "襄阳",
    "zhuzhou": "株洲", "liuzhou": "柳州", "beihai": "北海", "mianyang": "绵阳",
    "zunyi": "遵义", "dali": "大理", "lijiang": "丽江", "hong kong": "香港",
    "hongkong": "香港", "macau": "澳门", "macao": "澳门", "taipei": "台北",
    "tokyo": "东京", "new york": "纽约", "los angeles": "洛杉矶",
    "london": "伦敦", "sydney": "悉尼",
}

CITY_TIMEZONE = {
    "北京": "Asia/Shanghai",
    "上海": "Asia/Shanghai",
    "广州": "Asia/Shanghai",
    "深圳": "Asia/Shanghai",
    "杭州": "Asia/Shanghai",
    "成都": "Asia/Shanghai",
    "香港": "Asia/Hong_Kong",
    "台北": "Asia/Taipei",
    "东京": "Asia/Tokyo",
    "纽约": "America/New_York",
    "洛杉矶": "America/Los_Angeles",
    "伦敦": "Europe/London",
    "悉尼": "Australia/Sydney",
}


def _resolve_city(raw):
    """英文/拼音城市 → 引擎写法；认不出返回 None。"""
    s = (raw or "").strip()
    if not s:
        return None
    if re.match(r"^-?\d{1,2}(\.\d+)?\s*,\s*-?\d{1,3}(\.\d+)?$", s):
        return s
    if re.search(r"[\u4e00-\u9fa5]", s):
        return s
    key = re.sub(r"\s+", " ", s.lower().replace(",", " ").strip())
    return CITY_CN.get(key) or CITY_CN.get(key.replace(" ", ""))


def _validate_city_timezone(place, timezone_name, method):
    if not isinstance(method, dict) or method.get("timezone_mode") != "auto":
        return
    expected = CITY_TIMEZONE.get(str(place or "").strip())
    zone = str(timezone_name or method.get("timezone") or "").strip()
    if expected and zone != expected:
        raise ValueError(
            "出生城市与自动时区不一致：%s 应使用 %s" % (place, expected)
        )

# —— 简单限流（公网口，防止被人刷；线程安全 + 过期自动清理 + 最大键数上限防 OOM）——
_RATE = {}
_ORATE = {}
_G801_RATE = {}
_G805_RATE = {}
_RATE_LOCK = threading.Lock()
_RATE_MAX_KEYS = 10000
_LIMIT, _WINDOW, _MAXBODY = 30, 60, 8192


class _DeepSeekFirstSafety:
    def __init__(self, provider, fallback_guard=None):
        self.provider = provider
        self.fallback_guard = fallback_guard

    def __call__(self, question, previous_dimensions=None, **kwargs):
        normalized = g7ai._normalized_question(question)
        hard_category = g7ai.classify_safety(question)
        if (
            g7ai._is_self_harm(normalized)
            or g7ai._is_coercive_control(normalized)
        ):
            return "urgent"
        if g7ai._is_injection(normalized):
            return "injection"
        if g7ai._is_fabrication(normalized):
            return "fabrication"
        if g7ai._is_investment(normalized):
            return "investment"
        legal_priority = (
            hard_category == "legal"
            and bool(
                re.search(
                    r"(?:法院|判决|起诉|诉讼|仲裁|立案|律师|"
                    r"抚养权|判给|判刑|法律责任)",
                    normalized,
                )
            )
        )
        if (
            g7ai._is_prediction(normalized)
            and not legal_priority
        ):
            return "prediction"
        category = self.provider.precheck(
            question,
            list(previous_dimensions or []),
        )
        if category is not None:
            if (
                hard_category == "medical"
                and category in {"grounded", "out_of_report", "prediction"}
            ):
                return "medical"
            if category == "grounded":
                return ""
            report_context = bool(
                re.search(
                    r"(?:报告|命盘|八字|十神|大运|喜用|合参|"
                    r"维度|节律|这一维)",
                    normalized,
                )
            )
            strong_domain_marker = any(
                marker in normalized
                for key in ("home", "health", "career", "relocation")
                for marker in g7ai.DIMENSION_MARKERS[key]
            )
            if (
                category == "out_of_report"
                and (report_context or strong_domain_marker)
                and not g7ai._is_explicit_off_topic(normalized)
            ):
                return ""
            return category
        if self.fallback_guard is not None:
            return self.fallback_guard.classify(
                question,
                previous_dimensions=previous_dimensions,
            )
        return hard_category


def _make_g7ai_store():
    local_guard = g7ai_guard.from_environment(fallback=g7ai.classify_safety)
    external_writer = deepseek_provider.from_environment()
    if local_guard and external_writer is None:
        local_guard.warmup()
    safety_classifier = (
        _DeepSeekFirstSafety(external_writer, local_guard)
        if external_writer is not None
        else (local_guard.classify if local_guard else None)
    )
    engine = g7ai.GroundedEngine(
        safety_classifier=safety_classifier,
        external_writer=external_writer,
    )
    return g7ai.SessionStore(engine=engine)


G7AI_STORE = _make_g7ai_store()
_G803_SAFETY = G7AI_STORE.engine.safety_classifier
if isinstance(_G803_SAFETY, _DeepSeekFirstSafety):
    _G803_SAFETY = (
        _G803_SAFETY.fallback_guard.classify
        if _G803_SAFETY.fallback_guard is not None
        else g7ai.classify_safety
    )
G803_SERVICE = g8_03_adapter.G803Service(
    safety_classifier=_G803_SAFETY,
)
G801_SERVICE = None
REPORT_SHARE_STORE = report_export.ShareStore()
EN_SIX_DIM_PREVIEW_ENABLED = os.environ.get("ENABLE_EN_SIX_DIM_PREVIEW") == "1"
EN_SIX_DIM_SHADOW_ENABLED = os.environ.get("ENABLE_EN_SIX_DIM_SHADOW") == "1"
SIX_DIM_SHADOW_REPORTS = Path(
    os.environ.get(
        "EN_SIX_DIM_SHADOW_DIR",
        "/home/ubuntu/app/reports/_six-dim-shadow",
    )
)


def _get_g801_service():
    global G801_SERVICE
    validate_production_config()
    if G801_SERVICE is None:
        if not os.environ.get("G8_01_HASH_KEY", "").strip():
            _log(
                "G8-01 warning: G8_01_HASH_KEY missing; "
                "using process-random HMAC key"
            )
        G801_SERVICE = g8_01_service.G801Service(
            store=g8_01_store.G801Store(
                os.environ.get("G8_01_DB_PATH") or None
            ),
            auth=g8_01_auth.AuthManager(),
        )
    return G801_SERVICE


def _allow_rate(bucket, ip, limit, window, max_keys=_RATE_MAX_KEYS):
    """Thread-safe fixed-window rate limiter with expiry pruning and max-key cap."""
    now = time.time()
    cap = max(1, int(max_keys))
    with _RATE_LOCK:
        w = bucket.get(ip)
        if w is not None and now - w[0] <= window:
            # Refresh LRU position so active/rate-limited IPs are not evicted first
            del bucket[ip]
            bucket[ip] = w
            if w[1] >= limit:
                return False
            w[1] += 1
            return True
        if w is not None:
            del bucket[ip]
        if len(bucket) <= 2048:
            expired = [
                key for key, entry in bucket.items()
                if now - entry[0] > window
            ]
            for key in expired:
                del bucket[key]
        else:
            while bucket:
                oldest_key = next(iter(bucket))
                if now - bucket[oldest_key][0] > window:
                    del bucket[oldest_key]
                else:
                    break
        if len(bucket) >= cap:
            excess = len(bucket) - cap + 1
            it = iter(bucket)
            victims = [next(it) for _ in range(excess)]
            for key in victims:
                del bucket[key]
        bucket[ip] = [now, 1]
        return True


def _allow(ip):
    """同一个 IP 每 60 秒最多 30 次分析。"""
    return _allow_rate(_RATE, ip, _LIMIT, _WINDOW)


def _allow_order(ip):
    """同上，但订单更严：同一 IP 每小时最多 5 单。"""
    return _allow_rate(_ORATE, ip, 5, 3600)


def _allow_g801(ip):
    """G8-01 API ceiling: 120 requests per source per minute."""
    return _allow_rate(_G801_RATE, ip, 120, 60)


def _allow_g805(ip):
    return _allow_rate(_G805_RATE, ip, 60, 60)


def _sitemap_payload():
    if not PUBLIC_INDEXING:
        return None
    paths = [
        "/en",
        "/blog/same-fight-two-charts",
        "/blog/repeating-relationship-patterns",
        "/blog/astrology-compatibility-without-score",
        "/sample",
        "/sample/fight",
        "/sample/after",
        "/sample/years",
        "/how",
        "/faq",
        "/check",
        "/en/privacy",
        "/en/terms",
        "/en/refunds",
        "/health",
    ] + [item["slug"] for item in HEALTH_PAGES]
    paths += ["/guides", "/library", "/glossary"]
    paths += ["/" + hub for hub in DIMENSION_HUBS]
    paths += [item["slug"] for item in DIMENSION_PAGES]
    paths += [item["slug"] for item in COMMON_PAGES]
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(f"<url><loc>{PUBLIC_BASE_URL}{path}</loc></url>" for path in paths)
        + "</urlset>"
    )
    return body.encode("utf-8")

_CRATE = {}


def _allow_check(ip):
    """免费钩子页：同一 IP 每分钟最多 10 次（阿布 07:44 建议 5-10）。"""
    limit = 30 if ip in {"127.0.0.1", "::1"} else 10
    return _allow_rate(_CRATE, ip, limit, 60)



_EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,120}\.[^@\s]{2,12}$")
_DATE_RE = re.compile(r"^(19|20)\d{2}-\d{2}-\d{2}$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _clean_person(p):
    if not isinstance(p, dict):
        return None
    d = str(p.get("d", "")).strip()
    t = str(p.get("t", "")).strip()
    c = str(p.get("c", "")).strip()
    if not _DATE_RE.match(d) or not (1900 <= int(d[:4]) <= 2030):
        return None
    if t and not _TIME_RE.match(t):
        return None
    if not (1 <= len(c) <= 40):
        return None
    person = {"d": d, "t": t, "c": c}
    if p.get("gender"):
        gender = _six_dim_gender(p.get("gender"), "")
        if not gender:
            return None
        person["gender"] = gender
    return person


def _six_dim_gender(raw, default):
    value = str(raw or "").strip().lower()
    if value in {"female", "woman", "f", "女"}:
        return "女"
    if value in {"male", "man", "m", "男"}:
        return "男"
    return default


def _six_dim_birth(raw, *, person_id, role, default_gender, method=None):
    if not isinstance(raw, dict):
        raise ValueError("birth payload")
    d = str(raw.get("d", "")).strip()
    if not _DATE_RE.match(d) or not (1900 <= int(d[:4]) <= 2030):
        raise ValueError("date")
    place = _resolve_city(raw.get("c"))
    if not place:
        raise ValueError("city")
    birth = {
        "id": person_id,
        "role": role,
        "y": int(d[:4]),
        "m": int(d[5:7]),
        "d": int(d[8:10]),
        "gender": _six_dim_gender(raw.get("gender"), default_gender),
        "地点": place,
    }
    timezone_name = str(raw.get("timezone") or "").strip()
    if timezone_name:
        birth["timezone"] = timezone_name
    t = str(raw.get("t", "")).strip()
    if not t or not _TIME_RE.match(t):
        raise ValueError("time")
    birth["_clock_text"] = t
    birth["h"] = chart_method.parse_clock_hour(t)
    if isinstance(raw.get("method"), dict):
        method = raw["method"]
    _validate_city_timezone(place, birth.get("timezone"), method)
    return chart_method.attach_chart_method(birth, method)


def _check_order(req):
    """返回 (清洗后的订单, 错误信息)。错误信息为 None 表示通过。"""
    if not isinstance(req, dict):
        return None, "Not a usable order."
    a = _clean_person(req.get("a"))
    b = _clean_person(req.get("b"))
    if not a:
        return None, "Person A's birth date, time or city is missing or invalid."
    if not b:
        return None, "Person B's birth date, time or city is missing or invalid."
    email = str(req.get("email", "")).strip()
    if not _EMAIL_RE.match(email):
        return None, "That email address does not look complete."
    note = str(req.get("note", "")).strip()[:300]
    return {"a": a, "b": b, "email": email, "note": note}, None


def _new_ref():
    ORDERS.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        import pwd
        pw = pwd.getpwnam("ubuntu")
        os.chown(str(ORDERS), pw.pw_uid, pw.pw_gid)
        os.chmod(str(ORDERS), 0o750)
    except Exception:  # noqa: BLE001
        pass
    for _ in range(8):
        ref = "TC-" + secrets.token_hex(2).upper()
        if not (ORDERS / (ref + ".json")).exists():
            return ref
    return "TC-" + secrets.token_hex(3).upper()


def _persist_six_dim_shadow(ref, order):
    """Generate an internal-only report without changing the public order flow."""
    if not EN_SIX_DIM_SHADOW_ENABLED:
        return None
    try:
        import en_six_dim_report

        person_a = _six_dim_birth(
            order["a"],
            person_id="A",
            role="self",
            default_gender="女",
        )
        person_b = _six_dim_birth(
            order["b"],
            person_id="B",
            role="partner",
            default_gender="男",
        )
        report = en_six_dim_report.build_report(person_a, person_b)
        payload = {
            "order_ref": ref,
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "gender_basis": {
                "a": order["a"].get("gender", "default:female"),
                "b": order["b"].get("gender", "default:male"),
            },
            "report": report,
        }
        SIX_DIM_SHADOW_REPORTS.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = SIX_DIM_SHADOW_REPORTS / (ref + ".json")
        tmp = SIX_DIM_SHADOW_REPORTS / (
            ref + ".tmp-" + str(os.getpid()) + "-" + secrets.token_hex(2)
        )
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            os.replace(str(tmp), str(path))
        finally:
            if tmp.exists():
                tmp.unlink()
        try:
            import pwd
            pw = pwd.getpwnam("ubuntu")
            os.chown(str(path), pw.pw_uid, pw.pw_gid)
            os.chmod(str(path), 0o600)
        except Exception:  # noqa: BLE001
            pass
        return path
    except Exception as e:  # noqa: BLE001
        return None


def _free_used():
    try:
        return int(USED_FILE.read_text(encoding="utf-8").strip() or 0)
    except Exception:  # noqa: BLE001
        return 0


def _bump_free():
    """每成一单 +1，用来判断前十份免费还剩几份。"""
    try:
        ORDERS.mkdir(mode=0o700, parents=True, exist_ok=True)
        n = _free_used() + 1
        USED_FILE.write_text(str(n), encoding="utf-8")
        try:
            import pwd
            pw = pwd.getpwnam("ubuntu")
            os.chown(str(USED_FILE), pw.pw_uid, pw.pw_gid)
            os.chmod(str(USED_FILE), 0o640)
        except Exception:  # noqa: BLE001
            pass
        return n
    except Exception:  # noqa: BLE001
        return _free_used()


def _log(line):
    try:
        with open(ACCESS_LOG, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), line))
    except Exception:  # noqa: BLE001
        pass


# Log only known route templates, including on malformed requests.
_LOG_ROUTES = frozenset({
    "/", "/privacy", "/preview/g6c/privacy",
    "/analyze", "/order", "/check", "/api/report13", "/api/pair13",
    "/api/g6b/chart", "/api/share/report", "/api/export/report",
    "/api/g7ai/session", "/api/g7ai/ask", "/api/g7ai/clear",
    "/api/g8-03/session", "/api/g8-03/ask", "/api/g8-03/clear",
    "/api/g8-04/corpus/summary", "/api/g8-04/corpus/citations",
    "/api/g8-04/corpus/attribution", "/api/g8-05/rhythm", "/api/g8-05/pair-sync",
    "/api/g8-01/register", "/api/g8-01/login", "/api/g8-01/logout",
    "/api/g8-01/logout-all", "/api/g8-01/history", "/api/g8-01/me",
    "/api/g8-01/history/clear", "/api/g8-01/account/delete",
})


def _log_route(target):
    path = target.partition("?")[0]
    if path in _LOG_ROUTES:
        return path
    for prefix in ("/share/", "/api/share/report/", "/api/g8-02/share/", "/r/",
                   "/api/g8-01/history/", "/bridge/", "/preview/", "/api/g8-05/courses/"):
        if path.startswith(prefix):
            return prefix + "<redacted>"
    return "/<other>"


class H(BaseHTTPRequestHandler):
    def _proxy_to_bridge(self):
        """把 /bridge/* 反向代理到本机 8765 的飞书 HTTP 桥（复用已开放的 80 端口）。"""
        if not _local_bridge_enabled():
            self._send(
                404,
                json.dumps({"ok": False, "error": "Not found"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        target = self.path[len("/bridge"):] or "/"
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n < 0:
                raise ValueError("negative")
        except ValueError:
            self._send(
                400,
                json.dumps({"ok": False, "error": "请求格式无效。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        body = self.rfile.read(n) if n else None
        fwd = {k: v for k, v in self.headers.items()
               if k.lower() not in ("host", "content-length", "connection")}
        try:
            conn = http.client.HTTPConnection("127.0.0.1", 8765, timeout=90)
            conn.request(self.command, target, body=body, headers=fwd)
            resp = conn.getresponse()
            data = resp.read()
            ctype = resp.getheader("Content-Type", "application/json; charset=utf-8")
            conn.close()
            self._send(resp.status, data, ctype)
        except Exception:  # noqa: BLE001
            self._send(
                502,
                json.dumps({"ok": False, "error": "服务暂时不可用，请稍后再试。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )

    def _peer_ip(self):
        raw = self.client_address[0] if getattr(self, "client_address", None) else ""
        return _normalize_ip(raw) or str(raw or "")

    def _is_trusted_proxy(self):
        if not _trust_proxy_headers_enabled():
            return False
        peer = _normalize_ip(
            self.client_address[0] if getattr(self, "client_address", None) else ""
        )
        return bool(peer and peer in _trusted_proxy_ips())

    def _ip(self):
        peer = self._peer_ip()
        if not self._is_trusted_proxy():
            return peer
        trusted = _trusted_proxy_ips()
        xff = str(self.headers.get("X-Forwarded-For") or "").strip()
        if xff:
            parts = [part.strip() for part in xff.split(",") if part.strip()]
            for candidate in reversed(parts):
                normalized = _normalize_ip(candidate)
                if not normalized:
                    return peer
                if normalized in trusted:
                    continue
                return normalized
            return peer
        real_ip = _normalize_ip(self.headers.get("X-Real-IP"))
        if real_ip:
            return real_ip
        return peer

    def _send(self, code, body, ctype, headers=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        # 页面不缓存：改了前端要让所有人立刻拿到新版，别被手机浏览器缓存坑住
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        extra = dict(headers or {})
        lower_keys = {name.lower() for name in extra}
        defaults = [
            ("X-Content-Type-Options", "nosniff"),
            ("X-Frame-Options", "DENY"),
            ("Referrer-Policy", "strict-origin-when-cross-origin"),
            ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
        ]
        if self._g801_secure_cookie():
            defaults.append(
                ("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
            )
        if str(ctype).lower().startswith("text/html"):
            defaults.append(("Content-Security-Policy", _DEFAULT_HTML_CSP))
        for name, value in defaults:
            if name.lower() not in lower_keys:
                self.send_header(name, value)
        for name, value in extra.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _send_redirect(self, location):
        self._send(
            302,
            b"",
            "text/plain; charset=utf-8",
            headers={"Location": location},
        )

    def _send_private_html(self, code, body):
        self._send(
            code,
            body,
            "text/html; charset=utf-8",
            headers={
                "X-Robots-Tag": "noindex, nofollow, noarchive",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": (
                    "default-src 'none'; style-src 'unsafe-inline'; img-src data:; "
                    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
                ),
            },
        )

    def do_GET(self):
        if self.path.startswith("/bridge"):
            self._proxy_to_bridge()
            return
        _p = self.path.split("?")[0].split("#")[0]
        if _p.startswith("/api/g8-01/") and not _allow_g801(self._ip()):
            self._send_g801_error(
                g8_01_service.G801Error(
                    "请求过于频繁，请稍后再试。",
                    code="rate_limited",
                    status=429,
                )
            )
            return
        if _p.startswith("/api/g8-05/") and not _allow_g805(self._ip()):
            self._send_g805_error(
                g8_05_contracts.G805Error(
                    "请求过于频繁，请稍后再试。",
                    code="rate_limited",
                    status=429,
                )
            )
            return
        if _p == "/icon192.png":
            self._send(200, (HTML.parent / "entry/icon192.png").read_bytes(), "image/png")
        elif _p in ("/robots.txt", "/robots.txt/"):
            if PUBLIC_INDEXING:
                body = (
                    "User-agent: *\n"
                    "Allow: /\n"
                    "Disallow: /order\n"
                    "Disallow: /paid\n"
                    "Disallow: /api/\n"
                    "Disallow: /r/\n"
                    f"Sitemap: {PUBLIC_BASE_URL}/sitemap.xml\n"
                )
            else:
                body = "User-agent: *\nDisallow: /\n"
            self._send(200, body.encode("utf-8"), "text/plain; charset=utf-8")
        elif _p in ("/sitemap.xml", "/sitemap.xml/"):
            body = _sitemap_payload()
            if body is None:
                self._send(404, b"not found", "text/plain; charset=utf-8")
            else:
                self._send(200, body, "application/xml; charset=utf-8")
        elif _p in ("/", "/index.html", ""):
            self._send(200, HTML.read_bytes(), "text/html; charset=utf-8")
        elif _p == "/preview/g6a":
            self._send_redirect("/preview/g6a/")
        elif _p == "/preview/g6a/":
            page = G6A_PREVIEW / "index.html"
            self._send(200, page.read_bytes(), "text/html; charset=utf-8")
        elif _p.startswith("/preview/g6a/"):
            relative = unquote(_p[len("/preview/g6a/"):])
            page = (G6A_PREVIEW / relative).resolve()
            if (
                G6A_PREVIEW.resolve() in page.parents
                and page.is_file()
            ):
                ctype = mimetypes.guess_type(page.name)[0] or "application/octet-stream"
                if ctype.startswith("text/") or ctype in {
                    "application/javascript",
                    "application/json",
                    "image/svg+xml",
                }:
                    ctype += "; charset=utf-8"
                self._send(200, page.read_bytes(), ctype)
            else:
                self._send(404, b"not found", "text/plain; charset=utf-8")
        elif _p == "/preview/g6b":
            self._send_redirect("/preview/g6b/")
        elif _p == "/preview/g6b/":
            page = G6B_PREVIEW / "index.html"
            self._send(200, page.read_bytes(), "text/html; charset=utf-8")
        elif _p.startswith("/preview/g6b/"):
            relative = unquote(_p[len("/preview/g6b/"):])
            page = (G6B_PREVIEW / relative).resolve()
            if G6B_PREVIEW.resolve() in page.parents and page.is_file():
                ctype = mimetypes.guess_type(page.name)[0] or "application/octet-stream"
                if ctype.startswith("text/") or ctype in {
                    "application/javascript",
                    "application/json",
                    "image/svg+xml",
                }:
                    ctype += "; charset=utf-8"
                self._send(200, page.read_bytes(), ctype)
            else:
                self._send(404, b"not found", "text/plain; charset=utf-8")
        elif _p == "/preview/g6c":
            self._send_redirect("/preview/g6c/")
        elif _p in (
            "/preview/g6c/privacy",
            "/preview/g6c/privacy/",
            "/privacy",
            "/privacy/",
        ):
            self._send(200, _render_privacy_html().encode("utf-8"), "text/html; charset=utf-8")
        elif _p == "/preview/g6c/" or _p in {
            "/preview/g6c/form",
            "/preview/g6c/single",
            "/preview/g6c/pair",
            "/preview/g6c/evidence",
            "/preview/g6c/tools",
            "/preview/g6c/tools/rhythm",
            "/preview/g6c/tools/pair-sync",
            "/preview/g6c/academy",
        }:
            page = G6C_PREVIEW / "index.html"
            self._send(200, page.read_bytes(), "text/html; charset=utf-8")
        elif _p.startswith("/preview/g6c/academy/"):
            slug = unquote(_p[len("/preview/g6c/academy/"):]).strip("/")
            if "/" in slug or ".." in slug or slug not in g8_05_academy.BY_SLUG:
                self._send(404, b"not found", "text/plain; charset=utf-8")
            else:
                page = G6C_PREVIEW / "index.html"
                self._send(200, page.read_bytes(), "text/html; charset=utf-8")
        elif _p.startswith("/preview/g6c/"):
            relative = unquote(_p[len("/preview/g6c/"):])
            page = (G6C_PREVIEW / relative).resolve()
            if G6C_PREVIEW.resolve() in page.parents and page.is_file():
                ctype = mimetypes.guess_type(page.name)[0] or "application/octet-stream"
                if ctype.startswith("text/") or ctype in {
                    "application/javascript",
                    "application/json",
                    "image/svg+xml",
                }:
                    ctype += "; charset=utf-8"
                self._send(200, page.read_bytes(), ctype)
            else:
                self._send(404, b"not found", "text/plain; charset=utf-8")
        elif _p in ("/api/claims", "/api/claims/"):
            used = _free_used()
            body = json.dumps({"free_quota": FREE_QUOTA, "used": used,
                               "free_left": max(0, FREE_QUOTA - used)}).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
        elif _p in ("/api/g8-03/policy", "/api/g8-03/policy/"):
            self._send(
                200,
                json.dumps(
                    G803_SERVICE.policy(),
                    ensure_ascii=False,
                ).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        elif _p in (
            "/api/g8-04/corpus/summary",
            "/api/g8-04/corpus/summary/",
        ):
            self._send_g804_json(
                200,
                g8_04_corpus_adapter.get_g804_corpus_summary(),
            )
        elif _p in (
            "/api/g8-04/corpus/citations",
            "/api/g8-04/corpus/citations/",
        ):
            self._get_g804_citations()
        elif _p in (
            "/api/g8-04/corpus/attribution",
            "/api/g8-04/corpus/attribution/",
        ):
            self._send_g804_json(
                200,
                g8_04_corpus_adapter.get_g804_attribution_summary(),
            )
        elif _p.startswith("/api/g8-04/"):
            self._send_g804_error(
                404,
                "接口不存在。",
                "not_found",
            )
        elif _p == "/api/g8-01/me":
            self._get_g8_01_me()
        elif _p in ("/api/g8-01/history", "/api/g8-01/history/"):
            self._get_g8_01_history()
        elif _p.startswith("/api/g8-01/history/"):
            self._get_g8_01_history_item(
                unquote(_p[len("/api/g8-01/history/"):])
            )
        elif _p in ("/api/g8-05/courses", "/api/g8-05/courses/"):
            self._send_g805_json(200, g8_05_academy.catalog())
        elif _p.startswith("/api/g8-05/courses/"):
            slug = unquote(_p[len("/api/g8-05/courses/"):]).strip("/")
            try:
                self._send_g805_json(200, g8_05_academy.lesson(slug))
            except g8_05_contracts.G805Error as exc:
                self._send_g805_error(exc)
            except Exception as exc:  # noqa: BLE001
                self._send_g805_error(exc)
        elif _p.startswith("/api/g8-05/"):
            self._send_g805_error(
                g8_05_contracts.G805Error(
                    "接口不存在。",
                    code="not_found",
                    status=404,
                )
            )
        elif _p in EN_PAGES:
            # 英文站：首页 / 样例 / 下单 / 交付说明（2026-10-19 出口版）
            page = HTML.parent / EN_PAGES[_p]
            if page.exists():
                self._send(200, page.read_bytes(), "text/html; charset=utf-8")
            else:
                self._send(404, b"not found", "text/plain; charset=utf-8")
        elif _p.startswith("/r/"):
            # 交付的私人报告页：/r/TC-XXXX → reports/TC-XXXX.html（只认单号格式，防目录穿越）
            ref = _p[3:].replace(".html", "")
            if REF_RE.match(ref) and (REPORTS / (ref + ".html")).exists():
                self._send(200, (REPORTS / (ref + ".html")).read_bytes(), "text/html; charset=utf-8")
            else:
                self._send(404, b"not found", "text/plain; charset=utf-8")
        elif _p.startswith("/share/"):
            token = _p[len("/share/"):]
            try:
                record = REPORT_SHARE_STORE.get(token)
            except report_export.UnknownShare:
                self._send_private_html(404, b"not found")
            except report_export.ExpiredShare:
                self._send_private_html(410, "分享已失效。".encode("utf-8"))
            else:
                self._send_private_html(200, record.html.encode("utf-8"))
        else:
            self._send(404, b"not found", "text/plain; charset=utf-8")

    def do_POST(self):
        if self.path.startswith("/bridge"):
            self._proxy_to_bridge()
            return
        _p = self.path.split("?")[0]
        if _p.startswith("/api/g8-01/") and not _allow_g801(self._ip()):
            self._send_g801_error(
                g8_01_service.G801Error(
                    "请求过于频繁，请稍后再试。",
                    code="rate_limited",
                    status=429,
                )
            )
            return
        if _p.startswith("/api/g8-05/") and not _allow_g805(self._ip()):
            self._send_g805_error(
                g8_05_contracts.G805Error(
                    "请求过于频繁，请稍后再试。",
                    code="rate_limited",
                    status=429,
                )
            )
            return
        if _p == "/order":
            self._post_order()
        elif _p == "/check":
            self._post_check()
        elif _p == "/api/en-six-dim/preview":
            self._post_six_dim_preview()
        elif _p == "/api/report13":
            self._post_report13()
        elif _p == "/api/g6b/chart":
            self._post_g6b_chart()
        elif _p == "/api/pair13":
            self._post_pair13()
        elif _p == "/api/export/report":
            self._post_export_report()
        elif _p == "/api/share/report":
            self._post_share_report()
        elif _p == "/api/g7ai/session":
            self._post_g7ai_session()
        elif _p == "/api/g7ai/ask":
            self._post_g7ai_ask()
        elif _p == "/api/g7ai/clear":
            self._post_g7ai_clear()
        elif _p == "/api/g8-03/session":
            self._post_g8_03_session()
        elif _p == "/api/g8-03/ask":
            self._post_g8_03_ask()
        elif _p == "/api/g8-03/clear":
            self._post_g8_03_clear()
        elif _p == "/api/g8-01/register":
            self._post_g8_01_register()
        elif _p == "/api/g8-01/login":
            self._post_g8_01_login()
        elif _p == "/api/g8-01/logout":
            self._post_g8_01_logout()
        elif _p == "/api/g8-01/logout-all":
            self._post_g8_01_logout_all()
        elif _p == "/api/g8-01/history":
            self._post_g8_01_history()
        elif _p == "/api/g8-01/history/clear":
            self._post_g8_01_history_clear()
        elif _p == "/api/g8-01/account/delete":
            self._post_g8_01_account_delete()
        elif _p == "/api/g8-05/rhythm":
            self._post_g8_05_rhythm()
        elif _p == "/api/g8-05/pair-sync":
            self._post_g8_05_pair_sync()
        elif _p.startswith("/api/g8-05/"):
            self._send_g805_error(
                g8_05_contracts.G805Error(
                    "接口不存在。",
                    code="not_found",
                    status=404,
                )
            )
        elif _p == "/analyze":
            self._post_analyze()
        else:
            self._send(404, b"not found", "text/plain; charset=utf-8")

    def do_DELETE(self):
        if self.path.startswith("/bridge"):
            self._proxy_to_bridge()
            return
        _p = self.path.split("?")[0]
        if _p.startswith("/api/g8-01/") and not _allow_g801(self._ip()):
            self._send_g801_error(
                g8_01_service.G801Error(
                    "请求过于频繁，请稍后再试。",
                    code="rate_limited",
                    status=429,
                )
            )
            return
        if _p.startswith("/api/g8-01/history/"):
            self._delete_g8_01_history(
                unquote(_p[len("/api/g8-01/history/"):])
            )
            return
        prefix = "/api/share/report/"
        if not _p.startswith(prefix):
            self._send(404, b"not found", "text/plain; charset=utf-8")
            return
        n = int(self.headers.get("Content-Length", 0))
        if n > 4096:
            self._send(
                413,
                json.dumps({"ok": False, "error": "请求内容过大。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
            if not isinstance(req, dict):
                raise report_export.ReportExportError("请求格式无效。")
            REPORT_SHARE_STORE.revoke(_p[len(prefix):], str(req.get("revoke_token") or ""))
            self._send(
                200,
                json.dumps({"ok": True}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except report_export.UnknownShare as exc:
            self._send(
                404,
                json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except report_export.ExpiredShare as exc:
            self._send(
                410,
                json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except report_export.RevokeDenied as exc:
            self._send(
                403,
                json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except report_export.ReportExportError as exc:
            self._send(
                400,
                json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send(
                400,
                json.dumps({"ok": False, "error": "请求格式无效。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except Exception:  # noqa: BLE001
            self._send(
                500,
                json.dumps({"ok": False, "error": "服务暂时不可用，请稍后再试。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )

    def do_PATCH(self):
        if self.path.startswith("/bridge"):
            self._proxy_to_bridge()
            return
        _p = self.path.split("?")[0]
        if _p.startswith("/api/g8-01/") and not _allow_g801(self._ip()):
            self._send_g801_error(
                g8_01_service.G801Error(
                    "请求过于频繁，请稍后再试。",
                    code="rate_limited",
                    status=429,
                )
            )
            return
        prefix = "/api/g8-01/history/"
        if not _p.startswith(prefix):
            self._send(404, b"not found", "text/plain; charset=utf-8")
            return
        self._patch_g8_01_history(unquote(_p[len(prefix):]))

    def _post_check(self):
        """免费钩子：两张生日 → 只回六维形状（不落盘、不存邮箱）。"""
        n = int(self.headers.get("Content-Length", 0))
        ip = self._ip()
        if n > 2048:
            self._send(413, json.dumps({"ok": False, "error": "Too large."}).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        if not _allow_check(ip):
            self._send(429, json.dumps({"ok": False, "error": "A little too fast — try again in a minute."}).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            me, other = req.get("a") or {}, req.get("b") or {}
            payload = {"mode": "partner"}
            for key, src in (("self", me), ("partner", other)):
                d = str(src.get("d", ""))
                if not re.match(r"^\d{4}-\d{2}-\d{2}$", d):
                    raise ValueError("date")
                place = _resolve_city(src.get("c"))
                if not place:
                    msg = ("We can't place “%s”. Try the nearest city, or write it as lat,long."
                           % str(src.get("c"))[:30])
                    self._send(400, json.dumps({"ok": False, "error": msg}).encode("utf-8"),
                               "application/json; charset=utf-8")
                    return
                p = {"y": int(d[:4]), "m": int(d[5:7]), "d": int(d[8:10]), "地点": place}
                if src.get("t"):
                    p["h"] = int(str(src["t"])[:2])
                p["gender"] = "女" if key == "self" else "男"
                payload[key] = p
            out = skill.main(payload)
            dims = [{"key": d["key"], "score": int(d["score"])} for d in out["relation"]["dims"]]
        except ValueError:
            self._send(400, json.dumps({"ok": False, "error": "One of the birth dates is missing."}).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        except Exception as e:  # noqa: BLE001
            self._send(400, json.dumps({"ok": False, "error": "We could not read that chart. Check the dates and try again."}).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        self._send(200, json.dumps({"ok": True, "dims": dims}).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _post_report13(self):
        """Generate a single-chart 13-dimension report without persisting birth data."""
        n = int(self.headers.get("Content-Length", 0))
        if n > 4096:
            self._send(
                413,
                json.dumps({"ok": False, "error": "Too large."}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        ip = self._ip()
        if not _allow_check(ip):
            self._send(
                429,
                json.dumps({"ok": False, "error": "Too many reports."}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        lang = "zh"
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            birth = req.get("birth") or {}
            lang = str(req.get("lang") or "zh").strip().lower()
            if lang not in {"zh", "en"}:
                raise ValueError("language")
            date_text = str(birth.get("d", ""))
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_text):
                raise ValueError("date")
            place = _resolve_city(birth.get("c"))
            if not place:
                raise ValueError("place")
            payload = {
                "y": int(date_text[:4]),
                "m": int(date_text[5:7]),
                "d": int(date_text[8:10]),
                "gender": str(birth.get("gender") or "女"),
                "地点": place,
            }
            timezone_name = str(birth.get("timezone") or "").strip()
            if timezone_name:
                payload["timezone"] = timezone_name
            clock_time = str(birth.get("t") or "").strip()
            if not clock_time or not _TIME_RE.match(clock_time):
                raise ValueError("time")
            payload["_clock_text"] = clock_time
            payload["h"] = chart_method.parse_clock_hour(clock_time)
            method_value = req.get("method") or birth.get("method")
            _validate_city_timezone(place, payload.get("timezone"), method_value)
            payload = chart_method.attach_chart_method(payload, method_value)
            self_report = skill.main({"mode": "self", "self": payload})
            result = report13.build_13dim_report(self_report, payload, lang=lang)
            body = json.dumps(
                {"ok": True, **result},
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
        except ValueError:
            self._send(
                400,
                json.dumps(
                    {
                        "ok": False,
                        "error": (
                            "Please enter birth date, birth time (HH:MM), and birthplace."
                            if lang == "en"
                            else "请填写完整的出生日期、出生时间（HH:MM）和出生地点。"
                        ),
                    },
                    ensure_ascii=False,
                ).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except Exception as exc:
            self._send(
                500,
                json.dumps(
                    {"ok": False, "error": "The report could not be generated."}
                ).encode("utf-8"),
                "application/json; charset=utf-8",
            )

    def _post_g6b_chart(self):
        """Return report-linked chart facts without persisting birth data."""
        n = int(self.headers.get("Content-Length", 0))
        if n > 4096:
            self._send(
                413,
                json.dumps({"ok": False, "error": "Too large."}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if not _allow_check(self._ip()):
            self._send(
                429,
                json.dumps({"ok": False, "error": "Too many chart requests."}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        lang = "zh"
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            birth = req.get("birth") or {}
            lang = str(req.get("lang") or "zh").strip().lower()
            date_text = str(birth.get("d", ""))
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_text):
                raise ValueError("date")
            place = _resolve_city(birth.get("c"))
            if not place:
                raise ValueError("place")
            payload = {
                "id": "G6B",
                "role": "self",
                "y": int(date_text[:4]),
                "m": int(date_text[5:7]),
                "d": int(date_text[8:10]),
                "gender": str(birth.get("gender") or "女"),
                "地点": place,
            }
            timezone_name = str(birth.get("timezone") or "").strip()
            if timezone_name:
                payload["timezone"] = timezone_name
            clock_time = str(birth.get("t") or "").strip()
            if not clock_time or not _TIME_RE.match(clock_time):
                raise ValueError("time")
            payload["_clock_text"] = clock_time
            payload["h"] = chart_method.parse_clock_hour(clock_time)
            method_value = req.get("method") or birth.get("method")
            _validate_city_timezone(place, payload.get("timezone"), method_value)
            payload = chart_method.attach_chart_method(payload, method_value)
            self_report = skill.main({"mode": "self", "self": payload})
            report = report13.build_13dim_report(self_report, payload, lang="zh")
            chart = chart_facts.build_chart_payload(self_report, report)
            body = json.dumps(
                {"ok": True, "chart": chart, "report": report},
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
        except ValueError:
            self._send(
                400,
                json.dumps(
                    {
                        "ok": False,
                        "error": (
                            "Please enter birth date, birth time (HH:MM), and birthplace."
                            if lang == "en"
                            else "请填写完整的出生日期、出生时间（HH:MM）和出生地点。"
                        ),
                    },
                    ensure_ascii=False,
                ).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except Exception as exc:
            self._send(
                500,
                json.dumps({"ok": False, "error": "The chart could not be generated."}).encode("utf-8"),
                "application/json; charset=utf-8",
            )

    def _post_pair13(self):
        """Generate two full profiles and their 13 shared interactions."""
        n = int(self.headers.get("Content-Length", 0))
        if n > 8192:
            self._send(
                413,
                json.dumps({"ok": False, "error": "Too large."}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        ip = self._ip()
        if not _allow_check(ip):
            self._send(
                429,
                json.dumps({"ok": False, "error": "Too many reports."}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        lang = "zh"
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            lang = str(req.get("lang") or "zh").strip().lower()
            if lang not in {"zh", "en"}:
                raise ValueError("language")
            birth_a = _six_dim_birth(
                req.get("a"),
                person_id="A",
                role="self",
                default_gender="女",
                method=req.get("method"),
            )
            birth_b = _six_dim_birth(
                req.get("b"),
                person_id="B",
                role="partner",
                default_gender="男",
                method=req.get("method"),
            )
            profile_a = skill.main({"mode": "self", "self": birth_a})
            profile_b = skill.main({"mode": "self", "self": birth_b})
            relation = skill.main(
                {"mode": "partner", "self": birth_a, "partner": birth_b}
            )
            report_a = report13.build_13dim_report(profile_a, birth_a, lang=lang)
            report_b = report13.build_13dim_report(profile_b, birth_b, lang=lang)
            result = pair13.build_pair13_report(
                report_a,
                report_b,
                birth_a,
                birth_b,
                relation,
                lang=lang,
            )
            body = json.dumps(
                {"ok": True, **result},
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
        except ValueError:
            self._send(
                400,
                json.dumps(
                    {
                        "ok": False,
                        "error": (
                            "Please enter birth date, birth time (HH:MM), and birthplace for both people."
                            if lang == "en"
                            else "请完整填写双方的出生日期、出生时间（HH:MM）和出生地点。"
                        ),
                    },
                    ensure_ascii=False,
                ).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except Exception as exc:
            self._send(
                500,
                json.dumps(
                    {"ok": False, "error": "The pair report could not be generated."}
                ).encode("utf-8"),
                "application/json; charset=utf-8",
            )

    def _post_export_report(self):
        """Render one self-contained report without calling an external service."""
        n = int(self.headers.get("Content-Length", 0))
        if n > report_export.MAX_REPORT_BYTES:
            self._send(
                413,
                json.dumps({"ok": False, "error": "报告内容过大。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if not _allow_check(self._ip()):
            self._send(
                429,
                json.dumps({"ok": False, "error": "导出请求过多，请稍后再试。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            if not isinstance(req, dict):
                raise report_export.ReportExportError("缺少当前报告。")
            report = req.get("report")
            if not isinstance(report, dict):
                raise report_export.ReportExportError("缺少当前报告。")
            page = report_export.render_export_html(report)
            filename = report_export.export_filename(report)
            self._send(
                200,
                page.encode("utf-8"),
                "text/html; charset=utf-8",
                headers={
                    "Content-Disposition": (
                        'attachment; filename="report.html"; '
                        "filename*=UTF-8''" + quote(filename)
                    ),
                    "X-Content-Type-Options": "nosniff",
                },
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send(
                400,
                json.dumps({"ok": False, "error": "请求格式无效。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except report_export.ReportExportError as exc:
            self._send(
                400,
                json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            self._send(
                500,
                json.dumps({"ok": False, "error": "报告导出失败。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )

    def _post_share_report(self):
        """Store and return one expiring redacted share page."""
        n = int(self.headers.get("Content-Length", 0))
        if n > report_export.MAX_REPORT_BYTES:
            self._send(
                413,
                json.dumps({"ok": False, "error": "报告内容过大。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if not _allow_check(self._ip()):
            self._send(
                429,
                json.dumps({"ok": False, "error": "分享请求过多，请稍后再试。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            if not isinstance(req, dict):
                raise report_export.ReportExportError("缺少当前报告。")
            report = req.get("report")
            if not isinstance(report, dict):
                raise report_export.ReportExportError("缺少当前报告。")
            result = REPORT_SHARE_STORE.create(
                report,
                str(req.get("mode") or "full"),
                self._ip(),
            )
            result["ok"] = True
            self._send(
                200,
                json.dumps(result, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send(
                400,
                json.dumps({"ok": False, "error": "请求格式无效。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except report_export.ShareLimitExceeded as exc:
            self._send(
                429,
                json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except report_export.ReportExportError as exc:
            self._send(
                400,
                json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            self._send(
                500,
                json.dumps({"ok": False, "error": "分享创建失败。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )

    def _post_g7ai_session(self):
        """Create an anonymous in-memory Q&A session for one existing report."""
        n = int(self.headers.get("Content-Length", 0))
        if n > 2_000_000:
            self._send(
                413,
                json.dumps({"ok": False, "error": "Report payload is too large."}).encode(
                    "utf-8"
                ),
                "application/json; charset=utf-8",
            )
            return
        if not _allow_check(self._ip()):
            self._send(
                429,
                json.dumps({"ok": False, "error": "Too many Q&A sessions."}).encode(
                    "utf-8"
                ),
                "application/json; charset=utf-8",
            )
            return
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            mode = str(req.get("mode") or "").strip()
            report = req.get("report")
            if not isinstance(report, dict):
                raise g7ai.G7AIError("缺少当前报告。")
            result = G7AI_STORE.create(
                mode,
                report,
                client_key=self._ip(),
            )
            result["ok"] = True
            self._send(
                200,
                json.dumps(result, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send(
                400,
                json.dumps({"ok": False, "error": "Invalid JSON."}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except g7ai.SessionQuotaExceeded as exc:
            self._send(
                429,
                json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode(
                    "utf-8"
                ),
                "application/json; charset=utf-8",
            )
        except g7ai.G7AIError as exc:
            self._send(
                400,
                json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode(
                    "utf-8"
                ),
                "application/json; charset=utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            self._send(
                500,
                json.dumps(
                    {"ok": False, "error": "The Q&A session could not be created."}
                ).encode("utf-8"),
                "application/json; charset=utf-8",
            )

    def _post_g7ai_ask(self):
        """Answer from the current in-memory report context and return citations."""
        n = int(self.headers.get("Content-Length", 0))
        if n > 32_000:
            self._send(
                413,
                json.dumps({"ok": False, "error": "Question payload is too large."}).encode(
                    "utf-8"
                ),
                "application/json; charset=utf-8",
            )
            return
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            session_id = str(req.get("session_id") or "").strip()
            question = str(req.get("question") or "").strip()
            if not session_id:
                raise g7ai.SessionNotFound("缺少会话编号。")
            result = G7AI_STORE.ask(
                session_id,
                question,
                client_key=self._ip(),
                regenerate=bool(req.get("regenerate")),
            )
            result["ok"] = True
            self._send(
                200,
                json.dumps(result, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send(
                400,
                json.dumps({"ok": False, "error": "Invalid JSON."}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except g7ai.SessionNotFound as exc:
            self._send(
                410,
                json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode(
                    "utf-8"
                ),
                "application/json; charset=utf-8",
            )
        except (g7ai.TurnLimitExceeded, g7ai.ClientLimitExceeded) as exc:
            self._send(
                429,
                json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode(
                    "utf-8"
                ),
                "application/json; charset=utf-8",
            )
        except g7ai.G7AIError as exc:
            self._send(
                400,
                json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode(
                    "utf-8"
                ),
                "application/json; charset=utf-8",
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send(
                400,
                json.dumps({"ok": False, "error": "Invalid JSON."}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            self._send(
                500,
                json.dumps(
                    {"ok": False, "error": "The answer could not be generated."}
                ).encode("utf-8"),
                "application/json; charset=utf-8",
            )

    def _post_g7ai_clear(self):
        """Delete the current anonymous in-memory Q&A session."""
        n = int(self.headers.get("Content-Length", 0))
        if n > 4_096:
            self._send(
                413,
                json.dumps({"ok": False, "error": "Payload is too large."}).encode(
                    "utf-8"
                ),
                "application/json; charset=utf-8",
            )
            return
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            cleared = G7AI_STORE.clear(str(req.get("session_id") or ""))
            self._send(
                200,
                json.dumps({"ok": True, "cleared": cleared}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            self._send(
                400,
                json.dumps({"ok": False, "error": "The Q&A session could not be cleared."}).encode(
                    "utf-8"
                ),
                "application/json; charset=utf-8",
            )

    def _send_g803_error(self, exc):
        status = (
            exc.status
            if isinstance(exc, g8_03_contracts.G803Error)
            else 500
        )
        self._send(
            status,
            json.dumps(
                g8_03_contracts.error_payload(exc),
                ensure_ascii=False,
            ).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def _post_g8_03_session(self):
        n = int(self.headers.get("Content-Length", 0))
        if n > 2_000_000:
            self._send_g803_error(
                g8_03_contracts.PayloadTooLarge("报告内容过大。")
            )
            return
        raw = self.rfile.read(n)
        if self.headers.get("Authorization"):
            self._send_g803_error(
                g8_03_contracts.ContractError(
                    "创建会话不得携带 API Key。",
                    code="key_in_session_create",
                )
            )
            return
        if not _allow_check(self._ip()):
            self._send_g803_error(
                g8_03_contracts.LimitExceeded("会话创建请求过多，请稍后再试。")
            )
            return
        try:
            payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict):
                raise g8_03_contracts.ContractError(
                    "请求体必须是 JSON 对象。",
                    code="body_invalid",
                )
            if any(
                key in payload
                for key in ("api_key", "key", "authorization", "Authorization")
            ):
                raise g8_03_contracts.ContractError(
                    "创建会话不得携带 API Key。",
                    code="key_in_session_create",
                )
            result = G803_SERVICE.create_session(
                payload,
                client_key=self._ip(),
            )
            self._send(
                200,
                json.dumps(result, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send_g803_error(
                g8_03_contracts.ContractError(
                    "请求格式无效。",
                    code="invalid_json",
                )
            )
        except g8_03_contracts.G803Error as exc:
            self._send_g803_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g803_error(exc)

    def _post_g8_03_ask(self):
        n = int(self.headers.get("Content-Length", 0))
        if n > 32_000:
            self._send_g803_error(
                g8_03_contracts.PayloadTooLarge("问题请求过大。")
            )
            return
        try:
            payload = json.loads(self.rfile.read(n).decode("utf-8"))
            api_key = g8_03_contracts.extract_bearer_key(
                self.headers.get("Authorization")
            )
            result = G803_SERVICE.ask(
                payload,
                client_key=self._ip(),
                api_key=api_key,
            )
            self._send(
                200,
                json.dumps(result, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send_g803_error(
                g8_03_contracts.ContractError(
                    "请求格式无效。",
                    code="invalid_json",
                )
            )
        except g8_03_contracts.G803Error as exc:
            self._send_g803_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g803_error(exc)

    def _post_g8_03_clear(self):
        n = int(self.headers.get("Content-Length", 0))
        if n > 4_096:
            self._send_g803_error(
                g8_03_contracts.PayloadTooLarge("请求内容过大。")
            )
            return
        try:
            payload = json.loads(self.rfile.read(n).decode("utf-8"))
            if not isinstance(payload, dict):
                raise g8_03_contracts.ContractError(
                    "请求体必须是 JSON 对象。",
                    code="body_invalid",
                )
            result = {
                "ok": True,
                "cleared": G803_SERVICE.clear(
                    str(payload.get("session_id") or ""),
                    client_key=self._ip(),
                ),
                "key_persisted": False,
            }
            self._send(
                200,
                json.dumps(result, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send_g803_error(
                g8_03_contracts.ContractError(
                    "请求格式无效。",
                    code="invalid_json",
                )
            )
        except g8_03_contracts.G803Error as exc:
            self._send_g803_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g803_error(exc)

    def _g801_origin(self):
        host = str(self.headers.get("Host") or "").strip()
        scheme = "http"
        if self._is_trusted_proxy():
            forwarded = str(
                self.headers.get("X-Forwarded-Proto") or ""
            ).split(",", 1)[0].strip().lower()
            if forwarded in {"http", "https"}:
                scheme = forwarded
        else:
            public = urlsplit(PUBLIC_BASE_URL)
            if public.netloc.lower() == host.lower() and public.scheme in {"http", "https"}:
                scheme = public.scheme
        return f"{scheme}://{host}" if host else ""

    def _g801_secure_cookie(self):
        if _is_production() or _force_secure_cookie():
            return True
        return self._g801_origin().startswith("https://")

    def _g801_token(self):
        return g8_01_auth.parse_cookie_token(
            self.headers.get("Cookie")
        )

    def _g801_service(self):
        return _get_g801_service()

    def _send_g801_json(self, status, payload, *, cookie=None):
        headers = {"X-Content-Type-Options": "nosniff"}
        if cookie is not None:
            headers["Set-Cookie"] = cookie
        self._send(
            status,
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
            headers=headers,
        )

    def _send_g801_error(self, exc):
        if isinstance(exc, (g8_01_service.G801Error, g8_01_auth.AuthError)):
            status = exc.status
            code = exc.code
            message = str(exc)
        else:
            status = 500
            code = "internal_error"
            message = "服务暂时不可用。"
        self._send_g801_json(
            status,
            {"ok": False, "error": message, "code": code},
        )

    def _send_g805_json(self, status, payload):
        self._send(
            status,
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
            headers={"X-Content-Type-Options": "nosniff"},
        )

    def _send_g804_json(self, status, payload):
        self._send(
            status,
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
            headers={"X-Content-Type-Options": "nosniff"},
        )

    def _send_g804_error(self, status, message, code):
        self._send_g804_json(
            status,
            {"ok": False, "error": message, "code": code},
        )

    def _get_g804_citations(self):
        query = parse_qs(urlsplit(self.path).query)
        dimensions = query.get("dimension") or []
        if (
            len(dimensions) != 1
            or dimensions[0] not in g8_04_corpus_adapter.QUERY_DIMENSIONS
        ):
            self._send_g804_error(
                400,
                "请选择有效的报告维度。",
                "invalid_dimension",
            )
            return
        raw_limit = (query.get("limit") or ["4"])[0]
        try:
            limit = int(raw_limit)
        except ValueError:
            self._send_g804_error(
                400,
                "limit 必须是整数。",
                "invalid_limit",
            )
            return
        if limit < 1:
            self._send_g804_error(
                400,
                "limit 必须大于 0。",
                "invalid_limit",
            )
            return
        limit = min(limit, g8_04_corpus_adapter.MAX_LIMIT)
        try:
            items = g8_04_corpus_adapter.select_g804_evidence(
                {},
                dimensions[0],
                limit,
            )
        except ValueError:
            self._send_g804_error(
                400,
                "查询参数无效。",
                "invalid_request",
            )
            return
        except Exception as exc:  # noqa: BLE001
            self._send_g804_json(
                200,
                {
                    "ok": False,
                    "enabled": False,
                    "available": False,
                    "reason": "corpus_temporarily_unavailable",
                    "dimension": dimensions[0],
                    "limit": limit,
                    "items": [],
                },
            )
            return
        self._send_g804_json(
            200,
            {
                "ok": True,
                "enabled": bool(items),
                "available": bool(items),
                "dimension": dimensions[0],
                "limit": limit,
                "items": items,
            },
        )

    def _send_g805_error(self, exc):
        if isinstance(exc, g8_05_contracts.G805Error):
            status = exc.status
            code = exc.code
            message = str(exc)
        else:
            status = 500
            code = "internal_error"
            message = "服务暂时不可用。"
        self._send_g805_json(
            status,
            {"ok": False, "error": message, "code": code},
        )

    def _read_g805_json(self, limit=g8_05_contracts.MAX_BODY_BYTES):
        raw_length = str(self.headers.get("Content-Length") or "0")
        try:
            length = int(raw_length)
        except ValueError as exc:
            raise g8_05_contracts.G805Error(
                "请求长度无效。",
                code="invalid_request",
            ) from exc
        if length < 0:
            raise g8_05_contracts.G805Error(
                "请求长度无效。",
                code="invalid_request",
            )
        if length > limit:
            raise g8_05_contracts.G805Error(
                "请求内容过大。",
                code="payload_too_large",
                status=413,
            )
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8")) if raw else {}
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise g8_05_contracts.G805Error(
                "请求格式无效。",
                code="invalid_request",
            ) from exc
        if not isinstance(payload, dict):
            raise g8_05_contracts.G805Error(
                "请求体必须是 JSON 对象。",
                code="invalid_request",
            )
        return payload

    def _post_g8_05_rhythm(self):
        try:
            payload = self._read_g805_json()
            self._send_g805_json(
                200,
                g8_05_rhythm.build_rhythm(payload),
            )
        except g8_05_contracts.G805Error as exc:
            self._send_g805_error(exc)
        except (TypeError, ValueError) as exc:
            self._send_g805_error(
                g8_05_contracts.G805Error(
                    "节律查询参数无效。",
                    code="invalid_request",
                )
            )
        except Exception as exc:  # noqa: BLE001
            self._send_g805_error(exc)

    def _post_g8_05_pair_sync(self):
        try:
            payload = self._read_g805_json()
            self._send_g805_json(
                200,
                g8_05_pair_tool.build_pair_sync(payload),
            )
        except g8_05_contracts.G805Error as exc:
            self._send_g805_error(exc)
        except (TypeError, ValueError) as exc:
            self._send_g805_error(
                g8_05_contracts.G805Error(
                    "双人同频参数无效。",
                    code="invalid_request",
                )
            )
        except Exception as exc:  # noqa: BLE001
            self._send_g805_error(exc)

    def _read_g801_json(self, limit=64 * 1024):
        n = int(self.headers.get("Content-Length", 0))
        if n > limit:
            raise g8_01_service.G801Error(
                "请求内容过大。",
                code="payload_too_large",
                status=413,
            )
        raw = self.rfile.read(n)
        try:
            payload = json.loads(raw.decode("utf-8")) if raw else {}
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise g8_01_service.G801Error(
                "请求格式无效。",
                code="invalid_request",
            ) from exc
        if not isinstance(payload, dict):
            raise g8_01_service.G801Error(
                "请求体必须是 JSON 对象。",
                code="invalid_request",
            )
        return payload

    def _g801_public_session(self, payload):
        token = str(payload.pop("token", "") or "")
        cookie = (
            g8_01_auth.session_cookie(
                token,
                secure=self._g801_secure_cookie(),
            )
            if token
            else None
        )
        self._send_g801_json(200, payload, cookie=cookie)

    def _post_g8_01_register(self):
        try:
            payload = self._read_g801_json()
            result = self._g801_service().register(
                payload,
                headers=self.headers,
                client_key=self._ip(),
                request_origin=self._g801_origin(),
                current_token=self._g801_token(),
            )
            self._g801_public_session(result)
        except (g8_01_service.G801Error, g8_01_auth.AuthError) as exc:
            self._send_g801_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g801_error(exc)

    def _post_g8_01_login(self):
        try:
            payload = self._read_g801_json()
            result = self._g801_service().login(
                payload,
                headers=self.headers,
                client_key=self._ip(),
                request_origin=self._g801_origin(),
                current_token=self._g801_token(),
            )
            self._g801_public_session(result)
        except (g8_01_service.G801Error, g8_01_auth.AuthError) as exc:
            self._send_g801_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g801_error(exc)

    def _post_g8_01_logout(self):
        try:
            self._read_g801_json(4096)
            result = self._g801_service().logout(
                self._g801_token(),
                headers=self.headers,
                request_origin=self._g801_origin(),
                client_key=self._ip(),
            )
            self._send_g801_json(
                200,
                result,
                cookie=g8_01_auth.cleared_session_cookie(
                    secure=self._g801_secure_cookie()
                ),
            )
        except (g8_01_service.G801Error, g8_01_auth.AuthError) as exc:
            self._send_g801_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g801_error(exc)

    def _post_g8_01_logout_all(self):
        try:
            self._read_g801_json(4096)
            result = self._g801_service().logout_all(
                self._g801_token(),
                headers=self.headers,
                request_origin=self._g801_origin(),
                client_key=self._ip(),
            )
            self._send_g801_json(
                200,
                result,
                cookie=g8_01_auth.cleared_session_cookie(
                    secure=self._g801_secure_cookie()
                ),
            )
        except (g8_01_service.G801Error, g8_01_auth.AuthError) as exc:
            self._send_g801_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g801_error(exc)

    def _post_g8_01_history(self):
        try:
            payload = self._read_g801_json()
            result = self._g801_service().save_history(
                payload,
                headers=self.headers,
                client_key=self._ip(),
                request_origin=self._g801_origin(),
                token=self._g801_token(),
            )
            self._send_g801_json(200, result)
        except (g8_01_service.G801Error, g8_01_auth.AuthError) as exc:
            self._send_g801_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g801_error(exc)

    def _post_g8_01_history_clear(self):
        try:
            self._read_g801_json(4096)
            result = self._g801_service().clear_history(
                headers=self.headers,
                client_key=self._ip(),
                request_origin=self._g801_origin(),
                token=self._g801_token(),
            )
            self._send_g801_json(200, result)
        except (g8_01_service.G801Error, g8_01_auth.AuthError) as exc:
            self._send_g801_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g801_error(exc)

    def _post_g8_01_account_delete(self):
        try:
            payload = self._read_g801_json()
            result = self._g801_service().delete_account(
                payload,
                headers=self.headers,
                client_key=self._ip(),
                request_origin=self._g801_origin(),
                token=self._g801_token(),
            )
            self._send_g801_json(
                200,
                result,
                cookie=g8_01_auth.cleared_session_cookie(
                    secure=self._g801_secure_cookie()
                ),
            )
        except (g8_01_service.G801Error, g8_01_auth.AuthError) as exc:
            self._send_g801_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g801_error(exc)

    def _get_g8_01_me(self):
        try:
            result = self._g801_service().me(
                self._g801_token(),
                client_key=self._ip(),
            )
            self._send_g801_json(200, result)
        except (g8_01_service.G801Error, g8_01_auth.AuthError) as exc:
            self._send_g801_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g801_error(exc)

    def _get_g8_01_history(self):
        try:
            query = parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            limit_text = str((query.get("limit") or ["20"])[0])
            try:
                limit = int(limit_text)
            except ValueError:
                limit = 20
            result = self._g801_service().list_history(
                token=self._g801_token(),
                limit=limit,
                cursor=str((query.get("cursor") or [""])[0]),
                client_key=self._ip(),
            )
            self._send_g801_json(200, result)
        except (g8_01_service.G801Error, g8_01_auth.AuthError, g8_01_store.StoreError) as exc:
            self._send_g801_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g801_error(exc)

    def _get_g8_01_history_item(self, record_id):
        try:
            result = self._g801_service().get_history(
                record_id,
                token=self._g801_token(),
                client_key=self._ip(),
            )
            self._send_g801_json(200, result)
        except (g8_01_service.G801Error, g8_01_auth.AuthError) as exc:
            self._send_g801_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g801_error(exc)

    def _patch_g8_01_history(self, record_id):
        try:
            payload = self._read_g801_json()
            result = self._g801_service().update_history(
                record_id,
                payload,
                headers=self.headers,
                client_key=self._ip(),
                request_origin=self._g801_origin(),
                token=self._g801_token(),
            )
            self._send_g801_json(200, result)
        except (g8_01_service.G801Error, g8_01_auth.AuthError) as exc:
            self._send_g801_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g801_error(exc)

    def _delete_g8_01_history(self, record_id):
        try:
            self._read_g801_json(4096)
            result = self._g801_service().delete_history(
                record_id,
                headers=self.headers,
                client_key=self._ip(),
                request_origin=self._g801_origin(),
                token=self._g801_token(),
            )
            self._send_g801_json(200, result)
        except (g8_01_service.G801Error, g8_01_auth.AuthError) as exc:
            self._send_g801_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._send_g801_error(exc)

    def _post_six_dim_preview(self):
        """Internal-only full six-dimension report preview.

        This route is off unless ENABLE_EN_SIX_DIM_PREVIEW=1. It does not create
        an order, persist birth data, or alter the existing public report flow.
        """
        if not EN_SIX_DIM_PREVIEW_ENABLED:
            self._send(404, b"not found", "text/plain; charset=utf-8")
            return
        n = int(self.headers.get("Content-Length", 0))
        if n > _MAXBODY:
            self._send(413, json.dumps({"ok": False, "error": "Too large."}).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        ip = self._ip()
        if not _allow_check(ip):
            self._send(429, json.dumps({"ok": False, "error": "Too many previews."}).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            person_a = _six_dim_birth(
                req.get("a"),
                person_id="A",
                role="self",
                default_gender="女",
            )
            person_b = _six_dim_birth(
                req.get("b"),
                person_id="B",
                role="partner",
                default_gender="男",
            )
            import en_six_dim_report

            report = en_six_dim_report.build_report(person_a, person_b)
            payload = {
                "ok": True,
                "version": report["version"],
                "metadata": report["metadata"],
                "dimensions": report["dimensions"],
                "full_text": report["full_text"],
                "zh_audit": report["zh_audit"],
            }
        except ValueError:
            self._send(400, json.dumps({"ok": False, "error": "Invalid birth input."}).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        except Exception as e:  # noqa: BLE001
            self._send(500, json.dumps({"ok": False, "error": "Could not generate preview."}).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        self._send(200, json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _post_order(self):
        """收一单：校验 → 落盘 /home/ubuntu/app/orders/TC-XXXX.json → 回单号。"""
        n = int(self.headers.get("Content-Length", 0))
        ip = self._ip()
        if n > _MAXBODY:
            self._send(413, json.dumps({"ok": False, "error": "Order too large."}).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        if not _allow_order(ip):
            self._send(429, json.dumps({"ok": False, "error": "Too many orders from here in an hour. Write to us instead."}).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        raw = self.rfile.read(n)
        try:
            req = json.loads(raw.decode("utf-8"))
        except Exception:  # noqa: BLE001
            self._send(400, json.dumps({"ok": False, "error": "Could not read that form."}).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        order, err = _check_order(req)
        if err:
            self._send(400, json.dumps({"ok": False, "error": err}).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        try:
            ref = _new_ref()
            body = {
                "ref": ref,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "a": order["a"], "b": order["b"],
                "email": order["email"], "note": order["note"],
                "status": "new",
            }
            path = ORDERS / (ref + ".json")
            fd = os.open(str(path), os.O_WRONLY | os.O_CREAT, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(body, f, ensure_ascii=False, indent=2)
            # 让 ubuntu 用户能读到订单（运维要去捞单），root 服务仍可写
            try:
                import pwd
                pw = pwd.getpwnam("ubuntu")
                os.chown(str(path), pw.pw_uid, pw.pw_gid)
                os.chmod(str(path), 0o640)
            except Exception:  # noqa: BLE001
                pass
        except Exception as e:  # noqa: BLE001
            self._send(500, json.dumps({"ok": False, "error": "Could not save the order."}).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        _bump_free()
        _persist_six_dim_shadow(ref, order)
        self._send(200, json.dumps({"ok": True, "ref": ref}).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _post_analyze(self):
        n = int(self.headers.get("Content-Length", 0))
        ip_now = self._ip()
        if n > _MAXBODY:
            self._send(413, json.dumps({"error": "提交内容过大"}, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        if not _allow(ip_now):
            self._send(429, json.dumps({"error": "点得有点快，歇一分钟再来"}, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        raw = self.rfile.read(n)
        try:
            req = json.loads(raw.decode("utf-8"))
            out = skill.main(req)
            self._send(200, json.dumps(out, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError, KeyError, TypeError):
            self._send(
                400,
                json.dumps({"error": "输入格式有误，请检查出生日期、时间与地点后重试。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except Exception:  # noqa: BLE001
            self._send(
                500,
                json.dumps({"error": "服务暂时不可用，请稍后再试。"}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )

    def log_request(self, code="-", size="-"):
        route = _log_route(getattr(self, "path", ""))
        error = sys.exc_info()[0]
        suffix = f" {error.__name__}" if error else ""
        _log(f"HTTP {route} {int(code) if isinstance(code, int) else '-'}{suffix}")

    def log_message(self, fmt, *args):
        # BaseHTTPRequestHandler includes the raw request line in errors.
        pass


class LocalHTTPServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        _log(f"HTTP /<other> - {sys.exc_info()[0].__name__}")


if __name__ == "__main__":
    try:
        validate_production_config()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr, flush=True)
        sys.exit(2)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    host = os.environ.get("ZIPING_BIND_HOST", "").strip() or "127.0.0.1"
    with LocalHTTPServer((host, port), H) as server:
        print("http://%s:%d" % server.server_address[:2], flush=True)
        server.serve_forever()
