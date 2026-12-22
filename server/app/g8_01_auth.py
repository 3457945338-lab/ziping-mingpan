"""Password, session, cookie, rate-limit and CSRF primitives for G8-01."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from http.cookies import SimpleCookie
from typing import Any, Mapping
from urllib.parse import urlsplit


COOKIE_NAME = "g801_session"
SESSION_ABSOLUTE_SECONDS = 14 * 24 * 60 * 60
SESSION_IDLE_SECONDS = 7 * 24 * 60 * 60
SCRYPT_N = 2**15
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
SCRYPT_MAXMEM = 64 * 1024 * 1024

_WEAK_PASSWORDS = {
    "123456789012",
    "password1234",
    "qwertyuiop12",
    "111111111111",
    "1234567890123",
    "abcdefghijkl",
    "passwordpassword",
    "admin12345678",
    "letmein12345",
    "iloveyou1234",
    "woaini1314520",
    "888888888888",
    "000000000000",
    "a12345678901",
    "abcd12345678",
    "qwerty123456",
    "1qaz2wsx3edc",
    "1q2w3e4r5t6y",
    "zxcvbnm12345",
    "asdfghjkl123",
    "123123123123",
    "520131452013",
    "woaini5201314",
    "password!123",
    "admin12345",
    "zhiming12345",
}

_LOGIN_CONTROL_CATEGORIES = {"Cc", "Cf", "Cs", "Co", "Cn"}
_DUMMY_LOCK = threading.Lock()
_DUMMY_HASH: str | None = None


class AuthError(ValueError):
    def __init__(self, message: str, *, code: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


@dataclass(frozen=True)
class NewSession:
    token: str
    token_sha256: str
    expires_at: str


def normalize_login_id(value: Any) -> tuple[str, str]:
    display = unicodedata.normalize("NFC", str(value or "")).strip()
    if not 3 <= len(display) <= 64:
        raise AuthError("登录名长度必须为 3–64 个字符。", code="invalid_login_id")
    if any(character.isspace() for character in display):
        raise AuthError("登录名不能包含空白字符。", code="invalid_login_id")
    for character in display:
        if (
            unicodedata.category(character) in _LOGIN_CONTROL_CATEGORIES
            or character in {"\u202a", "\u202b", "\u202d", "\u202e", "\u2066", "\u2067", "\u2068", "\u2069"}
        ):
            raise AuthError("登录名包含不允许的控制字符。", code="invalid_login_id")
    return display.casefold(), display


def validate_password(password: Any, *, login_key: str = "") -> str:
    value = str(password or "")
    if not 12 <= len(value) <= 128:
        raise AuthError("密码长度必须为 12–128 个字符。", code="weak_password")
    if len(value.encode("utf-8")) > 256:
        raise AuthError("密码编码后不能超过 256 bytes。", code="weak_password")
    lowered = value.casefold()
    if lowered in _WEAK_PASSWORDS or value.isdigit():
        raise AuthError("密码过于常见或过弱。", code="weak_password")
    if login_key and lowered == login_key.casefold():
        raise AuthError("密码不能与登录名相同。", code="weak_password")
    categories = 0
    categories += bool(re.search(r"[a-z]", value))
    categories += bool(re.search(r"[A-Z]", value))
    categories += bool(re.search(r"\d", value))
    categories += bool(re.search(r"[^\w\s]", value, flags=re.UNICODE))
    if categories < 3:
        raise AuthError("密码需至少包含大小写、数字、符号中的三类。", code="weak_password")
    return value


def _b64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def _unb64(value: str) -> bytes:
    return base64.b64decode(value.encode("ascii"), validate=True)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
        maxmem=SCRYPT_MAXMEM,
    )
    return (
        f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}$"
        f"{_b64(salt)}${_b64(derived)}"
    )


def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, n, r, p, salt_b64, digest_b64 = encoded.split("$", 5)
        if scheme != "scrypt":
            return False
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=_unb64(salt_b64),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(_unb64(digest_b64)),
            maxmem=SCRYPT_MAXMEM,
        )
        return hmac.compare_digest(derived, _unb64(digest_b64))
    except (ValueError, TypeError):
        return False


def dummy_scrypt(password: str = "g8-01-dummy-password") -> None:
    global _DUMMY_HASH
    with _DUMMY_LOCK:
        if _DUMMY_HASH is None:
            _DUMMY_HASH = hash_password(password)
    verify_password(password, _DUMMY_HASH)


def token_sha256(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_session_token(now: datetime | None = None) -> NewSession:
    current = now or datetime.now(timezone.utc)
    token = secrets.token_urlsafe(32)
    expires = current + timedelta(seconds=SESSION_ABSOLUTE_SECONDS)
    return NewSession(
        token=token,
        token_sha256=token_sha256(token),
        expires_at=expires.isoformat(timespec="seconds"),
    )


def parse_cookie_token(cookie_header: str | None) -> str:
    if not cookie_header:
        return ""
    cookie = SimpleCookie()
    try:
        cookie.load(cookie_header)
    except Exception:
        return ""
    morsel = cookie.get(COOKIE_NAME)
    return morsel.value if morsel is not None else ""


def session_cookie(token: str, *, secure: bool) -> str:
    parts = [
        f"{COOKIE_NAME}={token}",
        "HttpOnly",
        "SameSite=Lax",
        "Path=/",
        f"Max-Age={SESSION_ABSOLUTE_SECONDS}",
    ]
    if secure:
        parts.append("Secure")
    return "; ".join(parts)


def cleared_session_cookie(*, secure: bool) -> str:
    parts = [
        f"{COOKIE_NAME}=",
        "HttpOnly",
        "SameSite=Lax",
        "Path=/",
        "Max-Age=0",
    ]
    if secure:
        parts.append("Secure")
    return "; ".join(parts)


class AuthManager:
    def __init__(
        self,
        *,
        hash_key: str | bytes | None = None,
        allowed_origins: tuple[str, ...] | list[str] | None = None,
        clock=time.time,
    ) -> None:
        configured = hash_key or os.environ.get("G8_01_HASH_KEY", "")
        if configured:
            self.hash_key = (
                configured.encode("utf-8")
                if isinstance(configured, str)
                else configured
            )
        else:
            self.hash_key = secrets.token_bytes(32)
        origins = allowed_origins
        if origins is None:
            raw = os.environ.get("G8_01_ALLOWED_ORIGINS", "")
            origins = tuple(item.strip() for item in raw.split(",") if item.strip())
            public = os.environ.get("RELVIEW_PUBLIC_BASE_URL", "").strip().rstrip("/")
            if public:
                origins = tuple(dict.fromkeys((*origins, public)))
        self.allowed_origins = {
            self._normalize_origin(item)
            for item in origins or ()
            if self._normalize_origin(item)
        }
        self.clock = clock

    @staticmethod
    def _normalize_origin(value: str) -> str:
        parts = urlsplit(str(value or "").strip())
        if parts.scheme not in {"http", "https"} or not parts.netloc:
            return ""
        return f"{parts.scheme.lower()}://{parts.netloc.lower()}"

    def hmac_key(self, value: str) -> str:
        return hmac.new(
            self.hash_key,
            str(value or "").encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def require_json_csrf(
        self,
        headers: Mapping[str, str],
        *,
        request_origin: str = "",
    ) -> None:
        content_type = str(headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            raise AuthError("请求必须使用 application/json。", code="invalid_request")
        if str(headers.get("X-G8-01-CSRF") or "") != "1":
            raise AuthError("缺少同源请求头。", code="csrf_rejected", status=403)
        fetch_site = str(headers.get("Sec-Fetch-Site") or "").strip().lower()
        if fetch_site and fetch_site != "same-origin":
            raise AuthError("跨站请求被拒绝。", code="csrf_rejected", status=403)
        origin = self._normalize_origin(str(headers.get("Origin") or ""))
        referer_origin = self._normalize_origin(str(headers.get("Referer") or ""))
        candidate = origin or referer_origin
        allowed = set(self.allowed_origins)
        if not allowed and request_origin:
            normalized_request = self._normalize_origin(request_origin)
            if normalized_request:
                allowed.add(normalized_request)
        if not candidate or candidate not in allowed:
            raise AuthError("请求来源不是本站同源地址。", code="csrf_rejected", status=403)
