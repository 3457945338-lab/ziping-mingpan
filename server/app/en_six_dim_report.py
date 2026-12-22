"""Unified six-dimension English report builder.

This module is additive. It prepares each pair once, then calls six independent
dimension builders. It is intended for an internal feature flag until the full
report has passed its own release gate.
"""

from __future__ import annotations

import copy
import json
import os
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

APP = Path(__file__).resolve().parent
_REPO_CANDIDATE = APP.parents[1]
if os.environ.get("EN_SIX_DIM_ROOT"):
    ROOT = Path(os.environ["EN_SIX_DIM_ROOT"]).resolve()
elif (
    (_REPO_CANDIDATE / "tools/透视镜qa").is_dir()
    and (_REPO_CANDIDATE / "server/rules").is_dir()
):
    ROOT = _REPO_CANDIDATE
else:
    # Flat production layout: everything runs from /home/ubuntu/app.
    ROOT = APP
TOOLS = ROOT / "tools/透视镜qa"
for candidate in (APP, TOOLS):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import build_en_five_dims as five  # noqa: E402
import build_stability_bazi_deep as stability_base  # noqa: E402
import build_stability_bazi_state_v2 as stability  # noqa: E402
import relationship_facts as rf  # noqa: E402

REPORT_VERSION = "en-six-dim-v0.1"
DIMENSION_ORDER = (
    "communication",
    "emotion",
    "values",
    "pace",
    "expression",
    "stability",
)
FORBIDDEN_EN = re.compile(r"\b(?:always|never|destined|guaranteed)\b", re.IGNORECASE)
FORBIDDEN_ZH = re.compile(r"必定|注定|一定会|永远|绝不|(?<!不)保证")
RULE_ID = re.compile(r"\b(?:X-WA|X-BZ|S-BZ)-[A-Za-z0-9-]+\b")


@lru_cache(maxsize=1)
def _five_dim_context() -> tuple[dict[str, dict[str, Any]], list[str], list[str]]:
    groups = json.loads(
        (five.STEP3 / "samples-v1.json").read_text(encoding="utf-8")
    )["groups"]
    communication = groups["沟通"]
    emotion = groups["安全感"]
    if len(communication) != 7 or len(emotion) != 7:
        raise AssertionError("signed five-dimension rule groups changed")
    approved_ids = set(communication + emotion)
    rules = {
        row["rule_id"]: row
        for row in five.load_jsonl(five.STEP3 / "rules-v2-step3.jsonl")
        if row["rule_id"] in approved_ids
    }
    if set(rules) != approved_ids:
        raise AssertionError("approved five-dimension rules did not load cleanly")
    return rules, communication, emotion


@lru_cache(maxsize=1)
def _stability_context() -> tuple[dict[str, dict[str, Any]], list[str], dict[str, dict[str, Any]]]:
    rules, ids = stability_base.stability_rules()
    source_rules = stability.load_source_rules()
    return rules, ids, source_rules


@lru_cache(maxsize=1)
def _bazi_state_rules() -> list[dict[str, Any]]:
    data = json.loads(
        (ROOT / "server/rules/T1023-EN稳定性试点/rules-bazi-state-v0.2.json").read_text(
            encoding="utf-8"
        )
    )
    return data["rules"]


def _with_side_id(birth: dict[str, Any], side: str) -> dict[str, Any]:
    item = copy.deepcopy(birth)
    item.setdefault("id", side)
    item.setdefault("gender", "男" if side == "man" else "女")
    return item


def _strip_source_rules(report: dict[str, Any]) -> dict[str, Any]:
    cleaned = dict(report)
    cleaned.pop("source_rules", None)
    return cleaned


def _demote_title(text: str, number: str) -> str:
    first, separator, rest = text.partition("\n\n")
    title = first[2:] if first.startswith("# ") else first
    prefix = "" if re.match(r"^\d{2}\s", title) else f"{number} "
    heading = f"## {prefix}{title}"
    if not separator:
        return heading
    nested = []
    for line in rest.splitlines():
        if line.startswith("#### "):
            line = "##### " + line[5:]
        elif line.startswith("### "):
            line = "#### " + line[4:]
        elif line.startswith("## "):
            line = "### " + line[3:]
        nested.append(line)
    return f"{heading}\n\n" + "\n".join(nested)


def _word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z']+", text))


def _validate_text(label: str, text: str) -> None:
    if FORBIDDEN_EN.search(text) or FORBIDDEN_ZH.search(text):
        raise AssertionError(f"{label}: forbidden absolute wording")
    if RULE_ID.search(text):
        raise AssertionError(f"{label}: rule identifier leaked into report prose")


def _dimension_facts_text(
    man: dict[str, Any], woman: dict[str, Any], facts: dict[str, Any]
) -> str:
    am, aw = man["astro"], woman["astro"]
    return (
        f"His Sun is {am['signs']['太阳']}, Moon is {am['signs']['月亮']}, "
        f"Ascendant is {am['asc']}. Her Sun is {aw['signs']['太阳']}, "
        f"Moon is {aw['signs']['月亮']}, Ascendant is {aw['asc']}. "
        f"Moon-to-Sun links are {facts['A']['moon_to_other_sun']} and "
        f"{facts['B']['moon_to_other_sun']}; core sign matches are "
        f"{facts['A']['core_sign_matches']}/{facts['B']['core_sign_matches']}. "
        f"Bazi pillars are {' '.join(man['bazi']['pillars'].values())} and "
        f"{' '.join(woman['bazi']['pillars'].values())}."
    )


def _five_dimensions(
    man: dict[str, Any],
    woman: dict[str, Any],
    facts: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    rules, communication_ids, emotion_ids = _five_dim_context()
    rule_signals = five.signals(rules, facts)
    outputs = {
        "communication": five.generate_communication(man, woman, facts, rule_signals),
        "emotion": five.generate_emotion(man, woman, facts, rule_signals),
        "values": five.generate_values(man, woman, facts, None),
        "pace": five.generate_pace(man, woman, facts, None),
        "expression": five.generate_expression(man, woman, facts, rule_signals),
    }
    for dimension, report in outputs.items():
        report["rule_group_size"] = (
            len(communication_ids)
            if dimension in {"communication", "expression"}
            else len(emotion_ids)
            if dimension == "emotion"
            else 0
        )
    return outputs


def _stability_dimension(
    man: dict[str, Any],
    woman: dict[str, Any],
    facts: dict[str, Any],
) -> dict[str, Any]:
    rules, signed_ids, source_rules = _stability_context()
    pair = stability.pair_state(man, woman, _bazi_state_rules())
    decision, supports, pressures = stability.pair_decision(pair)
    signed_hits = stability_base.signed_stability_hits(
        man, woman, facts, rules, signed_ids
    )
    pair.update(
        {
            "pair_decision": decision,
            "supports": supports,
            "pressures": pressures,
            "signed_hits": signed_hits,
            "source_rules": source_rules,
        }
    )
    text = stability.report_en(pair, decision, supports, pressures, signed_hits)
    return {
        "text": text,
        "tier": decision,
        "n_trad": sum(
            len(chart["decision"]["rules"])
            for chart in (pair["man"], pair["woman"])
        )
        + len(signed_hits),
        "decision": decision,
        "support_factors": supports,
        "pressure_factors": pressures,
        "state": _strip_source_rules(pair),
    }


def build_report_from_profiles(
    man_profile: dict[str, Any],
    woman_profile: dict[str, Any],
    *,
    include_zh_audit: bool = True,
) -> dict[str, Any]:
    """Build one complete six-dimension report from prepared profiles."""
    man = man_profile
    woman = woman_profile
    facts = rf.facts_for_pair(man, woman)
    dimensions = _five_dimensions(man, woman, facts)
    dimensions["stability"] = _stability_dimension(man, woman, facts)

    for dimension in DIMENSION_ORDER:
        _validate_text(dimension, dimensions[dimension]["text"])

    body = [
        _demote_title(dimensions[dimension]["text"], f"{index:02d}")
        for index, dimension in enumerate(DIMENSION_ORDER, 1)
    ]
    full_text = "# Two Charts · Six-Dimension Report\n\n" + "\n\n---\n\n".join(body)

    metadata = {
        "version": REPORT_VERSION,
        "dimensions": {
            dimension: {
                "tier": dimensions[dimension]["tier"],
                "n_trad": dimensions[dimension].get("n_trad", 0),
                "words": _word_count(dimensions[dimension]["text"]),
                "has_source": "Source:" in dimensions[dimension]["text"],
            }
            for dimension in DIMENSION_ORDER
        },
        "word_count": _word_count(full_text),
        "basis": _dimension_facts_text(man, woman, facts),
    }

    zh_audit = None
    if include_zh_audit:
        zh_audit = render_zh_audit(man, woman, facts, dimensions)
        _validate_text("zh-audit", zh_audit)

    return {
        "version": REPORT_VERSION,
        "man": man["birth"],
        "woman": woman["birth"],
        "dimensions": {
            key: {
                "text": value["text"],
                "tier": value["tier"],
                "n_trad": value.get("n_trad", 0),
            }
            for key, value in dimensions.items()
        },
        "full_text": full_text,
        "zh_audit": zh_audit,
        "metadata": metadata,
        "internal": {
            "facts": facts,
            "stability": _strip_source_rules(dimensions["stability"]["state"]),
        },
    }


def build_report(
    man_birth: dict[str, Any],
    woman_birth: dict[str, Any],
    *,
    include_zh_audit: bool = True,
) -> dict[str, Any]:
    """Build one report from raw birth dictionaries."""
    man = rf.prepare_profile(_with_side_id(man_birth, "man"))
    woman = rf.prepare_profile(_with_side_id(woman_birth, "woman"))
    return build_report_from_profiles(man, woman, include_zh_audit=include_zh_audit)


def render_zh_audit(
    man: dict[str, Any],
    woman: dict[str, Any],
    facts: dict[str, Any],
    dimensions: dict[str, dict[str, Any]],
) -> str:
    """Render a compact Chinese QA sheet for an English generated report."""
    man_state = stability.chart_state(man)
    woman_state = stability.chart_state(woman)
    lines = [
        "# 六维英文报告 · 中文核验稿",
        "",
        "## 盘面基线",
        "",
        f"- 男方：日主{man_state['day_gan']}{man_state['day_element']}，旺衰{man_state['wang']}/10，"
        f"{man_state['strength_zh']}，扶抑方向{'身强' if man_state['direction'] == 'strong' else '身弱'}。",
        f"- 女方：日主{woman_state['day_gan']}{woman_state['day_element']}，旺衰{woman_state['wang']}/10，"
        f"{woman_state['strength_zh']}，扶抑方向{'身强' if woman_state['direction'] == 'strong' else '身弱'}。",
        f"- 双方核心位同座：{facts['A']['core_sign_matches']} / {facts['B']['core_sign_matches']}。",
        f"- 男方月亮对女方太阳：{stability_base.RELATION_ZH.get(facts['A']['moon_to_other_sun'], facts['A']['moon_to_other_sun'])}；"
        f"女方月亮对男方太阳：{stability_base.RELATION_ZH.get(facts['B']['moon_to_other_sun'], facts['B']['moon_to_other_sun'])}。",
        "",
        "## 六维产出",
        "",
    ]
    labels = {
        "communication": "Communication / 沟通",
        "emotion": "Emotion / 情绪",
        "values": "Values / 价值观",
        "pace": "Pace / 节奏",
        "expression": "Expression / 表达",
        "stability": "Stability / 稳定",
    }
    for dimension in DIMENSION_ORDER:
        report = dimensions[dimension]
        lines.append(
            f"- {labels[dimension]}：档位 {report['tier']}；"
            f"命中 {report.get('n_trad', 0)}；"
            f"英文 {_word_count(report['text'])} 词；"
            f"Source {report['text'].count('Source:')} 条。"
        )
    stability_state = dimensions["stability"]["state"]
    lines.extend(
        [
            "",
            "## Stability 核验",
            "",
            f"- 支持项：{('、'.join(stability.FACTOR_ZH.get(x, x) for x in stability_state['supports']) or '无')}",
            f"- 压力项：{('、'.join(stability.FACTOR_ZH.get(x, x) for x in stability_state['pressures']) or '无')}",
            f"- 单盘与跨盘结构：合会、刑冲害破与四库均已进入英文核验段。",
            "",
            "本稿为内部核验，不直接对外展示；无签字规则仍不升格为吉凶结论。",
            "",
        ]
    )
    return "\n".join(lines)
