"""Match Chinese report dimensions to reviewed rule evidence."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import g8_04_corpus_adapter


APP = Path(__file__).resolve().parent
RULES_PATH = (
    APP.parent
    / "rules"
    / "T1017-单人六维蒸馏"
    / "_产出"
    / "单人六维规则表-古籍侧.json"
)
RULES_RELATIVE_PATH = (
    "server/rules/T1017-单人六维蒸馏/_产出/单人六维规则表-古籍侧.json"
)

SOURCE_DIMENSIONS: dict[str, tuple[str, ...]] = {
    "overview": ("自我认知", "稳定程度", "恢复能力"),
    "personality": ("自我认知", "情绪模式", "稳定程度"),
    "love": ("情绪模式", "需求表达", "稳定程度"),
    "career": ("自我认知", "需求表达", "稳定程度"),
    "wealth": ("稳定程度", "自我认知", "恢复能力"),
    "health": ("恢复能力", "情绪模式", "稳定程度"),
    "family": ("需求表达", "社交能量", "恢复能力"),
    "children": ("需求表达", "恢复能力", "社交能量"),
    "relocation": ("稳定程度", "自我认知", "社交能量"),
    "friends": ("社交能量", "需求表达", "稳定程度"),
    "home": ("恢复能力", "稳定程度", "情绪模式"),
    "inner_life": ("情绪模式", "恢复能力", "自我认知"),
    "parents": ("自我认知", "需求表达", "社交能量"),
}

MAPPING_NOTE = {
    "overview": "上游六维信号用于判断命盘底盘：自我评价是否稳定、遇到变化能否守住方向、受挫后能否回到常态。",
    "personality": "上游信号用于观察日常行为：如何评价自己、情绪回升快慢，以及长期行为是否能保持一致。",
    "love": "上游信号用于观察亲密互动：情绪如何被触发、需要是否说得出口、关系波动后能否修复。",
    "career": "上游信号用于观察工作方式：自我定位、表达需求、承压后的稳定性如何影响角色与权限。",
    "wealth": "上游信号用于观察资源判断：长期稳定性、自我评价和恢复能力如何影响风险承受与分配。",
    "health": "上游信号只用于观察压力、恢复与作息，不用于诊断疾病或推断脏腑。",
    "family": "上游信号用于观察家庭责任：是否敢提需求、社交电量多少，以及长期照护后的恢复成本。",
    "children": "上游信号用于观察照护方式：能否表达边界、是否有恢复空间，以及在关系中是否容易过度承担。",
    "relocation": "上游信号用于观察变化适应：稳定需求、自我定位和外部支持如何影响迁移后的落脚。",
    "friends": "上游信号用于观察人际交换：社交电量、需求表达和长期边界如何影响朋友与网络。",
    "home": "上游信号用于观察共同生活的承载力：恢复方式、稳定需求和情绪底色如何落到家务与空间。",
    "inner_life": "上游信号用于观察内在调节：情绪如何沉淀、恢复靠什么，以及自我评价是否会被一时状态带走。",
    "parents": "上游信号用于观察权威关系：自我是否稳、需求能否说清，以及面对评价时的社交压力。",
}

BLOCKED_EVIDENCE_TERMS = (
    "女命",
    "男命",
    "欺夫",
    "再嫁",
    "妻子",
    "夫主",
    "配偶",
    "孤寡",
    "好色",
    "咸池",
    "暗金",
    "笑面",
    "动刀",
    "狠戾",
    "嗜酒",
    "奸邪",
    "贫贱",
    "寡信",
    "毒害",
    "破散家业",
    "克子",
    "灾祸",
    "牢狱",
)


@lru_cache(maxsize=1)
def _rules() -> tuple[dict[str, dict[str, Any]], str]:
    payload = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    index: dict[str, dict[str, Any]] = {}
    for item in payload.get("rules", []):
        rule_id = str(item.get("出自哪条") or "").strip()
        if rule_id:
            index[rule_id] = item
    return index, str(payload.get("generated") or "unknown")


def _clean_rule_id(value: str) -> str:
    return str(value or "").split("｜", 1)[0].split("|", 1)[0].strip()


def select_evidence(
    profile: dict[str, Any],
    dimension_key: str,
    limit: int = 4,
) -> dict[str, Any]:
    """Return deterministic, source-bearing evidence for one report dimension."""

    index, generated = _rules()
    hit_map = profile.get("self_six_dims_hits") or {}
    source_dimensions = SOURCE_DIMENSIONS[dimension_key]
    matched: list[dict[str, Any]] = []
    seen: set[str] = set()
    matched_counts: dict[str, int] = {}
    candidates: dict[str, list[dict[str, Any]]] = {}
    for source_dimension in source_dimensions:
        hits = hit_map.get(source_dimension) or []
        matched_counts[source_dimension] = len(hits)
        candidates[source_dimension] = []
        for raw_id in hits:
            rule_id = _clean_rule_id(raw_id)
            if not rule_id or rule_id in seen:
                continue
            rule = index.get(rule_id)
            if not rule:
                continue
            source = str(rule.get("出处") or "").strip()
            quote = str(rule.get("原文片段") or "").strip()
            claim = str(rule.get("单人信号") or "").strip()
            condition = str(rule.get("机器条件") or "").strip()
            evidence_text = f"{claim} {quote} {condition}"
            unsafe = any(term in evidence_text for term in BLOCKED_EVIDENCE_TERMS)
            gender_specific = "gender:" in condition
            if not source or not quote or unsafe or gender_specific:
                continue
            seen.add(rule_id)
            logic = str(rule.get("判读逻辑") or "").strip()
            source_work, _, source_section = source.partition("·")
            candidates[source_dimension].append(
                {
                    "rule_id": rule_id,
                    "upstream_dimension": source_dimension,
                    "claim": claim,
                    "condition": condition,
                    "source": source,
                    "source_work": source_work.strip() or source,
                    "source_section": source_section.strip() or "原表未细分篇章",
                    "source_locator": f"{source}｜{rule_id}",
                    "source_path": f"{RULES_RELATIVE_PATH}#{rule_id}",
                    "quote": quote,
                    "logic": logic,
                    "reading": logic,
                    "direction": str(rule.get("方向") or "").strip(),
                    "mapping_note": MAPPING_NOTE[dimension_key],
                    "version": generated,
                    "evidence_level": "原文+机器条件"
                    if rule.get("机器条件")
                    else "原文",
                }
            )
    # Take one rule from each upstream dimension before taking a second.
    depth = 0
    while len(matched) < limit:
        added = False
        for source_dimension in source_dimensions:
            pool = candidates.get(source_dimension) or []
            if depth < len(pool):
                matched.append(pool[depth])
                added = True
                if len(matched) >= limit:
                    break
        if not added:
            break
        depth += 1
    for index, item in enumerate(matched, 1):
        item["evidence_id"] = f"{dimension_key.upper()}-E{index}"
    return {
        "items": matched,
        "matched_counts": matched_counts,
        "mapping_basis": (
            f"命盘在{('、'.join(source_dimensions))}等上游维度命中规则，"
            f"按“{MAPPING_NOTE[dimension_key]}”映射到当前维度。"
        ),
        "ruleset_generated": generated,
        "coverage": "matched" if matched else "no-reviewed-match",
    }


def select_evidence_with_g804(
    profile: dict[str, Any],
    dimension_key: str,
    limit: int = 4,
    g804_limit: int = 2,
) -> dict[str, Any]:
    """Keep the existing evidence chain and append read-only G8-04 cards."""

    result = select_evidence(profile, dimension_key, limit)
    try:
        g804_items = g8_04_corpus_adapter.select_g804_evidence(
            profile,
            dimension_key,
            g804_limit,
        )
    except (ValueError, OSError, RuntimeError):
        g804_items = []
    result["g804_items"] = g804_items
    result["g804_status"] = (
        "available" if g804_items else "unavailable_or_disabled"
    )
    return result


def evidence_count(report: dict[str, Any]) -> int:
    return sum(
        len((item.get("evidence") or {}).get("items") or [])
        for item in (report.get("dimensions") or {}).values()
    )
