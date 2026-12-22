"""Normalize real engine fields for the G6-B chart view."""

from __future__ import annotations

from typing import Any

import panming_fields
import skill


TEN_GOD_GROUPS = ("比劫", "食伤", "财", "官杀", "印")
VISIBLE_SOURCE = "bazi_self.shishen"


def _yin_yang(char: str, table: list[str]) -> str:
    return "阳" if table.index(char) % 2 == 0 else "阴"


def _group(name: str) -> str:
    if name in {"比肩", "劫财"}:
        return "比劫"
    if name in {"食神", "伤官"}:
        return "食伤"
    if name in {"正财", "偏财"}:
        return "财"
    if name in {"正官", "七杀"}:
        return "官杀"
    if name in {"正印", "偏印"}:
        return "印"
    return ""


def _positions_for_relation(
    value: str,
    zhi_positions: dict[str, list[str]],
) -> list[str]:
    positions: list[str] = []
    for char in value:
        if char not in panming_fields.TWELVE_ZHI:
            continue
        for position in zhi_positions.get(char, []):
            if position not in positions:
                positions.append(position)
    order = {"年": 0, "月": 1, "日": 2, "时": 3}
    return sorted(positions, key=lambda item: order.get(item, 99))


def _dimension_payloads(report: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for dimension in (report.get("dimensions") or {}).values():
        items.append(
            {
                "key": dimension.get("key"),
                "code": dimension.get("code"),
                "label": dimension.get("label"),
                "claims": dimension.get("claims") or [],
                "evidence": (dimension.get("evidence") or {}).get("items") or [],
            }
        )
    return items


def build_chart_payload(
    self_report: dict[str, Any],
    report: dict[str, Any],
) -> dict[str, Any]:
    bazi = self_report.get("bazi_self") or {}
    pillars = bazi.get("pillars") or {}
    visible = bazi.get("shishen") or {}
    has_hour = bool(bazi.get("has_hour")) and bool(pillars.get("时"))
    distribution = skill._wuxing_dist(bazi)
    wang_score = skill._wang_score(bazi)
    signals = skill._geju_signals(bazi)
    shensha = skill._shensha_signals(pillars, str(report.get("birth", {}).get("gender") or "女"))
    zhi_positions: dict[str, list[str]] = {}
    pillar_cards: list[dict[str, Any]] = []
    hidden_rows: list[dict[str, Any]] = []
    for position, value in pillars.items():
        if not value:
            pillar_cards.append(
                {
                    "position": position,
                    "value": None,
                    "empty": "未提供" if position == "时" else "未返回",
                    "source": f"bazi_self.pillars.{position}",
                }
            )
            continue
        stem, branch = value[0], value[1]
        zhi_positions.setdefault(branch, []).append(position)
        hidden = []
        for hidden_stem in panming_fields.ZHI_CANG.get(branch, ()):
            god = panming_fields._shishen(pillars.get("日", "")[:1], hidden_stem)
            row = {
                "position": position,
                "branch": branch,
                "stem": hidden_stem,
                "ten_god": god,
                "yin_yang": _yin_yang(hidden_stem, panming_fields.TEN_GAN),
                "source": f"panming_fields.ZHI_CANG.{branch}",
            }
            hidden.append(row)
            hidden_rows.append(row)
        pillar_cards.append(
            {
                "position": position,
                "gender": "日主" if position == "日" else visible.get(position),
                "stem": stem,
                "branch": branch,
                "stem_wuxing": panming_fields.GAN_WX.get(stem),
                "branch_wuxing": panming_fields.ZHI_WX.get(branch),
                "stem_yin_yang": _yin_yang(stem, panming_fields.TEN_GAN),
                "branch_yin_yang": _yin_yang(branch, panming_fields.TWELVE_ZHI),
                "hidden": hidden,
                "source": f"bazi_self.pillars.{position}",
            }
        )

    visible_rows = []
    for position in ("年", "月", "时"):
        value = visible.get(position)
        if value:
            visible_rows.append(
                {
                    "position": position,
                    "ten_god": value,
                    "group": _group(value),
                    "source": f"bazi_self.shishen.{position}",
                }
            )

    visible_groups = {
        category: {
            "count": sum(row["group"] == category for row in visible_rows),
            "positions": [
                f"{row['position']}{row['ten_god']}"
                for row in visible_rows
                if row["group"] == category
            ],
        }
        for category in TEN_GOD_GROUPS
    }
    hidden_groups = {
        category: {
            "count": sum(_group(row["ten_god"]) == category for row in hidden_rows),
            "positions": [
                f"{row['position']}{row['stem']}{row['ten_god']}"
                for row in hidden_rows
                if _group(row["ten_god"]) == category
            ],
        }
        for category in TEN_GOD_GROUPS
    }

    relation_hits = []
    for kind in ("六合", "三合", "相冲", "相害"):
        for value in signals.get(kind) or []:
            relation_hits.append(
                {
                    "kind": kind,
                    "value": value,
                    "positions": _positions_for_relation(str(value), zhi_positions),
                    "source": f"bazi_self.signals.{kind}",
                }
            )
    for value in signals.get("相刑") or signals.get("三刑") or []:
        relation_hits.append(
            {
                "kind": "相刑",
                "value": value,
                "positions": _positions_for_relation(str(value), zhi_positions),
                "source": "bazi_self.signals.相刑",
            }
        )

    def relation_state(kind: str, *, available: bool = True) -> dict[str, Any]:
        values = signals.get(kind) or []
        if not available:
            state, detail = "engine_unavailable", "当前引擎未返回独立信号"
        elif values:
            state, detail = "hit", f"命中 {len(values)} 条"
        else:
            state, detail = "not_hit", "本次返回字段无记录"
        return {"kind": kind, "state": state, "detail": detail}

    coverage = [
        relation_state("六合"),
        relation_state("三合"),
        relation_state("天干五合", available=False),
        relation_state("三会", available=False),
        relation_state("相冲"),
        {
            "kind": "相刑",
            "state": "hit" if signals.get("三刑") else "not_hit",
            "detail": f"命中 {len(signals.get('三刑') or [])} 条"
            if signals.get("三刑")
            else "本次返回字段无记录",
        },
        relation_state("相害"),
        relation_state("相破", available=False),
    ]
    markers = []
    if skill.has_taohua(bazi):
        markers.append(
            {
                "kind": "桃花",
                "value": "命中",
                "source": "skill.has_taohua(bazi_self)",
            }
        )
    day_stem = pillars.get("日", "")[:1]
    lu_branch = skill.GAN_LU.get(day_stem)
    if lu_branch and any(value and value[1] == lu_branch for value in pillars.values()):
        markers.append(
            {
                "kind": "禄",
                "value": "命中",
                "source": "skill.GAN_LU(bazi_self.pillars.日[0]) + bazi_self.pillars",
            }
        )

    future = (self_report.get("timeline") or {}).get("future") or []
    return {
        "version": "g6b-chart-v1",
        "display": {
            "birth": report.get("birth") or {},
            "day_master": pillars.get("日", "")[:1],
            "has_hour": has_hour,
        },
        "pillars": pillar_cards,
        "wuxing_distribution": distribution,
        "wang_score": {
            "score": wang_score,
            "max": 10,
            "source": "skill._wang_score(bazi_self)",
        },
        "yongshen": {
            "value": bazi.get("yongshen") or "未能确认",
            "source": "bazi_self.yongshen",
        },
        "jishen": {
            "value": bazi.get("jishen") or "未能确认",
            "source": "bazi_self.jishen",
        },
        "visible_ten_gods": visible_rows,
        "hidden_ten_gods": hidden_rows,
        "ten_god_groups": {
            "visible": visible_groups,
            "hidden": hidden_groups,
        },
        "relations": {
            "hits": relation_hits,
            "markers": markers,
            "coverage": coverage,
            "unsupported": ("天干五合", "三会", "相破"),
        },
        "dayun": [
            {
                "index": index,
                "value": value,
                "source": f"bazi_self.dayun[{index - 1}]",
            }
            for index, value in enumerate(bazi.get("dayun") or [], 1)
        ],
        "current_dayun": self_report.get("current_dayun"),
        "timeline_future": future,
        "annual_trigger": future[0] if future else None,
        "missing_fields": (
            ["current_dayun", "current_dayun.start_age", "current_dayun.end_age"]
            if not self_report.get("current_dayun")
            else []
        ),
        "field_sources": {
            "pillars": "bazi_self.pillars",
            "visible_ten_gods": "bazi_self.shishen",
            "hidden_ten_gods": "panming_fields.ZHI_CANG + panming_fields._shishen",
            "wuxing_distribution": "skill._wuxing_dist(bazi_self)",
            "wang_score": "skill._wang_score(bazi_self)",
            "relations": "skill._geju_signals(bazi_self)",
            "markers": "skill._shensha_signals + skill.has_taohua(bazi_self)",
            "dayun": "bazi_self.dayun",
            "timeline_future": "timeline.future",
            "yongshen": "bazi_self.yongshen",
            "jishen": "bazi_self.jishen",
        },
        "dimensions": _dimension_payloads(report),
    }
