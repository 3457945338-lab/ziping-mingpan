# -*- coding: utf-8 -*-
"""Self-contained report export and expiring, redacted share pages."""
from __future__ import annotations

import copy
import hmac
import html
import re
import secrets
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone

import chart_method


MAX_REPORT_BYTES = 4 * 1024 * 1024
DEFAULT_TTL_SECONDS = 24 * 60 * 60
_PRIVATE_KEYS = {
    "_chart_method",
    "_clock_text",
    "birth",
    "browser_session",
    "browserSession",
    "client_ip",
    "file_path",
    "full_name",
    "ip",
    "report_id",
    "reportId",
    "session_id",
    "sessionId",
    "source_file",
    "source_path",
    "storage",
    "storage_key",
    "user_name",
}
_SHARE_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{22}$")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?86[\s-]?)?1[3-9]\d(?:[\s-]?\d){8}(?!\d)")
_ID_CARD_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
_EMAIL_RE = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,120}\.[A-Za-z]{2,12}(?![A-Za-z0-9.-])")


class ReportExportError(ValueError):
    pass


class UnknownShare(ReportExportError):
    pass


class ExpiredShare(ReportExportError):
    pass


class ShareLimitExceeded(ReportExportError):
    pass


class RevokeDenied(ReportExportError):
    pass


def _dimensions(report: dict) -> dict:
    dimensions = report.get("dimensions")
    if isinstance(dimensions, dict) and dimensions:
        return dimensions
    nested = (report.get("report") or {}).get("dimensions")
    return nested if isinstance(nested, dict) else {}


def report_kind(report: dict) -> str:
    if not isinstance(report, dict) or not _dimensions(report):
        raise ReportExportError("当前报告缺少 13 维正文。")
    return "pair" if isinstance(report.get("people"), dict) else "single"


def _collect_births(value, found: list[dict]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "birth" and isinstance(child, dict):
                found.append(child)
            else:
                _collect_births(child, found)
    elif isinstance(value, list):
        for child in value:
            _collect_births(child, found)


def _date_terms(birth: dict) -> list[str]:
    try:
        year = int(birth.get("y"))
        month = int(birth.get("m"))
        day = int(birth.get("d"))
    except (TypeError, ValueError):
        return []
    return [
        f"{year}年{month}月{day}日",
        f"{year} 年 {month} 月 {day} 日",
        f"{year}-{month:02d}-{day:02d}",
        f"{year}/{month:02d}/{day:02d}",
        f"{year}.{month:02d}.{day:02d}",
    ]


def _birth_time_terms(birth: dict) -> list[str]:
    parts = chart_method.clock_parts(birth.get("h"))
    if parts is None:
        return []
    hour, minute = parts
    terms = [
        f"{hour}时{minute:02d}分",
        f"{hour} 时 {minute:02d} 分",
        f"{hour:02d}:{minute:02d}",
    ]
    if minute == 0:
        terms.extend((f"{hour}时", f"{hour} 时"))
    explicit = str(birth.get("_clock_text") or birth.get("clock_time") or "").strip()
    if explicit:
        terms.append(explicit)
    raw = birth.get("h")
    if isinstance(raw, float) and not raw.is_integer():
        terms.append(str(raw))
    return terms


def _scrub_text(value: str, births: list[dict]) -> str:
    text = value
    for birth in births:
        city = str(birth.get("地点") or birth.get("city") or "").strip()
        dates = _date_terms(birth)
        for date in dates:
            pattern = re.compile(
                rf"(?:本报告对应的|你的|对方的)?出生信息(?:是|为)?\s*"
                rf"{re.escape(date)}[^。\n]{{0,100}}。?"
            )
            text = pattern.sub("出生信息已隐藏。", text)
        for name_key in ("name", "姓名"):
            name = str(birth.get(name_key) or "").strip()
            if name:
                text = text.replace(name, "姓名已隐藏")
        if city:
            text = text.replace(city, "出生地已隐藏")
        for date in dates:
            text = text.replace(date, "出生日期已隐藏")
        for timestamp in _birth_time_terms(birth):
            text = text.replace(timestamp, "出生时间已隐藏")
    text = _PHONE_RE.sub("手机号已隐藏", text)
    text = _ID_CARD_RE.sub("身份证号已隐藏", text)
    return _EMAIL_RE.sub("邮箱已隐藏", text)


def _sanitize_value(value, births: list[dict]):
    if isinstance(value, dict):
        return {
            key: _sanitize_value(child, births)
            for key, child in value.items()
            if key not in _PRIVATE_KEYS
        }
    if isinstance(value, list):
        return [_sanitize_value(child, births) for child in value]
    if isinstance(value, str):
        return _scrub_text(value, births)
    return copy.deepcopy(value)


def sanitize_report(report: dict) -> dict:
    report_kind(report)
    births: list[dict] = []
    _collect_births(report, births)
    return _sanitize_value(report, births)


def _private_terms(raw_report: dict) -> list[str]:
    births: list[dict] = []
    _collect_births(raw_report, births)
    terms: list[str] = []
    for birth in births:
        terms.extend(_date_terms(birth))
        terms.extend(_birth_time_terms(birth))
        for key in ("地点", "city", "name", "姓名"):
            value = str(birth.get(key) or "").strip()
            if value:
                terms.append(value)
    strings: list[str] = []

    def collect_strings(value) -> None:
        if isinstance(value, dict):
            for child in value.values():
                collect_strings(child)
        elif isinstance(value, list):
            for child in value:
                collect_strings(child)
        elif isinstance(value, str):
            strings.append(value)

    collect_strings(raw_report)
    for text in strings:
        for pattern in (_PHONE_RE, _ID_CARD_RE, _EMAIL_RE):
            terms.extend(match.group(0) for match in pattern.finditer(text))
    return sorted(set(terms), key=len, reverse=True)


def _assert_private_data_absent(rendered: str, raw_report: dict) -> None:
    leaked = [term for term in _private_terms(raw_report) if term in rendered]
    if leaked:
        raise ReportExportError("导出内容仍含原始隐私字段。")


def _e(value) -> str:
    return html.escape(str(value or ""), quote=True)


def _text(value) -> str:
    return _e(value).replace("\n", "<br>")


def _paragraphs(value) -> str:
    chunks = [chunk.strip() for chunk in str(value or "").split("\n") if chunk.strip()]
    return "".join(f"<p>{_e(chunk)}</p>" for chunk in chunks)


def _local_report(report: dict) -> dict:
    return report.get("report") if isinstance(report.get("report"), dict) else report


def _bazi_for(report: dict) -> dict:
    local = _local_report(report)
    bazi = local.get("bazi")
    return bazi if isinstance(bazi, dict) else {}


def _day_master(report: dict) -> str:
    local = _local_report(report)
    explicit = str(local.get("day_master") or "").strip()
    if explicit:
        return explicit[:1]
    day = (_bazi_for(local).get("pillars") or {}).get("日", "")
    return str(day)[:1] or "日主"


def _pillars_panel(report: dict, label: str = "") -> str:
    bazi = _bazi_for(report)
    pillars = bazi.get("pillars") if isinstance(bazi.get("pillars"), dict) else {}
    shishen = bazi.get("shishen") if isinstance(bazi.get("shishen"), dict) else {}
    if not pillars:
        return ""
    cards = []
    for position in ("年", "月", "日", "时"):
        value = str(pillars.get(position) or "")
        if not value:
            if position == "时":
                cards.append(
                    '<div class="pillar"><span>时柱</span><b>未提供</b>'
                    "<small>时辰未知</small></div>"
                )
            continue
        role = "日主" if position == "日" else (shishen.get(position) or "十神未返回")
        cards.append(
            '<div class="pillar"><span>%s柱</span><b>%s</b><small>%s</small></div>'
            % (_e(position), _e(value), _e(role))
        )
    heading = f"<h3>{_e(label)}</h3>" if label else ""
    return (
        '<section class="chart-card">%s'
        '<p class="chart-meta">%s日主 · 由报告事实生成，不含原始出生信息</p>'
        '<div class="pillars">%s</div></section>'
        % (heading, _e(_day_master(report)), "".join(cards))
    )


def _evidence_cards(items: list[dict]) -> str:
    if not items:
        return '<p class="muted">当前维度没有可展开的证据。</p>'
    cards = []
    for item in items:
        cards.append(
            '<article class="evidence" data-evidence-id="%s">'
            "<b>%s</b><span>%s</span><q>%s</q>"
            "<span>命中条件：%s</span><span>来源定位：%s</span></article>"
            % (
                _e(item.get("evidence_id")),
                _e(item.get("source_work") or item.get("source")),
                _e(item.get("source_section") or "原表未细分篇章"),
                _e(item.get("quote")),
                _e(item.get("condition")),
                _e(item.get("source_locator") or item.get("source")),
            )
        )
    return "".join(cards)


def _method_step(changes: dict, label: str) -> str:
    if not changes:
        return ""
    positions = ("年", "月", "日", "时")
    changed = set(changes.get("changed_pillars") or [])
    cells = []
    for position in positions:
        before = (changes.get("default_pillars") or {}).get(position) or "未提供"
        after = (changes.get("selected_pillars") or {}).get(position) or "未提供"
        delta = (
            "默认 %s → %s" % (before, after)
            if position in changed
            else "默认 %s" % before
        )
        cells.append(
            '<div><small>%s柱%s</small><b>%s</b><span>%s</span></div>'
            % (
                _e(position),
                " · 已变化" if position in changed else "",
                _e(after),
                _e(delta),
            )
        )
    summary = (
        "与当前默认相比，%s柱有变化。"
        % "、".join(sorted(changed))
        if changed
        else "四柱与当前默认一致。"
    )
    return (
        '<section class="method-trace"><h3>%s口径与四柱差异</h3>'
        "<p>%s</p><div class=\"method-compare\">%s</div></section>"
        % (_e(label), _e(summary), "".join(cells))
    )


def _method_panel(report: dict, *, summary: bool) -> str:
    local = _local_report(report)
    if "people" in report:
        methods = local.get("methods") or {}
        changes = report.get("method_changes") or {}
        labels = (
            ("a", "你", methods.get("a"), changes.get("a")),
            ("b", "对方", methods.get("b"), changes.get("b")),
        )
        lines = [
            '<div><span>%s</span><b>%s</b></div>'
            % (_e(label), _e((method or {}).get("label") or "当前默认 · 兼容旧结果"))
            for _key, label, method, _changes in labels
        ]
        traces = "" if summary else "".join(
            _method_step(item, label)
            for _key, label, _method, item in labels
        )
        return (
            '<section class="method-panel"><h3>排盘口径</h3>'
            '<div class="method-labels">%s</div>%s</section>'
            % ("".join(lines), traces)
        )

    method = local.get("method_used")
    label = (method or {}).get("label") or "当前默认 · 兼容旧结果"
    trace = "" if summary else _method_step(local.get("method_changes") or {}, "本盘")
    return (
        '<section class="method-panel"><h3>排盘口径</h3>'
        '<p>%s</p>%s</section>' % (_e(label), trace)
    )


def _claim_cards(claims: list[dict]) -> str:
    return "".join(
        '<article class="claim"><div class="meta"><span>%s · %s</span><span>%s</span></div><p>%s</p></article>'
        % (
            _e(claim.get("basis_label") or claim.get("basis")),
            _e(claim.get("kind")),
            _e(claim.get("claim_id")),
            _text(claim.get("text")),
        )
        for claim in claims
    )


def _single_content(report: dict, *, summary: bool) -> str:
    sections = []
    for item in _dimensions(report).values():
        claims = item.get("claims") if isinstance(item.get("claims"), list) else []
        if summary:
            preferred = {
                "action",
                "applied",
                "boundary",
                "closing",
                "decision",
                "final_check",
                "ninety_day_plan",
                "practice",
            }
            selected = [claim for claim in claims if claim.get("kind") in preferred][:3]
            if not selected and claims:
                selected = claims[:1]
            body = _claim_cards(selected)
            evidence = ""
        else:
            body = _claim_cards(claims)
            evidence_items = (item.get("evidence") or {}).get("items") or []
            evidence = (
                '<div class="evidence-grid"><h3>可回查证据 · %s 条</h3>%s</div>'
                % (len(evidence_items), _evidence_cards(evidence_items))
            )
        sections.append(
            '<section class="dimension"><div class="kicker">%s · %s</div>'
            "<h2>%s</h2>%s%s</section>"
            % (_e(item.get("code")), _e(item.get("key")), _e(item.get("label")), body, evidence)
        )
    return "".join(sections)


def _pair_content(report: dict, *, summary: bool) -> str:
    sections = []
    for item in _dimensions(report).values():
        if summary:
            body = "".join(
                '<div class="pair-block"><span>%s</span><p>%s</p></div>'
                % (label, _text(item.get(field)))
                for label, field in (
                    ("共同互动", "interaction"),
                    ("最容易卡住的地方", "friction"),
                    ("共同行动", "action"),
                    ("共同复盘", "joint_review"),
                    ("边界", "boundary"),
                )
                if item.get(field)
            )
            evidence = ""
        else:
            body = (
                '<div class="pair-people">'
                '<div><span>你的机制</span><p>%s</p></div>'
                '<div><span>对方的机制</span><p>%s</p></div></div>'
                '<div class="pair-block"><span>共同互动</span><p>%s</p></div>'
                '<div class="pair-block"><span>最容易卡住的地方</span><p>%s</p></div>'
                '<div class="pair-block"><span>共同行动</span><p>%s</p></div>'
                '<div class="pair-block"><span>共同复盘</span><p>%s</p></div>'
                '<div class="pair-block"><span>边界</span><p>%s</p></div>'
                % (
                    _text(item.get("a_mechanism")),
                    _text(item.get("b_mechanism")),
                    _text(item.get("interaction")),
                    _text(item.get("friction")),
                    _text(item.get("action")),
                    _text(item.get("joint_review")),
                    _text(item.get("boundary")),
                )
            )
            evidence_data = item.get("evidence") or {}
            a_items = ((evidence_data.get("a") or {}).get("items") or [])
            b_items = ((evidence_data.get("b") or {}).get("items") or [])
            evidence = (
                '<div class="evidence-grid"><h3>A 的可回查证据 · %s 条</h3>%s'
                "<h3>B 的可回查证据 · %s 条</h3>%s</div>"
                % (
                    len(a_items),
                    _evidence_cards(a_items),
                    len(b_items),
                    _evidence_cards(b_items),
                )
            )
        sections.append(
            '<section class="dimension"><div class="kicker">%s · %s</div>'
            "<h2>%s</h2>%s%s</section>"
            % (_e(item.get("code")), _e(item.get("key")), _e(item.get("label")), body, evidence)
        )
    return "".join(sections)


_STYLE = """
:root{color-scheme:light;--ink:#251b17;--muted:#6f625b;--line:#d9cdc4;--red:#9e2f20;--paper:#fffaf5}
*{box-sizing:border-box}body{margin:0;background:#eee7e1;color:var(--ink);font:16px/1.75 "Microsoft YaHei","PingFang SC",sans-serif}
.page{width:min(920px,calc(100% - 32px));margin:24px auto;padding:56px 64px;background:var(--paper);box-shadow:0 18px 60px #3d24131a}
.mast{border-bottom:2px solid var(--ink);padding-bottom:28px;margin-bottom:32px}.mast small,.kicker,.pillar span,.chart-meta{color:var(--muted);font-size:12px;letter-spacing:.08em}
h1{font:400 clamp(36px,6vw,58px)/1.08 Georgia,"Songti SC",serif;margin:8px 0 12px}h2{font:400 28px/1.25 Georgia,"Songti SC",serif;margin:8px 0 20px}h3{font-size:15px;margin:0 0 12px}
.privacy{border:1px solid var(--line);padding:10px 14px;color:var(--muted);font-size:13px}.chart-card{border:1px solid var(--line);padding:18px;margin:20px 0 34px;break-inside:avoid}
.pillars{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.pillar{background:#fff;border:1px solid var(--line);padding:14px}.pillar b{display:block;font:400 34px/1.2 Georgia,"Songti SC",serif;margin:8px 0}.pillar small{color:var(--muted)}
.method-panel{border:1px solid var(--line);padding:18px;margin:20px 0;background:#fffaf5}.method-panel h3{margin:0 0 10px}.method-panel p{margin:0;color:var(--muted);font-size:14px}.method-labels{display:grid;grid-template-columns:1fr 1fr;gap:10px}.method-labels>div{border:1px solid var(--line);padding:12px}.method-labels span,.method-labels b{display:block}.method-labels span{color:var(--muted);font-size:11px}.method-trace{margin-top:16px}.method-compare{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:10px}.method-compare>div{border:1px solid var(--line);padding:10px;background:#fff}.method-compare small,.method-compare b,.method-compare span{display:block}.method-compare small,.method-compare span{color:var(--muted);font-size:10px}
.dimension{padding:28px 0;border-top:1px solid var(--line);break-before:auto}.claim{padding:15px 0;border-bottom:1px solid #e8ded7;break-inside:avoid}.claim p{margin:8px 0 0;white-space:normal}.meta{display:flex;justify-content:space-between;gap:12px;color:var(--muted);font-size:11px}
.pair-people{display:grid;grid-template-columns:1fr 1fr;gap:16px}.pair-people>div,.pair-block{border:1px solid var(--line);padding:16px;break-inside:avoid}.pair-block{margin-top:10px}.pair-people span,.pair-block span{color:var(--red);font-size:12px}
.pair-people p,.pair-block p{margin:7px 0 0}.evidence-grid{margin-top:24px}.evidence{border:1px solid var(--line);background:#fff;padding:14px;margin:10px 0;break-inside:avoid}.evidence b,.evidence span,.evidence q{display:block;margin-bottom:6px}.evidence q{font-size:15px}.muted{color:var(--muted)}
.foot{margin-top:36px;padding-top:18px;border-top:1px solid var(--line);color:var(--muted);font-size:12px}
@page{size:A4;margin:14mm}@media print{body{background:#fff}.page{width:auto;margin:0;padding:0;box-shadow:none}.dimension{break-before:page}.dimension:first-of-type{break-before:auto}.chart-card,.claim,.evidence,.pair-block{break-inside:avoid}a{color:inherit;text-decoration:none}}
@media(max-width:640px){.page{width:100%;margin:0;padding:28px 20px}.pillars{grid-template-columns:repeat(2,1fr)}.pair-people{grid-template-columns:1fr}.method-labels{grid-template-columns:1fr}.method-compare{grid-template-columns:repeat(2,1fr)}h1{font-size:38px}}
"""


def _document(title: str, report: dict, content: str, *, share: bool, summary: bool = False) -> str:
    kind = report_kind(report)
    local = _local_report(report)
    metadata = local.get("metadata") or report.get("metadata") or {}
    if kind == "pair":
        people = report.get("people") or {}
        day_line = "%s日主 × %s日主" % (
            _e(_day_master(people.get("a") or {})),
            _e(_day_master(people.get("b") or {})),
        )
        charts = (
            _pillars_panel(people.get("a") or {}, "A · 你的四柱")
            + _pillars_panel(people.get("b") or {}, "B · 对方的四柱")
        )
        count_line = (
            "%s 维共同互动 · 只保留核心建议与边界"
            % _e(metadata.get("dimension_count") or len(_dimensions(report)))
            if summary
            else "%s 维共同互动 · %s 字"
            % (
                _e(metadata.get("dimension_count") or len(_dimensions(report))),
                _e(metadata.get("word_count") or ""),
            )
        )
    else:
        day_line = "%s日主" % _e(_day_master(report))
        charts = _pillars_panel(report)
        count_line = (
            "%s 维 · 只保留核心建议与边界"
            % _e(metadata.get("dimension_count") or len(_dimensions(report)))
            if summary
            else "%s 维 · %s 段正文 · %s 条证据"
            % (
                _e(metadata.get("dimension_count") or len(_dimensions(report))),
                _e(metadata.get("claim_items") or ""),
                _e(metadata.get("evidence_items") or ""),
            )
        )
    method_panel = _method_panel(report, summary=summary)
    subtitle = "脱敏分享摘要" if share and not charts else ("脱敏分享" if share else "离线完整报告")
    return (
        "<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="robots" content="noindex,nofollow,noarchive">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'\">"
        "<title>%s</title><style>%s</style></head><body><main class=\"page\">"
        '<header class="mast"><small>子平命盘 · 十三维综合报告 · %s</small>'
        "<h1>%s</h1><p>%s</p><p class=\"privacy\">本页由报告事实生成，不含姓名、"
        "原始出生日期、出生时间或出生城市。分享链接仅保留脱敏副本。</p></header>"
        "%s%s%s<footer class=\"foot\">生成时间：%s。命盘内容用于自我观察，"
        "不替代医疗、法律、财务或安全专业意见。</footer></main></body></html>"
        % (
            _e(title),
            _STYLE,
            _e(subtitle),
            _e(title),
            "%s · %s" % (day_line, count_line),
            charts,
            method_panel,
            content,
            _e(datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")),
        )
    )


def render_export_html(report: dict) -> str:
    kind = report_kind(report)
    safe = sanitize_report(report)
    title = "A/B 双盘对照报告" if kind == "pair" else "单盘十三维报告"
    content = _pair_content(safe, summary=False) if kind == "pair" else _single_content(safe, summary=False)
    rendered = _document(title, safe, content, share=False)
    _assert_private_data_absent(rendered, report)
    return rendered


def render_share_html(report: dict, mode: str) -> str:
    if mode not in {"full", "summary"}:
        raise ReportExportError("分享范围必须是 full 或 summary。")
    kind = report_kind(report)
    safe = sanitize_report(report)
    if mode == "summary":
        safe.pop("bazi", None)
        safe.pop("method_changes", None)
        for person in (safe.get("people") or {}).values():
            if isinstance(person, dict):
                person.pop("bazi", None)
                if isinstance(person.get("report"), dict):
                    person["report"].pop("bazi", None)
                    person["report"].pop("method_changes", None)
    title = "A/B 双盘脱敏分享" if kind == "pair" else "单盘脱敏分享"
    content = (
        _pair_content(safe, summary=mode == "summary")
        if kind == "pair"
        else _single_content(safe, summary=mode == "summary")
    )
    rendered = _document(title, safe, content, share=True, summary=mode == "summary")
    _assert_private_data_absent(rendered, report)
    return rendered


def export_filename(report: dict) -> str:
    kind = report_kind(report)
    stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M")
    label = "双盘对照" if kind == "pair" else "单盘十三维"
    return f"子平命盘-{label}-{stamp}.html"


@dataclass
class ShareRecord:
    html: str
    mode: str
    expires_at: float
    revoke_token: str
    client_key: str
    revoked: bool = False


class ShareStore:
    def __init__(
        self,
        *,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
        max_global: int = 200,
        max_per_client: int = 8,
    ) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_global = max_global
        self.max_per_client = max_per_client
        self._items: dict[str, ShareRecord] = {}
        self._lock = threading.Lock()

    def _cleanup(self, now: float) -> None:
        stale = [
            token
            for token, item in self._items.items()
            if item.expires_at + DEFAULT_TTL_SECONDS < now
        ]
        for token in stale:
            self._items.pop(token, None)

    def create(self, report: dict, mode: str, client_key: str) -> dict:
        page = render_share_html(report, mode)
        now = time.time()
        with self._lock:
            self._cleanup(now)
            active = [item for item in self._items.values() if item.expires_at > now and not item.revoked]
            if len(active) >= self.max_global:
                raise ShareLimitExceeded("当前分享数量已达上限，请稍后再试。")
            if sum(item.client_key == client_key and item.expires_at > now and not item.revoked for item in active) >= self.max_per_client:
                raise ShareLimitExceeded("当前设备创建的分享过多，请先撤销旧链接。")
            token = secrets.token_urlsafe(16)
            revoke_token = secrets.token_urlsafe(24)
            expires_at = now + self.ttl_seconds
            self._items[token] = ShareRecord(
                html=page,
                mode=mode,
                expires_at=expires_at,
                revoke_token=revoke_token,
                client_key=client_key,
            )
        return {
            "token": token,
            "url": f"/share/{token}",
            "expires_at": datetime.fromtimestamp(expires_at, timezone.utc).isoformat(),
            "revoke_token": revoke_token,
            "mode": mode,
        }

    def get(self, token: str) -> ShareRecord:
        if not _SHARE_TOKEN_RE.fullmatch(token):
            raise UnknownShare("分享不存在。")
        with self._lock:
            item = self._items.get(token)
            if item is None:
                raise UnknownShare("分享不存在。")
            if item.revoked or item.expires_at <= time.time():
                raise ExpiredShare("分享已失效。")
            return item

    def revoke(self, token: str, revoke_token: str) -> None:
        if not _SHARE_TOKEN_RE.fullmatch(token):
            raise UnknownShare("分享不存在。")
        with self._lock:
            item = self._items.get(token)
            if item is None:
                raise UnknownShare("分享不存在。")
            if item.revoked or item.expires_at <= time.time():
                raise ExpiredShare("分享已失效。")
            if not hmac.compare_digest(item.revoke_token, str(revoke_token or "")):
                raise RevokeDenied("撤销口令不正确。")
            item.revoked = True

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
