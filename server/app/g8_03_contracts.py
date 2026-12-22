"""Contracts and fixed policy for the G8-03 Q&A service.

This module deliberately has no network access and no persistence.  It is the
single source of truth for channels, providers, auth-header names, model
allowlists, limits, and public error shapes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


MAX_QUESTION_CHARACTERS = 500
MAX_CONTEXT_TOKENS = 12_000
MAX_OUTPUT_TOKENS = 1_200
SESSION_TTL_SECONDS = 24 * 60 * 60

LOCAL_TURNS_PER_SESSION = 8
LOCAL_TURNS_PER_REPORT_DAY = 30
LOCAL_CONCURRENT_PER_CLIENT = 2
LOCAL_SESSIONS_PER_CLIENT_DAY = 10
LOCAL_ACTIVE_SESSIONS_PER_CLIENT = 3
LOCAL_GLOBAL_TURNS_PER_DAY = 2_000
LOCAL_GLOBAL_ACTIVE_SESSIONS = 500

BYOK_TURNS_PER_SESSION = 8
BYOK_CONCURRENT_PER_CLIENT = 2
BYOK_REQUESTS_PER_MINUTE = 20
BYOK_GLOBAL_REQUESTS_PER_DAY = 20_000

UPSTREAM_CONNECT_TIMEOUT_SECONDS = 4
UPSTREAM_READ_TIMEOUT_SECONDS = 25
UPSTREAM_TOTAL_TIMEOUT_SECONDS = 30
PROVIDER_COOLDOWN_SECONDS = 60
CIRCUIT_FAILURE_THRESHOLD = 2
CIRCUIT_OPEN_SECONDS = 60


@dataclass(frozen=True)
class ProviderSpec:
    provider_id: str
    label: str
    endpoint: str
    models: tuple[str, ...]
    auth_style: str

    def endpoint_for(self, model: str) -> str:
        return self.endpoint.format(model=model)


PROVIDERS: dict[str, ProviderSpec] = {
    "openai": ProviderSpec(
        provider_id="openai",
        label="OpenAI",
        endpoint="https://api.openai.com/v1/responses",
        models=("gpt-5", "gpt-5-mini"),
        auth_style="bearer",
    ),
    "anthropic": ProviderSpec(
        provider_id="anthropic",
        label="Anthropic",
        endpoint="https://api.anthropic.com/v1/messages",
        models=("claude-sonnet-4-5", "claude-haiku-4-5"),
        auth_style="x-api-key",
    ),
    "google": ProviderSpec(
        provider_id="google",
        label="Google",
        endpoint=(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            "{model}:generateContent"
        ),
        models=("gemini-2.5-pro", "gemini-2.5-flash"),
        auth_style="x-goog-api-key",
    ),
    "deepseek": ProviderSpec(
        provider_id="deepseek",
        label="DeepSeek",
        endpoint="https://api.deepseek.com/chat/completions",
        models=("deepseek-chat", "deepseek-reasoner"),
        auth_style="bearer",
    ),
}

# No compatible endpoint is approved in this gate.  Do not add an environment
# variable escape hatch here.
DISABLED_PROVIDERS: dict[str, str] = {
    "openai_compatible": "本关没有已审批的官方兼容端点，通道保持禁用。",
}


class G803Error(ValueError):
    """Base error carrying a stable machine code and HTTP status."""

    code = "g8_03_error"
    status = 400

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        if code is not None:
            self.code = code


class ContractError(G803Error):
    code = "invalid_request"
    status = 400


class PayloadTooLarge(ContractError):
    code = "payload_too_large"
    status = 413


class SessionNotFound(G803Error):
    code = "session_not_found"
    status = 410


class LimitExceeded(G803Error):
    code = "rate_limited"
    status = 429


class SafetyBlocked(G803Error):
    code = "safety_blocked"
    status = 200


class PrivacyBlocked(G803Error):
    code = "privacy_blocked"
    status = 422


class ProviderTechnicalFailure(G803Error):
    code = "provider_technical_failure"
    status = 502

    def __init__(
        self,
        message: str,
        *,
        reason: str,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.reason = reason
        self.retryable = retryable


class ProviderSecurityFailure(G803Error):
    code = "provider_security_failure"
    status = 502

    def __init__(self, message: str, *, reason: str) -> None:
        super().__init__(message)
        self.reason = reason


def provider_spec(provider_id: str) -> ProviderSpec:
    clean = str(provider_id or "").strip()
    if clean in DISABLED_PROVIDERS:
        raise ContractError(DISABLED_PROVIDERS[clean], code="provider_disabled")
    try:
        return PROVIDERS[clean]
    except KeyError as exc:
        raise ContractError("未登记的官方模型供应商。", code="provider_invalid") from exc


def validate_model(provider_id: str, model: str) -> str:
    spec = provider_spec(provider_id)
    clean = str(model or "").strip()
    if clean not in spec.models:
        raise ContractError(
            f"{spec.label} 模型不在初始白名单内。",
            code="model_not_allowed",
        )
    return clean


def provider_auth_headers(provider_id: str, api_key: str) -> dict[str, str]:
    spec = provider_spec(provider_id)
    key = str(api_key or "").strip()
    if not key:
        raise ContractError("用户自带模型缺少 API Key。", code="key_missing")
    if "\r" in key or "\n" in key:
        raise ContractError("API Key 含非法字符。", code="key_invalid")
    if spec.auth_style == "bearer":
        return {"Authorization": f"Bearer {key}"}
    if spec.auth_style == "x-api-key":
        return {
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
        }
    if spec.auth_style == "x-goog-api-key":
        return {"x-goog-api-key": key}
    raise ContractError("供应商鉴权合同无效。", code="provider_auth_invalid")


def extract_bearer_key(authorization: str | None) -> str:
    value = str(authorization or "").strip()
    if not value:
        return ""
    scheme, separator, key = value.partition(" ")
    if separator != " " or scheme.lower() != "bearer" or not key.strip():
        raise ContractError(
            "Authorization 必须使用 Bearer 临时密钥。",
            code="authorization_invalid",
        )
    if "\r" in key or "\n" in key:
        raise ContractError("API Key 含非法字符。", code="key_invalid")
    return key.strip()


def public_policy() -> dict[str, Any]:
    return {
        "ok": True,
        "channels": [
            {
                "id": "local",
                "label": "本地证据引擎",
                "requires_key": False,
                "product_price": 0,
            },
            {
                "id": "byok",
                "label": "用户自带模型",
                "requires_key": True,
                "product_price": 0,
            },
        ],
        "providers": [
            {
                "id": spec.provider_id,
                "label": spec.label,
                "models": list(spec.models),
                "requires_key": True,
            }
            for spec in PROVIDERS.values()
        ],
        "limits": {
            "local": {
                "turns_per_session": LOCAL_TURNS_PER_SESSION,
                "turns_per_report_day": LOCAL_TURNS_PER_REPORT_DAY,
                "global_turns_per_day": LOCAL_GLOBAL_TURNS_PER_DAY,
            },
            "byok": {
                "turns_per_session": BYOK_TURNS_PER_SESSION,
                "concurrent_per_client": BYOK_CONCURRENT_PER_CLIENT,
                "requests_per_minute": BYOK_REQUESTS_PER_MINUTE,
                "global_requests_per_day": BYOK_GLOBAL_REQUESTS_PER_DAY,
            },
        },
        "openai_compatible": {
            "enabled": False,
            "reason": DISABLED_PROVIDERS["openai_compatible"],
        },
    }


def validate_ask_envelope(
    payload: dict[str, Any],
    session: dict[str, Any],
) -> tuple[str, str, str, str, str, bool]:
    session_id = str(payload.get("session_id") or "").strip()
    question = str(payload.get("question") or "").strip()
    channel = str(payload.get("channel") or "").strip()
    provider_id = str(payload.get("provider_id") or "").strip()
    model = str(payload.get("model") or "").strip()
    regenerate = payload.get("regenerate", False)

    if not session_id:
        raise SessionNotFound("缺少会话编号。")
    if not question:
        raise ContractError("问题不能为空。", code="question_empty")
    if len(question) > MAX_QUESTION_CHARACTERS:
        raise ContractError("问题过长，请控制在 500 字以内。", code="question_too_long")
    if channel not in {"local", "byok"}:
        raise ContractError("channel 只能是 local 或 byok。", code="channel_invalid")
    if channel != session.get("channel"):
        raise ContractError("单次请求不得切换会话通道。", code="channel_mismatch")
    if not isinstance(regenerate, bool):
        raise ContractError("regenerate 必须是布尔值。", code="regenerate_invalid")

    if channel == "local":
        if provider_id or model:
            raise ContractError(
                "本地通道不得携带 provider_id 或 model。",
                code="local_provider_forbidden",
            )
    else:
        if provider_id != session.get("provider_id"):
            raise ContractError(
                "BYOK 请求的 provider_id 必须与创建会话一致。",
                code="provider_mismatch",
            )
        model = validate_model(provider_id, model)
        if model != session.get("model"):
            raise ContractError(
                "BYOK 请求的 model 必须与创建会话一致。",
                code="model_mismatch",
            )

    return session_id, question, channel, provider_id, model, regenerate


def error_payload(exc: BaseException) -> dict[str, Any]:
    if isinstance(exc, G803Error):
        return {
            "ok": False,
            "error": str(exc),
            "code": exc.code,
        }
    return {
        "ok": False,
        "error": "服务暂时不可用。",
        "code": "internal_error",
    }
