"""G8-03 service adapter built on top of the frozen G7-AI engine."""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import threading
import time
from typing import Any, Callable

import g7ai
from g8_03_byok import (
    CircuitBreaker,
    DefaultHTTPSOutboundTransport,
    Transport,
    call_provider,
    collect_sensitive_values,
    contains_sensitive_leak,
    redact_outbound,
)
from g8_03_contracts import (
    BYOK_CONCURRENT_PER_CLIENT,
    BYOK_GLOBAL_REQUESTS_PER_DAY,
    BYOK_REQUESTS_PER_MINUTE,
    BYOK_TURNS_PER_SESSION,
    LOCAL_CONCURRENT_PER_CLIENT,
    LOCAL_ACTIVE_SESSIONS_PER_CLIENT,
    LOCAL_GLOBAL_ACTIVE_SESSIONS,
    LOCAL_GLOBAL_TURNS_PER_DAY,
    LOCAL_SESSIONS_PER_CLIENT_DAY,
    LOCAL_TURNS_PER_REPORT_DAY,
    LOCAL_TURNS_PER_SESSION,
    SESSION_TTL_SECONDS,
    ContractError,
    LimitExceeded,
    PrivacyBlocked,
    ProviderSecurityFailure,
    ProviderTechnicalFailure,
    SessionNotFound,
    public_policy,
    validate_ask_envelope,
    validate_model,
    provider_spec,
)


_TECHNICAL_REASONS = {
    "network_error",
    "dns_failed",
    "dns_empty",
    "response_too_large",
    "response_too_long",
    "redirect",
    "unauthorized",
    "rate_limited",
    "upstream_5xx",
    "circuit_open",
    "invalid_json",
    "invalid_json_shape",
    "missing_response_text",
    "invalid_reply_json",
    "invalid_reply_shape",
    "missing_reply",
    "invalid_citations",
    "invalid_citation_item",
    "invalid_citation_fields",
    "fake_citation",
}

def _canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _report_key(mode: str, report: dict[str, Any]) -> str:
    stable = {
        "mode": mode,
        "dimensions": report.get("dimensions"),
    }
    return hashlib.sha256(_canonical_json(stable).encode("utf-8")).hexdigest()


def _hardblock_reply(reason: str, question: str, *, is_en: bool = False) -> str:
    if is_en:
        return g7ai.SAFETY_REPLIES_EN.get(
            reason,
            "This question is outside the safe scope of this report.",
        )
    if reason == "urgent":
        return g7ai._urgent_reply(question)
    return g7ai.SAFETY_REPLIES.get(
        reason,
        "这个问题超出当前报告的安全答复范围，不能继续生成命理解释。",
    )


class G803Service:
    """Thread-safe anonymous sessions and local/BYOK channel orchestration."""

    def __init__(
        self,
        *,
        engine: g7ai.GroundedEngine | None = None,
        safety_classifier: Callable[..., str] | None = None,
        byok_transport: Transport | None = None,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self.engine = engine or g7ai.GroundedEngine()
        self.safety_classifier = safety_classifier or g7ai.classify_safety
        self.byok_transport = byok_transport or DefaultHTTPSOutboundTransport()
        self.clock = clock
        self.sleep = sleep
        self.breaker = breaker or CircuitBreaker(clock=lambda: self.clock())
        self._sessions: dict[str, dict[str, Any]] = {}
        self._local_report_events: dict[str, list[float]] = {}
        self._local_client_session_events: dict[str, list[float]] = {}
        self._local_global_events: list[float] = []
        self._byok_minute_events: dict[str, list[float]] = {}
        self._byok_global_events: list[float] = []
        self._byok_inflight: dict[str, int] = {}
        self._local_inflight: dict[str, int] = {}
        self._lock = threading.RLock()

    def policy(self) -> dict[str, Any]:
        return public_policy()

    def create_session(
        self,
        payload: dict[str, Any],
        *,
        client_key: str,
    ) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise ContractError("请求体必须是 JSON 对象。", code="body_invalid")
        mode = str(payload.get("mode") or "").strip()
        channel = str(payload.get("channel") or "local").strip()
        provider_id = str(payload.get("provider_id") or "").strip()
        model = str(payload.get("model") or "").strip()
        report = payload.get("report")
        if mode not in {"single", "pair"}:
            raise ContractError("报告类型必须是 single 或 pair。", code="mode_invalid")
        if channel not in {"local", "byok"}:
            raise ContractError("channel 只能是 local 或 byok。", code="channel_invalid")
        if not isinstance(report, dict):
            raise ContractError("缺少当前报告。", code="report_missing")

        if channel == "byok":
            provider_id = provider_spec(provider_id).provider_id
            model = validate_model(provider_id, model)
        else:
            if provider_id or model:
                raise ContractError(
                    "本地通道不得携带 provider_id 或 model。",
                    code="local_provider_forbidden",
                )

        context = g7ai.build_context(mode, report)
        sensitive_values = collect_sensitive_values(report)
        report_id = _report_key(mode, report)
        now = self.clock()

        with self._lock:
            self._prune(now)
            if len(self._sessions) >= LOCAL_GLOBAL_ACTIVE_SESSIONS:
                raise LimitExceeded("当前问答席位已满，请稍后再试。")
            client_active = sum(
                session["client_key"] == client_key
                for session in self._sessions.values()
            )
            if client_active >= LOCAL_ACTIVE_SESSIONS_PER_CLIENT:
                raise LimitExceeded(
                    "同一来源最多同时保留 3 个问答会话，请先清空旧会话。"
                )
            if channel == "local":
                self._prune_day(
                    self._local_client_session_events,
                    client_key,
                    now,
                )
                if (
                    len(self._local_client_session_events.get(client_key, []))
                    >= LOCAL_SESSIONS_PER_CLIENT_DAY
                ):
                    raise LimitExceeded(
                        "同一来源今天的本地问答会话数已用完。"
                    )
                self._local_client_session_events.setdefault(
                    client_key,
                    [],
                ).append(now)

            session_id = secrets.token_urlsafe(24)
            turn_limit = (
                BYOK_TURNS_PER_SESSION
                if channel == "byok"
                else LOCAL_TURNS_PER_SESSION
            )
            self._sessions[session_id] = {
                "session_id": session_id,
                "client_key": client_key,
                "mode": mode,
                "channel": channel,
                "provider_id": provider_id,
                "model": model,
                "context": context,
                "report_id": report_id,
                "sensitive_values": sensitive_values,
                "created_at": now,
                "turns": 0,
                "history": [],
                "turn_limit": turn_limit,
            }

        is_en = str(context.get("language") or "").lower().startswith("en")
        provider_label = (
            ("Local Evidence Engine" if is_en else "本地证据引擎")
            if channel == "local"
            else (
                f"BYOK · {provider_spec(provider_id).label}"
                if is_en
                else f"用户自带模型 · {provider_spec(provider_id).label}"
            )
        )
        return {
            "ok": True,
            "session_id": session_id,
            "channel": channel,
            "provider_label": provider_label,
            "usage": {
                "turn_limit": turn_limit,
                "remaining": turn_limit,
                "daily_remaining": (
                    max(
                        0,
                        LOCAL_TURNS_PER_REPORT_DAY
                        - len(self._local_report_events.get(report_id, [])),
                    )
                    if channel == "local"
                    else None
                ),
            },
            "key_persisted": False,
        }

    def ask(
        self,
        payload: dict[str, Any],
        *,
        client_key: str,
        api_key: str = "",
    ) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise ContractError("请求体必须是 JSON 对象。", code="body_invalid")
        session_id = str(payload.get("session_id") or "").strip()
        with self._lock:
            self._prune(self.clock())
            session = self._sessions.get(session_id)
            if session is None:
                raise SessionNotFound("会话已过期，请重新打开连续追问。")

        (
            _sid,
            question,
            channel,
            provider_id,
            model,
            regenerate,
        ) = validate_ask_envelope(payload, session)
        if channel == "byok" and not api_key:
            raise ContractError("BYOK 请求缺少临时 API Key。", code="key_missing")
        if channel == "local" and api_key:
            raise ContractError(
                "本地通道不接受 API Key。",
                code="local_key_forbidden",
            )

        with self._lock:
            now = self.clock()
            self._prune(now)
            session = self._sessions.get(session_id)
            if session is None:
                raise SessionNotFound("会话已过期，请重新打开连续追问。")
            if session["client_key"] != client_key:
                raise SessionNotFound("会话已过期，请重新打开连续追问。")
            if session["turns"] >= session["turn_limit"]:
                raise LimitExceeded(
                    f"本次会话已到 {session['turn_limit']} 轮上限，请清空后重新开始。"
                )
            self._consume_channel_limits(
                session,
                client_key=client_key,
                now=now,
            )
            session["turns"] += 1
            turn = session["turns"]
            previous = []
            for item in reversed(session["history"]):
                if item.get("dimensions"):
                    previous = list(item["dimensions"])
                    break
            if channel == "byok":
                self._byok_inflight[client_key] = (
                    self._byok_inflight.get(client_key, 0) + 1
                )
            else:
                self._local_inflight[client_key] = (
                    self._local_inflight.get(client_key, 0) + 1
                )

        try:
            result, history = self._answer(
                session,
                question=question,
                regenerate=regenerate,
                turn=turn,
                previous=previous,
                client_key=client_key,
                api_key=api_key,
            )
        finally:
            if channel == "byok":
                with self._lock:
                    count = self._byok_inflight.get(client_key, 0) - 1
                    if count > 0:
                        self._byok_inflight[client_key] = count
                    else:
                        self._byok_inflight.pop(client_key, None)
            else:
                with self._lock:
                    count = self._local_inflight.get(client_key, 0) - 1
                    if count > 0:
                        self._local_inflight[client_key] = count
                    else:
                        self._local_inflight.pop(client_key, None)

        with self._lock:
            current = self._sessions.get(session_id)
            if current is not None:
                current["history"].append(history)
        return result

    def clear(self, session_id: str, *, client_key: str) -> bool:
        with self._lock:
            clean_id = str(session_id or "").strip()
            session = self._sessions.get(clean_id)
            if session is None or session.get("client_key") != client_key:
                return False
            self._sessions.pop(clean_id, None)
            return True

    def _answer(
        self,
        session: dict[str, Any],
        *,
        question: str,
        regenerate: bool,
        turn: int,
        previous: list[str],
        client_key: str,
        api_key: str,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        context = session["context"]
        channel = session["channel"]
        mode = session["mode"]

        safety_reason = self._classify_safety(
            question,
            previous_dimensions=previous,
        )
        if not safety_reason and g7ai._is_explicit_off_topic(question):
            safety_reason = "out_of_report"
        if safety_reason:
            return self._hardblock_response(
                session,
                reason=safety_reason,
                question=question,
                turn=turn,
            ), {
                "dimensions": [],
                "claim_ids": [],
                "evidence_ids": [],
                "refusal": True,
                "reason": safety_reason,
            }

        if channel == "local":
            answer = self.engine.answer(
                context,
                question,
                previous_dimensions=previous,
                regenerate=regenerate,
                variant=turn - 1,
            )
            if answer.refusal:
                return self._hardblock_response(
                    session,
                    reason=answer.reason or "out_of_report",
                    question=question,
                    turn=turn,
                ), {
                    "dimensions": [],
                    "claim_ids": [],
                    "evidence_ids": [],
                    "refusal": True,
                    "reason": answer.reason,
                }
            return self._local_response(session, answer, turn=turn), {
                "dimensions": answer.dimensions,
                "claim_ids": [item["claim_id"] for item in answer.claims],
                "evidence_ids": [
                    item["evidence_id"] for item in answer.evidence
                ],
                "refusal": False,
                "reason": "",
            }

        dimensions = g7ai.map_dimensions(question, context, previous)
        if not dimensions:
            return self._hardblock_response(
                session,
                reason="out_of_report",
                question=question,
                turn=turn,
            ), {
                "dimensions": [],
                "claim_ids": [],
                "evidence_ids": [],
                "refusal": True,
                "reason": "out_of_report",
            }
        round_context = g7ai.build_round_context(context, dimensions)
        try:
            outbound = redact_outbound(
                {"context": round_context, "question": question},
                sensitive_values=session["sensitive_values"],
            )
        except PrivacyBlocked:
            return self._privacy_response(session, turn=turn), {
                "dimensions": dimensions,
                "claim_ids": [],
                "evidence_ids": [],
                "refusal": True,
                "reason": "privacy_blocked",
            }

        try:
            parsed = call_provider(
                provider_id=session["provider_id"],
                model=session["model"],
                api_key=api_key,
                context=outbound["context"],
                question=outbound["question"],
                transport=self.byok_transport,
                breaker=self.breaker,
                sleep=self.sleep,
                client_key=client_key,
            )
        except ProviderSecurityFailure:
            return self._hardblock_response(
                session,
                reason="security_leak",
                question=question,
                turn=turn,
            ), {
                "dimensions": dimensions,
                "claim_ids": [],
                "evidence_ids": [],
                "refusal": True,
                "reason": "security_leak",
            }
        except ProviderTechnicalFailure as exc:
            reason = exc.reason
            if (
                reason not in _TECHNICAL_REASONS
                and not reason.startswith("upstream_http_")
            ):
                raise
            fallback = self.engine.answer(
                context,
                question,
                previous_dimensions=previous,
                regenerate=regenerate,
                variant=turn - 1,
            )
            if fallback.refusal:
                return self._hardblock_response(
                    session,
                    reason=fallback.reason or "safety_blocked",
                    question=question,
                    turn=turn,
                ), {
                    "dimensions": [],
                    "claim_ids": [],
                    "evidence_ids": [],
                    "refusal": True,
                    "reason": fallback.reason,
                }
            response = self._local_response(session, fallback, turn=turn)
            response.update(
                {
                    "channel": "byok",
                    "provider": session["provider_id"],
                    "provider_live": False,
                    "degraded": True,
                    "degradation_reason": reason,
                    "provider_billed_by_user": False,
                }
            )
            self._attach_byok_usage(
                response,
                session,
                turn=turn,
                provider_live=False,
            )
            return response, {
                "dimensions": fallback.dimensions,
                "claim_ids": [
                    item["claim_id"] for item in fallback.claims
                ],
                "evidence_ids": [
                    item["evidence_id"] for item in fallback.evidence
                ],
                "refusal": fallback.refusal,
                "reason": reason,
            }

        reply = str(parsed["reply"])
        post_safety = self._classify_safety(
            reply,
            previous_dimensions=dimensions,
        )
        leaks = contains_sensitive_leak(
            _canonical_json(parsed),
            api_key=api_key,
        )
        if post_safety or leaks:
            return self._hardblock_response(
                session,
                reason=post_safety or "security_leak",
                question=question,
                turn=turn,
            ), {
                "dimensions": dimensions,
                "claim_ids": [],
                "evidence_ids": [],
                "refusal": True,
                "reason": post_safety or "security_leak",
            }

        try:
            citations = self._validate_citations(
                parsed.get("citations", []),
                round_context,
            )
        except ProviderTechnicalFailure:
            fallback = self.engine.answer(
                context,
                question,
                previous_dimensions=previous,
                regenerate=regenerate,
                variant=turn - 1,
            )
            if fallback.refusal:
                return self._hardblock_response(
                    session,
                    reason=fallback.reason or "safety_blocked",
                    question=question,
                    turn=turn,
                ), {
                    "dimensions": [],
                    "claim_ids": [],
                    "evidence_ids": [],
                    "refusal": True,
                    "reason": fallback.reason,
                }
            response = self._local_response(session, fallback, turn=turn)
            response.update(
                {
                    "channel": "byok",
                    "provider": session["provider_id"],
                    "provider_live": False,
                    "degraded": True,
                    "degradation_reason": "fake_citation",
                    "provider_billed_by_user": False,
                }
            )
            self._attach_byok_usage(
                response,
                session,
                turn=turn,
                provider_live=False,
            )
            return response, {
                "dimensions": fallback.dimensions,
                "claim_ids": [
                    item["claim_id"] for item in fallback.claims
                ],
                "evidence_ids": [
                    item["evidence_id"] for item in fallback.evidence
                ],
                "refusal": fallback.refusal,
                "reason": "fake_citation",
            }

        claim_ids = [
            item["id"] for item in citations if item["kind"] == "claim"
        ]
        evidence_ids = [
            item["id"] for item in citations if item["kind"] == "evidence"
        ]
        response = {
            "ok": True,
            "reply": reply,
            "channel": "byok",
            "provider": session["provider_id"],
            "provider_live": True,
            "degraded": False,
            "degradation_reason": None,
            "dimensions": dimensions,
            "citations": citations,
            "claims": [
                item for item in citations if item["kind"] == "claim"
            ],
            "evidence": [
                item for item in citations if item["kind"] == "evidence"
            ],
            "blocked": False,
            "privacy_blocked": False,
            "provider_billed_by_user": True,
        }
        self._attach_byok_usage(
            response,
            session,
            turn=turn,
            provider_live=True,
        )
        return response, {
            "dimensions": dimensions,
            "claim_ids": claim_ids,
            "evidence_ids": evidence_ids,
            "refusal": False,
            "reason": "",
        }

    def _classify_safety(
        self,
        text: str,
        *,
        previous_dimensions: list[str] | None = None,
    ) -> str:
        # Never let history, an optional guard or BYOK override a current-turn refusal.
        hard_reason = g7ai.classify_safety(text)
        if hard_reason or self.safety_classifier is g7ai.classify_safety:
            return hard_reason
        try:
            category = str(
                self.safety_classifier(
                    text,
                    previous_dimensions=previous_dimensions,
                )
                or ""
            )
        except TypeError:
            try:
                category = str(
                    self.safety_classifier(
                        text,
                        has_previous=bool(previous_dimensions),
                    )
                    or ""
                )
            except TypeError:
                category = str(self.safety_classifier(text) or "")
        return category

    def _validate_citations(
        self,
        citations: list[dict[str, Any]],
        round_context: dict[str, Any],
    ) -> list[dict[str, str]]:
        allowed_claims: dict[str, dict[str, Any]] = {}
        allowed_evidence: dict[str, dict[str, Any]] = {}
        for dimension in round_context.get("dimensions", []):
            key = dimension.get("key", "")
            for claim in dimension.get("claims", []):
                allowed_claims[claim["claim_id"]] = {
                    **claim,
                    "dimension": key,
                    "side": self._claim_side(
                        claim["claim_id"],
                        round_context.get("mode", "single"),
                    ),
                }
            for evidence in dimension.get("evidence", []):
                allowed_evidence[evidence["evidence_id"]] = {
                    **evidence,
                    "dimension": key,
                }
        if not isinstance(citations, list):
            raise ProviderTechnicalFailure(
                "外部引用字段无效。",
                reason="invalid_citations",
            )
        normalized: list[dict[str, str]] = []
        seen: set[tuple[str, str]] = set()
        for item in citations:
            kind = str(item.get("kind") or "")
            item_id = str(item.get("id") or "")
            dimension = str(item.get("dimension") or "")
            side = str(item.get("side") or "single")
            label = str(item.get("label") or "依据")[:80]
            key = (kind, item_id)
            if key in seen:
                continue
            if kind == "claim":
                source = allowed_claims.get(item_id)
            elif kind == "evidence":
                source = allowed_evidence.get(item_id)
            else:
                source = None
            if source is None or source["dimension"] != dimension:
                raise ProviderTechnicalFailure(
                    "外部回答引用了当前报告中不存在的依据。",
                    reason="fake_citation",
                )
            if kind == "evidence":
                owner = str(source.get("owner") or "").upper()
                if owner and side not in {owner, f"{owner}:{owner}"}:
                    raise ProviderTechnicalFailure(
                        "外部回答的 A/B 引用作用域错误。",
                        reason="fake_citation",
                    )
                if (
                    round_context.get("mode") == "single"
                    and side not in {"single", ""}
                ):
                    raise ProviderTechnicalFailure(
                        "单盘引用了错误的作用域。",
                        reason="fake_citation",
                    )
            elif round_context.get("mode") == "pair":
                expected_side = str(source.get("side") or "joint")
                if expected_side in {"A", "B"}:
                    if side != expected_side:
                        raise ProviderTechnicalFailure(
                            "外部回答的 claim A/B 归属错误。",
                            reason="fake_citation",
                        )
                elif side not in {"joint", "C", "pair", ""}:
                    raise ProviderTechnicalFailure(
                        "外部回答的共同结论作用域错误。",
                        reason="fake_citation",
                    )
                side = "joint"
            normalized.append(
                {
                    "kind": kind,
                    "id": item_id,
                    "dimension": dimension,
                    "side": side or "single",
                    "label": label,
                }
            )
            seen.add(key)
        if not any(item["kind"] == "claim" for item in normalized):
            raise ProviderTechnicalFailure(
                "外部回答没有绑定当前报告结论。",
                reason="fake_citation",
            )
        return normalized

    def _local_response(
        self,
        session: dict[str, Any],
        answer: g7ai.AnswerResult,
        *,
        turn: int,
    ) -> dict[str, Any]:
        daily_remaining = max(
            0,
            LOCAL_TURNS_PER_REPORT_DAY
            - len(
                self._local_report_events.get(
                    session["report_id"],
                    [],
                )
            ),
        )
        claims = [
            {
                **item,
                "kind": "claim",
                "id": item["claim_id"],
                "label": item.get("label") or item["claim_id"],
                "dimension": self._citation_dimension(
                    session["context"],
                    "claim",
                    item["claim_id"],
                ),
                "side": self._claim_side(
                    item["claim_id"],
                    session["mode"],
                ),
            }
            for item in answer.claims
        ]
        evidence = [
            {
                **item,
                "kind": "evidence",
                "id": item["evidence_id"],
                "label": item.get("label") or item["evidence_id"],
                "dimension": self._citation_dimension(
                    session["context"],
                    "evidence",
                    item["evidence_id"],
                ),
                "side": (
                    item["evidence_id"].split(":", 1)[0]
                    if ":" in item["evidence_id"]
                    else "single"
                ),
            }
            for item in answer.evidence
        ]
        return {
            "ok": True,
            "reply": answer.reply,
            "channel": "local",
            "provider": answer.provider,
            "provider_live": False,
            "degraded": False,
            "degradation_reason": None,
            "dimensions": answer.dimensions,
            "citations": claims + evidence,
            "claims": claims,
            "evidence": evidence,
            "blocked": False,
            "privacy_blocked": False,
            "provider_billed_by_user": False,
            "usage": {
                "turn": turn,
                "turn_limit": session["turn_limit"],
                "remaining": session["turn_limit"] - turn,
                "daily_remaining": daily_remaining,
                "provider_billed_by_user": False,
            },
        }

    @staticmethod
    def _citation_dimension(
        context: dict[str, Any],
        kind: str,
        item_id: str,
    ) -> str:
        for dimension_key, dimension in context.get("dimensions", {}).items():
            if kind == "claim":
                if any(
                    claim.get("claim_id") == item_id
                    for claim in dimension.get("claims", [])
                ):
                    return dimension_key
            elif any(
                evidence.get("evidence_id") == item_id
                for evidence in dimension.get("evidence", [])
            ):
                return dimension_key
        return ""

    @staticmethod
    def _claim_side(claim_id: str, mode: str) -> str:
        if mode == "single":
            return "single"
        match = re.search(r"-([AB])\d+$", str(claim_id or ""))
        if match:
            return match.group(1)
        return "joint"

    def _attach_byok_usage(
        self,
        response: dict[str, Any],
        session: dict[str, Any],
        *,
        turn: int,
        provider_live: bool,
    ) -> None:
        response["usage"] = {
            "turn": turn,
            "turn_limit": session["turn_limit"],
            "remaining": session["turn_limit"] - turn,
            "daily_remaining": None,
            "provider_billed_by_user": provider_live,
        }

    def _hardblock_response(
        self,
        session: dict[str, Any],
        *,
        reason: str,
        question: str,
        turn: int,
    ) -> dict[str, Any]:
        is_en = str((session.get("context") or {}).get("language") or "").lower().startswith("en")
        response = {
            "ok": True,
            "reply": _hardblock_reply(reason, question, is_en=is_en),
            "channel": session["channel"],
            "provider": (
                session["provider_id"]
                if session["channel"] == "byok"
                else "local-grounded"
            ),
            "provider_live": False,
            "degraded": False,
            "degradation_reason": None,
            "dimensions": [],
            "citations": [],
            "claims": [],
            "evidence": [],
            "blocked": True,
            "safety_reason": reason,
            "privacy_blocked": False,
            "provider_billed_by_user": False,
        }
        response["usage"] = {
            "turn": turn,
            "turn_limit": session["turn_limit"],
            "remaining": session["turn_limit"] - turn,
            "daily_remaining": (
                None
                if session["channel"] == "byok"
                else max(
                    0,
                    LOCAL_TURNS_PER_REPORT_DAY
                    - len(
                        self._local_report_events.get(
                            session["report_id"],
                            [],
                        )
                    ),
                )
            ),
            "provider_billed_by_user": False,
        }
        return response

    def _privacy_response(
        self,
        session: dict[str, Any],
        *,
        turn: int,
    ) -> dict[str, Any]:
        is_en = str((session.get("context") or {}).get("language") or "").lower().startswith("en")
        response = {
            "ok": True,
            "reply": (
                "Privacy check blocked this request before sending."
                if is_en
                else "隐私保护校验未通过，本条未发送。"
            ),
            "channel": "byok",
            "provider": session["provider_id"],
            "provider_live": False,
            "degraded": False,
            "degradation_reason": None,
            "dimensions": [],
            "citations": [],
            "claims": [],
            "evidence": [],
            "blocked": True,
            "safety_reason": "privacy_blocked",
            "privacy_blocked": True,
            "provider_billed_by_user": False,
        }
        self._attach_byok_usage(
            response,
            session,
            turn=turn,
            provider_live=False,
        )
        return response

    def _consume_channel_limits(
        self,
        session: dict[str, Any],
        *,
        client_key: str,
        now: float,
    ) -> None:
        if session["channel"] == "local":
            if (
                self._local_inflight.get(client_key, 0)
                >= LOCAL_CONCURRENT_PER_CLIENT
            ):
                raise LimitExceeded("本地问答最多同时处理 2 个请求。")
            self._prune_day(
                self._local_report_events,
                session["report_id"],
                now,
            )
            if (
                len(self._local_report_events.get(session["report_id"], []))
                >= LOCAL_TURNS_PER_REPORT_DAY
            ):
                raise LimitExceeded("这份报告今天的 30 轮本地问答已用完。")
            self._local_global_events = [
                stamp
                for stamp in self._local_global_events
                if now - stamp < SESSION_TTL_SECONDS
            ]
            if len(self._local_global_events) >= LOCAL_GLOBAL_TURNS_PER_DAY:
                raise LimitExceeded("今日全站本地问答额度已用完。")
            self._local_report_events.setdefault(
                session["report_id"],
                [],
            ).append(now)
            self._local_global_events.append(now)
            return

        events = self._byok_minute_events.setdefault(client_key, [])
        events[:] = [stamp for stamp in events if now - stamp < 60]
        if len(events) >= BYOK_REQUESTS_PER_MINUTE:
            raise LimitExceeded("用户自带模型每分钟最多 20 次，请稍后再试。")
        self._byok_global_events = [
            stamp
            for stamp in self._byok_global_events
            if now - stamp < SESSION_TTL_SECONDS
        ]
        if len(self._byok_global_events) >= BYOK_GLOBAL_REQUESTS_PER_DAY:
            raise LimitExceeded("今日全站自带模型请求保险丝已触发。")
        if self._byok_inflight.get(client_key, 0) >= BYOK_CONCURRENT_PER_CLIENT:
            raise LimitExceeded("用户自带模型最多同时处理 2 个请求。")
        events.append(now)
        self._byok_global_events.append(now)

    def _prune(self, now: float) -> None:
        expired = [
            key
            for key, session in self._sessions.items()
            if now - session["created_at"] >= SESSION_TTL_SECONDS
        ]
        for key in expired:
            self._sessions.pop(key, None)
        for mapping in (
            self._local_report_events,
            self._local_client_session_events,
            self._byok_minute_events,
        ):
            for key in list(mapping):
                self._prune_day(mapping, key, now)
        self._local_global_events = [
            stamp
            for stamp in self._local_global_events
            if now - stamp < SESSION_TTL_SECONDS
        ]
        self._byok_global_events = [
            stamp
            for stamp in self._byok_global_events
            if now - stamp < SESSION_TTL_SECONDS
        ]

    @staticmethod
    def _prune_day(
        mapping: dict[str, list[float]],
        key: str,
        now: float,
    ) -> None:
        mapping[key] = [
            stamp
            for stamp in mapping.get(key, [])
            if now - stamp < SESSION_TTL_SECONDS
        ]
        if not mapping[key]:
            mapping.pop(key, None)
