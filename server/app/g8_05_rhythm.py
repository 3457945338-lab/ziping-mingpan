"""Deterministic chart rhythm lookup for G8-05."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import chart_method
import skill
from g8_05_contracts import (
    G805Error,
    build_single,
    element_counts,
    normalize_person,
    parse_at,
    report_citations,
)


JIE_NAMES = (
    "立春",
    "惊蛰",
    "清明",
    "立夏",
    "芒种",
    "小暑",
    "立秋",
    "白露",
    "寒露",
    "立冬",
    "大雪",
    "小寒",
)

JIE_NAMES_EN = (
    "Lichun (Start of Spring)",
    "Jingzhe (Awakening of Insects)",
    "Qingming (Clear and Bright)",
    "Lixia (Start of Summer)",
    "Mangzhong (Grain in Ear)",
    "Xiaoshu (Minor Heat)",
    "Liqiu (Start of Autumn)",
    "Bailu (White Dew)",
    "Hanlu (Cold Dew)",
    "Lidong (Start of Winter)",
    "Daxue (Major Snow)",
    "Xiaohan (Minor Cold)",
)

_ELEMENT_EN = {"木": "Wood", "火": "Fire", "土": "Earth", "金": "Metal", "水": "Water"}


def _yongshen_en(text: str) -> str:
    found = [word for char, word in _ELEMENT_EN.items() if char in str(text or "")]
    if found:
        return f"Favourable elements: {', '.join(found)} (verify full chart conditions in the 13-dimension report)."
    return "No single useful-element shorthand was returned; review full chart conditions in the complete report."


def _next_jie(at: datetime) -> dict[str, Any]:
    instant = at.astimezone(timezone.utc)
    candidates = [
        (chart_method.solar_term_utc(year, index), index)
        for year in (instant.year - 1, instant.year, instant.year + 1)
        for index in range(12)
    ]
    term_utc, index = min(
        item for item in candidates if item[0] >= instant
    )
    local = term_utc.astimezone(at.tzinfo)
    return {
        "name": JIE_NAMES[index],
        "name_en": JIE_NAMES_EN[index],
        "at": local.isoformat(timespec="seconds"),
        "at_utc": term_utc.isoformat(timespec="seconds"),
        "remaining_seconds": max(
            0,
            int((term_utc - instant).total_seconds()),
        ),
    }


def _current_dayun(
    original_birth: dict[str, Any],
    report: dict[str, Any],
    query_year: int,
) -> str:
    dayun = list((report.get("bazi") or {}).get("dayun") or [])
    if not dayun:
        return ""
    method = chart_method.chart_method_for(original_birth)
    bazi_facts = skill.bazi(original_birth)
    start_age = bazi_facts.get("luck_start_age")
    forward = bool(bazi_facts.get("luck_forward"))
    if method.get("luck_start") == "exact_jie_minutes":
        if start_age is None:
            start_age = chart_method.exact_luck_start_age(
                original_birth,
                forward=forward,
            )
    elif start_age is None:
        start_age = 3.0
    age = max(0.0, query_year - int(original_birth["y"]) - start_age)
    index = min(len(dayun) - 1, max(0, int(age // 10)))
    return str(dayun[index])


def build_rhythm(payload: dict[str, Any]) -> dict[str, Any]:
    lang = "en" if str(payload.get("lang") or "zh").strip().lower().startswith("en") else "zh"
    source, birth, method, report = build_single(
        payload.get("birth"),
        payload.get("method"),
        lang=lang,
    )
    query_at = parse_at(payload.get("at"), source["timezone"])
    query_source = {
        "d": query_at.strftime("%Y-%m-%d"),
        "t": query_at.strftime("%H:%M"),
        "c": source["c"],
        "timezone": source["timezone"],
        "gender": source["gender"],
    }
    _query_source, query_birth, _query_method = normalize_person(
        query_source,
        method_raw=method,
        person_id="G805-DAY",
        role="self",
        default_gender=source["gender"],
        year_range=(1940, 2060),
    )
    query_profile = skill.main({"mode": "self", "self": query_birth})
    pillars = dict(
        (query_profile.get("bazi_self") or {}).get("pillars") or {}
    )
    year_entry = {}
    timeline = report.get("timeline") or {}
    for item in (timeline.get("future") or []) + (timeline.get("past") or []):
        if int(item.get("year") or 0) == query_at.year:
            year_entry = item
            break
    original_bazi = report.get("bazi") or {}
    ten_gods = dict((query_profile.get("bazi_self") or {}).get("shishen") or {})
    visible_pillars = {
        "年": pillars.get("年") or "",
        "月": pillars.get("月") or "",
        "日": pillars.get("日") or "",
        "时": (pillars.get("时") or "") if source.get("t") else "",
    }
    visible_ten_gods = {
        "年": ten_gods.get("年") or "",
        "月": ten_gods.get("月") or "",
        "时": (ten_gods.get("时") or "") if source.get("t") else "",
    }
    yongshen = str(original_bazi.get("yongshen") or "")
    dayun = _current_dayun(birth, report, query_at.year)
    citations = report_citations(
        report,
        ("overview", "career", "inner_life"),
        claims_per_dimension=1,
        evidence_per_dimension=1,
    )
    if lang == "en":
        observations = [
            {
                "title": "Query-Time Four Pillars",
                "text": (
                    f"Calendar pillars at query time: Year {pillars.get('年', 'N/A')}, "
                    f"Month {pillars.get('月', 'N/A')}, "
                    f"Day {pillars.get('日', 'N/A')}, "
                    f"Hour {visible_pillars['时'] or 'N/A'}."
                ),
                "kind": "chart_fact",
            },
            {
                "title": "Useful-Element Clue",
                "text": _yongshen_en(yongshen),
                "kind": "evidence",
            },
            {
                "title": "Annual Reading Focus",
                "text": (
                    f"Query year {query_at.year} ({pillars.get('年', '')}) within current decade cycle {dayun or 'N/A'}. "
                    "Use this as a reading cue for pacing and decisions, not as a guaranteed event forecast."
                ),
                "kind": "report_reading",
            },
        ]
        boundaries = [
            "Reads traditional calendar and chart structure only — no luck scores or fortune ratings.",
            "Does not predict specific events or replace medical, financial, legal, or safety advice.",
            "All four birth pillars (date and time) are required for complete hour-pillar observation.",
        ]
    else:
        observations = [
            {
                "title": "当前四柱",
                "text": (
                    f"查询时刻的历法四柱为：年柱 {pillars.get('年', '未提供')}、"
                    f"月柱 {pillars.get('月', '未提供')}、"
                    f"日柱 {pillars.get('日', '未提供')}、"
                    + (
                        f"时柱 {visible_pillars['时']}。"
                        if visible_pillars["时"]
                        else "本命未提供出生时辰，时柱留空。"
                    )
                ),
                "kind": "chart_fact",
            },
            {
                "title": "本命取用线索",
                "text": yongshen or "原报告没有单独的用神结论，请回到完整报告核对条件。",
                "kind": "evidence",
            },
            {
                "title": "年度阅读入口",
                "text": (
                    str(year_entry.get("label") or "原报告没有该年份的流年摘要。")
                    .rstrip("。！？")
                    + "。这里只作为报告阅读线索，不保证事件。"
                ),
                "kind": "report_reading",
            },
        ]
        boundaries = [
            "这里只读传统历法与命盘结构，不生成吉凶分数。",
            "不预测具体事件，不替代医疗、投资、法律或安全专业意见。",
            "未知出生时间会减少时柱相关观察。",
        ]
    return {
        "ok": True,
        "language": lang,
        "query_at": query_at.isoformat(timespec="seconds"),
        "timezone": source["timezone"],
        "pillars": {
            "year": visible_pillars["年"],
            "month": visible_pillars["月"],
            "day": visible_pillars["日"],
            "hour": visible_pillars["时"],
        },
        "ten_gods": {
            "year": visible_ten_gods["年"],
            "month": visible_ten_gods["月"],
            "hour": visible_ten_gods["时"],
        },
        "elements": element_counts(visible_pillars),
        "current_luck": {
            "dayun": dayun,
            "liunian": pillars.get("年", ""),
            "year_label": year_entry.get("label", ""),
        },
        "next_term": _next_jie(query_at),
        "observations": observations,
        "citations": citations,
        "boundaries": boundaries,
    }
