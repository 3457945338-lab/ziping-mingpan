"""Fact-based two-chart comparison for G8-05."""

from __future__ import annotations

from typing import Any

import pair13
import relationship_facts
import report13
import skill
from g8_05_contracts import (
    G805Error,
    element_counts,
    normalize_person,
    report_citations,
)


def _claim_texts(item: dict[str, Any], kinds: tuple[str, ...], limit: int) -> list[str]:
    return [
        str(claim.get("text") or "")
        for claim in item.get("claims") or []
        if claim.get("kind") in kinds and str(claim.get("text") or "")
    ][:limit]


def build_pair_sync(payload: dict[str, Any]) -> dict[str, Any]:
    lang = "en" if str(payload.get("lang") or "zh").strip().lower().startswith("en") else "zh"
    a_payload = payload.get("a")
    b_payload = payload.get("b")
    if not isinstance(a_payload, dict) or not isinstance(b_payload, dict):
        raise G805Error(
            "Please provide birth details for both people." if lang == "en" else "请提供双方出生参数。",
            code="invalid_request",
        )
    source_a, birth_a, method_a = normalize_person(
        a_payload.get("birth"),
        method_raw=a_payload.get("method"),
        person_id="A",
        role="self",
        default_gender="女",
    )
    source_b, birth_b, method_b = normalize_person(
        b_payload.get("birth"),
        method_raw=b_payload.get("method"),
        person_id="B",
        role="partner",
        default_gender="男",
    )
    profile_a = skill.main({"mode": "self", "self": birth_a})
    profile_b = skill.main({"mode": "self", "self": birth_b})
    relation = skill.main(
        {"mode": "partner", "self": birth_a, "partner": birth_b}
    )
    report_a = report13.build_13dim_report(profile_a, birth_a, lang=lang)
    report_b = report13.build_13dim_report(profile_b, birth_b, lang=lang)
    pillars_a = dict((report_a.get("bazi") or {}).get("pillars") or {})
    pillars_b = dict((report_b.get("bazi") or {}).get("pillars") or {})
    if not source_a.get("t"):
        pillars_a["时"] = ""
    if not source_b.get("t"):
        pillars_b["时"] = ""
    ten_gods_a = dict((report_a.get("bazi") or {}).get("shishen") or {})
    ten_gods_b = dict((report_b.get("bazi") or {}).get("shishen") or {})
    if not source_a.get("t"):
        ten_gods_a["时"] = ""
    if not source_b.get("t"):
        ten_gods_b["时"] = ""
    pair_report = pair13.build_pair13_report(
        report_a,
        report_b,
        birth_a,
        birth_b,
        relation,
        lang=lang,
    )
    love = (pair_report.get("dimensions") or {}).get("love") or {}
    shared = _claim_texts(love, ("interaction", "joint_review"), 3)
    complementary = _claim_texts(
        love,
        ("a_mechanism", "b_mechanism"),
        2,
    )
    friction = _claim_texts(love, ("friction", "boundary"), 3)
    actions = _claim_texts(love, ("action",), 2)
    raw_facts = relationship_facts.facts_for_pair(birth_a, birth_b)
    facts = {
        "a": raw_facts.get("A") or {},
        "b": raw_facts.get("B") or {},
    }
    citations = report_citations(
        pair_report,
        ("love", "family", "career"),
        claims_per_dimension=2,
        evidence_per_dimension=2,
    )
    if lang == "en":
        if not shared:
            shared = ["Review the full two-chart report to verify shared interaction cues."]
        if not complementary:
            complementary = ["No additional complementary cues returned beyond the full report."]
        if not friction:
            friction = ["No extra friction points listed; verify against real communication."]
        if not actions:
            actions = ["Agree on one small, reversible action and review it together after two weeks."]
        boundaries = [
            "Sync highlights structural similarity, complement, and friction — never a relationship verdict.",
            "No compatibility score is generated, and no person is blamed as incompatible.",
            "Never replace safety, medical, financial, or legal advice with chart readings.",
        ]
    else:
        if not shared:
            shared = ["双方共同互动需要回到完整双盘报告核对，当前没有额外共同线索。"]
        if not complementary:
            complementary = ["双方各自机制暂未形成可展示的互补项。"]
        if not friction:
            friction = ["当前没有额外的摩擦项，仍需结合真实沟通核对。"]
        if not actions:
            actions = ["先约定一个可撤回、可复查的小行动，再观察两周。"]
        boundaries = [
            "同频只表示命盘结构相似、互补或摩擦，不代表关系结果。",
            "不提供婚配评分，也不判断谁克谁、谁必须修复。",
            "关系安全、医疗、财务和法律问题不使用命盘替代专业意见。",
        ]
    return {
        "ok": True,
        "language": lang,
        "pillars": {
            "a": pillars_a,
            "b": pillars_b,
        },
        "day_master": {
            "a": report_a.get("day_master", ""),
            "b": report_b.get("day_master", ""),
        },
        "elements": {
            "a": element_counts(pillars_a),
            "b": element_counts(pillars_b),
        },
        "ten_gods": {
            "a": ten_gods_a,
            "b": ten_gods_b,
        },
        "yongshen": {
            "a": report_a.get("bazi", {}).get("yongshen", ""),
            "b": report_b.get("bazi", {}).get("yongshen", ""),
        },
        "shared_patterns": shared,
        "complementary_patterns": complementary,
        "friction_patterns": friction,
        "communication_actions": actions,
        "facts": facts,
        "citations": citations,
        "full_report_url": "/preview/g6c/pair",
        "restore_payload": {
            "a": {"birth": source_a, "method": method_a},
            "b": {"birth": source_b, "method": method_b},
        },
        "boundaries": boundaries,
    }
