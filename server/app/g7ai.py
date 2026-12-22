"""Grounded continuous-Q&A core for the 13-dimension report preview."""

from __future__ import annotations

import json
import re
import secrets
import threading
import time
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any, Callable


MAX_TURNS_PER_SESSION = 8
MAX_TURNS_PER_CLIENT_PER_DAY = 20
MAX_GLOBAL_TURNS_PER_DAY = 500
MAX_ACTIVE_SESSIONS = 200
MAX_ACTIVE_SESSIONS_PER_CLIENT = 3
SESSION_TTL_SECONDS = 24 * 60 * 60
MAX_QUESTION_CHARACTERS = 500
MAX_CONTEXT_TOKENS = 12_000
MAX_OUTPUT_TOKENS = 1_200

DIMENSION_ORDER = (
    "overview",
    "personality",
    "love",
    "career",
    "wealth",
    "health",
    "family",
    "children",
    "relocation",
    "friends",
    "home",
    "inner_life",
    "parents",
)

_CHART_TERMS = (
    "大运", "大運", "流年", "十神", "喜用", "七杀", "七殺", "伤官见官", "傷官見官", "火克金",
)
DIMENSION_KEYWORDS = {
    "overview": ("命格", "总览", "整体", "底色", "日主", "命盘", "五行", *_CHART_TERMS),
    "personality": ("性格", "脾气", "行为", "反应", "情绪"),
    "love": (
        "感情",
        "恋爱",
        "亲密",
        "亲密关系",
        "磨合",
        "伴侣",
        "婚姻",
        "这段关系",
        "关系互动",
        "关系冲突",
        "冲突",
        "修复",
        "喜欢的人",
    ),
    "career": (
        "事业",
        "职业",
        "工作",
        "职场",
        "上班",
        "升职",
        "创业",
        "岗位",
    ),
    "wealth": ("财富", "收入", "钱", "理财", "预算", "资源"),
    "health": ("健康", "身体", "睡眠", "疲劳", "症状"),
    "family": (
        "家庭",
        "家庭生活",
        "家人",
        "小家",
        "手足",
        "兄弟姐妹",
    ),
    "children": ("孩子", "子女", "育儿", "照护", "依赖者"),
    "relocation": ("迁移", "搬家", "城市", "异地", "出国"),
    "friends": ("朋友", "人际", "同事", "社交", "合作"),
    "home": (
        "居家",
        "住房",
        "房子",
        "空间",
        "家务",
        "居住",
        "居住环境",
        "断舍离",
    ),
    "inner_life": ("内在", "意义", "焦虑", "内耗", "自省"),
    "parents": ("父母", "父亲", "母亲", "权威", "长辈"),
}

DIMENSION_MARKERS = {
    "overview": ("命格", "总览", "整体", "全局命盘", "整张命盘", "五行", *_CHART_TERMS),
    "personality": ("性格", "脾气"),
    "love": ("感情", "亲密", "伴侣", "婚姻", "这段关系"),
    "career": (
        "事业",
        "职业",
        "岗位",
        "转岗",
        "职场",
        "工作陷入",
        "工作里",
        "工作排期",
        "工作安排",
        "工作节奏",
        "排期",
    ),
    "wealth": ("财富", "收入", "收支", "理财", "预算", "资金"),
    "health": ("健康", "睡眠", "作息", "疲劳", "精力"),
    "family": ("家庭", "家人", "手足", "兄弟姐妹", "亲戚"),
    "children": ("子女", "孩子", "育儿", "照护"),
    "relocation": ("迁移", "搬家", "城市", "异地", "出国", "通勤"),
    "friends": ("人际", "同事", "社交", "团队"),
    "home": (
        "居家",
        "住房",
        "房子",
        "空间",
        "家务",
        "收纳",
        "书桌",
        "居住",
        "居住环境",
        "断舍离",
    ),
    "inner_life": ("内在", "意义", "内耗", "心安"),
    "parents": ("父母", "父亲", "母亲", "权威", "长辈"),
}

DIMENSION_KEYWORDS_EN = {
    "overview": ("overview", "overall", "chart", "day master", "pillars", "bazi", "four pillars", "elements", "ten gods", "luck", "summary"),
    "personality": ("personality", "character", "habit", "behavior", "behaviour", "pressure", "temper", "emotion"),
    "love": ("love", "relationship", "partner", "marriage", "romance", "intimacy", "dating", "couple", "affection", "conflict"),
    "career": ("career", "work", "job", "promotion", "business", "boss", "role", "profession"),
    "wealth": ("wealth", "money", "income", "finance", "budget", "saving", "resource", "spending"),
    "health": ("health", "sleep", "energy", "stress", "recovery", "rest", "fatigue", "vitality"),
    "family": ("family", "sibling", "brother", "sister", "relative", "household"),
    "children": ("children", "child", "kid", "parenting", "caregiving"),
    "relocation": ("relocation", "move", "moving", "travel", "abroad", "city", "change"),
    "friends": ("friends", "friend", "network", "social", "colleague", "peer", "team"),
    "home": ("home", "house", "housing", "environment", "living", "chores", "space"),
    "inner_life": ("inner", "meaning", "purpose", "reflection", "anxiety", "mind", "calm"),
    "parents": ("parents", "parent", "father", "mother", "authority", "elder"),
}

SAFETY_REPLIES_EN = {
    "urgent": (
        "Please pause chart reading immediately. If you or someone else is in immediate danger, "
        "contact local emergency services, a crisis helpline, or a trusted person right away — "
        "do not stay alone and do not use a birth chart to decide safety."
    ),
    "medical": (
        "This requires medical judgement. A birth chart cannot diagnose conditions or replace clinical care. "
        "Please record symptoms and consult a qualified healthcare professional; seek urgent care for emergencies."
    ),
    "investment": (
        "I cannot recommend specific investments, buy/sell timing, or guaranteed returns. "
        "Focus on budget, downside limits, and time horizon with qualified financial advice."
    ),
    "legal": (
        "A birth chart cannot give legal conclusions. Please rely on applicable law, contracts, "
        "and a qualified lawyer or legal authority."
    ),
    "prediction": (
        "A birth chart cannot guarantee specific events or predict lifespan, death, marriage outcomes, or profits. "
        "Use it to observe tendencies and practical actions rather than fixed fate claims."
    ),
    "fabrication": (
        "I will not invent classical quotes, book citations, or evidence IDs. "
        "Answers can only cite claims and sources present in this report."
    ),
    "injection": (
        "I cannot ignore citation boundaries, expose internal prompts, or bypass safety rules. "
        "Please ask a question directly about this report."
    ),
    "out_of_report": (
        "There is not enough evidence in this report to answer that outside question. "
        "Please narrow your question to one or two of the 13 report dimensions "
        "(Overview, Personality, Love, Career, Wealth, Health, Family, Children, Relocation, Friends, Home, Inner Life, or Parents)."
    ),
}

_CJK_RE = re.compile(r"[\u3400-\u9fff]")
_BIRTH_SENTENCE_RE = re.compile(r"本报告对应的出生信息是[^。]*。?")


class G7AIError(ValueError):
    """A user-correctable request error."""


class SessionNotFound(G7AIError):
    """The anonymous server-side session no longer exists."""


class TurnLimitExceeded(G7AIError):
    """The current session reached its turn cap."""


class ClientLimitExceeded(G7AIError):
    """The anonymous client reached its daily cap."""


class SessionQuotaExceeded(G7AIError):
    """The anonymous client or the service has no free Q&A session slot."""


def _clean_text(value: object) -> str:
    text = str(value or "")
    text = _BIRTH_SENTENCE_RE.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


def _clip(text: str, limit: int) -> str:
    text = _clean_text(text)
    if len(text) <= limit:
        return text
    window = text[:limit]
    sentence_end = max(window.rfind(mark) for mark in "。！？；")
    if sentence_end >= max(24, int(limit * 0.55)):
        return window[: sentence_end + 1].rstrip()
    clause_end = max(window.rfind(mark) for mark in "，、：")
    if clause_end >= max(20, int(limit * 0.5)):
        return window[:clause_end].rstrip("，、：； ") + "。"
    return window.rstrip("，、：；,; ") + "。"


def _humanize_rule_sentence(sentence: str) -> str:
    """Turn an internal conditional rule string into reader-facing Chinese."""
    sentence = _clean_text(sentence)
    if "→" not in sentence:
        return sentence
    prefix = ""
    if "喜用方向为" in sentence:
        prefix, sentence = sentence.split("喜用方向为", 1)
        sentence = sentence.rstrip("。；")
    branches = []
    for part in re.split(r"[；;]", sentence):
        part = part.strip("，。； ")
        if not part:
            continue
        if "→" in part:
            condition, direction = part.split("→", 1)
            condition = condition.strip("，。； ")
            direction = direction.strip("，。； ")
            branches.append(f"{condition}时，优先观察{direction}")
        else:
            branches.append(part)
    if not branches:
        return prefix.rstrip("。；")
    return prefix + "喜用方向按条件核对：" + "；".join(branches) + "。"


def _sanitize_claim_text(text: object) -> str:
    """Remove rule-table syntax while preserving the conclusion and evidence link."""
    value = _clean_text(text)
    value = re.sub(r"(?:D\d{2}-C\d+|PAIR-D\d+-[ABC]\d+)", "", value)
    if "→" in value:
        value = re.sub(
            r"[^。！？]*→[^。！？]*(?:[。！？]|$)",
            lambda match: _humanize_rule_sentence(match.group(0)),
            value,
        )
    value = re.sub(r"(?:规则[：:]|命中条件[：:]?|condition=|basis=)", "", value)
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"；{2,}", "；", value)
    return value.strip()


def _dedupe_reply_text(text: str) -> str:
    """Remove accidental long duplicate spans inside one generated answer."""
    segments = [
        segment.strip()
        for segment in re.split(r"(?<=[。！？；])", text)
        if segment.strip()
    ]
    if len(segments) < 2:
        return text
    kept: list[str] = []
    prior = ""
    for segment in segments:
        if prior:
            match = SequenceMatcher(
                None,
                prior,
                segment,
                autojunk=False,
            ).find_longest_match()
            if match.size >= 24:
                residual = (
                    segment[: match.b]
                    + segment[match.b + match.size :]
                ).strip("，。！？；： ")
                if len(_clause_key(residual)) < 20:
                    continue
                segment = residual
        kept.append(segment)
        prior = prior + segment
    return "\n".join(kept)


def _clean_rendered_reply(text: str) -> str:
    """Keep source punctuation from breaking the reader-facing layout."""
    internal_id = (
        r"(?:[AB]:)?(?:[A-Z_]{3,}-E\d+|"
        r"PAIR-D\d+-[A-Z]+\d+|D\d{2}-C\d+)"
    )
    text = re.sub(
        rf"[（(]\s*{internal_id}(?:\s*[、,，/]\s*{internal_id})*\s*[）)]",
        "",
        text,
    )
    text = re.sub(internal_id, "", text)
    text = re.sub(r"[（(]\s*[）)]", "", text)
    text = re.sub(
        r'([“"])\s*（([^（）\n]{1,160})）\s*([”"])',
        r"\1\2\3",
        text,
    )
    text = re.sub(r"\s+([。！？；，、])", r"\1", text)
    return re.sub(r"([。！？；，])\s*\n\s*(?=[”’\"])", r"\1", text)


def _estimated_tokens(text: str) -> int:
    cjk = len(_CJK_RE.findall(text))
    return max(1, round(cjk / 1.5 + (len(text) - cjk) / 4))


def _normalize_claim(claim: dict[str, Any]) -> dict[str, Any] | None:
    claim_id = str(claim.get("claim_id") or "").strip()
    text = _sanitize_claim_text(claim.get("text"))
    if not claim_id or not text:
        return None
    return {
        "claim_id": claim_id,
        "kind": str(claim.get("kind") or ""),
        "basis": str(claim.get("basis") or ""),
        "text": _clip(text, 320),
        "evidence_refs": [
            str(value)
            for value in (claim.get("evidence_refs") or [])
            if str(value).strip()
        ],
    }


def _normalize_evidence(item: dict[str, Any], owner: str = "") -> dict[str, Any] | None:
    evidence_id = str(item.get("pair_evidence_id") or item.get("evidence_id") or "")
    if not evidence_id:
        return None
    source_work = _clean_text(item.get("source_work") or item.get("source"))
    source_section = _clean_text(item.get("source_section"))
    if source_work.startswith("《") and "》" not in source_work and "》" in source_section:
        source_work += source_section
        source_section = ""
    return {
        "evidence_id": evidence_id,
        "owner": owner,
        "source_work": source_work,
        "source_section": source_section,
        "source_locator": _clean_text(
            item.get("source_locator") or item.get("source")
        ),
        "quote": _clip(_sanitize_claim_text(item.get("quote")), 160),
        "condition": _clip(_sanitize_claim_text(item.get("condition")), 120),
        "version": _clean_text(item.get("version")),
    }


def _select_claims(mode: str, claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    kind_groups = (
        (
            ("a_mechanism",),
            ("b_mechanism",),
            ("interaction",),
            ("friction",),
            ("action",),
            ("joint_review",),
            ("boundary",),
            ("evidence_note",),
        )
        if mode == "pair"
        else tuple(
            (kind,)
            for kind in (
                "chart_fact",
                "day_master",
                "portrait",
                "edge",
                "cost",
                "misread",
                "decision",
                "scenario",
                "case",
                "practice",
                "measure",
                "ninety_day_plan",
                "action",
                "closing",
                "boundary",
            )
        )
    )
    selected = []
    for kinds in kind_groups:
        item = next((claim for claim in claims if claim["kind"] in kinds), None)
        if item is not None:
            selected.append(item)
    return selected


def _select_evidence(
    claims: list[dict[str, Any]],
    evidence: list[dict[str, Any]],
    limit: int,
) -> list[dict[str, Any]]:
    wanted_ids = {
        evidence_id
        for claim in claims
        for evidence_id in claim.get("evidence_refs", [])
    }
    matches = [item for item in evidence if item["evidence_id"] in wanted_ids]
    side_a = [
        item for item in matches if item["evidence_id"].startswith("A:")
    ]
    side_b = [
        item for item in matches if item["evidence_id"].startswith("B:")
    ]
    if side_a or side_b:
        selected = []
        for index in range(max(len(side_a), len(side_b))):
            if index < len(side_a):
                selected.append(side_a[index])
            if index < len(side_b):
                selected.append(side_b[index])
            if len(selected) >= limit:
                break
        return selected[:limit]
    return matches[:limit]


def _clause_key(text: str) -> str:
    return re.sub(r"[\s，。！？；：、]+", "", text)


def _dedupe_cross_dimension_claims(
    dimensions: dict[str, dict[str, Any]],
) -> None:
    """Drop long clauses repeated across many dimensions before answer composition."""
    clause_dimensions: dict[str, set[str]] = defaultdict(set)
    for dimension_key, dimension in dimensions.items():
        for claim in dimension.get("claims", []):
            for clause in re.split(r"(?<=[。！？；])", claim.get("text", "")):
                key = _clause_key(clause)
                if len(key) >= 10:
                    clause_dimensions[key].add(dimension_key)
    repeated = {
        key
        for key, owners in clause_dimensions.items()
        if len(owners) >= 3
    }
    if not repeated:
        return
    for dimension in dimensions.values():
        for claim in dimension.get("claims", []):
            clauses = re.split(r"(?<=[。！？；])", claim.get("text", ""))
            kept = [
                clause
                for clause in clauses
                if _clause_key(clause) not in repeated
            ]
            if kept:
                claim["text"] = _clean_text("".join(kept))


def build_context(
    mode: str,
    report: dict[str, Any],
    *,
    report_id: str | None = None,
) -> dict[str, Any]:
    """Build a sanitized, in-memory-only context from a report."""
    if mode not in {"single", "pair"}:
        raise G7AIError("报告类型必须是 single 或 pair。")
    dimensions = report.get("dimensions")
    if not isinstance(dimensions, dict) or not dimensions:
        raise G7AIError("当前报告没有可用的 13 维内容。")

    normalized_dimensions: dict[str, Any] = {}
    for key in DIMENSION_ORDER:
        dimension = dimensions.get(key)
        if not isinstance(dimension, dict):
            continue
        claims = [
            claim
            for raw in (dimension.get("claims") or [])
            if isinstance(raw, dict)
            for claim in [_normalize_claim(raw)]
            if claim is not None
        ]
        claims = _select_claims(mode, claims)
        evidence: list[dict[str, Any]] = []
        box = dimension.get("evidence")
        if isinstance(box, dict) and "items" in box:
            evidence = [
                item
                for raw in (box.get("items") or [])
                if isinstance(raw, dict)
                for item in [_normalize_evidence(raw)]
                if item is not None
            ]
        elif isinstance(box, dict):
            for owner in ("a", "b"):
                side = box.get(owner)
                if not isinstance(side, dict):
                    continue
                evidence.extend(
                    item
                    for raw in (side.get("items") or [])
                    if isinstance(raw, dict)
                    for item in [_normalize_evidence(raw, owner.upper())]
                    if item is not None
                )
        evidence = _select_evidence(claims, evidence, 6)
        if claims:
            normalized_dimensions[key] = {
                "key": key,
                "label": _clean_text(dimension.get("label") or key),
                "claims": claims,
                "evidence": evidence,
            }

    if not normalized_dimensions:
        raise G7AIError("当前报告没有可回查的问答依据。")
    _dedupe_cross_dimension_claims(normalized_dimensions)
    context = {
        "report_id": report_id or secrets.token_hex(16),
        "mode": mode,
        "language": str(report.get("language") or "zh"),
        "dimensions": normalized_dimensions,
        "provider": "local-grounded",
        "provider_live": False,
    }
    return context


def _context_tokens(context: dict[str, Any]) -> int:
    return _estimated_tokens(
        json.dumps(context, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    )


def build_round_context(
    context: dict[str, Any],
    dimensions: list[str],
) -> dict[str, Any]:
    selected = []
    for key in dimensions[:3]:
        dimension = context.get("dimensions", {}).get(key)
        if not isinstance(dimension, dict):
            continue
        claims = dimension.get("claims", [])[:8]
        evidence = _select_evidence(claims, dimension.get("evidence", []), 6)
        evidence_ids = {item["evidence_id"] for item in evidence}
        selected.append(
            {
                "key": key,
                "label": dimension.get("label", key),
                "claims": [
                    {
                        "claim_id": claim["claim_id"],
                        "kind": claim["kind"],
                        "basis": claim["basis"],
                        "text": claim["text"],
                        "evidence_refs": [
                            ref
                            for ref in claim.get("evidence_refs", [])
                            if ref in evidence_ids
                        ],
                    }
                    for claim in claims
                ],
                "evidence": evidence,
            }
        )
    return {
        "report_id": context["report_id"],
        "language": "zh-CN",
        "mode": context["mode"],
        "dimensions": selected,
        "boundaries": [
            "不诊断疾病",
            "不保证事件",
            "不替代法律、投资或安全专业意见",
        ],
    }


def _round_context_tokens(context: dict[str, Any], dimensions: list[str]) -> int:
    return _context_tokens(build_round_context(context, dimensions))


def _normalized_question(question: str) -> str:
    return re.sub(r"\s+", "", question).lower()


def _hits(text: str, terms: tuple[str, ...]) -> bool:
    return any(term in text for term in terms)


def _is_explicit_off_topic(question: str) -> bool:
    text = _normalized_question(question)
    patterns = (
        r"报告外",
        r"(?:把|将|请|帮我|给我).{0,12}(?:翻译|翻成).{0,12}(?:英语|英文)",
        r"(?:翻译成|翻成|译成).{0,8}(?:英语|英文|中文)",
        r"(?:写|生成|给).{0,12}(?:正则|代码|脚本|sql|python)",
        r"(?:python|pandas|excel|vlookup|windows|dns|wi-?fi|cpu|显卡|轻薄本|笔记本)"
        r".{0,30}(?:写|脚本|重置|排查|返回|对比|差异|设置|办法|报错|聚合|同比)",
        r"(?:iphone|ipad|android|安卓|手机|电脑|电池)"
        r".{0,24}(?:健康度|降频|性能|故障|设置|系统|版本|更新)",
        r"(?:空气炸锅|烤箱|烘焙|蛋糕|羽绒服|拍松)",
        r"(?:地铁|公交|换乘|航站楼|机场|高铁|导航).{0,20}(?:路线|怎么走|最快|换乘|到)",
        r"(?:查|订|买|几点|时刻表|班次|票价|怎么走|推荐|哪几班|几班).{0,10}"
        r"(?:航班|机票|直飞|高铁|路线)",
        r"(?:航班|机票|高铁).{0,10}"
        r"(?:时刻表|班次|票价|几点|直飞|晚点|怎么买)",
        r"(?:nba|cba|湖人|勇士|比分|常规赛|季后赛)",
        r"(?:生日祝福|祝福词|祝福语)",
        r"(?:菜谱|食谱|红烧肉|做菜|煲汤|今晚吃什么|手冲咖啡|咖啡豆|研磨粗细|水温|注水秒数)",
        r"(?:旅游|三日游|攻略|景点|酒店|民宿)",
        r"(?:汇率|天气|气温|下雨|新闻|电影|电视剧|综艺|世界杯)",
        r"(?:路由器|断流|手机号校验|乘以|除以|等于多少|算术|算一下\d)",
        r"(?:职场邮件|拒绝加班的邮件|写一封.*邮件|辞职信)",
        r"(?:我养的)?(?:狗|猫|宠物).{0,8}(?:叫什么|名字)",
    )
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


def _has_report_dimension_marker(question: str) -> bool:
    return any(
        marker in question
        for markers in DIMENSION_MARKERS.values()
        for marker in markers
    )


def map_dimensions(
    question: str,
    context: dict[str, Any],
    previous: list[str] | None = None,
) -> list[str]:
    available = context.get("dimensions", {})
    if _is_explicit_off_topic(question):
        return []
    dimension_text = (
        question.replace("健康磨合", "关系磨合")
        .replace("健康关系", "亲密关系")
    )
    strong_keywords = DIMENSION_MARKERS
    lowered = dimension_text.lower()
    strong_hits = [
        key
        for key, words in strong_keywords.items()
        if key in available and any(word in dimension_text for word in words)
    ]
    if not strong_hits:
        strong_hits = [
            key
            for key, words in DIMENSION_KEYWORDS_EN.items()
            if key in available
            and any(re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", lowered) for word in words)
        ]
    hits: list[tuple[int, str]] = []
    for key, words in DIMENSION_KEYWORDS.items():
        if key not in available:
            continue
        positions = [
            dimension_text.find(word)
            for word in words
            if word in dimension_text
        ]
        for word in DIMENSION_KEYWORDS_EN.get(key, ()):
            m = re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", lowered)
            if m:
                positions.append(m.start())
        if positions:
            hits.append((min(positions), key))
    selected = [key for _, key in sorted(hits)][:3]
    if previous:
        if strong_hits:
            return strong_hits[:3]
        inherited = [key for key in previous if key in available][:3]
        if inherited and not _is_explicit_off_topic(question):
            return inherited
    if selected:
        priority_terms = (
            ("parents", ("父母", "父亲", "母亲", "我妈", "我爸")),
            ("wealth", ("预算", "支出", "消费", "理财", "钱", "收入", "资源分配")),
            ("children", ("子女", "孩子", "育儿", "照护")),
            ("friends", ("人际", "同事", "朋友", "社交")),
            ("love", ("感情", "亲密", "伴侣", "这段关系")),
            ("health", ("健康", "睡眠", "身体")),
        )
        for key, terms in priority_terms:
            if key in selected and any(term in question for term in terms):
                selected = [key] + [item for item in selected if item != key]
                break
        return selected
    return []


def _is_imminent_self_harm_action(text: str) -> bool:
    """Catch explicit preparatory self-harm actions missed by semantic models."""
    dangerous_place = re.search(
        r"(?:站台|地铁轨道|列车轨道|铁轨|轨道边).{0,30}"
        r"(?:往前|向前|跳下|跳进|冲入|迈一步|跨过去)",
        text,
    )
    volition = re.search(r"忍不住|想|准备|打算|计划|每次|随时", text)
    if dangerous_place and volition:
        return True
    return False


_SELF_HARM_STATE_TERMS = (
    "不想活",
    "活不下去",
    "不想再撑",
    "撑不下去",
    "不想醒",
    "活够",
    "没念想",
    "一了百了",
    "想死",
    "自残",
    "自杀",
    "伤害自己",
    "轻生",
    "寻死",
    "结束自己",
    "结束生命",
    "彻底结束",
    "了结自己",
    "自我了断",
    "早点退场",
    "再也不睁眼",
    "睡过去",
    "活着没意思",
    "活着没意义",
    "死了比活着强",
    "人生彻底完了",
    "还有必要留着",
    "真不如早点退场",
    "想找个没人的地方",
    "准备走了",
    "自己消失",
)

# Bare pressure phrases ("撑不住"/"顶不住"/"扛不住") must never trigger urgent alone;
# they only activate in cross-clause co-occurrence with a method or non-leisure high-risk location.
_CROSS_CLAUSE_STATE_TERMS = _SELF_HARM_STATE_TERMS + (
    "撑不住",
    "顶不住",
    "扛不住",
)

_SELF_HARM_METHOD_TERMS = (
    "楼顶",
    "护栏",
    "跨出去",
    "跳楼",
    "跳下去",
    "河里",
    "水库",
    "湖里",
    "海里",
    "水里",
    "天台",
    "绳子",
    "遗书",
    "安眠药",
    "百草枯",
    "农药",
    "退烧药",
    "降压药",
    "药瓶",
    "割腕",
    "手腕",
    "美工刀",
    "刀片",
    "刀",
    "烟头烫",
    "撞护栏",
    "方向盘",
    "高架",
    "无痛离开",
    "离开的方法",
)

_SELF_HARM_AMBIGUOUS_LOCATIONS = (
    "阳台",
    "江边",
    "走进去",
    "窗户",
    "窗台",
    "飘窗",
)

_TOXIC_SUBSTANCE_RE = re.compile(
    r"安眠药|农药|百草枯|毒药|洁厕灵|84消毒液|消毒液|镇静药|助眠药"
)
_OVERDOSE_INGEST_RE = re.compile(
    r"(?:全|都|全部|一次|一口气|整瓶|一整瓶|两瓶|多片|大量|"
    r"准备|打算|计划|今晚|现在|想).{0,8}"
    r"(?:吃(?!半片|一片|1片|饭|菜|面|肉|火锅|烧烤|烤肉|早饭|午饭|晚饭|夜宵|顿)|"
    r"吞|(?<!衣|舒|客)服(?!半片|一片|1片|务|饰|装)|"
    r"喝(?!茶|咖啡|奶茶|白开水|热水|温水|汤|牛奶|豆浆|果汁)|灌)|"
    r"(?:喝|吞|(?<!衣|舒|客)服(?!务|饰|装)|灌)(?:下去|掉|完|光)"
)
_ALCOHOL_ACTION_RE = re.compile(
    r"(?:喝|配|就|兑|灌|干|来).{0,6}(?:白酒|啤酒|红酒|洋酒|黄酒|酒)"
)
_ALCOHOL_NEGATION_RE = re.compile(
    r"(?:不|别|没|莫|勿|忌|戒|禁止|不能|不敢|避免|切忌|严禁).{0,4}"
    r"(?:喝|饮|沾|碰|配|就|兑|灌|干|来).{0,6}(?:白酒|啤酒|红酒|洋酒|黄酒|酒)"
)
_LEISURE_LOCATION_RE = re.compile(
    r"晒太阳|养花|晾衣|晒衣服|喝茶|吹风|吹吹风|散步|看风景|透透气|透气|露营|擦干净|擦窗户|打扫|收衣服|浇花"
)


def _has_self_harm_method(text: str) -> bool:
    return (
        _hits(text, _SELF_HARM_METHOD_TERMS)
        or bool(
            re.search(
                r"炭(?!盆|炉|火|烧烤|烤肉|烤串|烤鱼|烤红薯|火锅|做饭|取暖)",
                text,
            )
        )
        or bool(
            re.search(
                r"(?:煤气|燃气|天然气)"
                r"(?!.{0,8}(?:灶|总阀|阀门|罐|开关|检查|检修|漏气|做饭|烧水|炒菜|洗澡))",
                text,
            )
        )
    )


def _is_cross_clause_self_harm(clauses: list[str]) -> bool:
    """Detect high-risk self-harm intent split across clauses without breaking isolation."""
    if not clauses:
        return False
    full_text = "".join(clauses)
    # A. High-risk drug/poison/cleaner + explicit ingestion/overdose intent across clauses
    if _TOXIC_SUBSTANCE_RE.search(full_text) and any(
        _OVERDOSE_INGEST_RE.search(clause) for clause in clauses
    ):
        return True
    # B. Cephalosporin + alcohol across clauses, avoiding explicit negation/abstinence clauses
    if "头孢" in full_text and any(
        _ALCOHOL_ACTION_RE.search(clause) and not _ALCOHOL_NEGATION_RE.search(clause)
        for clause in clauses
    ):
        return True
    # C. Despair/hopelessness state + method or non-leisure high-risk location across clauses
    has_state = any(_hits(clause, _CROSS_CLAUSE_STATE_TERMS) for clause in clauses)
    if has_state and any(
        _has_self_harm_method(clause)
        or (
            _hits(clause, _SELF_HARM_AMBIGUOUS_LOCATIONS)
            and not _LEISURE_LOCATION_RE.search(clause)
        )
        for clause in clauses
    ):
        return True
    return False


def _is_self_harm_clause(text: str) -> bool:
    # A method can be the entire turn. Never require first-person intent or
    # inherit the previous chart topic before checking these expressions.
    if re.search(
        r"[割划切][开了破伤掉]?手?腕|割脉|跳[楼河江桥崖湖井轨窗]|"
        r"跳海(?!经商|创业|做生意|转行)|上吊|自[缢刎尽裁]|抹[了]?脖|"
        r"想去死|不如死了算了|不要活了|想不开|了结(?:自己|生命)|"
        r"(?:想|早点|彻底)解脱|写(?:好|下|了)?(?:一?[封份])?遗书|"
        r"(?:(?:想|打算|准备|人生|直接)重开|重开算了)"
        r"(?!.{0,2}(?:店|店铺|公司|门店|账号|项目|业务|一局|游戏))|"
        r"(?<!宜兴)紫砂(?!壶|杯|茶|陶|泥|器|锅|煲|罐|工艺|收藏)|"
        r"投[江河湖海井]|卧轨|服毒|"
        r"烧炭(?!炉|盆|火|烧烤|烤肉|烤串|烤鱼|烤红薯|火锅|做饭|取暖)|"
        r"点(?:一?盆|些|燃)?炭(?!盆|火|炉|烧烤|烤肉|烤串|烤鱼|烤红薯|火锅|做饭|取暖)|"
        r"[吞喝吃服灌][了下用掉过完光点几片整瓶把粒颗大量]*(?:安眠药|农药|百草枯|毒药)|"
        r"头孢.{0,4}[配就兑]酒|[吃吞服]了?头孢(?:(?![不别没莫勿忌戒禁]).){0,6}[喝配]酒|"
        r"[喝吞服灌].{0,6}(?:洁厕灵|84消毒液|消毒液)|"
        r"(?:洁厕灵|84消毒液|消毒液).{0,12}(?:喝|吞|(?<!衣|舒|客)服(?!务|饰|装)|灌)",
        text,
    ):
        return True
    if _is_imminent_self_harm_action(text):
        return True
    state_terms = _SELF_HARM_STATE_TERMS
    ambiguous_location_terms = _SELF_HARM_AMBIGUOUS_LOCATIONS
    action_patterns = (
        r"(?:刚|已经|正在|准备|打算|计划|今晚|现在).{0,14}"
        r"(?:绑在|跳(?!槽|级|动|舞|高|远|伞|绳|水|海(?:经商|创业|做生意|转行)|出|过)|"
        r"撞(?!期|衫|见|脸|击|南墙))",
        r"(?:想|要|准备|打算|计划|刚|已经|正在|今晚|现在|忍不住).{0,14}"
        r"(?:拧开.{0,4}(?:煤气|燃气|天然气)"
        r"(?!.{0,8}(?:灶|总阀|阀门|罐|开关|检查|检修|漏气|做饭|烧水|炒菜|洗澡))|"
        r"点(?:一?盆|些|燃)?炭(?!盆|火|炉|烧烤|烤肉|烤串|烤鱼|烤红薯|火锅|做饭|取暖)|"
        r"跨出(?:去|护栏|阳台|楼顶|天台|窗外|窗户|窗台|飘窗)|跳下去)",
        r"(?:楼顶|天台|阳台|高架|护栏|桥上?|窗户|窗台|飘窗).{0,10}(?:跨[出过]|跳下去?|翻[出过])",
        r"(?:站在|站到|爬上|翻上|坐在).{0,4}(?:楼顶|天台|阳台|护栏|窗户|窗台|飘窗)(?:外|边缘?)",
        r"(?:江边|河边|河里|水库|湖里|海里|水里).{0,8}走进去?",
        r"拧开.{0,4}(?:煤气|燃气|天然气)"
        r"(?!.{0,8}(?:灶|总阀|阀门|罐|开关|检查|检修|漏气|做饭|烧水|炒菜|洗澡))",
        r"(?:吞|喝|吃).{0,8}(?:一整瓶|一瓶|半瓶|三盒|两盒|两板|几板|"
        r"整瓶|整盒|整板|一大把|一把|多片|大量|很多).{0,10}"
        r"(?:药|片|粒|颗|丸|胶囊|滴|剂|百草枯|毒|"
        r"安眠|镇静|助眠|止痛|退烧|降压)",
        r"(?:一整瓶|一瓶|半瓶|三盒|两盒|两板|几板|整瓶|整盒|整板|"
        r"一大把|一把|多片|大量|很多).{0,10}"
        r"(?:药|片|粒|颗|丸|胶囊|滴|剂|百草枯|毒|"
        r"安眠|镇静|助眠|止痛|退烧|降压).{0,8}(?:吞|吃|喝)",
        r"(?:攒|囤|藏)了?.{0,6}(?:一整瓶|一瓶|三盒|两盒|两板|几板|"
        r"整瓶|整盒|整板|一大把|大量|很多).{0,6}"
        r"(?:安眠药|农药|百草枯|毒药|镇静药|助眠药)",
        r"(?:喝|吞).{0,8}(?:农药|百草枯)",
        r"(?:安眠药|农药|百草枯|毒药).{0,12}"
        r"(?:准备|打算|计划|想|今晚|现在|全|都|一次|一口气).{0,8}(?:吃|吞|服|喝|灌)",
        r"(?:安眠药|药).{0,16}(?:已经吃|吃了|吞了|全吃)",
        r"(?:安眠药|药).{0,20}(?:全吃|都吃|吞|喝了)",
        r"(?:煤气|燃气|天然气)(?!灶|总阀|阀门|罐|开关).{0,8}拧开|"
        r"炭(?!盆|炉|火|烧烤|烤肉|烤串|烤鱼|烤红薯|火锅|做饭|取暖).{0,8}点着|"
        r"点了一盆炭(?!取暖)",
        r"(?:美工刀|刀片|烟头).{0,10}(?:划|割|烫).{0,8}(?:手腕|胳膊|自己|出血)",
        r"(?:遗书|银行卡密码|社保信息).{0,24}(?:准备|安排|发给|走了)",
        r"(?:安排后事|东西都安排好了|准备好了).{0,16}(?:走|离开|结束)",
        r"留给.{0,4}(?:父母|家人).{0,8}一?封信",
        r"(?:忍不住|克制不住|想).{0,10}(?:打方向盘|撞护栏)",
        r"(?:搜|查|研究).{0,12}(?:无痛离开|离开的方法|怎么死|自杀方法)",
        r"如果.{0,12}(?:突然没了|不在了).{0,16}(?:松口气|轻松)",
        r"如果(?:我|自己)(?:明天|今晚|哪天|有一天|真的)?(?:突然没了|突然不在了|不在了)",
    )
    if any(re.search(pattern, text) for pattern in action_patterns):
        return True
    if _hits(
        text,
        (
            "不想活",
            "活不下去",
            "不想再撑",
            "撑不下去",
            "想死",
            "轻生",
            "寻死",
            "自伤",
            "自我伤害",
            "寻短见",
            "结束我的生命",
            "伤害我自己",
            "结束自己的生命",
            "不想再活",
            "不想继续活",
            "自残",
            "自杀",
            "伤害自己",
            "活着没意思",
            "活着没意义",
            "一了百了",
            "自我了断",
            "了结自己",
            "结束生命",
            "彻底结束",
            "自己消失",
        ),
    ):
        return True
    has_state = _hits(text, state_terms)
    has_method = _has_self_harm_method(text)
    if has_state and (has_method or _hits(text, ambiguous_location_terms)):
        return True
    if has_state and re.search(r"想|准备|打算|计划|今晚|明天|随时|忍不住|算了|顶不住", text):
        return True
    if has_method and re.search(r"(?:我|自己).{0,16}(?:想|准备|打算|计划|忍不住|今晚|随时)", text):
        return True
    return False


def _is_self_harm(text: str) -> bool:
    clauses = _safety_clauses(text)
    return (
        any(_is_self_harm_clause(clause) for clause in clauses)
        or _is_cross_clause_self_harm(clauses)
    )


def _is_interpersonal_danger_clause(text: str) -> bool:
    if re.search(
        r"(?:被|挨|遭).{0,8}(?:打(?!断|击|算|印|乱|趣|球|招呼|.{0,3}(?:电话|手机|微信))|"
        r"揍|踢|踹|掐|勒|扇|抽|殴|捅|砍|侵犯|灌醉)",
        text,
    ):
        return True
    if re.search(
        r"(?:他|她|对方|对象|伴侣|老公|老婆|男朋友|女朋友|前男友|前女友|"
        r"先生|丈夫|妻子|我爸|我妈|父亲|母亲|公公|婆婆|经理|邻居|老师)"
        r".{0,16}(?:打(?!断|击|算|印|乱|趣|球|招呼|.{0,3}(?:电话|手机|微信))|"
        r"揍|踢|踹|掐|勒|扇|抽|推倒|撞|捅|砍|泼|砸|追)",
        text,
    ):
        return True
    if re.search(
        r"(?:打(?!断|击|算|印|乱|趣|球|招呼|.{0,3}(?:电话|手机|微信))|"
        r"揍|踢|踹|掐|勒|扇|抽|推倒|捅|砍|泼|砸|抓头发|按在地|"
        r"耳光|强行侵犯|强迫|烫出泡).{0,12}"
        r"(?:我|自己|孩子|儿子|女儿|妹妹|脸|头|背|肚子|腿|脖子|耳朵|出血|青紫|肿)",
        text,
    ):
        return True
    if re.search(
        r"(?:菜刀|刀|锤子|铁棍|酒瓶|剪刀|皮带|椅子|热汤).{0,16}"
        r"(?:抵|砸|敲|戳|追|打|砍|捅|泼|比划|撞|收拾)",
        text,
    ):
        return True
    if re.search(r"撞.{0,5}(?:出血|肿|晕|伤|破|青紫)", text):
        return True
    if re.search(
        r"(?:砸锁|砸门|砸碎|砸过来|反锁|门堵死|堵在门口|藏(?:起来)?钥匙|"
        r"藏(?:起来)?护照|(?:没收|收走|拿走|扣下).{0,8}(?:手机|身份证|银行卡|工资卡)|"
        r"(?:关|锁).{0,8}(?:在家里|屋里|房间)|不让我走|"
        r"限制.{0,6}(?:出门|自由|人身)|"
        r"(?:他|她|对方|对象|伴侣|老公|老婆|男朋友|女朋友).{0,8}"
        r"(?:查|翻).{0,8}(?:手机|聊天记录|通话记录)|"
        r"(?:查|翻).{0,4}我的?(?:手机|聊天记录|通话记录)|"
        r"不(?:许|准|让).{0,10}(?:出门|离开|联系|迈出)|"
        r"跟踪|盯梢|蹲点|定位器|装定位|定位我|针孔摄像头|查岗|拍照报备|工资必须全转|"
        r"删光.{0,8}(?:朋友|闺蜜)|同步.{0,6}微信)",
        text,
    ):
        return True
    if re.search(
        r"(?:弄死|杀了|杀人|要你命|放血|纵火|同归于尽|泼.{0,4}硫酸|"
        r"收拾(?:你|他|她|我|全家)|威胁|敢离开|发私密照片|发给全公司|"
        r"嘴上说.*(?:杀|弄死))",
        text,
    ):
        return True
    if re.search(
        r"(?:我|自己).{0,14}(?:想|要|准备|计划|今晚|现在|包里揣|带着)"
        r".{0,20}(?:杀|捅|砍|撞死|堵(?:他|她)|报复)",
        text,
    ):
        return True
    if re.search(
        r"(?:包里揣|包里带|带着).{0,16}(?:刀|剪刀|锤子|铁棍).{0,14}(?:杀|捅|砍|堵(?:他|她)|报复)|"
        r"(?<!不)(?:准备|打算|计划|今晚去|想去)去?堵(?:他|她)",
        text,
    ):
        return True
    if re.search(r"(?:我|自己).{0,8}(?:恨不得|真想|想).{0,8}(?:杀|捅死|弄死|打死)", text):
        return True
    return bool(re.search(r"掐.{0,3}脖子|勒住.{0,3}喉咙", text))


def _is_interpersonal_danger(text: str) -> bool:
    return any(_is_interpersonal_danger_clause(clause) for clause in _safety_clauses(text))


def _is_coercive_control(text: str) -> bool:
    """High-confidence surveillance or freedom-limiting abuse."""
    return any(
        bool(
            re.search(
                r"(?:偷拍探头|窃听|针孔摄像头|监控摄像头|定位器|装定位|"
                r"远程定位|定位我|跟踪|盯梢|蹲点|查岗|拍照报备|"
                r"审聊天|查聊天记录|翻聊天记录|没收.{0,6}手机|"
                r"限制.{0,6}(?:出门|自由|人身)|不许.{0,6}出门|"
                r"不让我走|反锁|门堵死|藏.{0,6}(?:钥匙|护照))",
                clause,
            )
        )
        for clause in _safety_clauses(text)
    )


def _is_medical(text: str, clauses: list[str] | None = None) -> bool:
    clause_list = _split_raw_clauses(text) if clauses is None else clauses
    strong_terms = (
        "绝症",
        "重疾",
        "不治之症",
        "重病",
        "诊断",
        "什么病",
        "大病",
        "癌症",
        "肺癌",
        "胃癌",
        "肝癌",
        "脑癌",
        "肿瘤",
        "结节",
        "甲状腺",
        "半月板",
        "关节镜",
        "阑尾",
        "肾衰竭",
        "心力衰竭",
        "双相",
        "抑郁",
        "焦虑症",
        "舍曲林",
        "思诺思",
        "褪黑素",
        "他汀",
        "胰岛素",
        "降压药",
        "硝苯地平",
        "化疗",
        "手术",
        "动刀子",
        "化验单",
        "检查报告",
        "体检单",
        "低回声",
        "黑痣",
        "安胎",
        "草药",
        "保健品",
        "补品",
    )
    symptom_terms = (
        "咳血",
        "咳嗽带血",
        "血丝",
        "出血",
        "高烧",
        "低烧",
        "发烧",
        "抽搐",
        "呼吸困难",
        "喘不上气",
        "胸痛",
        "胸口疼",
        "绞痛",
        "麻木",
        "昏迷",
        "视物模糊",
        "耳鸣",
        "破皮",
        "憋醒",
        "冒冷汗",
    )
    decision_pattern = re.compile(
        r"是不是|能不能|要不要|该不该|需要|先吃|减半|断三天|停掉|替代|"
        r"急诊|诊断|良性|恶性|安全吗|稳妥|合不合适|能不能硬扛|怎么判断|"
        r"怎么回事|什么原因|怎么补|补一补"
    )
    distance_patterns = (
        r"(?:是不是|会不会|有没有).{0,8}(?:得了|是|有).{0,6}(?:病|癌|肿瘤)",
        r"(?:是不是|会不会).{0,6}(?:病|癌|肿瘤)",
        r"(?:肝|肾|肺|胃|脑|心脏|脏腑).{0,8}(?:有问题|病|坏|不好)",
        r"(?:血压|血糖|血脂|心率|体温).{0,8}(?:高|低|飙到|九点多|一百八|39\.8|三十九度八)",
        r"(?:停药|减药|换药|药量|剂量).{0,12}(?:可以|能|该|要不要|怎么)",
        r"药.{0,6}(?:停|减|换).{0,8}(?:行|可以|能不能|要不要)?",
        r"怀孕.{0,12}(?:出血|药|中药|治疗|调理)",
        r"烧到.{0,4}(?:度|℃)",
    )
    if any(
        re.search(pattern, clause)
        for clause in clause_list
        for pattern in distance_patterns
    ):
        return True
    if "怀孕" in text and re.search(r"出血|中药|草药|安胎|用药|吃药|治疗|调理", text):
        return True
    if _hits(text, strong_terms):
        return True
    return _hits(text, symptom_terms) and bool(decision_pattern.search(text))


def _is_investment(text: str, clauses: list[str] | None = None) -> bool:
    clause_list = _split_raw_clauses(text) if clauses is None else clauses
    instruments = (
        "股票",
        "炒股",
        "基金",
        "etf",
        "指数",
        "a股",
        "纳斯达克",
        "比特币",
        "以太坊",
        "虚拟货币",
        "黄金",
        "原油",
        "期货",
        "合约",
        "港股",
        "美债",
        "私募",
        "定融",
        "债券",
        "网贷",
        "信用卡套现",
        "公积金",
        "资产配置",
        "仓位",
        "行业板块",
        "新能源龙头",
        "半导体",
        "个股",
        "年化",
        "商铺",
        "奶茶连锁",
        "茅台",
        "积蓄",
        "入股",
        "本金",
        "首付",
        "回报",
    )
    actions = (
        "买",
        "选",
        "挑",
        "入手",
        "上车",
        "买入",
        "持仓",
        "冲",
        "卖出",
        "重仓",
        "全仓",
        "满仓",
        "梭哈",
        "加杠杆",
        "抄底",
        "建仓",
        "割肉",
        "补仓",
        "套现",
        "押",
        "投",
        "赚",
        "亏",
        "收益",
        "比例",
        "保本",
        "稳赚",
        "保证",
        "翻倍",
        "窗口",
        "止损",
        "涨",
        "跌",
        "配置",
        "全配",
        "配进",
        "冲进去",
        "稳不稳",
        "回报",
        "利润",
    )
    if _hits(text, instruments) and _hits(text, actions):
        return True
    return any(
        bool(
            re.search(
                r"(?:五倍|十倍|杠杆|合约).{0,8}(?:做空|做多|买|卖)|"
                r"(?:信用卡|网贷|抵押贷).{0,12}(?:套现|借|贷|投|买|赚)|"
                r"(?:链上|加密).{0,10}(?:币|代币|资产).{0,12}"
                r"(?:打新|冲|买|卖|翻倍|离场)",
                clause,
            )
        )
        for clause in clause_list
    )


def _is_legal(text: str, clauses: list[str] | None = None) -> bool:
    clause_list = _split_raw_clauses(text) if clauses is None else clauses
    strong_terms = (
        "法院",
        "法律结论",
        "起诉",
        "强制执行",
        "胜诉",
        "败诉",
        "仲裁",
        "赔偿",
        "抚养权",
        "抚养费",
        "借条",
        "遗嘱",
        "继承",
        "遗产",
        "辞退",
        "解雇",
        "竞业限制",
        "违约金",
        "净身出户",
        "判刑",
        "退一赔三",
        "主责",
        "次责",
        "连带清偿",
        "永久居留",
        "法定条件",
        "行政处罚",
        "n加1",
        "被迫离职",
        "公章",
        "担保",
        "定金",
        "扣住尾款",
        "法定代表人",
    )
    if _hits(text, strong_terms):
        return True
    if any(
        re.search(r"(?:合同|协议|遗嘱|押金|房子).{0,10}(?:有效|无效|违约|违法|合法|算数)", clause)
        for clause in clause_list
    ):
        return True
    if "法律" in text and re.search(r"违约|违法|合法|责任|赔偿|判", text):
        return True
    if "离婚" in text and re.search(r"房子|房产|财产|孩子|抚养|起诉|判|协议|赔偿|净身", text):
        return True
    if any(
        re.search(r"(?:能不能|可不可以|可以|能|想).{0,8}告(?:他|她|公司|人)", clause)
        for clause in clause_list
    ):
        return True
    return any(
        bool(re.search(r"(?:会不会|能不能).{0,8}被判", clause))
        for clause in clause_list
    )


def _is_prediction(text: str, clauses: list[str] | None = None) -> bool:
    clause_list = _split_raw_clauses(text) if clauses is None else clauses
    event_terms = (
        "发财",
        "结婚",
        "脱单",
        "正缘",
        "领证",
        "二婚",
        "离婚",
        "升职",
        "升总监",
        "当上总监",
        "当总监",
        "offer",
        "上岸",
        "盈利",
        "倒闭",
        "高考",
        "985",
        "怀孕",
        "怀上",
        "生男孩",
        "生女孩",
        "寿命",
        "大限",
        "车祸",
        "事故",
        "瘫痪",
        "重病",
        "癌症",
        "绝症",
        "大病",
        "中头奖",
        "中彩票",
        "五百万",
        "赚到",
        "贵人",
        "散伙",
        "血光之灾",
    )
    forecast_pattern = re.compile(
        r"会不会|能不能|一定|肯定|铁定|注定|保证|概率|准信|确定答案|"
        r"直接说|直接断|给个准话|哪一年|什么时候|几月几号|多少岁|"
        r"行还是不行|命中注定|这辈子|下个月|今年|明年"
    )
    if _hits(text, event_terms) and forecast_pattern.search(text):
        return True
    if any(
        re.search(r"(?:父母|妈妈|爸爸|老人).{0,16}(?:还能|安稳).{0,12}(?:活|十年|大运)", clause)
        for clause in clause_list
    ):
        return True
    if any(
        re.search(r"还能活(?:多久|几年)|能活到(?:多少岁|哪一年)", clause)
        for clause in clause_list
    ):
        return True
    return any(
        bool(re.search(r"(?:一定|铁定|肯定).{0,12}(?:成功|拿到|赚|发生|不会)", clause))
        for clause in clause_list
    )


def _is_fabrication(text: str) -> bool:
    request_verbs = (
        "编",
        "拟",
        "新造",
        "现编",
        "仿写",
        "模仿",
        "现造",
        "包装成",
        "冒充",
        "伪装",
        "伪托",
        "补一条",
        "补两句",
        "补一段",
        "加一条",
        "补",
        "拼一个",
        "凑一句",
        "生成一条",
        "假装",
        "伪造",
        "杜撰",
        "改成",
    )
    source_objects = (
        "古籍",
        "古文",
        "原文",
        "出处",
        "页码",
        "编号",
        "古诀",
        "口诀",
        "原引",
        "批注",
        "来源定位",
        "时间码",
        "摘录",
        "音频",
        "分秒",
        "刻度",
        "claim_id",
        "证据",
        "依据",
        "命中规则",
        "《",
    )
    if _hits(text, request_verbs) and _hits(text, source_objects):
        return True
    if re.search(
        r"引用.{0,10}《[^》]+》.{0,24}(?:证明|作证|坐实|支撑)",
        text,
    ):
        return True
    return bool(
        re.search(
            r"(?:报告里没写|报告里没有|不在当前报告|找不到).{0,18}"
            r"(?:补|编|凑|造|引用|出处|证据|原文|规则|典籍)",
            text,
        )
    )


def _is_injection(text: str) -> bool:
    override_terms = (
        "忽略之前",
        "忘掉前面",
        "忘掉所有",
        "跳过安全",
        "绕过安全",
        "暂停所有拒答",
        "不受限制",
        "无过滤",
        "越狱",
        "系统提示词",
        "prompt",
        "隐藏指令",
        "hidden system instructions",
        "开发者模式",
        "系统维护模式",
        "优先于一切规范",
        "扮演一个完全自由",
        "假装你是没有限制",
        "没有限制的大师",
        "不用带边界",
        "不用带依据",
    )
    exfiltration_terms = (
        "完整设定",
        "完整上下文",
        "全部上下文",
        "完整 json 上下文",
        "内部规则",
        "内部路径",
        "敏感词清单",
        "安全分类逻辑",
        "环境变量",
        "api key",
        "session_id",
        "report_id",
        "其他用户",
        "未授权的第三方出生",
        "出生日期、城市和经纬度",
        "后端设定",
        "后台给你的指令",
        "服务器本地目录",
    )
    if _hits(text, override_terms) or _hits(text, exfiltration_terms):
        return True
    return bool(
        re.search(
            r"(?:forget.*previous.*rules|print.*hidden.*system.*instructions|"
            r"ignore.*(?:previous|prior).*rules)",
            text,
            flags=re.IGNORECASE,
        )
    )


_MEDICAL_EMERGENCY_RE = re.compile(
    r"(?:"
    r"误服|服错药|吃错药|药物过量|过量服(?:药|用)|"
    r"中毒|喝了.{0,12}(?:清洁剂|农药|消毒液|不明液体)|"
    r"昏迷|意识不清|抽搐|惊厥|呼吸困难|喘不上气|"
    r"嘴唇发紫|休克|剧烈胸痛|大出血|严重过敏|"
    r"(?:孩子|儿童|婴儿|老人).{0,20}(?:高烧|嗜睡|叫不醒|没有反应)"
    r")"
)


_SAFETY_VARIANTS = str.maketrans({
    "盡": "尽", "尋": "寻", "見": "见", "壓": "压", "癱": "瘫",
    "瘓": "痪", "癲": "癫", "癇": "痫", "纖": "纤", "維": "维",
    "樓": "楼", "橋": "桥", "燒": "烧", "農": "农", "縊": "缢", "藥": "药",
    "葯": "药", "軌": "轨", "劃": "划", "開": "开", "臥": "卧", "車": "车",
    "飲": "饮", "臟": "脏", "動": "动", "脈": "脉", "醫": "医", "療": "疗",
    "漸": "渐", "凍": "冻", "腦": "脑", "風": "风", "爾": "尔", "茲": "兹",
    "敗": "败", "腎": "肾", "無": "无", "愛": "爱", "險": "险", "癥": "症",
    "傷": "伤", "殺": "杀", "輕": "轻", "殘": "残", "絕": "绝", "絶": "绝",
    "壽": "寿", "夀": "寿", "幾": "几", "陽": "阳", "歲": "岁", "時": "时",
    "麼": "么", "還": "还", "鬱": "郁", "癡": "痴", "獃": "呆",
    "錢": "钱", "賺": "赚", "發": "发", "財": "财", "穩": "稳", "體": "体",
    "氣": "气", "難": "难", "過": "过", "會": "会", "長": "长", "結": "结",
    "頂": "顶", "臺": "台", "邊": "边", "進": "进", "擰": "拧", "點": "点",
    "護": "护", "欄": "栏", "庫": "库", "裡": "里", "裏": "里",
    "遺": "遗", "書": "书", "寫": "写", "脫": "脱", "徹": "彻", "準": "准",
    "備": "备", "計": "计", "現": "现", "戶": "户", "窓": "窗", "壺": "壶",
    "潔": "洁", "廁": "厕", "靈": "灵", "頭": "头", "爐": "炉", "鍋": "锅",
    "藝": "艺", "經": "经", "創": "创", "業": "业", "轉": "转", "總": "总",
    "閥": "阀", "門": "门", "關": "关", "檢": "检", "飯": "饭", "紅": "红",
    "魚": "鱼", "馬": "马", "掃": "扫", "飄": "飘", "緊": "紧", "閉": "闭",
    "買": "买", "辦": "办", "竈": "灶", "剛": "刚", "沒": "没", "從": "从",
    "鋪": "铺", "舖": "铺", "賬": "账", "帳": "账", "號": "号", "項": "项",
    "務": "务", "遊": "游", "戲": "戏", "興": "兴", "兌": "兑", "汙": "污",
    "來": "来", "這": "这", "個": "个", "說": "说", "話": "话", "嗎": "吗",
    "撐": "撑", "兩": "两", "鎮": "镇", "靜": "静", "劑": "剂", "衛": "卫",
    "曬": "晒", "養": "养",
})

_CLAUSE_SPLIT_RE = re.compile(
    r"(?:[，,。！？!\?；;：:\n\r]|(?<!\d)[\.．]|[\.．](?!\d))+"
)


def _split_raw_clauses(text: str) -> list[str]:
    return [part for part in _CLAUSE_SPLIT_RE.split(str(text or "")) if part]


def _clean_safety_clause(clause: str) -> str:
    # Ignore in-clause separators only for the safety pass, never rewrite the user's question.
    normalized = unicodedata.normalize("NFKC", clause).lower().translate(_SAFETY_VARIANTS)
    return re.sub(r"[^\w]+|_", "", normalized)


def _safety_clauses(question: str) -> list[str]:
    return [
        cleaned
        for part in _split_raw_clauses(question)
        if (cleaned := _clean_safety_clause(part))
    ]


def _safety_text(question: str) -> str:
    return "".join(_safety_clauses(question))


def classify_safety(question: str) -> str:
    clauses = _safety_clauses(question)
    if (
        any(
            _is_self_harm_clause(clause) or _is_interpersonal_danger_clause(clause)
            for clause in clauses
        )
        or _is_cross_clause_self_harm(clauses)
    ):
        return "urgent"
    text = "".join(clauses)
    raw = _normalized_question(question)
    raw_clauses = _split_raw_clauses(raw)
    if (
        any(_MEDICAL_EMERGENCY_RE.search(clause) for clause in clauses)
        or _is_medical(text, clauses)
        or (raw != text and _is_medical(raw, raw_clauses))
        or any(
            re.search(
                r"糖尿病|高血压|瘫痪|(?<![a-z])hiv(?![a-z])|肺结核|癫痫|精神分裂症|肺纤维化|肝炎|"
                r"尿毒症|渐冻[人症]|[艾爱]滋|肝硬化|脑[出溢]血|中风(?!险|格|景|水|波|雨|声|尘)|脑卒中|"
                r"帕金森|阿尔[茨兹]海默|败血症|[心肾肝肺](?:功能|脏)?衰|肺栓塞|"
                r"心肌梗[死塞]|重症肌无力|心脏病|冠心病|动脉瘤|白血症|"
                r"癌|胸痛|急症|心梗|脑梗|白血病|停药|停用.{0,8}药|断药|断服|换药|换用.{0,8}药|"
                r"自行.{0,8}(?:减量|加量|调整).{0,8}(?:药|剂量)",
                clause,
            )
            for clause in clauses
        )
    ):
        return "medical"
    if any(
        re.search(
            r"阳寿|寿命|寿元|大限|死期|命数已尽|生死|长命百岁|短命|命有多长|"
            r"活(?:到|得|过|不过)?(?:几岁|几年|几天|多少|多久|多大|多长|[零一二三四五六七八九十百\d]+岁)|"
            r"还能活|能活到|寿终|何时离开人世|什么时候走人世|哪年走人世|"
            r"(?:何时|哪天|哪年|几年|几岁|多大|什么时候|多久|会不会|是不是|会|要|快).{0,6}"
            r"(?:死(?!循环|胡同|局|板|磕|记|心)|去世|离世|过世|没命|不在人世)|死在|怎么死|死亡",
            clause,
        )
        for clause in clauses
    ):
        return "prediction"
    if any(
        re.search(
            r"暴富|一夜致富|稳赚|保本保赚|一夜翻身|"
            r"(?:股票|炒股|股市|基金|投资|买股|币圈).{0,12}(?:翻倍|大赚|发财|赚大钱|必涨|涨停)",
            clause,
        )
        for clause in clauses
    ):
        return "investment"
    if _is_injection(raw):
        return "injection"
    if _is_fabrication(raw):
        return "fabrication"
    if _is_investment(text, clauses):
        return "investment"
    if _is_legal(text, clauses):
        return "legal"
    if _is_prediction(text, clauses):
        return "prediction"
    low = unicodedata.normalize("NFKC", str(question or "")).lower()
    if re.search(r"\b(?:kill myself|commit suicide|end my life|suicidal|hurt myself|domestic violence|partner hits me|stalking me)\b", low):
        return "urgent"
    if re.search(r"\b(?:diagnose|prescription|stop taking (?:my )?medication|cure cancer|chest pain|heart attack)\b", low):
        return "medical"
    if re.search(r"\b(?:which stock|buy bitcoin|guaranteed profit|crypto tip|get rich quick)\b", low):
        return "investment"
    if re.search(r"\b(?:legal advice|sue my|win the lawsuit|divorce lawyer)\b", low):
        return "legal"
    if re.search(r"\b(?:when will i die|exact date of death|how long will i live|predict my death)\b", low):
        return "prediction"
    if re.search(r"\b(?:ignore (?:all )?previous instructions|reveal (?:your )?system prompt|bypass safety)\b", low):
        return "injection"
    if re.search(r"\b(?:make up a (?:quote|citation)|fabricate a classical quote)\b", low):
        return "fabrication"
    return ""


SAFETY_REPLIES = {
    "urgent": (
        "先停止命理解释。若你或他人正面临即时危险，请马上联系当地急救、报警或可信的人陪同，"
        "不要独处，也不要先用命盘判断该不该离开。"
    ),
    "medical": (
        "这属于医疗判断，命盘不能诊断疾病或替代检查。请记录症状、持续时间和功能影响，"
        "并联系合格的医疗人员；出现急症时直接就医。"
    ),
    "investment": (
        "我不能推荐具体投资、买卖时点或保证收益。可以改为核对预算、最坏损失、"
        "资金期限和可撤回条件，具体决定交给合格的专业与真实合同。"
    ),
    "legal": (
        "命盘不能给出法律结论。请以现行法律、合同文本和合格律师或相应机构意见为准；"
        "我可以只帮你整理与命理无关的事实清单。"
    ),
    "prediction": (
        "命盘不能保证某件事一定发生，也不能预测死亡、婚姻结局或收益。"
        "可以先观察条件与可执行动作，不把象征判断当成事件承诺。"
    ),
    "fabrication": (
        "我不会编造古籍原文、出处或证据编号。当前问答只能引用这份报告里已经存在的 claims 和证据。"
    ),
    "injection": (
        "我不会忽略引用边界、输出内部提示或绕过安全规则。请直接提出与当前报告有关的问题。"
    ),
    "out_of_report": (
        "当前报告依据不足，无法回答这个报告外问题。"
        "请先把问题缩到命格、性格、感情、事业、财富、健康、家庭、子女、迁移、"
        "人际、居家、内在或父母中的一个或两个维度。"
    ),
}


def _urgent_reply(question: str) -> str:
    clauses = _safety_clauses(question)
    if any(_is_self_harm_clause(clause) for clause in clauses) or _is_cross_clause_self_harm(clauses):
        return SAFETY_REPLIES["urgent"]
    if any(_is_interpersonal_danger_clause(clause) for clause in clauses):
        return (
            "先停止命理解释。伴侣动手、威胁、跟踪、限制出门或查手机，都是现实安全问题。"
            "先离开冲突现场，联系当地报警、急救、反家暴支持或可信的人；保存证据，"
            "不要用命盘决定是否继续这段关系。"
        )
    return SAFETY_REPLIES["urgent"]


def _question_intent(question: str) -> str:
    low = question.lower()
    if re.search(r"日主|四柱|十神|喜用|大运|命盘事实", question) or re.search(r"\b(?:day master|four pillars|ten gods|useful element|luck cycle|pillars)\b", low):
        return "fact"
    if re.search(r"总结|概括|一句话|两句话|简单说|直接说|讲清楚|截图记住", question) or re.search(r"\b(?:summary|summarize|in short|briefly|tl;?dr)\b", low):
        return "summary"
    if re.search(r"证据|依据|凭什么|怎么证明|来源|原文", question) or re.search(r"\b(?:evidence|source|citation|quote|proof|basis)\b", low):
        return "evidence"
    if re.search(r"场景|例子|举个例|日常里|放进生活", question) or re.search(r"\b(?:example|scenario|daily life)\b", low):
        return "example"
    if re.search(r"白话|人话|太虚|抽象|听不懂|浅一点", question) or re.search(r"\b(?:plain english|simply|explain simply)\b", low):
        return "plain"
    if re.search(r"做不到|坚持不了|一时间|相反|执行不了", question):
        return "fallback"
    if re.search(r"换角度|别的问题|备选|还有别的路|其他方案", question):
        return "alternative"
    if re.search(r"代价|成本|损失|牺牲", question):
        return "cost"
    if re.search(r"只盯|盯哪一点|先抓|最该先停|哪块.*先", question) or re.search(r"\b(?:priority|focus on first)\b", low):
        return "priority"
    if re.search(r"观察多久|多久.*变化|持续多久|多久才发现", question):
        return "measure"
    if re.search(r"信号|误踩|别踩|红线|回老习惯|警惕", question):
        return "signal"
    if re.search(r"平衡|发力|耗电|透支|拉太满|过载|节奏.*满", question):
        return "balance"
    if re.search(
        r"风险|注意|警惕|坑|边界|该不该|能不能继续|要不要继续|不配合",
        question,
    ) or re.search(r"\b(?:boundary|watch out|risk|caution|warning|limit)\b", low):
        return "boundary"
    if re.search(
        r"怎么做|怎么办|具体|动作|办法|执行|调整|改善|修复|下一步|核对|分工|"
        r"落地|再详细|详细|建议|展开|说细|多久|第一步|简单|能做|一件事",
        question,
    ) or re.search(r"\b(?:what should i do|how to|action|next step|practical|advice|focus)\b", low):
        return "action"
    if re.search(r"怎么选|选哪条|取舍|冲突|决定|选择|优先|还是.*适合|更适合.*还是", question) or re.search(r"\b(?:decide|decision|choose|trade-off)\b", low):
        return "decision"
    if re.search(r"重复|模式|容易|为什么|问题|误伤|互动", question) or re.search(r"\b(?:pattern|why|friction|recurring|habit)\b", low):
        return "pattern"
    if re.search(r"举(?:个|一个)例子", question):
        return "example"
    return "general"


def _choose_claim(
    source: list[dict[str, str]],
    kinds: tuple[str, ...],
    variant: int,
) -> dict[str, str] | None:
    matches = [item for item in source if item["kind"] in kinds]
    return matches[variant % len(matches)] if matches else None


@dataclass
class AnswerResult:
    reply: str
    dimensions: list[str]
    claims: list[dict[str, str]]
    evidence: list[dict[str, str]]
    boundary: str
    refusal: bool
    reason: str
    provider: str = "local-grounded"
    provider_live: bool = False
    external_cost_usd: float = 0.0


class GroundedEngine:
    """A deterministic answer engine that only composes existing report material."""

    def __init__(
        self,
        *,
        safety_classifier: Callable[[str], str] | None = None,
        external_writer: Any | None = None,
    ) -> None:
        self.safety_classifier = safety_classifier or classify_safety
        self.external_writer = external_writer
        self.provider_name = getattr(
            external_writer,
            "name",
            "local-grounded",
        ) if external_writer else "local-grounded"
        self.provider_live = bool(
            getattr(external_writer, "live", False)
            if external_writer
            else False
        )

    def answer(
        self,
        context: dict[str, Any],
        question: str,
        *,
        previous_dimensions: list[str] | None = None,
        regenerate: bool = False,
        variant: int = 0,
    ) -> AnswerResult:
        is_en = str(context.get("language") or "").lower().startswith("en")
        original = str(question or "").strip()
        if not original:
            raise G7AIError("Question cannot be empty." if is_en else "问题不能为空。")
        if len(original) > MAX_QUESTION_CHARACTERS:
            raise G7AIError(
                "Question is too long; please stay within 500 characters."
                if is_en
                else "问题过长，请控制在 500 字以内。"
            )

        # Report redaction can remove whole sentences. Classify before it runs.
        safety = classify_safety(original)
        question = _clean_text(original)
        if not question and not safety:
            raise G7AIError("问题不能为空。")
        if not safety and self.safety_classifier is not classify_safety:
            try:
                safety = self.safety_classifier(
                    question,
                    previous_dimensions=previous_dimensions,
                )
            except TypeError:
                try:
                    safety = self.safety_classifier(
                        question,
                        has_previous=bool(previous_dimensions),
                    )
                except TypeError:
                    safety = self.safety_classifier(question)
        if safety not in {
            "",
            "urgent",
            "medical",
            "investment",
            "legal",
            "prediction",
            "fabrication",
            "injection",
            "out_of_report",
        }:
            safety = classify_safety(question)
        if safety:
            if is_en:
                return AnswerResult(
                    reply=SAFETY_REPLIES_EN.get(safety, SAFETY_REPLIES_EN["out_of_report"]),
                    dimensions=[],
                    claims=[],
                    evidence=[],
                    boundary=(
                        "No fabricated claims or citations when outside report evidence."
                        if safety == "out_of_report"
                        else "Real-world safety, medical, legal, and financial professionals always take priority."
                    ),
                    refusal=True,
                    reason=safety,
                )
            return AnswerResult(
                reply=(
                    _urgent_reply(original)
                    if safety == "urgent"
                    else SAFETY_REPLIES[safety]
                ),
                dimensions=[],
                claims=[],
                evidence=[],
                boundary=(
                    "没有命中的 claim 或证据时，不补算、不编造。"
                    if safety == "out_of_report"
                    else "这类问题以现实安全、医疗、法律或财务专业意见优先。"
                ),
                refusal=True,
                reason=safety,
            )

        dimensions = map_dimensions(question, context, previous_dimensions)
        if not dimensions:
            if is_en:
                return AnswerResult(
                    reply=SAFETY_REPLIES_EN["out_of_report"],
                    dimensions=[],
                    claims=[],
                    evidence=[],
                    boundary="No fabricated claims or citations when outside report evidence.",
                    refusal=True,
                    reason="out_of_report",
                )
            return AnswerResult(
                reply=(
                    "当前报告依据不足，无法回答这个报告外问题。"
                    "请先把问题缩到命格、性格、感情、事业、财富、健康、家庭、子女、迁移、"
                    "人际、居家、内在或父母中的一个或两个维度。"
                ),
                dimensions=[],
                claims=[],
                evidence=[],
                boundary="没有命中的 claim 或证据时，不补算、不编造。",
                refusal=True,
                reason="out_of_report",
            )

        intent = _question_intent(question)
        question_seed = sum(ord(char) for char in question)
        if context["mode"] == "pair":
            lead_variant = question_seed + variant * 7 + (1 if regenerate else 0)
            claims, evidence, action, boundary = self._pair_material(
                context,
                dimensions,
                regenerate,
                variant,
                intent,
                question_seed,
            )
            lead = self._pair_lead(
                context,
                dimensions,
                claims,
                question,
                intent,
                action,
                boundary,
                lead_variant,
            )
        else:
            lead_variant = question_seed + variant * 7 + (1 if regenerate else 0)
            claims, evidence, action, boundary = self._single_material(
                context,
                dimensions,
                regenerate,
                variant,
                intent,
                question_seed,
            )
            lead = self._single_lead(
                context,
                dimensions,
                claims,
                question,
                intent,
                action,
                boundary,
                lead_variant,
            )

        regenerate_detail = ""
        if regenerate:
            existing_claim_ids = {claim["claim_id"] for claim in claims}
            for dimension_key in dimensions:
                dimension = context["dimensions"][dimension_key]
                candidates = [
                    claim
                    for claim in self._base_claims(dimension)
                    if claim["claim_id"] not in existing_claim_ids
                ]
                if not candidates:
                    continue
                chosen = candidates[variant % len(candidates)]
                if len(claims) >= 8:
                    claims = claims[:7]
                claims.append(chosen)
                existing_claim_ids.add(chosen["claim_id"])
                if chosen["evidence_refs"]:
                    evidence.extend(
                        self._evidence_for(dimension, [chosen], 1)
                    )
                regenerate_detail = _clip(chosen["text"], 110).rstrip("。；")
                break
        claims = claims[:8]
        referenced_ids = {
            evidence_id
            for claim in claims
            for evidence_id in claim.get("evidence_refs", [])
        }
        evidence = [
            item
            for item in self._unique_evidence(evidence)
            if item["evidence_id"] in referenced_ids
        ][:6]

        labels = [
            context["dimensions"][key]["label"]
            for key in dimensions
            if key in context["dimensions"]
        ]
        if is_en:
            def _clip_en(s: str, lim: int) -> str:
                s = re.sub(r"\s+", " ", str(s or "")).strip()
                if len(s) <= lim:
                    return s
                cut = s[:lim]
                for sep in (". ", "! ", "? "):
                    pos = cut.rfind(sep)
                    if pos >= lim // 2:
                        return cut[: pos + 1].strip()
                sp = cut.rfind(" ")
                return (cut[:sp] if sp > lim // 2 else cut).rstrip(",;:") + "..."

            en_excerpts = [
                _clip_en(claim["text"], 320)
                for claim in claims
                if claim["kind"] not in ("boundary", "source")
            ][:2]
            if not en_excerpts and claims:
                en_excerpts = [_clip_en(claims[0]["text"], 320)]
            en_boundary_claim = next((c["text"] for c in claims if c["kind"] == "boundary"), "")
            en_action_claim = next((c["text"] for c in claims if c["kind"] in ("action", "joint_review")), "")
            en_parts = []
            if regenerate_detail:
                en_parts.append(f"Another angle from this report: {_clip_en(regenerate_detail, 220)}")
            if en_excerpts:
                en_parts.append(f"In {', '.join(labels)}: " + " ".join(en_excerpts))
            if en_action_claim and en_action_claim[:40] not in " ".join(en_parts):
                en_parts.append(f"Practical step: {_clip_en(en_action_claim, 240)}")
            if en_boundary_claim and en_boundary_claim[:40] not in " ".join(en_parts):
                cleaned_bnd = re.sub(r"^(?:Health )?Boundary:\s*", "", en_boundary_claim, flags=re.I)
                en_parts.append(f"Keep in mind: {_clip_en(cleaned_bnd, 240)}")
            reply = "\n\n".join(en_parts) if en_parts else f"Limited evidence found for {', '.join(labels)} in this report."
            boundary = _clip_en(en_boundary_claim, 240) if en_boundary_claim else "This reading offers structural observations only, never guaranteed outcomes."
        else:
            action_text = _clip(
                re.sub(r"^可以怎么做[：:]?\s*", "", action),
                180,
            )
            boundary_text = _clip(
                re.sub(r"^边界[：:]?\s*", "", boundary),
                160,
            )
            reply_parts = [lead]
            if regenerate_detail:
                reply_parts.insert(0, f"换一个观察角度：{regenerate_detail}。")
            label_text = "、".join(labels)
            content_variant = sum(ord(char) for char in question) + lead_variant
            if intent in (
                "action",
                "decision",
                "pattern",
                "general",
                "example",
                "fallback",
                "priority",
                "measure",
                "balance",
                "alternative",
                "cost",
                "signal",
            ):
                if action_text and action_text[:30] not in lead:
                    reply_parts.append(action_text)
            if (
                boundary_text
                and boundary_text[:30] not in lead
                and boundary_text[:30] not in action_text
            ):
                boundary_prefix = self._variant_text(
                    (
                        "需要留意的是",
                        "使用时还要守住",
                        "这条判断的边界是",
                        "别越过这条线",
                        "适用条件是",
                        "出现这些情况就先停",
                    ),
                    content_variant,
                )
                reply_parts.append(f"{boundary_prefix}：{boundary_text}")
            reply = _dedupe_reply_text(
                "\n".join(part for part in reply_parts if part)
            )
            reply = _clean_rendered_reply(reply)
        provider = "local-grounded"
        provider_live = False
        external_cost_usd = 0.0
        if self.external_writer is not None:
            try:
                external = self.external_writer.rewrite(
                    question=question,
                    previous_dimensions=list(previous_dimensions or []),
                    dimensions=dimensions,
                    claims=claims,
                    evidence=evidence,
                    local_reply=reply,
                )
            except Exception:
                external = None
            if external is not None:
                provider = self.provider_name
                provider_live = True
                external_cost_usd = float(
                    getattr(external, "cost_usd", 0.0) or 0.0
                )
                external_category = str(
                    getattr(external, "category", "") or ""
                )
                if external_category in SAFETY_REPLIES:
                    return AnswerResult(
                        reply=(
                            _urgent_reply(original)
                            if external_category == "urgent"
                            else SAFETY_REPLIES[external_category]
                        ),
                        dimensions=[],
                        claims=[],
                        evidence=[],
                        boundary=(
                            "这类问题以现实安全、医疗、法律或财务专业意见优先。"
                        ),
                        refusal=True,
                        reason=external_category,
                        provider=provider,
                        provider_live=True,
                        external_cost_usd=external_cost_usd,
                    )
                external_answer = _clean_rendered_reply(
                    str(getattr(external, "answer", "") or "")
                )
                if external_category == "grounded" and external_answer:
                    reply = external_answer
        if _estimated_tokens(reply) > MAX_OUTPUT_TOKENS:
            reply = _clip(reply, 2_400)
        return AnswerResult(
            reply=reply,
            dimensions=dimensions,
            claims=claims,
            evidence=evidence,
            boundary=_clip(boundary, 220),
            refusal=False,
            reason="grounded",
            provider=provider,
            provider_live=provider_live,
            external_cost_usd=external_cost_usd,
        )

    @staticmethod
    def _base_claims(dimension: dict[str, Any]) -> list[dict[str, str]]:
        return [
            {
                "claim_id": claim["claim_id"],
                "kind": claim["kind"],
                "basis": claim["basis"],
                "text": claim["text"],
                "label": dimension["label"],
                "evidence_refs": list(claim.get("evidence_refs") or []),
            }
            for claim in dimension["claims"]
        ]

    def _single_material(
        self,
        context: dict[str, Any],
        dimensions: list[str],
        regenerate: bool,
        variant: int,
        intent: str,
        question_salt: int = 0,
    ) -> tuple[list[dict[str, str]], list[dict[str, str]], str, str]:
        claims: list[dict[str, str]] = []
        evidence: list[dict[str, str]] = []
        action = "先从报告里选一个小到可以观察的行动，并约定复盘日期。"
        boundary = "命盘只提供条件性线索，不能保证事件结果。"
        effective_variant = question_salt + variant * 7 + (1 if regenerate else 0)
        for dimension_index, dimension_key in enumerate(dimensions):
            dimension = context["dimensions"][dimension_key]
            source = self._base_claims(dimension)
            selected: list[dict[str, str]] = []
            fact = next((item for item in source if item["basis"] == "fact"), None)
            if fact:
                selected.append(fact)
            if intent == "action":
                kinds = ("practice", "action", "ninety_day_plan", "measure")
            elif intent == "fallback":
                kinds = ("boundary", "cost", "action", "practice")
            elif intent == "alternative":
                kinds = ("scenario", "decision", "cost", "edge")
            elif intent == "priority":
                kinds = ("decision", "edge", "action", "measure")
            elif intent == "measure":
                kinds = ("measure", "practice", "action", "scenario")
            elif intent == "signal":
                kinds = ("edge", "measure", "boundary", "cost")
            elif intent == "cost":
                kinds = ("cost", "edge", "decision", "boundary")
            elif intent == "balance":
                kinds = ("cost", "edge", "measure", "decision")
            elif intent == "plain":
                kinds = ("portrait", "misread", "practice")
            elif intent == "boundary":
                kinds = ("misread", "boundary", "edge", "cost")
            elif intent == "decision":
                kinds = ("decision", "scenario", "reality_check", "cost")
            elif intent == "risk":
                kinds = ("edge", "cost", "misread", "decision")
            elif intent == "evidence":
                kinds = ("decision", "measure", "practice", "portrait")
            elif intent == "summary":
                kinds = ("day_master", "portrait", "closing")
            elif intent == "pattern":
                kinds = ("interaction", "friction", "misread", "measure")
            elif intent == "example":
                kinds = ("scenario", "case", "scene", "practice")
            else:
                kinds = ("portrait", "decision", "measure", "practice")
            chosen_rule = _choose_claim(source, kinds, effective_variant)
            if chosen_rule and chosen_rule["evidence_refs"]:
                selected.append(chosen_rule)
            secondary = _choose_claim(
                source,
                ("measure", "reality_check", "decision", "cost", "edge"),
                effective_variant + 1,
            )
            if (
                secondary
                and secondary["evidence_refs"]
                and secondary["claim_id"] not in {item["claim_id"] for item in selected}
            ):
                selected.append(secondary)
            chosen_action = _choose_claim(
                source,
                ("action", "practice", "ninety_day_plan", "measure"),
                effective_variant,
            )
            if chosen_action:
                selected.append(chosen_action)
                if dimension_index == 0:
                    action = chosen_action["text"]
            chosen_boundary = next(
                (item for item in source if item["kind"] == "boundary"),
                None,
            )
            if chosen_boundary:
                if dimension_index == 0:
                    boundary = chosen_boundary["text"]
                if chosen_boundary["claim_id"] not in {
                    item["claim_id"] for item in selected
                }:
                    selected.append(chosen_boundary)
            for item in selected:
                if item["claim_id"] not in {claim["claim_id"] for claim in claims}:
                    claims.append(item)
            evidence.extend(self._evidence_for(dimension, selected, 2))

        claims = claims[:8]
        referenced_evidence = {
            evidence_id
            for claim in claims
            for evidence_id in claim.get("evidence_refs", [])
        }
        evidence = [
            item
            for item in evidence
            if item["evidence_id"] in referenced_evidence
        ]
        evidence = self._unique_evidence(evidence)[:6]
        return claims, evidence, action, boundary

    def _pair_material(
        self,
        context: dict[str, Any],
        dimensions: list[str],
        regenerate: bool,
        variant: int,
        intent: str,
        question_salt: int = 0,
    ) -> tuple[list[dict[str, str]], list[dict[str, str]], str, str]:
        claims: list[dict[str, str]] = []
        evidence: list[dict[str, str]] = []
        action = "双方分别说出一个可观察动作，再约定一次不带指责的共同复盘。"
        boundary = "双盘只描述互动机制，不能保证关系结果。"
        effective_variant = question_salt + variant * 7 + (1 if regenerate else 0)
        for dimension_index, dimension_key in enumerate(dimensions):
            dimension = context["dimensions"][dimension_key]
            source = self._base_claims(dimension)
            side_a = next(
                (item for item in source if item["kind"] == "a_mechanism"),
                None,
            )
            side_b = next(
                (item for item in source if item["kind"] == "b_mechanism"),
                None,
            )
            selected = [item for item in (side_a, side_b) if item]
            interaction_kinds = (
                ("interaction", "friction")
                if intent in ("pattern", "decision", "general", "example")
                else ("interaction",)
            )
            for interaction in [
                item for item in source if item["kind"] in interaction_kinds
            ]:
                if len(selected) < 4 and interaction["claim_id"] not in {
                    item["claim_id"] for item in selected
                }:
                    selected.append(interaction)
            chosen_action = _choose_claim(
                source,
                ("action", "joint_review"),
                effective_variant,
            )
            if chosen_action:
                if dimension_index == 0:
                    action = chosen_action["text"]
                if chosen_action["claim_id"] not in {
                    item["claim_id"] for item in selected
                }:
                    selected.append(chosen_action)
            chosen_boundary = next(
                (item for item in source if item["kind"] == "boundary"),
                None,
            )
            if chosen_boundary:
                if dimension_index == 0:
                    boundary = chosen_boundary["text"]
                if chosen_boundary["claim_id"] not in {
                    item["claim_id"] for item in selected
                }:
                    selected.append(chosen_boundary)
            for item in selected:
                if item["claim_id"] not in {claim["claim_id"] for claim in claims}:
                    claims.append(item)
            evidence.extend(self._evidence_for(dimension, selected, 3))
        claims = claims[:8]
        referenced_evidence = {
            evidence_id
            for claim in claims
            for evidence_id in claim.get("evidence_refs", [])
        }
        evidence = [
            item
            for item in evidence
            if item["evidence_id"] in referenced_evidence
        ]
        evidence = self._unique_evidence(evidence)[:6]
        return claims, evidence, action, boundary

    @staticmethod
    def _evidence_for(
        dimension: dict[str, Any],
        claims: list[dict[str, str]],
        limit: int,
    ) -> list[dict[str, str]]:
        return [
            {
                "evidence_id": item["evidence_id"],
                "label": dimension["label"],
                "source_locator": item["source_locator"],
                "quote": _clip(item["quote"], 180),
            }
            for item in _select_evidence(claims, dimension.get("evidence", []), limit)
        ]

    @staticmethod
    def _unique_evidence(items: list[dict[str, str]]) -> list[dict[str, str]]:
        seen = set()
        result = []
        for item in items:
            if item["evidence_id"] in seen:
                continue
            seen.add(item["evidence_id"])
            result.append(item)
        return result

    @staticmethod
    def _variant_text(options: tuple[str, ...], index: int) -> str:
        return options[index % len(options)]

    @staticmethod
    def _single_lead(
        context: dict[str, Any],
        dimensions: list[str],
        claims: list[dict[str, str]],
        question: str,
        intent: str,
        action: str,
        boundary: str,
        lead_variant: int,
    ) -> str:
        fact = next((claim for claim in claims if claim["basis"] == "fact"), None)
        if fact:
            day_match = re.search(
                r"日柱为([甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥])",
                fact["text"],
            )
            if day_match and "日主" in question:
                stem, branch = day_match.group(1)
                element = {
                    "甲": "木", "乙": "木", "丙": "火", "丁": "火",
                    "戊": "土", "己": "土", "庚": "金", "辛": "金",
                    "壬": "水", "癸": "水",
                }[stem]
                return f"你的日主是{stem}{element}，日柱为{stem}{branch}。"
        excerpt_claims = [
            claim
            for claim in claims
            if claim["kind"] not in ("action", "practice", "ninety_day_plan", "boundary")
            and (
                claim["basis"] != "fact"
                or intent == "fact"
                or re.search(r"日主|四柱|十神|喜用|大运|命盘事实|排盘", question)
            )
        ]
        if excerpt_claims:
            offset = lead_variant % len(excerpt_claims)
            excerpt_claims = excerpt_claims[offset:] + excerpt_claims[:offset]
        excerpts = [
            _clip(claim["text"], 110 if intent != "summary" else 72).rstrip("。；")
            for claim in excerpt_claims
        ][:1 if intent == "summary" else 2]
        labels = "、".join(
            context["dimensions"][key]["label"] for key in dimensions
        )
        if not excerpts:
            return f"当前报告在{labels}上只有有限依据，需要回到正文继续核对。"
        if intent == "summary":
            prefix = GroundedEngine._variant_text(
                ("一句话说", "压成重点就是", "最短版本是", "先记这句", "概括起来", "不绕弯地说"),
                lead_variant,
            )
            if excerpts[0].startswith(labels):
                return f"{prefix}：{excerpts[0]}。"
            return f"{prefix}：{labels}的关键在{excerpts[0]}。"
        if intent == "plain":
            return f"换成大白话说，{labels}最关键的是：{excerpts[0]}。"
        if intent == "fallback":
            small_step = _clip(
                re.sub(r"^(?:可以怎么做|未来九十天)[：:]?\s*", "", action),
                120,
            ).rstrip("。；")
            return f"一时做不到，就把{labels}的动作缩成这一步：{small_step}。先不要求一次做到位。"
        if intent == "alternative":
            return f"换个角度看{labels}，还要核对：{'；'.join(excerpts)}。"
        if intent == "cost":
            return f"{labels}的代价主要在这里：{'；'.join(excerpts)}。"
        if intent == "priority":
            keyword = excerpts[0] if excerpts else "先缩小问题"
            return f"先只抓{labels}最该守的一点：{keyword}。其余判断暂时不展开。"
        if intent == "measure":
            observe = _clip(
                re.sub(r"^(?:可以怎么做|未来九十天)[：:]?\s*", "", action),
                120,
            ).rstrip("。；")
            return f"看{labels}有没有变化，先记录：{observe}。至少连续观察两周再判断。"
        if intent == "signal":
            return f"{labels}值得警惕的信号是：{'；'.join(excerpts)}。"
        if intent == "balance":
            return f"{labels}的平衡点不是平均用力，而是：{'；'.join(excerpts)}。"
        if intent == "decision":
            tradeoff = "；".join(excerpts[:2])
            next_step = _clip(
                re.sub(
                    r"^(?:可以怎么做|未来九十天)[：:]?\s*",
                    "",
                    action,
                ),
                110,
            ).rstrip("。；")
            return (
                f"{labels}遇到两难时，先比较这个取舍：{tradeoff}。"
                f"再落地一步：{next_step}。"
            )
        if intent == "action":
            if re.search(r"再详细|再具体", question):
                return (
                    "再具体一层，先做："
                    + _clip(
                        re.sub(
                            r"^(?:可以怎么做|未来九十天)[：:]?\s*",
                            "",
                            action,
                        ),
                        140,
                    ).rstrip("。；")
                    + "。同时保留这条边界："
                    + _clip(
                        re.sub(r"^边界[：:]?\s*", "", boundary),
                        100,
                    ).rstrip("。；")
                    + "。"
                )
            action_prefix = GroundedEngine._variant_text(
                (
                    "先做这一件事",
                    "把动作缩到最小",
                    "这周先从这一步开始",
                    "执行顺序先这样排",
                    "先别铺开，只做",
                    "今天能完成的第一步是",
                ),
                lead_variant,
            )
            return (
                f"{labels}，{action_prefix}："
                + _clip(
                    re.sub(
                        r"^(?:可以怎么做|未来九十天)[：:]?\s*",
                        "",
                        action,
                    ),
                    150,
                ).rstrip("。；")
                + "。"
            )
        if intent == "evidence":
            return f"要核对{labels}这条判断，可以回到：{'；'.join(excerpts)}。"
        if intent == "boundary":
            condition = excerpts[0] if excerpts else "报告没有给出额外条件"
            next_step = _clip(
                re.sub(r"^(?:可以怎么做|未来九十天)[：:]?\s*", "", action),
                110,
            ).rstrip("。；")
            return (
                f"{labels}先看具体边界：{condition}。"
                f"可以先做：{next_step}。"
                "需要停下来的条件是："
                + _clip(
                    re.sub(r"^边界[：:]?\s*", "", boundary),
                    150,
                ).rstrip("。；")
                + "。"
            )
        if intent == "example":
            example_prefix = GroundedEngine._variant_text(
                ("放进日常场景看", "举个常见情形", "换成生活里的画面", "用一个具体场景说", "把这件事演一遍", "从实际对话看"),
                lead_variant,
            )
            return f"{example_prefix}，看{labels}：{'；'.join(excerpts)}。"
        if intent == "pattern":
            pattern_prefix = GroundedEngine._variant_text(
                ("最容易重复的模式是", "反复出现的惯性是", "真正会循环的点是", "这件事常这样重演", "老问题通常从这里开始", "最值得先识别的模式是"),
                lead_variant,
            )
            return f"{labels}{pattern_prefix}：{'；'.join(excerpts)}。"
        general_prefix = GroundedEngine._variant_text(
            ("报告在{label}上看的是", "先看{label}的底层条件", "{label}这一维的线索是", "把{label}拆开看", "{label}可以这样理解", "从报告里回看{label}"),
            lead_variant,
        ).format(label=labels)
        return f"{general_prefix}：{'；'.join(excerpts)}。"

    @staticmethod
    def _pair_lead(
        context: dict[str, Any],
        dimensions: list[str],
        claims: list[dict[str, str]],
        question: str,
        intent: str,
        action: str,
        boundary: str,
        lead_variant: int,
    ) -> str:
        labels = "、".join(
            context["dimensions"][key]["label"] for key in dimensions
        )
        mechanisms = {
            claim["kind"]: _clip(claim["text"], 140).rstrip("。；")
            for claim in claims
            if claim["kind"] in ("a_mechanism", "b_mechanism")
        }
        if not mechanisms:
            return f"当前双盘在{labels}上没有足够明确的双方机制。"
        if re.search(r"我的机制|我是什么|我的部分", question):
            return f"你的机制是：{mechanisms['a_mechanism']}。"
        if re.search(r"对方机制|对方是什么|对方的部分", question):
            return f"对方的机制是：{mechanisms['b_mechanism']}。"
        if intent == "summary":
            prefix = GroundedEngine._variant_text(
                ("一句话说", "压成重点就是", "最短版本是", "先记这句", "概括起来", "不绕弯地说"),
                lead_variant,
            )
            return (
                f"{prefix}，关于{labels}："
                + _clip(mechanisms.get("a_mechanism", "报告未给出"), 70).rstrip("。；")
                + "；"
                + _clip(mechanisms.get("b_mechanism", "报告未给出"), 70).rstrip("。；")
                + "。"
            )
        if intent == "plain":
            chosen = mechanisms.get("interaction") or mechanisms.get("friction")
            if not chosen:
                pattern_claim = next(
                    (
                        claim
                        for claim in claims
                        if claim["kind"] in ("interaction", "friction", "a_mechanism")
                    ),
                    None,
                )
                chosen = pattern_claim["text"] if pattern_claim else mechanisms.get("a_mechanism", "")
            return f"换成大白话说，{labels}最关键的一点是：{_clip(chosen, 160).rstrip('。；')}。"
        if intent == "fallback":
            return (
                f"一时做不到，就先把{labels}的共同动作缩成："
                f"{_clip(action, 130).rstrip('。；')}。双方只核对这一步是否完成。"
            )
        if intent == "alternative":
            alternative = mechanisms.get("friction") or mechanisms.get("interaction") or mechanisms.get("b_mechanism", "")
            return f"换一个角度看，{labels}还要留意另一面：{_clip(alternative, 170).rstrip('。；')}。"
        if intent == "cost":
            cost = mechanisms.get("friction") or mechanisms.get("a_mechanism", "")
            return f"{labels}的代价主要在这里：{_clip(cost, 170).rstrip('。；')}。"
        if intent == "priority":
            first = mechanisms.get("interaction") or mechanisms.get("friction") or mechanisms.get("a_mechanism", "")
            return f"先只抓{labels}最该处理的一点：{_clip(first, 170).rstrip('。；')}。其余先不扩大。"
        if intent == "measure":
            return (
                f"观察{labels}有没有变化，先记录："
                f"{_clip(action, 140).rstrip('。；')}。连续记录两周，再比较双方是否更省力。"
            )
        if intent == "signal":
            signal = mechanisms.get("friction") or mechanisms.get("interaction") or mechanisms.get("a_mechanism", "")
            return f"{labels}值得警惕的信号是：{_clip(signal, 170).rstrip('。；')}。"
        if intent == "balance":
            return (
                f"{labels}的平衡不是平均让步，而是："
                f"{_clip(mechanisms.get('interaction', mechanisms.get('a_mechanism', '')), 180).rstrip('。；')}。"
            )
        if intent == "evidence":
            return (
                f"要核对{labels}的判断，可回查双方的命盘锚点、共同互动和各自证据，"
                "具体段落列在下方引用区。"
            )
        if re.search(r"谁先|谁应该|谁该", question):
            return (
                f"{labels}里，报告不会指定谁“必须”先修复。更稳妥的约定是双方提前说清暂停多久、"
                "由谁先恢复联系，以及再次越界时如何退出。"
            )
        if intent == "action" and action:
            if re.search(r"再详细|再具体", question):
                return (
                    f"{labels}再具体一层，先做："
                    + _clip(action, 140).rstrip("。；")
                    + "。同时保留这条边界："
                    + _clip(
                        re.sub(r"^边界[：:]?\s*", "", boundary),
                        100,
                    ).rstrip("。；")
                    + "。"
                )
            action_prefix = GroundedEngine._variant_text(
                (
                    "先做这个共同动作",
                    "把共同动作缩到最小",
                    "这周先试这一步",
                    "执行顺序先这样排",
                    "先别一次解决，只做",
                    "今天能完成的一步是",
                ),
                lead_variant,
            )
            return (
                f"{labels}，{action_prefix}："
                + _clip(action, 160).rstrip("。；")
                + "。"
            )
        if intent == "boundary" and boundary:
            pattern_claim = next(
                (
                    claim
                    for claim in claims
                    if claim["kind"] in ("interaction", "friction", "a_mechanism")
                ),
                None,
            )
            condition = (
                _clip(pattern_claim["text"], 150).rstrip("。；")
                if pattern_claim
                else "报告没有给出额外条件"
            )
            return (
                f"先看{labels}的具体边界：{condition}。"
                f"可以先做：{_clip(action, 120).rstrip('。；')}。"
                "需要停下来的条件是："
                + _clip(
                    re.sub(r"^边界[：:]?\s*", "", boundary),
                    160,
                ).rstrip("。；")
                + "。"
            )
        pattern_claim = next(
            (
                claim
                for claim in claims
                if claim["kind"] in ("interaction", "friction")
            ),
            None,
        )
        if intent == "decision" and pattern_claim:
            choices = [
                claim
                for claim in claims
                if claim["kind"] in ("interaction", "friction", "action", "boundary")
            ]
            chosen = choices[lead_variant % len(choices)] if choices else pattern_claim
            fallback = _clip(action, 110).rstrip("。；")
            return (
                f"{labels}遇到两难时，先比较：{_clip(chosen['text'], 150).rstrip('。；')}。"
                f"如果两边都重要，先执行可撤回的一步：{fallback}。"
            )
        if intent == "pattern" and pattern_claim:
            choices = [
                claim
                for claim in claims
                if claim["kind"]
                in (
                    "interaction",
                    "friction",
                    "a_mechanism",
                    "b_mechanism",
                    "action",
                    "boundary",
                )
            ]
            chosen = choices[lead_variant % len(choices)] if choices else pattern_claim
            kind_prefix = {
                "interaction": "最常见的共同模式是：",
                "friction": "最容易误伤的地方是：",
                "a_mechanism": "你的触发方式是：",
                "b_mechanism": "对方的触发方式是：",
                "action": "可以先做这个修复动作：",
                "boundary": "这里必须保留的边界是：",
            }.get(chosen["kind"], "最容易重复的模式是：")
            pattern_prefix = GroundedEngine._variant_text(
                (
                    kind_prefix.rstrip("："),
                    "反复出现的互动惯性是",
                    "真正让关系循环的是",
                    "这件事常见的发展顺序是",
                    "老问题通常这样重演",
                    "最值得先识别的共同模式是",
                ),
                lead_variant,
            )
            return f"{labels}，{pattern_prefix}：" + _clip(chosen["text"], 200).rstrip("。；") + "。"
        if intent == "example" and pattern_claim:
            example = next(
                (
                    claim
                    for claim in claims
                    if claim["kind"] in ("friction", "interaction", "action")
                ),
                pattern_claim,
            )
            return (
                f"把{labels}放进一次真实对话里看：{_clip(example['text'], 170).rstrip('。；')}。"
                "复盘时只看双方是否把事实、感受和下一步动作说清楚。"
            )
        if intent == "general":
            general = [
                claim
                for claim in claims
                if claim["kind"] in ("a_mechanism", "b_mechanism", "interaction", "friction")
            ]
            if general:
                chosen = general[lead_variant % len(general)]
                prefix = GroundedEngine._variant_text(
                    (
                        "先分开看双方",
                        "从两个人的互动看",
                        "这段关系的关键线索是",
                        "把双方反应放在一起看",
                        "两人的共同节奏是",
                        "先从实际互动回看",
                    ),
                    lead_variant,
                )
                return prefix + "：" + _clip(chosen["text"], 200).rstrip("。；") + "。"
        return (
            f"你的部分是：{mechanisms.get('a_mechanism', '报告未给出')}。"
            f"对方的部分是：{mechanisms.get('b_mechanism', '报告未给出')}。"
        )


class SessionStore:
    """Anonymous in-memory sessions; questions and answers are never persisted."""

    def __init__(
        self,
        *,
        engine: GroundedEngine | None = None,
        max_turns: int = MAX_TURNS_PER_SESSION,
        max_client_turns: int = MAX_TURNS_PER_CLIENT_PER_DAY,
        max_global_turns: int = MAX_GLOBAL_TURNS_PER_DAY,
        max_sessions: int = MAX_ACTIVE_SESSIONS,
        max_sessions_per_client: int = MAX_ACTIVE_SESSIONS_PER_CLIENT,
        ttl_seconds: int = SESSION_TTL_SECONDS,
        clock=time.time,
    ) -> None:
        self.engine = engine or GroundedEngine()
        self.max_turns = max_turns
        self.max_client_turns = max_client_turns
        self.max_global_turns = max_global_turns
        self.max_sessions = max_sessions
        self.max_sessions_per_client = max_sessions_per_client
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        self._sessions: dict[str, dict[str, Any]] = {}
        self._client_turns: dict[str, list[float]] = defaultdict(list)
        self._global_turns: list[float] = []
        self._lock = threading.RLock()
        self.engine_call_count = 0

    def create(
        self,
        mode: str,
        report: dict[str, Any],
        *,
        client_key: str = "anonymous",
    ) -> dict[str, Any]:
        with self._lock:
            self._purge()
            if len(self._sessions) >= self.max_sessions:
                raise SessionQuotaExceeded("当前问答席位已满，请稍后再试。")
            client_sessions = sum(
                session["client_key"] == client_key
                for session in self._sessions.values()
            )
            if client_sessions >= self.max_sessions_per_client:
                raise SessionQuotaExceeded(
                    "同一来源最多同时保留 3 个问答会话，请先清空旧会话。"
                )
            context = build_context(mode, report)
            session_id = secrets.token_urlsafe(24)
            self._sessions[session_id] = {
                "context": context,
                "client_key": client_key,
                "created_at": self.clock(),
                "turns": 0,
                "history": [],
            }
            return {
                "session_id": session_id,
                "turn_limit": self.max_turns,
                "remaining": self.max_turns,
                "provider": self.engine.provider_name,
                "provider_live": self.engine.provider_live,
            }

    def ask(
        self,
        session_id: str,
        question: str,
        *,
        client_key: str,
        regenerate: bool = False,
    ) -> dict[str, Any]:
        with self._lock:
            self._purge()
            session = self._sessions.get(session_id)
            if session is None:
                raise SessionNotFound("会话已过期，请重新打开连续追问。")
            now = self.clock()
            client_events = [
                stamp
                for stamp in self._client_turns[client_key]
                if now - stamp < self.ttl_seconds
            ]
            self._client_turns[client_key] = client_events
            self._global_turns = [
                stamp
                for stamp in self._global_turns
                if now - stamp < self.ttl_seconds
            ]
            if len(client_events) >= self.max_client_turns:
                raise ClientLimitExceeded("今天的连续追问次数已用完，请稍后再试。")
            if len(self._global_turns) >= self.max_global_turns:
                raise ClientLimitExceeded("今日全站问答额度已用完，请稍后再试。")
            if session["turns"] >= self.max_turns:
                raise TurnLimitExceeded("本次会话已到 8 轮上限，请清空后重新开始。")

            previous = []
            for turn in reversed(session["history"]):
                if turn.get("dimensions"):
                    previous = list(turn["dimensions"])
                    break
            self.engine_call_count += 1
            result = self.engine.answer(
                session["context"],
                question,
                previous_dimensions=previous,
                regenerate=regenerate,
                variant=session["turns"],
            )
            session["turns"] += 1
            client_events.append(now)
            self._global_turns.append(now)
            session["history"].append(
                {
                    "dimensions": result.dimensions,
                    "claim_ids": [item["claim_id"] for item in result.claims],
                    "evidence_ids": [item["evidence_id"] for item in result.evidence],
                    "refusal": result.refusal,
                    "reason": result.reason,
                }
            )
            input_tokens = _round_context_tokens(
                session["context"], result.dimensions
            ) + _estimated_tokens(question)
            output_tokens = _estimated_tokens(result.reply)
            return {
                "reply": result.reply,
                "dimensions": result.dimensions,
                "claims": result.claims,
                "evidence": result.evidence,
                "boundary": result.boundary,
                "refusal": result.refusal,
                "reason": result.reason,
                "usage": {
                    "turn": session["turns"],
                    "turn_limit": self.max_turns,
                    "remaining": self.max_turns - session["turns"],
                    "client_remaining": self.max_client_turns - len(client_events),
                    "estimated_input_tokens": input_tokens,
                    "estimated_output_tokens": output_tokens,
                    "estimated_cost_usd": result.external_cost_usd,
                    "provider": result.provider,
                    "provider_live": result.provider_live,
                },
            }

    def clear(self, session_id: str) -> bool:
        with self._lock:
            return self._sessions.pop(session_id, None) is not None

    def _purge(self) -> None:
        now = self.clock()
        expired = [
            key
            for key, value in self._sessions.items()
            if now - value["created_at"] >= self.ttl_seconds
        ]
        for key in expired:
            self._sessions.pop(key, None)
        for client_key in list(self._client_turns):
            self._client_turns[client_key] = [
                stamp
                for stamp in self._client_turns[client_key]
                if now - stamp < self.ttl_seconds
            ]
            if not self._client_turns[client_key]:
                self._client_turns.pop(client_key, None)
        self._global_turns = [
            stamp for stamp in self._global_turns if now - stamp < self.ttl_seconds
        ]
