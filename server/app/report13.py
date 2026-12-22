"""Build a 13-dimension single-chart report from the existing Bazi engine.

The 330-page public library remains the editorial base. This module selects the
reviewed day-master page for each life dimension and adds chart-specific facts.
It is intentionally deterministic so large corpora can be regenerated exactly.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import report_evidence


CLASSIC_WORK_EN: dict[str, str] = {
    "《三命通会》": "Sanming Tonghui (《三命通会》)",
    "《滴天髓》": "Ditian Sui (《滴天髓》)",
    "《滴天髓阐微》": "Ditian Sui Chanwei (《滴天髓阐微》)",
    "《子平真诠》": "Ziping Zhenquan (《子平真诠》)",
    "《子平真诠评注》": "Ziping Zhenquan Commentary (《子平真诠评注》)",
    "《穷通宝鉴》": "Qiongtong Baojian (《穷通宝鉴》)",
    "《渊海子平》": "Yuanhai Ziping (《渊海子平》)",
    "《神峰通考》": "Shenfeng Tongkao (《神峰通考》)",
    "《栏江网》": "Lanjiang Wang (《栏江网》)",
    "《命理约言》": "Mingli Yueyan (《命理约言》)",
    "《星平会海》": "Xingping Huihai (《星平会海》)",
}

UPSTREAM_DIM_EN: dict[str, str] = {
    "自我认知": "Self-Awareness",
    "稳定程度": "Stability",
    "恢复能力": "Recovery & Resilience",
    "情绪模式": "Emotional Rhythm",
    "需求表达": "Needs Expression",
    "社交能量": "Social Energy",
}

MAPPING_NOTE_EN: dict[str, str] = {
    "overview": "Classical chart signals for baseline orientation, stability under pressure, and recovery pace.",
    "personality": "Classical signals for self-regulation, emotional bounce-back, and day-to-day behavioural habits.",
    "love": "Classical signals for emotional triggers, expressing needs, and repair patterns in close bonds.",
    "career": "Classical signals for role positioning, boundary expression, and steadiness under work demands.",
    "wealth": "Classical signals for long-term resource discipline, risk tolerance, and allocation habits.",
    "health": "Classical signals for workload, recovery, and seasonal rhythm only — never medical diagnosis.",
    "family": "Classical signals for family obligations, asking for help, and long-term caregiving load.",
    "children": "Classical signals for caregiving style, setting boundaries, and avoiding over-responsibility.",
    "relocation": "Classical signals for adapting to movement, change, and building support in new settings.",
    "friends": "Classical signals for social energy, reciprocity, and long-term boundaries with peers.",
    "home": "Classical signals for shared living rhythms, recovery space, and domestic steadiness.",
    "inner_life": "Classical signals for reflection, emotional settling, and restoring inner attention.",
    "parents": "Classical signals for authority templates, clear boundaries, and handling expectations.",
}


def _work_en(source_work: str) -> str:
    raw = str(source_work or "").strip()
    if raw in CLASSIC_WORK_EN:
        return CLASSIC_WORK_EN[raw]
    for zh, en in CLASSIC_WORK_EN.items():
        if zh.strip("《》") in raw:
            return en
    return f"Classical Text ({raw})" if raw else "Classical Source"


def _en_evidence_box(self_report: dict[str, Any], dimension: dict[str, Any]) -> dict[str, Any]:
    key = dimension["key"]
    raw_box = report_evidence.select_evidence_with_g804(self_report, key)
    items: list[dict[str, Any]] = []
    for item in raw_box.get("items") or []:
        work_en = _work_en(item.get("source_work") or item.get("source") or "")
        upstream_en = UPSTREAM_DIM_EN.get(
            str(item.get("upstream_dimension") or ""),
            dimension["label"],
        )
        items.append(
            {
                **item,
                "source_work_en": work_en,
                "upstream_dimension_en": upstream_en,
                "plain_en": (
                    f"Matched classical rule in {work_en} ({item.get('rule_id', '')}) "
                    f"mapped via {upstream_en} to {dimension['label']}. "
                    f"{MAPPING_NOTE_EN.get(key, '')}"
                ).strip(),
                "mapping_note_en": MAPPING_NOTE_EN.get(key, ""),
            }
        )
    return {
        **raw_box,
        "items": items,
        "mapping_basis_en": MAPPING_NOTE_EN.get(key, ""),
    }


REPORT_VERSION = "report13-v0.1"
APP = Path(__file__).resolve().parent
CONTENT = APP / "content"

STEMS = {
    "甲": "JIA",
    "乙": "YI",
    "丙": "BING",
    "丁": "DING",
    "戊": "WU",
    "己": "JI",
    "庚": "GENG",
    "辛": "XIN",
    "壬": "REN",
    "癸": "GUI",
}

STEMS_EN = {
    "甲": "Jia Wood",
    "乙": "Yi Wood",
    "丙": "Bing Fire",
    "丁": "Ding Fire",
    "戊": "Wu Earth",
    "己": "Ji Earth",
    "庚": "Geng Metal",
    "辛": "Xin Metal",
    "壬": "Ren Water",
    "癸": "Gui Water",
}

BRANCHES_EN = {
    "子": "Zi",
    "丑": "Chou",
    "寅": "Yin",
    "卯": "Mao",
    "辰": "Chen",
    "巳": "Si",
    "午": "Wu",
    "未": "Wei",
    "申": "Shen",
    "酉": "You",
    "戌": "Xu",
    "亥": "Hai",
}

TEN_GODS_EN = {
    "比肩": "Peer",
    "劫财": "Rob Wealth",
    "食神": "Eating God",
    "伤官": "Hurting Officer",
    "偏财": "Indirect Wealth",
    "正财": "Direct Wealth",
    "七杀": "Seven Killings",
    "正官": "Direct Officer",
    "偏印": "Indirect Resource",
    "正印": "Direct Resource",
}

PILLAR_NAMES_EN = {"年": "Year", "月": "Month", "日": "Day", "时": "Hour"}

SIGNS_EN = {
    "白羊": "Aries",
    "金牛": "Taurus",
    "双子": "Gemini",
    "巨蟹": "Cancer",
    "狮子": "Leo",
    "处女": "Virgo",
    "天秤": "Libra",
    "天蝎": "Scorpio",
    "射手": "Sagittarius",
    "摩羯": "Capricorn",
    "水瓶": "Aquarius",
    "双鱼": "Pisces",
}

DIMENSIONS: tuple[dict[str, Any], ...] = (
    {
        "key": "overview",
        "code": "D01",
        "label": "Life Overview",
        "file_dir": "dimensions",
        "focus": "the month command, day-master strength and the overall direction of the chart",
    },
    {
        "key": "personality",
        "code": "D02",
        "label": "Personality & Patterns",
        "file_dir": "dimensions",
        "focus": "the day master, visible ten-god functions and the response pattern under pressure",
    },
    {
        "key": "love",
        "code": "D03",
        "label": "Love & Intimacy",
        "file_dir": "dimensions",
        "focus": "day-branch relations, expression and the conditions that shape closeness",
    },
    {
        "key": "career",
        "code": "D04",
        "label": "Work & Career",
        "file_dir": "dimensions",
        "focus": "officer, output, resource and the practical direction of work",
    },
    {
        "key": "wealth",
        "code": "D05",
        "label": "Money & Resources",
        "file_dir": "dimensions",
        "focus": "wealth, output and peer functions around earning, keeping and sharing",
    },
    {
        "key": "health",
        "code": "D06",
        "label": "Health & Vitality",
        "file_dir": "health",
        "focus": "load, recovery, seasonal balance and observable stress patterns",
    },
    {
        "key": "family",
        "code": "D07",
        "label": "Family & Siblings",
        "file_dir": "dimensions",
        "focus": "month-pillar support, peer functions and responsibility inside the family",
    },
    {
        "key": "children",
        "code": "D08",
        "label": "Children & Caregiving",
        "file_dir": "dimensions",
        "focus": "output functions, care, teaching and expectations carried into the next generation",
    },
    {
        "key": "relocation",
        "code": "D09",
        "label": "Relocation & Change",
        "file_dir": "dimensions",
        "focus": "movement, clashes and the support that makes a change workable",
    },
    {
        "key": "friends",
        "code": "D10",
        "label": "Friends & Networks",
        "file_dir": "dimensions",
        "focus": "peer functions, exchange and the difference between support and dependence",
    },
    {
        "key": "home",
        "code": "D11",
        "label": "Home & Environment",
        "file_dir": "dimensions",
        "focus": "resource, wealth and the day branch as practical conditions for home life",
    },
    {
        "key": "inner_life",
        "code": "D12",
        "label": "Inner Life & Meaning",
        "file_dir": "dimensions",
        "focus": "useful-god direction, resource, output and the conditions that restore attention",
    },
    {
        "key": "parents",
        "code": "D13",
        "label": "Parents & Authority",
        "file_dir": "dimensions",
        "focus": "year and month pillars, resource and officer as authority templates",
    },
)


@lru_cache(maxsize=64)
def load_page(path_text: str) -> dict[str, Any]:
    path = Path(path_text)
    text = path.read_text(encoding="utf-8-sig")
    match = re.match(r"\A---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not match:
        raise ValueError(f"missing frontmatter: {path}")
    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ": " in line:
            key, value = line.split(": ", 1)
            meta[key.strip()] = value.strip().strip('"').strip("'")
    body = text[match.end():]
    sections: list[tuple[str, list[str]]] = []
    current_heading = ""
    current: list[str] = []
    intro: list[str] = []
    for raw in body.splitlines():
        line = raw.strip()
        if line.startswith("# "):
            continue
        if line.startswith("## "):
            if current_heading or current:
                sections.append((current_heading, current))
            current_heading = line[3:].strip()
            current = []
            continue
        if line:
            current.append(line)
    if current_heading or current:
        sections.append((current_heading, current))
    if sections and sections[0][0] == "":
        intro = sections.pop(0)[1]
    return {"meta": meta, "intro": intro, "sections": sections}


def clean_markdown(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def section_text(items: list[str], limit: int = 2) -> tuple[str, list[str]]:
    headings: list[str] = []
    parts: list[str] = []
    for heading, lines in items[:limit]:
        headings.append(heading)
        paragraph = clean_markdown(" ".join(lines))
        if paragraph:
            parts.append(paragraph)
    return "\n\n".join(parts), headings


def special(items: list[tuple[str, list[str]]], name: str) -> str:
    for heading, lines in items:
        if heading.lower() == name.lower():
            return clean_markdown(" ".join(lines))
    return ""


def _page_for(dimension: dict[str, Any], stem_code: str) -> Path:
    filename = f"{dimension['code']}-DM-{stem_code}.md"
    return CONTENT / dimension["file_dir"] / filename


def _visible_ten_gods(bazi_self: dict[str, Any]) -> str:
    items = bazi_self.get("shishen") or {}
    ordered = [
        f"{PILLAR_NAMES_EN.get(key, 'Pillar')}: {TEN_GODS_EN.get(value, 'not returned')}"
        for key, value in items.items()
        if value
    ]
    return ", ".join(ordered) if ordered else "not exposed by the engine"


def _future_year(timeline: dict[str, Any]) -> str:
    future = timeline.get("future") or []
    if not future:
        return "No annual trigger was returned for this chart."
    first = future[0]
    return f"First annual trigger: {first.get('year')}."


def _pillar_en(value: str) -> str:
    value = str(value or "")
    if not value:
        return "not available"
    return " ".join(
        STEMS_EN.get(char) or BRANCHES_EN.get(char) or "unknown"
        for char in value
    )


def _element_direction_en(text: str, fallback: str) -> str:
    mapping = {"木": "Wood", "火": "Fire", "土": "Earth", "金": "Metal", "水": "Water"}
    found = []
    for char, word in mapping.items():
        if char in str(text or "") and word not in found:
            found.append(word)
    return ", ".join(found) if found else fallback


def _dayun_en(items: list[str]) -> str:
    return ", ".join(_pillar_en(item) for item in items[:3]) if items else "not available"


def _sign_en(value: str) -> str:
    value = str(value or "").strip()
    return SIGNS_EN.get(value, "not returned")


def _dimension_paragraph(
    dimension: dict[str, Any],
    self_report: dict[str, Any],
) -> str:
    bazi = self_report.get("bazi_self") or {}
    pillars = bazi.get("pillars") or {}
    astrology = self_report.get("astrology") or {}
    useful = bazi.get("yongshen") or "not returned with confidence"
    avoid = bazi.get("jishen") or "not returned with confidence"
    day = _pillar_en(pillars.get("日", ""))
    month = _pillar_en(pillars.get("月", ""))
    year = _pillar_en(pillars.get("年", ""))
    hour = _pillar_en(pillars.get("时", ""))
    dayun = bazi.get("dayun") or []
    dayun_text = _dayun_en(dayun)
    future = _future_year(self_report.get("timeline") or {})
    useful = _element_direction_en(str(useful), "not returned with confidence")
    avoid = _element_direction_en(
        str(avoid), "conditions opposed to the useful direction"
    )
    return (
        f"For this chart, the day pillar is {day}, the month pillar is {month}, "
        f"the year pillar is {year}, and the hour pillar is {hour}. "
        f"The visible ten-god functions are {_visible_ten_gods(bazi)}. "
        f"The useful direction is {useful}; the condition to avoid is {avoid}. "
        f"The first three decade pillars are {dayun_text}. "
        f"Western placements add Sun {_sign_en(astrology.get('sun'))}, "
        f"Moon {_sign_en(astrology.get('moon'))}, Venus {_sign_en(astrology.get('venus'))} "
        f"and Mars {_sign_en(astrology.get('mars'))}. {future} "
        f"In the {dimension['label']} dimension, this reading follows {dimension['focus']}."
    )


def build_dimension(
    dimension: dict[str, Any],
    stem_code: str,
    self_report: dict[str, Any],
) -> dict[str, Any]:
    path = _page_for(dimension, stem_code)
    page = load_page(str(path))
    body, selected_headings = section_text(page["sections"], limit=2)
    boundary = special(page["sections"], "What this does not mean")
    source = special(page["sections"], "Source note")
    intro = clean_markdown(" ".join(page["intro"]))
    paragraph = _dimension_paragraph(dimension, self_report)
    pieces = [
        paragraph,
        intro,
        body,
        f"Boundary: {boundary}" if boundary else "",
        f"Source: {source}" if source else "",
    ]
    if dimension["key"] == "health":
        pieces.append(
            "Health boundary: this is cultural reflection and self-observation, "
            "not a diagnosis, treatment plan or organ prediction. Persistent, severe "
            "or urgent symptoms require a qualified medical professional."
        )
    text = "\n\n".join(piece for piece in pieces if piece)
    evidence_box = _en_evidence_box(self_report, dimension)
    evidence_ids = [
        str(ev.get("evidence_id") or "")
        for ev in evidence_box.get("items") or []
        if ev.get("evidence_id")
    ]
    raw_paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
    claims: list[dict[str, Any]] = []
    for idx, para in enumerate(raw_paragraphs, 1):
        if idx == 1:
            kind, basis, basis_label = "chart_fact", "fact", "Chart Facts"
            refs: list[str] = []
        elif para.startswith(("Boundary:", "Health boundary:")):
            kind, basis, basis_label = "boundary", "boundary", "Reading Boundary"
            refs = []
        elif para.startswith("Source:"):
            kind, basis, basis_label = "source", "rule", "Source Note"
            refs = evidence_ids[:2]
        elif idx == 2:
            kind, basis, basis_label = "portrait", "rule", "Core Pattern"
            refs = evidence_ids[:2]
        else:
            kind, basis, basis_label = "decision", "rule", "Practical Reading"
            refs = evidence_ids[:2]
        claims.append(
            {
                "claim_id": f"EN-{dimension['code']}-{idx:02d}",
                "kind": kind,
                "basis": basis,
                "basis_label": basis_label,
                "text": para,
                "evidence_refs": refs,
            }
        )
    word_count = len(re.findall(r"[A-Za-z][A-Za-z'’\-]*", text))
    return {
        "key": dimension["key"],
        "code": dimension["code"],
        "label": dimension["label"],
        "page_id": page["meta"].get("page_id", ""),
        "source_slug": page["meta"].get("slug", ""),
        "selected_sections": selected_headings,
        "text": text,
        "claims": claims,
        "claim_ids": [c["claim_id"] for c in claims],
        "evidence": evidence_box,
        "character_count": word_count,
        "word_count": word_count,
    }


def build_13dim_report(
    self_report: dict[str, Any],
    birth: dict[str, Any],
    lang: str = "en",
) -> dict[str, Any]:
    if lang == "zh":
        from report13_zh import build_13dim_report_zh

        return build_13dim_report_zh(self_report, birth)
    if lang != "en":
        raise ValueError(f"unsupported report language: {lang!r}")
    bazi = self_report.get("bazi_self") or {}
    day_pillar = (bazi.get("pillars") or {}).get("日", "")
    day_stem = day_pillar[:1]
    stem_code = STEMS.get(day_stem)
    if not stem_code:
        raise ValueError(f"unknown day stem: {day_stem!r}")

    dimensions = {
        dimension["key"]: build_dimension(dimension, stem_code, self_report)
        for dimension in DIMENSIONS
    }
    if len(dimensions) != 13 or any(not item["text"] for item in dimensions.values()):
        raise AssertionError("one or more of the 13 dimensions is empty")
    total_words = sum(item["word_count"] for item in dimensions.values())
    total_claims = sum(len(item.get("claims") or []) for item in dimensions.values())
    total_evidence = sum(
        len((item.get("evidence") or {}).get("items") or [])
        for item in dimensions.values()
    )
    report = {
        "version": REPORT_VERSION,
        "language": "en",
        "birth": birth,
        "day_master": day_stem,
        "bazi": bazi,
        "astrology": self_report.get("astrology") or {},
        "self_six_dims": self_report.get("self_six_dims") or {},
        "timeline": self_report.get("timeline") or {},
        "dimensions": dimensions,
        "metadata": {
            "dimension_count": len(dimensions),
            "word_count": total_words,
            "character_count": total_words,
            "claim_items": total_claims,
            "evidence_items": total_evidence,
            "text_unit": "words",
            "language": "en",
            "source_pages": [item["page_id"] for item in dimensions.values()],
        },
    }
    if self_report.get("method_used"):
        report["method_used"] = self_report["method_used"]
        report["method_changes"] = self_report.get("method_changes") or {}
    return report


def render_markdown(report: dict[str, Any]) -> str:
    birth = report["birth"]
    lines = [
        f"# Thirteen-Dimension Reading for {birth.get('gender', 'person')}",
        "",
        (
            f"Born {birth.get('y')}-{int(birth.get('m', 0)):02d}-{int(birth.get('d', 0)):02d}, "
            f"hour {birth.get('h', 'unknown')}, {birth.get('地点', '')}."
        ),
        "",
    ]
    for index, dimension in enumerate(DIMENSIONS, 1):
        item = report["dimensions"][dimension["key"]]
        lines.extend([f"## {index:02d}. {dimension['label']}", "", item["text"], ""])
    return "\n".join(lines)


if __name__ == "__main__":
    print(json.dumps({"dimensions": [d["label"] for d in DIMENSIONS]}, indent=2))
