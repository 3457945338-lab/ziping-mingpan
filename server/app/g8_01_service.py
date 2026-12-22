"""Account, optional cloud history and cross-device restore service for G8-01."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Mapping
from zoneinfo import ZoneInfo

import chart_method
import pair13
import report13
import skill
from citytable import CITY
from g8_01_auth import (
    AuthError,
    AuthManager,
    SESSION_IDLE_SECONDS,
    dummy_scrypt,
    hash_password,
    issue_session_token,
    normalize_login_id,
    token_sha256,
    validate_password,
    verify_password,
)
from g8_01_store import G801Store, HistoryLimitExceeded, StoreError


PRIVACY_VERSION = "2026-12-06-v1"
SCHEMA_VERSION = "g8-01-v1"
MAX_HISTORY = 200
MAX_TITLE = 80
MAX_NOTE = 2_000

_DATE_RE = re.compile(r"^(19\d{2}|20\d{2})-\d{2}-\d{2}$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_COORD_RE = re.compile(r"^-?\d{1,2}(?:\.\d+)?\s*,\s*-?\d{1,3}(?:\.\d+)?$")

_CITY_ALIASES = {
    "beijing": "北京",
    "shanghai": "上海",
    "guangzhou": "广州",
    "shenzhen": "深圳",
    "hangzhou": "杭州",
    "chengdu": "成都",
    "chongqing": "重庆",
    "tianjin": "天津",
    "nanjing": "南京",
    "wuhan": "武汉",
    "xian": "西安",
    "xi'an": "西安",
    "suzhou": "苏州",
    "qingdao": "青岛",
    "dalian": "大连",
    "xiamen": "厦门",
    "fuzhou": "福州",
    "jinan": "济南",
    "zhengzhou": "郑州",
    "changsha": "长沙",
    "kunming": "昆明",
    "harbin": "哈尔滨",
    "shenyang": "沈阳",
    "changchun": "长春",
    "shijiazhuang": "石家庄",
    "taiyuan": "太原",
    "hefei": "合肥",
    "nanchang": "南昌",
    "nanning": "南宁",
    "guiyang": "贵阳",
    "lanzhou": "兰州",
    "xining": "西宁",
    "yinchuan": "银川",
    "urumqi": "乌鲁木齐",
    "hohhot": "呼和浩特",
    "lhasa": "拉萨",
    "haikou": "海口",
    "sanya": "三亚",
    "ningbo": "宁波",
    "wenzhou": "温州",
    "wuxi": "无锡",
    "changzhou": "常州",
    "nantong": "南通",
    "xuzhou": "徐州",
    "yantai": "烟台",
    "weifang": "潍坊",
    "zibo": "淄博",
    "tangshan": "唐山",
    "luoyang": "洛阳",
    "kaifeng": "开封",
    "guilin": "桂林",
    "zhuhai": "珠海",
    "dongguan": "东莞",
    "foshan": "佛山",
    "zhongshan": "中山",
    "huizhou": "惠州",
    "shantou": "汕头",
    "quanzhou": "泉州",
    "yangzhou": "扬州",
    "zhenjiang": "镇江",
    "huzhou": "湖州",
    "jiaxing": "嘉兴",
    "shaoxing": "绍兴",
    "jinhua": "金华",
    "taizhou": "台州",
    "wuhu": "芜湖",
    "anshan": "鞍山",
    "jilin": "吉林",
    "daqing": "大庆",
    "baotou": "包头",
    "yichang": "宜昌",
    "xiangyang": "襄阳",
    "zhuzhou": "株洲",
    "liuzhou": "柳州",
    "beihai": "北海",
    "mianyang": "绵阳",
    "zunyi": "遵义",
    "dali": "大理",
    "lijiang": "丽江",
    "hong kong": "香港",
    "hongkong": "香港",
    "macau": "澳门",
    "macao": "澳门",
    "taipei": "台北",
    "tokyo": "东京",
    "new york": "纽约",
    "los angeles": "洛杉矶",
    "london": "伦敦",
    "sydney": "悉尼",
}

_CITY_TIMEZONE = {
    "北京": "Asia/Shanghai",
    "上海": "Asia/Shanghai",
    "广州": "Asia/Shanghai",
    "深圳": "Asia/Shanghai",
    "杭州": "Asia/Shanghai",
    "成都": "Asia/Shanghai",
    "香港": "Asia/Hong_Kong",
    "台北": "Asia/Taipei",
    "东京": "Asia/Tokyo",
    "纽约": "America/New_York",
    "洛杉矶": "America/Los_Angeles",
    "伦敦": "Europe/London",
    "悉尼": "Australia/Sydney",
}

_METHOD_ALLOWED = {
    "timezone_mode": {"auto", "manual"},
    "time_basis": {"true_solar", "solar_longitude", "clock_time"},
    "dst_mode": {"auto", "force_off", "force_on"},
    "zi_day_boundary": {"00:00", "23:00"},
    "year_boundary": {"lichun", "lunar_new_year"},
    "month_boundary": {"jieqi", "lunar_month"},
    "luck_direction": {"traditional", "forward", "reverse"},
    "luck_start": {"current_three_year", "exact_jie_minutes"},
    "strength_profile": {"current_ratio", "month_command_weighted"},
    "useful_god_profile": {"current", "seasonal_adjust", "channeling"},
}

_FORBIDDEN_KEY_PARTS = (
    "api_key",
    "apikey",
    "g8_03_api_key",
    "authorization",
    "password_hash",
    "token_sha256",
)

_SECRET_VALUE_RE = re.compile(
    r"(?:"
    r"sk-(?:proj-|ant-)?[A-Za-z0-9_-]{12,}"
    r"|AIza[0-9A-Za-z_-]{20,}"
    r"|Bearer\s+[A-Za-z0-9._-]{12,}"
    r")",
    re.IGNORECASE,
)


class G801Error(RuntimeError):
    def __init__(self, message: str, *, code: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


def _now(clock: float) -> datetime:
    return datetime.fromtimestamp(clock, timezone.utc)


def _iso(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def _default_method(timezone_name: str) -> dict[str, Any]:
    return {
        "version": "g8-06-v1",
        "preset": "current-default",
        "time_basis": "true_solar",
        "timezone_mode": "auto",
        "timezone": timezone_name,
        "dst_mode": "auto",
        "zi_day_boundary": "00:00",
        "year_boundary": "lichun",
        "month_boundary": "jieqi",
        "luck_direction": "traditional",
        "luck_start": "current_three_year",
        "strength_profile": "current_ratio",
        "useful_god_profile": "current",
    }


def _contains_forbidden_key(value: Any) -> bool:
    if isinstance(value, dict):
        for key, item in value.items():
            lowered = str(key).casefold()
            if any(part in lowered for part in _FORBIDDEN_KEY_PARTS):
                return True
            if _contains_forbidden_key(item):
                return True
    elif isinstance(value, (list, tuple)):
        return any(_contains_forbidden_key(item) for item in value)
    return False


def _contains_secret_value(value: Any) -> bool:
    if isinstance(value, str):
        return bool(_SECRET_VALUE_RE.search(value))
    if isinstance(value, dict):
        return any(_contains_secret_value(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(_contains_secret_value(item) for item in value)
    return False


class G801Service:
    def __init__(
        self,
        *,
        store: G801Store,
        auth: AuthManager,
        clock=time.time,
    ) -> None:
        self.store = store
        self.auth = auth
        self.clock = clock
        self.store.prune_attempts(
            _iso(_now(self.clock()) - timedelta(days=30))
        )

    def _csrf(
        self,
        headers: Mapping[str, str],
        request_origin: str,
    ) -> None:
        self.auth.require_json_csrf(headers, request_origin=request_origin)

    def _client_hash(self, client_key: str) -> str:
        return self.auth.hmac_key(f"client:{client_key}")

    def _account_hash(self, login_key: str) -> str:
        return self.auth.hmac_key(f"account:{login_key}")

    def _since(self, seconds: int) -> str:
        return _iso(_now(self.clock()) - timedelta(seconds=seconds))

    def _record_attempt(
        self,
        *,
        client_key: str,
        login_key: str,
        event: str,
        succeeded: bool,
    ) -> None:
        self.store.record_attempt(
            client_key_hash=self._client_hash(client_key),
            account_key_hash=self._account_hash(login_key),
            event=event,
            succeeded=succeeded,
        )

    def _session(
        self,
        token: str,
        *,
        touch: bool = True,
        client_key: str = "",
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        if not token:
            raise G801Error("请先登录。", code="auth_required", status=401)
        token_hash = token_sha256(token)

        def invalid(message: str = "请先登录。") -> None:
            if client_key:
                self.store.record_attempt(
                    client_key_hash=self._client_hash(client_key),
                    account_key_hash=token_hash,
                    event="session_probe",
                    succeeded=False,
                )
            raise G801Error(
                message,
                code="auth_required",
                status=401,
            )

        if client_key:
            failures = self.store.failure_count(
                client_key_hash=self._client_hash(client_key),
                account_key_hash=token_hash,
                since=self._since(600),
                event="session_probe",
            )
            if failures >= 10:
                raise G801Error(
                    "会话探测异常次数过多，请稍后再试。",
                    code="auth_cooldown",
                    status=429,
                )
        session = self.store.get_session(token_hash)
        if session is None:
            invalid()
        now = _now(self.clock())
        try:
            last_seen = datetime.fromisoformat(session["last_seen_at"])
        except ValueError:
            self.store.revoke_session(session["id"])
            invalid()
        if (now - last_seen).total_seconds() >= SESSION_IDLE_SECONDS:
            self.store.revoke_session(session["id"])
            invalid("登录已过期，请重新登录。")
        user = self.store.get_user_by_id(session["user_id"])
        if user is None:
            self.store.revoke_session(session["id"])
            invalid()
        if touch and (now - last_seen).total_seconds() >= 300:
            self.store.touch_session(session["id"], last_seen_at=_iso(now))
        return session, user

    def _session_or_none(
        self,
        token: str,
        client_key: str = "",
    ) -> tuple[dict[str, Any], dict[str, Any]] | None:
        if not token:
            return None
        try:
            return self._session(token, touch=False, client_key=client_key)
        except G801Error as exc:
            if exc.status == 429:
                raise
            return None

    @staticmethod
    def _public_user(user: dict[str, Any]) -> dict[str, Any]:
        return {
            "login_id": user["login_display"],
            "created_at": user["created_at"],
            "privacy_version": user["privacy_version"],
        }

    def _new_session_payload(
        self,
        user: dict[str, Any],
    ) -> dict[str, Any]:
        new_session = issue_session_token(_now(self.clock()))
        self.store.create_session(
            user_id=user["id"],
            token_sha256=new_session.token_sha256,
            expires_at=new_session.expires_at,
            created_at=_iso(_now(self.clock())),
        )
        return {
            "ok": True,
            "token": new_session.token,
            "expires_at": new_session.expires_at,
            "user": self._public_user(user),
        }

    def register(
        self,
        payload: dict[str, Any],
        *,
        headers: Mapping[str, str],
        client_key: str,
        request_origin: str,
        current_token: str = "",
    ) -> dict[str, Any]:
        self._csrf(headers, request_origin)
        if self._session_or_none(current_token, client_key) is not None:
            raise G801Error("已登录账号无需重复注册。", code="already_authenticated", status=409)
        if (
            payload.get("privacy_consent") is not True
            or str(payload.get("privacy_version") or "") != PRIVACY_VERSION
        ):
            raise G801Error("请先阅读并确认隐私摘要。", code="invalid_request")
        login_key, login_display = normalize_login_id(payload.get("login_id"))
        password = validate_password(payload.get("password"), login_key=login_key)
        client_hash = self._client_hash(client_key)
        if (
            self.store.client_failure_count(
                client_hash,
                self._since(3600),
                event="register",
            )
            >= 10
        ):
            raise G801Error("注册尝试过多，请稍后再试。", code="auth_cooldown", status=429)
        self.store.prune_attempts(self._since(30 * 24 * 3600))
        try:
            user = self.store.create_user(
                login_key=login_key,
                login_display=login_display,
                password_hash=hash_password(password),
                privacy_version=PRIVACY_VERSION,
                privacy_consent_at=_iso(_now(self.clock())),
            )
        except sqlite3.IntegrityError as exc:
            self._record_attempt(
                client_key=client_key,
                login_key=login_key,
                event="register",
                succeeded=False,
            )
            raise G801Error("该登录名已被使用。", code="login_id_taken", status=409) from exc
        self._record_attempt(
            client_key=client_key,
            login_key=login_key,
            event="register",
            succeeded=True,
        )
        return self._new_session_payload(user)

    def login(
        self,
        payload: dict[str, Any],
        *,
        headers: Mapping[str, str],
        client_key: str,
        request_origin: str,
        current_token: str = "",
    ) -> dict[str, Any]:
        self._csrf(headers, request_origin)
        login_key, _display = normalize_login_id(payload.get("login_id"))
        password = str(payload.get("password") or "")
        if len(password) > 128:
            raise AuthError("登录名或密码不正确。", code="invalid_credentials", status=401)
        existing = self._session_or_none(current_token, client_key)
        client_hash = self._client_hash(client_key)
        account_hash = self._account_hash(login_key)
        if (
            self.store.failure_count(
                client_key_hash=client_hash,
                account_key_hash=account_hash,
                since=self._since(900),
                event="login",
            )
            >= 5
        ):
            raise G801Error("登录失败次数过多，请稍后再试。", code="auth_cooldown", status=429)
        user = self.store.get_user_by_login(login_key)
        if user is None:
            dummy_scrypt()
            valid = False
        else:
            valid = verify_password(password, user["password_hash"])
        if not valid:
            self._record_attempt(
                client_key=client_key,
                login_key=login_key,
                event="login",
                succeeded=False,
            )
            raise G801Error("登录名或密码不正确。", code="invalid_credentials", status=401)
        if existing is not None:
            self.store.revoke_session(existing[0]["id"])
        self._record_attempt(
            client_key=client_key,
            login_key=login_key,
            event="login",
            succeeded=True,
        )
        return self._new_session_payload(user)

    def logout(
        self,
        token: str,
        *,
        headers: Mapping[str, str],
        request_origin: str,
        client_key: str = "",
    ) -> dict[str, Any]:
        self._csrf(headers, request_origin)
        session, _user = self._session(token, client_key=client_key)
        self.store.revoke_session(session["id"])
        return {"ok": True}

    def logout_all(
        self,
        token: str,
        *,
        headers: Mapping[str, str],
        request_origin: str,
        client_key: str = "",
    ) -> dict[str, Any]:
        self._csrf(headers, request_origin)
        session, _user = self._session(token, client_key=client_key)
        revoked = self.store.revoke_all_sessions(session["user_id"])
        return {"ok": True, "revoked": revoked}

    def me(self, token: str, client_key: str = "") -> dict[str, Any]:
        _session, user = self._session(token, client_key=client_key)
        return {
            "ok": True,
            "user": self._public_user(user),
            "history_count": self.store.count_history(user["id"]),
        }

    def _normalize_method(
        self,
        raw: Any,
        *,
        timezone_name: str,
    ) -> dict[str, Any]:
        method = dict(raw) if isinstance(raw, dict) else {}
        if not method:
            return _default_method(timezone_name)
        method["version"] = "g8-06-v1"
        method.setdefault("preset", "custom")
        method.setdefault("timezone_mode", "auto")
        method["timezone"] = str(method.get("timezone") or timezone_name)
        for key, allowed in _METHOD_ALLOWED.items():
            value = method.get(key)
            if value not in allowed:
                raise G801Error(
                    f"排盘流派字段无效：{key}",
                    code="invalid_request",
                )
        return method

    def _normalize_person(
        self,
        raw: Any,
        *,
        person_id: str,
        role: str,
        default_gender: str,
        method_raw: Any,
    ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        if not isinstance(raw, dict):
            raise G801Error("出生参数无效。", code="invalid_request")
        date_text = str(raw.get("d") or "")
        if not _DATE_RE.match(date_text):
            raise G801Error("出生日期无效。", code="invalid_request")
        year, month, day = (int(part) for part in date_text.split("-"))
        if not 1900 <= year <= 2030:
            raise G801Error("出生年份超出支持范围。", code="invalid_request")
        try:
            date(year, month, day)
        except ValueError as exc:
            raise G801Error("出生日期无效。", code="invalid_request") from exc
        raw_place = str(raw.get("c") or raw.get("地点") or "").strip()
        place = _CITY_ALIASES.get(raw_place.casefold(), raw_place)
        if not place or (not _COORD_RE.match(place) and place not in CITY and not re.search(r"[\u4e00-\u9fff]", place)):
            raise G801Error("出生地无效。", code="invalid_request")
        timezone_name = str(raw.get("timezone") or "").strip()
        if not timezone_name:
            timezone_name = _CITY_TIMEZONE.get(place, "Asia/Shanghai")
        if not re.match(
            r"^[A-Za-z_]+(?:/[A-Za-z0-9_+\-]+)+$",
            timezone_name,
        ):
            raise G801Error("出生时区无效。", code="invalid_request")
        timezone_mode = str(
            (method_raw or {}).get("timezone_mode")
            if isinstance(method_raw, dict)
            else "auto"
        ) or "auto"
        expected_timezone = _CITY_TIMEZONE.get(place)
        if (
            timezone_mode == "auto"
            and expected_timezone
            and timezone_name != expected_timezone
        ):
            raise G801Error("出生城市与时区不一致。", code="invalid_request")
        gender = str(raw.get("gender") or default_gender)
        if gender in {"female", "woman", "f", "女"}:
            gender = "女"
        elif gender in {"male", "man", "m", "男"}:
            gender = "男"
        else:
            raise G801Error("性别参数无效。", code="invalid_request")
        clock_text = str(raw.get("t") or "")
        if clock_text and not _TIME_RE.match(clock_text):
            raise G801Error("出生时间无效。", code="invalid_request")
        source = {
            "d": date_text,
            "t": clock_text,
            "c": raw_place,
            "timezone": timezone_name,
            "gender": gender,
        }
        engine_birth = {
            "id": person_id,
            "role": role,
            "y": year,
            "m": month,
            "d": day,
            "gender": gender,
            "地点": place,
            "timezone": timezone_name,
        }
        if clock_text:
            engine_birth["_clock_text"] = clock_text
            engine_birth["h"] = chart_method.parse_clock_hour(clock_text)
        method = self._normalize_method(method_raw, timezone_name=timezone_name)
        if method["timezone_mode"] == "manual":
            method["preset"] = "custom"
            if method.get("dst_mode") == "auto":
                method["dst_mode"] = "force_off"
            offset = method.get("tz_offset_minutes")
            if offset is None:
                clock_hour = float(engine_birth.get("h") or 0)
                try:
                    zone = ZoneInfo(timezone_name)
                except Exception as exc:
                    raise G801Error("出生时区无效。", code="invalid_request") from exc
                moment = datetime(
                    year,
                    month,
                    day,
                    int(clock_hour) % 24,
                    int(round((clock_hour % 1) * 60)) % 60,
                    tzinfo=zone,
                )
                resolved = moment.utcoffset()
                if resolved is None:
                    raise G801Error("无法解析手动时区偏移。", code="invalid_request")
                offset = resolved.total_seconds() / 60
            try:
                offset_minutes = float(offset)
            except (TypeError, ValueError) as exc:
                raise G801Error("手动时区偏移必须是分钟数。", code="invalid_request") from exc
            if not -840 <= offset_minutes <= 840:
                raise G801Error("手动时区偏移超出范围。", code="invalid_request")
            method["tz_offset_minutes"] = offset_minutes
        try:
            engine_birth = chart_method.attach_chart_method(engine_birth, method)
        except ValueError as exc:
            raise G801Error("排盘流派参数无效。", code="invalid_request") from exc
        return source, engine_birth, method

    def _generate(
        self,
        kind: str,
        birth_payload: dict[str, Any],
        method_payload: dict[str, Any],
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        if kind == "single":
            source, birth, method = self._normalize_person(
                birth_payload,
                person_id="G801",
                role="self",
                default_gender="女",
                method_raw=method_payload,
            )
            profile = skill.main({"mode": "self", "self": birth})
            report = report13.build_13dim_report(profile, birth, lang="zh")
            canonical_birth = source
            canonical_method = method
        elif kind == "pair":
            if not isinstance(method_payload, dict):
                raise G801Error("双盘流派参数无效。", code="invalid_request")
            a_raw = birth_payload.get("a")
            b_raw = birth_payload.get("b")
            source_a, birth_a, method_a = self._normalize_person(
                a_raw,
                person_id="A",
                role="self",
                default_gender="女",
                method_raw=method_payload.get("a"),
            )
            source_b, birth_b, method_b = self._normalize_person(
                b_raw,
                person_id="B",
                role="partner",
                default_gender="男",
                method_raw=method_payload.get("b"),
            )
            profile_a = skill.main({"mode": "self", "self": birth_a})
            profile_b = skill.main({"mode": "self", "self": birth_b})
            relation = skill.main(
                {"mode": "partner", "self": birth_a, "partner": birth_b}
            )
            report_a = report13.build_13dim_report(profile_a, birth_a, lang="zh")
            report_b = report13.build_13dim_report(profile_b, birth_b, lang="zh")
            report = pair13.build_pair13_report(
                report_a,
                report_b,
                birth_a,
                birth_b,
                relation,
                lang="zh",
            )
            canonical_birth = {"a": source_a, "b": source_b}
            canonical_method = {"a": method_a, "b": method_b}
        else:
            raise G801Error("历史类型只能是 single 或 pair。", code="invalid_request")

        metadata = report.get("metadata") or {}
        fingerprint = hashlib.sha256(
            json.dumps(
                {
                    "kind": kind,
                    "birth": canonical_birth,
                    "method": canonical_method,
                },
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        summary = {
            "schema_version": SCHEMA_VERSION,
            "generator_version": str(report.get("version") or metadata.get("content_version") or ""),
            "dimension_count": int(metadata.get("dimension_count") or 13),
            "word_count": int(metadata.get("word_count") or 0),
            "evidence_count": int(metadata.get("evidence_items") or 0),
            "claim_count": int(metadata.get("claim_items") or 0),
            "input_fingerprint": fingerprint,
        }
        return report, {
            "birth_payload": canonical_birth,
            "method_payload": canonical_method,
            "summary": summary,
        }

    def _history_public(
        self,
        record: dict[str, Any],
        *,
        include_payload: bool = False,
        include_report: bool = False,
    ) -> dict[str, Any]:
        result = {
            "id": record["id"],
            "kind": record["kind"],
            "title": record["title"],
            "note": record["note"],
            "report_summary": record["report_summary"],
            "created_at": record["created_at"],
            "updated_at": record["updated_at"],
        }
        if include_payload:
            result["birth_payload"] = record["birth_payload"]
            result["method_payload"] = record["method_payload"]
        if include_report:
            report, _canonical = self._generate(
                record["kind"],
                record["birth_payload"],
                record["method_payload"],
            )
            result["report"] = report
        return result

    def save_history(
        self,
        payload: dict[str, Any],
        *,
        headers: Mapping[str, str],
        client_key: str,
        request_origin: str,
        token: str,
    ) -> dict[str, Any]:
        self._csrf(headers, request_origin)
        session, user = self._session(token, client_key=client_key)
        if _contains_forbidden_key(payload) or _contains_secret_value(payload):
            raise G801Error("历史请求不得包含 API Key。", code="invalid_request")
        kind = str(payload.get("kind") or "")
        title = str(payload.get("title") or "").strip()
        note = str(payload.get("note") or "")
        if not 1 <= len(title) <= MAX_TITLE or len(note) > MAX_NOTE:
            raise G801Error("标题或备注长度无效。", code="invalid_request")
        birth_payload = payload.get("birth_payload")
        method_payload = payload.get("method_payload")
        if not isinstance(birth_payload, dict) or not isinstance(method_payload, dict):
            raise G801Error("缺少出生参数或流派参数。", code="invalid_request")
        _report, canonical = self._generate(kind, birth_payload, method_payload)
        try:
            record = self.store.create_history(
                user_id=session["user_id"],
                kind=kind,
                title=title,
                birth_payload=canonical["birth_payload"],
                method_payload=canonical["method_payload"],
                report_summary=canonical["summary"],
                note=note,
                max_records=MAX_HISTORY,
            )
        except HistoryLimitExceeded as exc:
            raise G801Error(
                "历史记录已达 200 条，请先删除旧记录。",
                code="history_limit",
                status=409,
            ) from exc
        return {"ok": True, "history": self._history_public(record)}

    def list_history(
        self,
        *,
        token: str,
        limit: int = 20,
        cursor: str = "",
        client_key: str = "",
    ) -> dict[str, Any]:
        session, _user = self._session(token, client_key=client_key)
        try:
            result = self.store.list_history(
                session["user_id"],
                limit=limit,
                cursor=cursor or None,
            )
        except StoreError as exc:
            raise G801Error("历史游标无效。", code="invalid_request") from exc
        return {
            "ok": True,
            "items": [
                self._history_public(item)
                for item in result["items"]
            ],
            "next_cursor": result["next_cursor"],
        }

    def get_history(
        self,
        record_id: str,
        *,
        token: str,
        client_key: str = "",
    ) -> dict[str, Any]:
        session, _user = self._session(token, client_key=client_key)
        record = self.store.get_history(session["user_id"], record_id)
        if record is None:
            raise G801Error("历史记录不存在。", code="history_not_found", status=404)
        return {
            "ok": True,
            "history": self._history_public(
                record,
                include_payload=True,
                include_report=True,
            ),
        }

    def update_history(
        self,
        record_id: str,
        payload: dict[str, Any],
        *,
        headers: Mapping[str, str],
        client_key: str,
        request_origin: str,
        token: str,
    ) -> dict[str, Any]:
        self._csrf(headers, request_origin)
        session, _user = self._session(token, client_key=client_key)
        if _contains_forbidden_key(payload) or _contains_secret_value(payload):
            raise G801Error("历史请求不得包含 API Key。", code="invalid_request")
        title = payload.get("title")
        note = payload.get("note")
        if title is not None:
            title = str(title).strip()
            if not 1 <= len(title) <= MAX_TITLE:
                raise G801Error("标题长度无效。", code="invalid_request")
        if note is not None:
            note = str(note)
            if len(note) > MAX_NOTE:
                raise G801Error("备注长度无效。", code="invalid_request")
        record = self.store.update_history(
            session["user_id"],
            record_id,
            title=title,
            note=note,
        )
        if record is None:
            raise G801Error("历史记录不存在。", code="history_not_found", status=404)
        return {"ok": True, "history": self._history_public(record)}

    def delete_history(
        self,
        record_id: str,
        *,
        headers: Mapping[str, str],
        client_key: str,
        request_origin: str,
        token: str,
    ) -> dict[str, Any]:
        self._csrf(headers, request_origin)
        session, _user = self._session(token, client_key=client_key)
        deleted = self.store.delete_history(session["user_id"], record_id)
        if not deleted:
            raise G801Error("历史记录不存在。", code="history_not_found", status=404)
        return {"ok": True, "deleted": 1}

    def clear_history(
        self,
        *,
        headers: Mapping[str, str],
        client_key: str,
        request_origin: str,
        token: str,
    ) -> dict[str, Any]:
        self._csrf(headers, request_origin)
        session, _user = self._session(token, client_key=client_key)
        deleted = self.store.clear_history(session["user_id"])
        return {"ok": True, "deleted": deleted}

    def delete_account(
        self,
        payload: dict[str, Any],
        *,
        headers: Mapping[str, str],
        client_key: str,
        request_origin: str,
        token: str,
    ) -> dict[str, Any]:
        self._csrf(headers, request_origin)
        session, user = self._session(token, client_key=client_key)
        if str(payload.get("confirmation") or "") != "DELETE":
            raise G801Error(
                "请输入 DELETE 完成二次确认。",
                code="delete_confirmation_required",
            )
        account_hash = self._account_hash(user["login_key"])
        client_hash = self._client_hash(client_key)
        if (
            self.store.failure_count(
                client_key_hash=client_hash,
                account_key_hash=account_hash,
                since=self._since(900),
                event="account_delete",
            )
            >= 3
        ):
            raise G801Error("密码复验失败次数过多，请稍后再试。", code="auth_cooldown", status=429)
        if not verify_password(str(payload.get("password") or ""), user["password_hash"]):
            self.store.record_attempt(
                client_key_hash=client_hash,
                account_key_hash=account_hash,
                event="account_delete",
                succeeded=False,
            )
            raise G801Error(
                "密码复验失败。",
                code="password_verification_failed",
                status=401,
            )
        self.store.record_attempt(
            client_key_hash=client_hash,
            account_key_hash=account_hash,
            event="account_delete",
            succeeded=True,
        )
        counts = self.store.delete_account(user["id"], account_hash)
        if any(counts["after"].values()):
            raise G801Error("注销清理未完成。", code="internal_error", status=500)
        return {"ok": True, "deleted": counts}
