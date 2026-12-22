"""Validation and shared helpers for G8-05 tools and academy."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import chart_method
import report13
import skill
from g8_01_service import (
    _CITY_ALIASES,
    _CITY_TIMEZONE,
    _METHOD_ALLOWED,
    _default_method,
)


MAX_BODY_BYTES = 32_000
DATE_RE = re.compile(r"^(19\d{2}|20\d{2})-(\d{2})-(\d{2})$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
TIMEZONE_RE = re.compile(r"^[A-Za-z_]+(?:/[A-Za-z0-9_+\-]+)+$")


class G805Error(ValueError):
    def __init__(self, message: str, *, code: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


def parse_at(value: Any, default_timezone: str) -> datetime:
    text = str(value or "").strip()
    if not text:
        return datetime.now(ZoneInfo(default_timezone))
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise G805Error("查询时间必须是带时区的 ISO 时间。", code="invalid_request") from exc
    if parsed.tzinfo is None:
        raise G805Error("查询时间必须带时区。", code="invalid_request")
    return parsed.astimezone(ZoneInfo(default_timezone))


def normalize_method(
    value: Any,
    *,
    timezone_name: str,
) -> dict[str, Any]:
    if value in (None, {}):
        method = _default_method(timezone_name)
    elif isinstance(value, dict):
        defaults = _default_method(timezone_name)
        method = dict(defaults)
        method.update(value)
        if "preset" not in value and any(
            key in _METHOD_ALLOWED
            and method.get(key) != defaults.get(key)
            for key in value
        ):
            method["preset"] = "custom"
    else:
        raise G805Error("排盘流派参数无效。", code="invalid_request")
    method["timezone"] = str(method.get("timezone") or timezone_name)
    for key, allowed in _METHOD_ALLOWED.items():
        if method.get(key) not in allowed:
            raise G805Error(f"排盘流派字段无效：{key}", code="invalid_request")
    return method


def normalize_person(
    raw: Any,
    *,
    method_raw: Any,
    person_id: str,
    role: str,
    default_gender: str,
    year_range: tuple[int, int] = (1900, 2030),
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    if not isinstance(raw, dict):
        raise G805Error("出生参数无效。", code="invalid_request")
    match = DATE_RE.match(str(raw.get("d") or ""))
    if not match:
        raise G805Error("出生日期无效。", code="invalid_request")
    year, month, day = (int(part) for part in match.groups())
    try:
        date(year, month, day)
    except ValueError as exc:
        raise G805Error("出生日期无效。", code="invalid_request") from exc
    if not year_range[0] <= year <= year_range[1]:
        raise G805Error("出生年份超出支持范围。", code="invalid_request")

    raw_place = str(raw.get("c") or raw.get("地点") or "").strip()
    place = _CITY_ALIASES.get(raw_place.casefold(), raw_place)
    if not place or not re.search(r"[\u4e00-\u9fff]", place):
        raise G805Error("出生地无效。", code="invalid_request")
    timezone_name = str(raw.get("timezone") or "").strip()
    if not timezone_name:
        timezone_name = _CITY_TIMEZONE.get(place, "Asia/Shanghai")
    if not TIMEZONE_RE.match(timezone_name):
        raise G805Error("出生时区无效。", code="invalid_request")
    try:
        ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise G805Error("出生时区无效。", code="invalid_request") from exc
    method = normalize_method(method_raw, timezone_name=timezone_name)
    if method["timezone_mode"] == "auto":
        expected_timezone = _CITY_TIMEZONE.get(place)
        if expected_timezone and expected_timezone != timezone_name:
            raise G805Error("出生城市与时区不一致。", code="invalid_request")
        if (
            method.get("timezone")
            and str(method["timezone"]) != timezone_name
        ):
            raise G805Error("出生时区与排盘时区不一致。", code="invalid_request")
    else:
        method["preset"] = "custom"
        if method.get("dst_mode") == "auto":
            method["dst_mode"] = "force_off"
        timezone_name = str(method.get("timezone") or timezone_name)
        try:
            ZoneInfo(timezone_name)
        except ZoneInfoNotFoundError as exc:
            raise G805Error("出生时区无效。", code="invalid_request") from exc
        offset = method.get("tz_offset_minutes")
        if offset is not None:
            try:
                offset = float(offset)
            except (TypeError, ValueError) as exc:
                raise G805Error(
                    "手动时区偏移无效。",
                    code="invalid_request",
                ) from exc
            if not -840 <= offset <= 840:
                raise G805Error(
                    "手动时区偏移超出范围。",
                    code="invalid_request",
                )

    gender = str(raw.get("gender") or default_gender)
    if gender in {"female", "woman", "f", "女"}:
        gender = "女"
    elif gender in {"male", "man", "m", "男"}:
        gender = "男"
    else:
        raise G805Error("性别参数无效。", code="invalid_request")

    clock_text = str(raw.get("t") or "").strip()
    if not clock_text or not TIME_RE.match(clock_text):
        raise G805Error("请填写出生时间（HH:MM），八字须四柱齐全。", code="invalid_request")
    engine_birth: dict[str, Any] = {
        "id": person_id,
        "role": role,
        "y": year,
        "m": month,
        "d": day,
        "gender": gender,
        "地点": place,
        "timezone": timezone_name,
    }
    engine_birth["_clock_text"] = clock_text
    engine_birth["h"] = chart_method.parse_clock_hour(clock_text)
    if method["timezone_mode"] == "manual":
        offset = method.get("tz_offset_minutes")
        if offset is None:
            clock_hour = float(engine_birth.get("h") or 0)
            moment = datetime(
                year,
                month,
                day,
                int(clock_hour) % 24,
                int(round((clock_hour % 1) * 60)) % 60,
                tzinfo=ZoneInfo(timezone_name),
            )
            resolved = moment.utcoffset()
            offset = (resolved.total_seconds() / 60) if resolved else 0
        offset = float(offset)
        if not -840 <= offset <= 840:
            raise G805Error(
                "手动时区偏移超出范围。",
                code="invalid_request",
            )
        method["tz_offset_minutes"] = offset
    try:
        engine_birth = chart_method.attach_chart_method(engine_birth, method)
    except ValueError as exc:
        raise G805Error("排盘流派参数无效。", code="invalid_request") from exc
    source = {
        "d": f"{year:04d}-{month:02d}-{day:02d}",
        "t": clock_text,
        "c": raw_place,
        "timezone": timezone_name,
        "gender": gender,
    }
    return source, engine_birth, method


def build_single(
    birth_raw: Any,
    method_raw: Any,
    *,
    lang: str = "zh",
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    source, birth, method = normalize_person(
        birth_raw,
        method_raw=method_raw,
        person_id="G805",
        role="self",
        default_gender="女",
    )
    profile = skill.main({"mode": "self", "self": birth})
    report_lang = "en" if str(lang or "zh").strip().lower().startswith("en") else "zh"
    report = report13.build_13dim_report(profile, birth, lang=report_lang)
    return source, birth, method, report


def element_counts(pillars: dict[str, Any]) -> dict[str, int]:
    counts = {name: 0 for name in ("木", "火", "土", "金", "水")}
    for pillar in pillars.values():
        for character in str(pillar or ""):
            element = skill.GAN_WX.get(character) or skill.ZHI_WX.get(character)
            if element:
                counts[element] += 1
    return counts


def report_citations(
    report: dict[str, Any],
    dimensions: tuple[str, ...],
    *,
    claims_per_dimension: int = 1,
    evidence_per_dimension: int = 1,
) -> list[dict[str, str]]:
    def evidence_items(value: Any) -> list[dict[str, Any]]:
        if not isinstance(value, dict):
            return []
        direct = value.get("items")
        if isinstance(direct, list):
            return [
                item for item in direct if isinstance(item, dict)
            ]
        groups = [
            evidence_items(child)
            for child in value.values()
        ]
        groups = [group for group in groups if group]
        nested: list[dict[str, Any]] = []
        for index in range(max((len(group) for group in groups), default=0)):
            for group in groups:
                if index < len(group):
                    nested.append(group[index])
        return nested

    result: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for key in dimensions:
        dimension = (report.get("dimensions") or {}).get(key)
        if not isinstance(dimension, dict):
            continue
        for claim in (dimension.get("claims") or [])[:claims_per_dimension]:
            claim_id = str(claim.get("claim_id") or "")
            if claim_id and ("claim", claim_id) not in seen:
                result.append(
                    {
                        "kind": "claim",
                        "id": claim_id,
                        "dimension": key,
                        "label": str(dimension.get("label") or key),
                    }
                )
                seen.add(("claim", claim_id))
        evidence_box = dimension.get("evidence") or {}
        for evidence in evidence_items(evidence_box)[:evidence_per_dimension]:
            evidence_id = str(
                evidence.get("pair_evidence_id")
                or evidence.get("evidence_id")
                or ""
            )
            if evidence_id and ("evidence", evidence_id) not in seen:
                result.append(
                    {
                        "kind": "evidence",
                        "id": evidence_id,
                        "dimension": key,
                        "label": str(dimension.get("label") or key),
                    }
                )
                seen.add(("evidence", evidence_id))
    return result


def error_payload(exc: BaseException) -> dict[str, Any]:
    if isinstance(exc, G805Error):
        return {"ok": False, "error": str(exc), "code": exc.code}
    return {"ok": False, "error": "服务暂时不可用。", "code": "internal_error"}
