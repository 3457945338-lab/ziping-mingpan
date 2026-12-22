#!/usr/bin/env python3
"""Deterministic relationship facts used by the v2 rule samples.

This module is additive.  It does not change skill.py's existing output contract.
Every public function accepts either a raw birth dict or a prepared profile from
``prepare_profile`` and returns one scalar that can be used by rule conditions.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

if __package__:
    from . import astro_chart, skill
else:  # direct imports when server/app is on sys.path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import astro_chart  # type: ignore
    import skill  # type: ignore


_ZHI = ("子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥")
_FIRE = {"丙", "丁", "巳", "午"}
_EARTH = {"戊", "己", "丑", "辰", "未", "戌"}
_HARMONIOUS_SIGN_STEPS = {2, 4}
_DISCORDANT_SIGN_STEPS = {3, 5, 6}
_BENEFICS = {"金星", "木星"}
_MALEFICS = {"火星", "土星"}
_ASPECT_EN = {
    "合": "conjunction",
    "六合": "sextile",
    "刑": "square",
    "三合": "trine",
    "冲": "opposition",
}


def _gender(value: dict[str, Any]) -> str:
    raw = value.get("gender") or (value.get("birth") or {}).get("gender") or "男"
    return "女" if str(raw).lower() in {"女", "female", "f", "woman"} else "男"


def _birth(value: dict[str, Any]) -> dict[str, Any]:
    return value.get("birth") if isinstance(value.get("birth"), dict) else value


def prepare_profile(birth: dict[str, Any]) -> dict[str, Any]:
    if all(key in birth for key in ("bazi", "astro", "shensha", "wang")):
        return birth
    bz = skill.bazi(birth)
    wang = skill._wang_score(bz)
    shensha = skill._shensha_signals(bz.get("pillars") or {}, _gender(birth))
    astro = astro_chart.chart(birth)
    return {
        "birth": birth,
        "bazi": bz,
        "wang": wang,
        "shensha": shensha,
        "astro": astro,
    }


def _profile(value: dict[str, Any]) -> dict[str, Any]:
    return value if "bazi" in value and "astro" in value else prepare_profile(_birth(value))


def _pillars(profile: dict[str, Any]) -> list[str]:
    return [
        str(v)
        for v in (profile["bazi"].get("pillars") or {}).values()
        if v and len(str(v)) >= 2
    ]


def fire_count(value: dict[str, Any]) -> int:
    profile = _profile(value)
    return sum(ch in _FIRE for pillar in _pillars(profile) for ch in pillar)


def earth_count(value: dict[str, Any]) -> int:
    profile = _profile(value)
    return sum(ch in _EARTH for pillar in _pillars(profile) for ch in pillar)


def kongwang_strength(value: dict[str, Any]) -> str:
    profile = _profile(value)
    if not profile["shensha"].get("空亡"):
        return "not_present"
    wang = int(profile["wang"])
    if wang <= 3:
        return "declining"
    if wang >= 7:
        return "prosperous"
    return "mixed"


def yangren(value: dict[str, Any]) -> bool:
    return bool(_profile(value)["shensha"].get("羊刃"))


def flying_blade(value: dict[str, Any]) -> bool:
    return bool(_profile(value)["shensha"].get("飞刃"))


def three_punishment(value: dict[str, Any]) -> bool:
    profile = _profile(value)
    zhi = {p[1] for p in _pillars(profile)}
    return any(group <= zhi for group in ({"寅", "巳", "申"}, {"丑", "戌", "未"}))


def day_de(value: dict[str, Any]) -> bool:
    profile = _profile(value)
    day = (profile["bazi"].get("pillars") or {}).get("日") or ""
    return day in {"甲寅", "丙辰", "戊辰", "庚辰", "壬戌"}


def day_pillar(value: dict[str, Any]) -> str | None:
    return (_profile(value)["bazi"].get("pillars") or {}).get("日")


def male_peer_rob_wealth(value: dict[str, Any]) -> str | None:
    profile = _profile(value)
    if _gender(profile) != "男":
        return None
    shishen = (profile["bazi"].get("shishen") or {}).values()
    count = sum(name in {"比肩", "劫财"} for name in shishen)
    return "heavy" if count >= 2 else "light"


def female_output_eating(value: dict[str, Any]) -> str | None:
    profile = _profile(value)
    if _gender(profile) != "女":
        return None
    shishen = (profile["bazi"].get("shishen") or {}).values()
    count = sum(name in {"食神", "伤官"} for name in shishen)
    return "heavy" if count >= 2 else "light"


def role(value: dict[str, Any]) -> str:
    return "husband" if _gender(_profile(value)) == "男" else "wife"


def strength(value: dict[str, Any]) -> str:
    wang = int(_profile(value)["wang"])
    if wang >= 7:
        return "strong"
    if wang <= 3:
        return "weak"
    return "balanced"


def solitary_spouse_pattern(value: dict[str, Any]) -> bool:
    profile = _profile(value)
    flag = "孤辰" if _gender(profile) == "男" else "寡宿"
    return bool(profile["shensha"].get(flag))


def _astro_aspect(profile: dict[str, Any], a: str, b: str) -> str | None:
    for item in profile["astro"].get("aspects") or []:
        if {item.get("a"), item.get("b")} == {a, b}:
            raw = item.get("aspect")
            return _ASPECT_EN.get(raw, raw)
    return None


def dominant_planet(value: dict[str, Any]) -> str | None:
    dominant = set(_profile(value)["astro"].get("dominant") or ())
    for name in ("火星", "水星", "金星", "月亮", "太阳", "土星", "木星"):
        if name in dominant:
            return {
                "太阳": "sun",
                "月亮": "moon",
                "水星": "mercury",
                "金星": "venus",
                "火星": "mars",
                "木星": "jupiter",
                "土星": "saturn",
            }[name]
    return None


def mercury_dignity(value: dict[str, Any]) -> str:
    dignity = set(_profile(value)["astro"].get("dignity_raw", {}).get("水星") or ())
    if dignity & {"入庙", "擢升"}:
        return "strong"
    if dignity & {"落陷", "弱"}:
        return "weak"
    return "neutral"


def moon_dignity(value: dict[str, Any]) -> str:
    dignity = set(_profile(value)["astro"].get("dignity_raw", {}).get("月亮") or ())
    if dignity & {"入庙", "擢升"}:
        return "strong"
    if dignity & {"落陷", "弱"}:
        return "weak"
    return "neutral"


def sun_moon_aspect(value: dict[str, Any]) -> str:
    return _astro_aspect(_profile(value), "太阳", "月亮") or "none"


def _points(profile: dict[str, Any]) -> list[int]:
    chart = profile["astro"]
    asc = float(chart["asc_lon"])
    sun = float(chart["lons"]["太阳"])
    moon = float(chart["lons"]["月亮"])
    fortune = (asc + moon - sun) % 360 if chart.get("sect") == "昼" else (asc + sun - moon) % 360
    return [int(lon // 30) % 12 for lon in (sun, moon, asc, fortune)]


def _sign_steps(a: int, b: int) -> int:
    diff = abs(a - b) % 12
    return min(diff, 12 - diff)


def _cross_sign_stats(a: dict[str, Any], b: dict[str, Any]) -> tuple[int, int, int]:
    pa, pb = _points(a), _points(b)
    pairs = zip(pa, pb)
    matches = sum(x == y for x, y in pairs)
    pairs = zip(pa, pb)
    harmonious = sum(_sign_steps(x, y) in _HARMONIOUS_SIGN_STEPS for x, y in pairs)
    pairs = zip(pa, pb)
    discordant = sum(_sign_steps(x, y) in _DISCORDANT_SIGN_STEPS for x, y in pairs)
    return matches, harmonious, discordant


def core_sign_matches(value: dict[str, Any], other: dict[str, Any]) -> int:
    return _cross_sign_stats(_profile(value), _profile(other))[0]


def core_harmony_count(value: dict[str, Any], other: dict[str, Any]) -> int:
    return _cross_sign_stats(_profile(value), _profile(other))[1]


def core_discord_count(value: dict[str, Any], other: dict[str, Any]) -> int:
    return _cross_sign_stats(_profile(value), _profile(other))[2]


def core_opposition_count(value: dict[str, Any], other: dict[str, Any]) -> int:
    pa, pb = _points(_profile(value)), _points(_profile(other))
    return sum(_sign_steps(x, y) == 6 for x, y in zip(pa, pb))


def core_square_count(value: dict[str, Any], other: dict[str, Any]) -> int:
    pa, pb = _points(_profile(value)), _points(_profile(other))
    return sum(_sign_steps(x, y) == 3 for x, y in zip(pa, pb))


def _sign_relation(a: int, b: int) -> str:
    steps = _sign_steps(a, b)
    if steps == 0:
        return "conjunction"
    if steps == 4:
        return "trine"
    if steps == 2:
        return "sextile"
    if steps == 3:
        return "square"
    if steps == 6:
        return "opposition"
    return "none"


def moon_to_other_sun(value: dict[str, Any], other: dict[str, Any]) -> str:
    a = _profile(value)["astro"]
    b = _profile(other)["astro"]
    return _sign_relation(int(float(a["lons"]["月亮"]) // 30), int(float(b["lons"]["太阳"]) // 30))


def _has_planet_sign_aspect(value: dict[str, Any], other: dict[str, Any], planets: set[str], signs: set[str]) -> bool:
    a = _profile(value)["astro"]
    b = _profile(other)["astro"]
    other_signs = {b["signs"].get("太阳"), b["signs"].get("月亮")}
    for planet in planets:
        source_sign = a["signs"].get(planet)
        if not source_sign:
            continue
        for target_sign in other_signs:
            if target_sign and _sign_relation(astro_chart.ZODIAC.index(source_sign), astro_chart.ZODIAC.index(target_sign)) in signs:
                return True
    return False


def benefic_aspect_to_configuration(value: dict[str, Any], other: dict[str, Any]) -> bool:
    return _has_planet_sign_aspect(value, other, _BENEFICS, {"conjunction", "trine", "sextile"})


def malefic_aspect_to_luminary_configuration(value: dict[str, Any], other: dict[str, Any]) -> bool:
    return _has_planet_sign_aspect(value, other, _MALEFICS, {"square", "opposition"})


def asc_within_17(value: dict[str, Any], other: dict[str, Any]) -> bool:
    a = float(_profile(value)["astro"]["asc_lon"])
    b = float(_profile(other)["astro"]["asc_lon"])
    distance = abs(a - b) % 360.0
    return min(distance, 360.0 - distance) <= 17.0


def peer_output_pair_complement(value: dict[str, Any], other: dict[str, Any]) -> bool:
    a, b = _profile(value), _profile(other)
    return (
        male_peer_rob_wealth(a) == "heavy" and female_output_eating(b) == "heavy"
    ) or (
        female_output_eating(a) == "heavy" and male_peer_rob_wealth(b) == "heavy"
    )


def facts_for_pair(birth_a: dict[str, Any], birth_b: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return all registry facts for a real pair of births."""
    a = prepare_profile(birth_a)
    b = prepare_profile(birth_b)
    common_a = {
        "core_sign_matches": core_sign_matches(a, b),
        "core_harmony_count": core_harmony_count(a, b),
        "core_discord_count": core_discord_count(a, b),
        "core_opposition_count": core_opposition_count(a, b),
        "core_square_count": core_square_count(a, b),
        "moon_to_other_sun": moon_to_other_sun(a, b),
        "benefic_aspect_to_configuration": benefic_aspect_to_configuration(a, b),
        "malefic_aspect_to_luminary_configuration": malefic_aspect_to_luminary_configuration(a, b),
        "asc_within_17": asc_within_17(a, b),
        "peer_output_pair_complement": peer_output_pair_complement(a, b),
    }
    common_b = {
        "core_sign_matches": core_sign_matches(b, a),
        "core_harmony_count": core_harmony_count(b, a),
        "core_discord_count": core_discord_count(b, a),
        "core_opposition_count": core_opposition_count(b, a),
        "core_square_count": core_square_count(b, a),
        "moon_to_other_sun": moon_to_other_sun(b, a),
        "benefic_aspect_to_configuration": benefic_aspect_to_configuration(b, a),
        "malefic_aspect_to_luminary_configuration": malefic_aspect_to_luminary_configuration(b, a),
        "asc_within_17": asc_within_17(b, a),
        "peer_output_pair_complement": peer_output_pair_complement(b, a),
    }
    single_a = {
        "fire_count": fire_count(a),
        "earth_count": earth_count(a),
        "kongwang_strength": kongwang_strength(a),
        "yangren": yangren(a),
        "flying_blade": flying_blade(a),
        "three_punishment": three_punishment(a),
        "day_de": day_de(a),
        "male_peer_rob_wealth": male_peer_rob_wealth(a),
        "female_output_eating": female_output_eating(a),
        "day_pillar": day_pillar(a),
        "role": role(a),
        "strength": strength(a),
        "solitary_spouse_pattern": solitary_spouse_pattern(a),
        "dominant_planet": dominant_planet(a),
        "mercury_dignity": mercury_dignity(a),
        "moon_dignity": moon_dignity(a),
        "sun_moon_aspect": sun_moon_aspect(a),
    }
    single_b = {
        "fire_count": fire_count(b),
        "earth_count": earth_count(b),
        "kongwang_strength": kongwang_strength(b),
        "yangren": yangren(b),
        "flying_blade": flying_blade(b),
        "three_punishment": three_punishment(b),
        "day_de": day_de(b),
        "male_peer_rob_wealth": male_peer_rob_wealth(b),
        "female_output_eating": female_output_eating(b),
        "day_pillar": day_pillar(b),
        "role": role(b),
        "strength": strength(b),
        "solitary_spouse_pattern": solitary_spouse_pattern(b),
        "dominant_planet": dominant_planet(b),
        "mercury_dignity": mercury_dignity(b),
        "moon_dignity": moon_dignity(b),
        "sun_moon_aspect": sun_moon_aspect(b),
    }
    return {"A": {**common_a, **single_a}, "B": {**common_b, **single_b}}
