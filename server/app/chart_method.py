"""G8-06 chart-method normalization and time-correction helpers.

P0 exposes only the time-related switches. Later G8-06 phases can extend the
whitelist without changing how the current-default preset is resolved.
"""

from __future__ import annotations

import math
import json
import re
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import ephem
from citytable import OVERSEAS_TIMEZONES as _CITYTABLE_OVERSEAS_TIMEZONES


METHOD_VERSION = "g8-06-v1"
DEFAULT_PRESET = "current-default"
CURRENT_DEFAULTS = {
    "version": METHOD_VERSION,
    "preset": DEFAULT_PRESET,
    "time_basis": "true_solar",
    "timezone_mode": "auto",
    "timezone": None,
    "tz_offset_minutes": None,
    "dst_mode": "auto",
    "zi_day_boundary": "00:00",
    "year_boundary": "lichun",
    "month_boundary": "jieqi",
    "luck_direction": "traditional",
    "luck_start": "current_three_year",
    "strength_profile": "current_ratio",
    "useful_god_profile": "current",
}
DEFAULT_TIMEZONE = "Asia/Shanghai"
LOCATION_TIMEZONES = {
    "香港": "Asia/Hong_Kong",
    "澳门": "Asia/Macau",
    "台北": "Asia/Taipei",
    "台中": "Asia/Taipei",
    "高雄": "Asia/Taipei",
    "新加坡": "Asia/Singapore",
    "吉隆坡": "Asia/Kuala_Lumpur",
    "槟城": "Asia/Kuala_Lumpur",
    "新山": "Asia/Kuala_Lumpur",
    "曼谷": "Asia/Bangkok",
    "雅加达": "Asia/Jakarta",
    "马尼拉": "Asia/Manila",
    "东京": "Asia/Tokyo",
    "大阪": "Asia/Tokyo",
    "首尔": "Asia/Seoul",
    "迪拜": "Asia/Dubai",
    "纽约": "America/New_York",
    "洛杉矶": "America/Los_Angeles",
    "旧金山": "America/Los_Angeles",
    "西雅图": "America/Los_Angeles",
    "芝加哥": "America/Chicago",
    "休斯敦": "America/Chicago",
    "多伦多": "America/Toronto",
    "温哥华": "America/Vancouver",
    "悉尼": "Australia/Sydney",
    "墨尔本": "Australia/Melbourne",
    "奥克兰": "Pacific/Auckland",
    "伦敦": "Europe/London",
    "曼彻斯特": "Europe/London",
    "巴黎": "Europe/Paris",
    "柏林": "Europe/Berlin",
    "法兰克福": "Europe/Berlin",
    "米兰": "Europe/Rome",
    "马德里": "Europe/Madrid",
    "莫斯科": "Europe/Moscow",
    "开罗": "Africa/Cairo",
    "约翰内斯堡": "Africa/Johannesburg",
    "圣保罗": "America/Sao_Paulo",
}
for _loc_name, _loc_tz in _CITYTABLE_OVERSEAS_TIMEZONES.items():
    LOCATION_TIMEZONES.setdefault(_loc_name, _loc_tz)

_TIME_BASES = {"clock_time", "solar_longitude", "true_solar"}
_TIMEZONE_MODES = {"manual", "auto"}
_DST_MODES = {"auto", "force_on", "force_off"}
_ZI_DAY_BOUNDARIES = {"00:00", "23:00"}
_YEAR_BOUNDARIES = {"lichun", "lunar_new_year"}
_MONTH_BOUNDARIES = {"jieqi", "lunar_month"}
_LUCK_DIRECTIONS = {"traditional", "forward", "reverse"}
_LUCK_START_MODES = {"current_three_year", "exact_jie_minutes"}
_STRENGTH_PROFILES = {"current_ratio", "month_command_weighted"}
_USEFUL_GOD_PROFILES = {
    "current",
    "seasonal_adjust",
    "channeling",
}
_PRESETS = {DEFAULT_PRESET, "custom"}
_METHOD_KEYS = set(CURRENT_DEFAULTS)
_CLOCK_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_LUNAR_TABLE = Path(__file__).with_name("lunar_calendar_1901_2030.json")
_LUNAR_MONTH_BRANCHES = (
    "寅",
    "卯",
    "辰",
    "巳",
    "午",
    "未",
    "申",
    "酉",
    "戌",
    "亥",
    "子",
    "丑",
)
_JIE_BRANCHES = (
    "寅",
    "卯",
    "辰",
    "巳",
    "午",
    "未",
    "申",
    "酉",
    "戌",
    "亥",
    "子",
    "丑",
)
_JIE_TARGETS = (
    (2, 4, 315.0),
    (3, 6, 345.0),
    (4, 5, 15.0),
    (5, 6, 45.0),
    (6, 6, 75.0),
    (7, 7, 105.0),
    (8, 8, 135.0),
    (9, 8, 165.0),
    (10, 8, 195.0),
    (11, 7, 225.0),
    (12, 7, 255.0),
    (1, 6, 285.0),
)


def parse_clock_hour(value: Any) -> float | None:
    """Return an exact local clock hour, preserving minutes as a fraction."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError("出生时间必须是小时数或 HH:MM")
    if isinstance(value, (int, float)):
        hour = float(value)
        if not math.isfinite(hour) or not 0 <= hour < 24:
            raise ValueError("出生时间超出范围")
        return hour
    text = str(value).strip()
    match = _CLOCK_TIME_RE.fullmatch(text)
    if not match:
        raise ValueError("出生时间必须是 HH:MM")
    return int(match.group(1)) + int(match.group(2)) / 60.0


def clock_parts(value: Any) -> tuple[int, int] | None:
    hour = parse_clock_hour(value)
    if hour is None:
        return None
    total_minutes = int(round(hour * 60.0)) % (24 * 60)
    return total_minutes // 60, total_minutes % 60


def format_clock_time(value: Any, missing: str = "时辰未提供") -> str:
    parts = clock_parts(value)
    if parts is None:
        return missing
    hour, minute = parts
    if minute:
        return "%d时%02d分" % (hour, minute)
    return "%d时" % hour


def format_birth_time(
    birth: dict[str, Any],
    missing: str = "时辰未提供",
) -> str:
    """Prefer an explicit API clock string, preserving legacy float output."""
    explicit = str(birth.get("_clock_text") or birth.get("clock_time") or "").strip()
    if explicit:
        return format_clock_time(explicit, missing=missing)
    raw = birth.get("h")
    if isinstance(raw, float) and not raw.is_integer():
        return "%s时" % raw
    return format_clock_time(raw, missing=missing)


def local_datetime(birth: dict[str, Any]) -> datetime:
    """Build a minute-safe local datetime, carrying 23:59.7 into 00:00."""
    hour = parse_clock_hour(birth.get("h"))
    if hour is None:
        raise ValueError("出生时间未提供")
    total_minutes = int(round(hour * 60.0))
    base = datetime(int(birth["y"]), int(birth["m"]), int(birth["d"]))
    return base + timedelta(minutes=total_minutes)


def _birth_offset(birth: dict[str, Any] | None) -> float:
    if not birth:
        return 480.0
    raw = birth.get("tz_offset_minutes")
    if raw is None:
        return 480.0
    try:
        value = float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("时区偏移必须是分钟数") from exc
    if not -840 <= value <= 840:
        raise ValueError("时区偏移超出范围")
    return value


def _birth_timezone(birth: dict[str, Any] | None) -> str | None:
    if not birth:
        return None
    raw = birth.get("timezone") or birth.get("tz_name")
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


def _canonical_dst_mode(raw: Any) -> str:
    text = str(raw or "force_off").strip().lower()
    if text == "off":
        text = "force_off"
    if text == "on":
        text = "force_on"
    if text not in _DST_MODES:
        raise ValueError("不支持夏令时模式：%s" % text)
    return text


def _timezone_for_location(location: Any) -> str | None:
    text = str(location or "").strip()
    if not text:
        return None
    if text in LOCATION_TIMEZONES:
        return LOCATION_TIMEZONES[text]
    matches = [
        (name, timezone)
        for name, timezone in LOCATION_TIMEZONES.items()
        if name in text
    ]
    if not matches:
        return None
    return max(matches, key=lambda item: len(item[0]))[1]


def _defaults_for_birth(birth: dict[str, Any] | None) -> dict[str, Any]:
    """Resolve the current-default method without locking in legacy shortcuts."""

    timezone = _birth_timezone(birth)
    explicit_offset = bool(birth and birth.get("tz_offset_minutes") is not None)
    if timezone is None and not explicit_offset:
        timezone = (
            _timezone_for_location(birth.get("地点") if birth else None)
            or DEFAULT_TIMEZONE
        )
    if timezone:
        return {
            **CURRENT_DEFAULTS,
            "timezone_mode": "auto",
            "timezone": timezone,
            "tz_offset_minutes": None,
            "dst_mode": "auto",
        }
    return {
        **CURRENT_DEFAULTS,
        "timezone_mode": "manual",
        "timezone": None,
        "tz_offset_minutes": _birth_offset(birth),
        "dst_mode": "force_off",
    }


def normalize_chart_method(
    raw: dict[str, Any] | None,
    *,
    birth: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate a method payload and fill the safe current-default values."""
    if raw is None:
        return _defaults_for_birth(birth)
    if not isinstance(raw, dict):
        raise ValueError("排盘口径必须是对象")
    unknown = sorted(set(raw) - _METHOD_KEYS)
    if unknown:
        raise ValueError("排盘口径包含未知字段：%s" % ", ".join(unknown))

    version = str(raw.get("version") or METHOD_VERSION).strip()
    if version != METHOD_VERSION:
        raise ValueError("排盘口径版本不支持：%s" % version)
    preset = str(raw.get("preset") or "custom").strip()
    if preset not in _PRESETS:
        raise ValueError("不支持排盘预设：%s" % preset)

    time_basis = str(raw.get("time_basis") or "true_solar").strip()
    if time_basis not in _TIME_BASES:
        raise ValueError("不支持时间基准：%s" % time_basis)
    timezone_mode = str(raw.get("timezone_mode") or "manual").strip()
    if timezone_mode not in _TIMEZONE_MODES:
        raise ValueError("不支持时区模式：%s" % timezone_mode)
    dst_mode = _canonical_dst_mode(raw.get("dst_mode"))
    zi_day_boundary = str(raw.get("zi_day_boundary") or "00:00").strip()
    if zi_day_boundary not in _ZI_DAY_BOUNDARIES:
        raise ValueError("不支持子时换日口径：%s" % zi_day_boundary)
    year_boundary = str(raw.get("year_boundary") or "lichun").strip()
    if year_boundary not in _YEAR_BOUNDARIES:
        raise ValueError("不支持年柱分界：%s" % year_boundary)
    month_boundary = str(raw.get("month_boundary") or "jieqi").strip()
    if month_boundary not in _MONTH_BOUNDARIES:
        raise ValueError("不支持月柱分界：%s" % month_boundary)
    luck_direction = str(raw.get("luck_direction") or "traditional").strip()
    if luck_direction not in _LUCK_DIRECTIONS:
        raise ValueError("不支持大运顺逆：%s" % luck_direction)
    luck_start = str(raw.get("luck_start") or "current_three_year").strip()
    if luck_start not in _LUCK_START_MODES:
        raise ValueError("不支持起运算法：%s" % luck_start)
    strength_profile = str(raw.get("strength_profile") or "current_ratio").strip()
    if strength_profile not in _STRENGTH_PROFILES:
        raise ValueError("不支持旺衰权重：%s" % strength_profile)
    useful_god_profile = str(
        raw.get("useful_god_profile") or "current"
    ).strip()
    if useful_god_profile not in _USEFUL_GOD_PROFILES:
        raise ValueError("不支持取用优先：%s" % useful_god_profile)

    timezone = raw.get("timezone") or _birth_timezone(birth)
    timezone = str(timezone).strip() if timezone is not None else None
    timezone = timezone or None

    if timezone_mode == "auto":
        if not timezone:
            raise ValueError("自动时区必须提供 IANA 时区名")
        try:
            ZoneInfo(timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("无法识别 IANA 时区：%s" % timezone) from exc
        offset = raw.get("tz_offset_minutes")
        if offset is not None:
            raise ValueError("自动时区不能同时指定固定时区偏移")
        offset_minutes = None
    else:
        offset = (
            raw.get("tz_offset_minutes")
            if raw.get("tz_offset_minutes") is not None
            else _birth_offset(birth)
        )
        try:
            offset_minutes = float(offset)
        except (TypeError, ValueError) as exc:
            raise ValueError("时区偏移必须是分钟数") from exc
        if not -840 <= offset_minutes <= 840:
            raise ValueError("时区偏移超出范围")
        if dst_mode == "auto":
            raise ValueError("手动时区不能自动判断夏令时")

    if preset == DEFAULT_PRESET:
        default_method = _defaults_for_birth(birth)
        expected = {
            "version": METHOD_VERSION,
            "time_basis": "true_solar",
            "timezone_mode": default_method["timezone_mode"],
            "dst_mode": default_method["dst_mode"],
            "zi_day_boundary": "00:00",
            "year_boundary": "lichun",
            "month_boundary": "jieqi",
            "luck_direction": "traditional",
            "luck_start": "current_three_year",
            "strength_profile": "current_ratio",
            "useful_god_profile": "current",
        }
        for key, value in expected.items():
            actual = version if key == "version" else {
                "time_basis": time_basis,
                "timezone_mode": timezone_mode,
                "dst_mode": dst_mode,
                "zi_day_boundary": zi_day_boundary,
                "year_boundary": year_boundary,
                "month_boundary": month_boundary,
                "luck_direction": luck_direction,
                "luck_start": luck_start,
                "strength_profile": strength_profile,
                "useful_god_profile": useful_god_profile,
            }[key]
            if actual != value:
                raise ValueError("current-default 预设不能被改写，请使用 custom")

    return {
        "version": version,
        "preset": preset,
        "time_basis": time_basis,
        "timezone_mode": timezone_mode,
        "timezone": timezone,
        "tz_offset_minutes": offset_minutes,
        "dst_mode": dst_mode,
        "zi_day_boundary": zi_day_boundary,
        "year_boundary": year_boundary,
        "month_boundary": month_boundary,
        "luck_direction": luck_direction,
        "luck_start": luck_start,
        "strength_profile": strength_profile,
        "useful_god_profile": useful_god_profile,
    }


def current_default_method(
    birth: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return _defaults_for_birth(birth)


def public_method(method: dict[str, Any]) -> dict[str, Any]:
    """Return metadata safe for reports, exports and summaries."""
    return {
        "preset": method["preset"],
        "label": method_label(method),
    }


def attach_chart_method(
    birth: dict[str, Any],
    raw: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a copy of birth data with a validated private method payload."""
    if not isinstance(birth, dict):
        raise ValueError("出生信息必须是对象")
    candidate = raw
    if candidate is None:
        candidate = birth.get("_chart_method") or birth.get("method")
    value = dict(birth)
    value["_chart_method"] = normalize_chart_method(candidate, birth=birth)
    return value


def chart_method_for(birth: dict[str, Any]) -> dict[str, Any]:
    cached = birth.get("_chart_method") or birth.get("chart_method")
    if isinstance(cached, dict):
        return cached
    return normalize_chart_method(birth.get("method"), birth=birth)


def _minutes(value: Any) -> float:
    if value is None:
        return 0.0
    return value.total_seconds() / 60.0


def effective_utc_offset_minutes(
    birth: dict[str, Any],
    method: dict[str, Any] | None = None,
) -> float:
    """Resolve the actual UTC offset used by one birth record."""
    resolved = method or chart_method_for(birth)
    dst_mode = resolved["dst_mode"]
    if resolved["timezone_mode"] == "manual":
        offset = float(resolved["tz_offset_minutes"])
        if dst_mode == "force_on":
            offset += 60.0
        return offset

    fold = int(birth.get("fold") or 0)
    if fold not in (0, 1):
        raise ValueError("fold 只能是 0 或 1")
    zone = ZoneInfo(str(resolved["timezone"]))
    try:
        local = local_datetime(birth)
    except ValueError:
        if birth.get("h") not in (None, ""):
            raise
        # Unknown hour still needs the location's offset for non-time facts.
        local = datetime(int(birth["y"]), int(birth["m"]), int(birth["d"]), 12)
    local = local.replace(tzinfo=zone, fold=fold)
    actual = _minutes(local.utcoffset())
    dst = _minutes(local.dst())
    if dst_mode == "force_off":
        return actual - dst
    if dst_mode == "force_on":
        return actual - dst + 60.0
    return actual


def equation_of_time(dt: datetime) -> float:
    """Approximate equation of time in minutes."""
    n = dt.timetuple().tm_yday
    b = 2 * math.pi * (n - 81) / 364
    return 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)


def corrected_hour(
    birth: dict[str, Any],
    *,
    longitude: float | None = None,
) -> float | None:
    """Apply the selected time basis and return a 0-24 local hour."""
    hour = parse_clock_hour(birth.get("h"))
    if hour is None:
        return None
    method = chart_method_for(birth)
    if method["time_basis"] == "clock_time":
        corrected = local_datetime(birth)
        return (corrected.hour * 60 + corrected.minute) / 60.0
    if longitude is None:
        return None

    corrected = corrected_datetime(birth, longitude=longitude)
    if corrected is None:
        return None
    return (corrected.hour * 60 + corrected.minute) / 60.0


def corrected_datetime(
    birth: dict[str, Any],
    *,
    longitude: float | None = None,
) -> datetime | None:
    """Return a minute-safe local date/time after the selected correction."""
    if parse_clock_hour(birth.get("h")) is None:
        return None
    local = local_datetime(birth)
    method = chart_method_for(birth)
    if method["time_basis"] == "clock_time":
        return local
    if longitude is None:
        return None

    standard_meridian = effective_utc_offset_minutes(birth, method) / 4.0
    correction = (float(longitude) - standard_meridian) * 4.0
    if method["time_basis"] == "true_solar":
        correction += equation_of_time(local)
    return local + timedelta(minutes=int(round(correction)))


def chart_dates(
    birth: dict[str, Any],
    *,
    longitude: float | None = None,
) -> tuple[date, date]:
    """Return the calendar date and day-pillar date.

    Both the current default and custom methods use the corrected solar date.
    The selected Zi boundary then controls whether the day pillar advances.
    """
    method = chart_method_for(birth)
    original = date(int(birth["y"]), int(birth["m"]), int(birth["d"]))
    corrected = corrected_datetime(birth, longitude=longitude)
    if corrected is None:
        return original, original
    calendar_date = corrected.date()
    day_date = calendar_date
    corrected_minutes = corrected.hour * 60 + corrected.minute
    if method["zi_day_boundary"] == "23:00" and corrected_minutes >= 23 * 60:
        day_date = day_date + timedelta(days=1)
    return calendar_date, day_date


@lru_cache(maxsize=1)
def _lunar_calendar() -> dict[str, Any]:
    return json.loads(_LUNAR_TABLE.read_text(encoding="utf-8"))


def lunar_date_for(value: date) -> dict[str, Any]:
    """Return lunar year, numbered month, leap flag and month start date."""
    table = _lunar_calendar()
    start = date.fromisoformat(table["range_start"])
    end = date.fromisoformat(table["range_end"])
    if not start <= value <= end:
        raise ValueError("农历兼容口径仅支持 1901-02-19 至 2030-12-31")

    years = table["years"]
    for lunar_year in (value.year, value.year - 1):
        year_data = years.get(str(lunar_year))
        if not year_data:
            continue
        cursor = date.fromisoformat(year_data["start"])
        for month in year_data["months"]:
            month_end = cursor + timedelta(days=int(month["days"]))
            if cursor <= value < month_end:
                return {
                    "lunar_year": lunar_year,
                    "month": int(month["month"]),
                    "is_leap": bool(month["is_leap"]),
                    "month_start": cursor,
                    "day": (value - cursor).days + 1,
                }
            cursor = month_end
    raise ValueError("无法定位农历日期")


def lunar_month_branch(month: int) -> str:
    if not 1 <= int(month) <= 12:
        raise ValueError("农历月份超出范围")
    return _LUNAR_MONTH_BRANCHES[int(month) - 1]


def _sun_longitude(dt: datetime) -> float:
    instant = ephem.Date(dt)
    sun = ephem.Sun(instant)
    equatorial = ephem.Equatorial(
        sun.g_ra,
        sun.g_dec,
        epoch=instant,
    )
    return math.degrees(
        float(ephem.Ecliptic(equatorial, epoch=instant).lon)
    ) % 360.0


def _angle_delta(value: float, target: float) -> float:
    return (value - target + 180.0) % 360.0 - 180.0


@lru_cache(maxsize=512)
def solar_term_utc(year: int, index: int) -> datetime:
    """Return one of the twelve Jie instants in UTC."""
    if not 0 <= index < len(_JIE_TARGETS):
        raise ValueError("节气序号超出范围")
    month, day, target = _JIE_TARGETS[index]
    cursor = datetime(year, month, day) - timedelta(days=2)
    previous_delta = _angle_delta(_sun_longitude(cursor), target)
    bracket: tuple[datetime, datetime] | None = None
    for _ in range(21):
        following = cursor + timedelta(hours=6)
        following_delta = _angle_delta(_sun_longitude(following), target)
        if previous_delta <= 0 <= following_delta:
            bracket = (cursor, following)
            break
        cursor = following
        previous_delta = following_delta
    if bracket is None:
        raise ValueError("无法定位节气时刻")

    low, high = bracket
    for _ in range(36):
        middle = low + (high - low) / 2
        delta = _angle_delta(_sun_longitude(middle), target)
        if delta < 0:
            low = middle
        else:
            high = middle
    return high.replace(tzinfo=UTC)


def birth_utc_datetime(
    birth: dict[str, Any],
    method: dict[str, Any] | None = None,
) -> datetime:
    """Convert the entered civil clock time to an absolute UTC instant."""
    resolved = method or chart_method_for(birth)
    local = local_datetime(birth)
    offset = effective_utc_offset_minutes(birth, resolved)
    return (local - timedelta(minutes=offset)).replace(tzinfo=UTC)


def latest_jie(birth: dict[str, Any]) -> tuple[int, str, datetime]:
    """Return the most recent Jie before the civil birth instant."""
    instant = birth_utc_datetime(birth)
    year = int(birth["y"])
    candidates = [
        (solar_term_utc(candidate_year, index), index)
        for candidate_year in (year - 1, year, year + 1)
        for index in range(12)
    ]
    eligible = [item for item in candidates if item[0] <= instant]
    if not eligible:
        raise ValueError("无法定位出生前最近的节令")
    term, index = max(eligible)
    return index, _JIE_BRANCHES[index], term


def exact_luck_start_age(birth: dict[str, Any], forward: bool) -> float:
    """Convert the distance to the adjacent Jie by 3 days = 1 year."""
    instant = birth_utc_datetime(birth)
    year = int(birth["y"])
    candidates = [
        solar_term_utc(candidate_year, index)
        for candidate_year in (year - 1, year, year + 1)
        for index in range(12)
    ]
    term = (
        min(value for value in candidates if value >= instant)
        if forward
        else max(value for value in candidates if value <= instant)
    )
    days = abs((term - instant).total_seconds()) / 86400.0
    return days / 3.0


def is_true_solar(birth: dict[str, Any]) -> bool:
    method = chart_method_for(birth)
    return method["time_basis"] == "true_solar" and birth.get("h") is not None


def method_label(method: dict[str, Any]) -> str:
    """Short, privacy-safe label for reports and exports."""
    basis = {
        "clock_time": "钟表时间",
        "solar_longitude": "经度平太阳时",
        "true_solar": "真太阳时",
    }[method["time_basis"]]
    dst = {
        "auto": "按历史时区",
        "force_on": "强制夏令时",
        "force_off": "不启用夏令时",
    }[method["dst_mode"]]
    year = {
        "lichun": "立春年界",
        "lunar_new_year": "农历年界",
    }[method["year_boundary"]]
    month = {
        "jieqi": "节令月界",
        "lunar_month": "农历月界",
    }[method["month_boundary"]]
    luck = {
        "traditional": "大运传统顺逆",
        "forward": "大运顺排",
        "reverse": "大运逆排",
    }[method["luck_direction"]]
    start = {
        "current_three_year": "简化三年起运",
        "exact_jie_minutes": "交节分钟起运",
    }[method["luck_start"]]
    strength = {
        "current_ratio": "当前旺衰",
        "month_command_weighted": "月令加权",
    }[method["strength_profile"]]
    useful = {
        "current": "综合取用",
        "seasonal_adjust": "调候优先",
        "channeling": "通关优先",
    }[method["useful_god_profile"]]
    return "%s · %s换日 · %s · %s · %s · %s · %s · %s · %s" % (
        basis,
        method["zi_day_boundary"],
        year,
        month,
        dst,
        luck,
        start,
        strength,
        useful,
    )
