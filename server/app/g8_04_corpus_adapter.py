"""Read-only, fail-closed adapter for the frozen G8-04 corpus."""

from __future__ import annotations

import hashlib
import json
import os
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any


DEFAULT_MANIFEST = (
    Path(__file__).resolve().parents[3] / "zhiming-data" / "g8-04-corpus-v2"
    / "manifests" / "corpus-v2-manifest.json"
)
EXPECTED_VERSION = "g8-04-corpus-v2-final"
DIMENSIONS = frozenset(
    {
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
    }
)
ALLOWED_CITATION_DIMENSIONS = DIMENSIONS | {"cross_dimension"}
QUERY_DIMENSIONS = DIMENSIONS | {"cross_dimension"}
MAX_LIMIT = 50


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def _disabled(reason: str) -> dict[str, Any]:
    return {
        "enabled": False,
        "available": False,
        "reason": reason,
        "citations": [],
    }


def _configured_path(manifest_path: str | Path | None) -> tuple[Path, str | None]:
    configured = Path(
        os.environ.get("G8_04_CORPUS_MANIFEST")
        or DEFAULT_MANIFEST
    ).expanduser()
    requested = configured if manifest_path is None else Path(manifest_path)
    requested = requested.expanduser().resolve()
    configured = configured.expanduser().resolve()
    if requested != configured:
        if os.environ.get("G8_04_ALLOW_MANIFEST_OVERRIDE") != "1":
            return requested, "manifest_override_denied"
    return requested, None


@lru_cache(maxsize=8)
def _load_cached(
    manifest_name: str,
    manifest_mtime_ns: int,
    manifest_size: int,
) -> dict[str, Any]:
    del manifest_mtime_ns, manifest_size
    manifest_path = Path(manifest_name)
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return _disabled("manifest_unreadable")
    if not isinstance(manifest, dict) or manifest.get("version") != EXPECTED_VERSION:
        return _disabled("manifest_version_mismatch")

    root = manifest_path.parent.parent.resolve()

    def checked_path(field: str, hash_field: str) -> Path | dict[str, Any]:
        raw_path = manifest.get(field)
        expected_hash = str(manifest.get(hash_field) or "").upper()
        if not raw_path or not expected_hash:
            return _disabled(f"{field}_missing")
        if (not isinstance(raw_path, str) or "\\" in raw_path or ":" in raw_path
                or raw_path.startswith("/") or ".." in raw_path.split("/")):
            return _disabled(f"{field}_invalid")
        try:
            path = (root / raw_path).resolve()
            if not path.is_relative_to(root) or not path.is_file() or _sha256(path) != expected_hash:
                return _disabled(f"{field}_hash_mismatch")
        except (ValueError, OSError, RuntimeError):
            return _disabled(f"{field}_unreadable")
        return path

    segments_path = checked_path("segments_path", "segments_sha256")
    if isinstance(segments_path, dict):
        return segments_path
    citations_path = checked_path("citations_path", "citations_sha256")
    if isinstance(citations_path, dict):
        return citations_path
    attribution_path = checked_path("attribution_manifest", "attribution_sha256")
    if isinstance(attribution_path, dict):
        return attribution_path

    try:
        texts = {}
        normalized = set()
        with segments_path.open(encoding="utf-8") as source:
            for line in source:
                row = json.loads(line)
                if row["segment_id"] in texts or row["text_normalized"] in normalized:
                    return _disabled("segment_duplicate")
                texts[row["segment_id"]] = row["text_raw"]
                normalized.add(row["text_normalized"])
    except (OSError, ValueError, KeyError, TypeError):
        return _disabled("segments_unreadable")
    if not texts or len(texts) != manifest.get("segments_count") or (
        len(texts) != manifest.get("total_conservative_count")
    ):
        return _disabled("segment_count_mismatch")
    try:
        citations = [
            json.loads(line)
            for line in citations_path.read_text(encoding="utf-8").splitlines()
            if line
        ]
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return _disabled("citations_unreadable")
    if (not isinstance(manifest.get("stock_matches"), int)
            or manifest.get("stock_credit_counted") != 0
            or any(not isinstance(row, dict) or not isinstance(row.get("segment_id"), str)
                   or not isinstance(row.get("citation_id"), str) for row in citations)):
        return _disabled("invalid_corpus_metadata")
    if len(citations) != 405 or len(citations) != manifest.get("citations_count"):
        return _disabled("citation_count_mismatch")
    if (len({item.get("segment_id") for item in citations}) != len(citations)
            or any(not item.get("quote") or item["quote"] != texts.get(item.get("segment_id"))
                   or item.get("reading") != item["quote"] for item in citations)):
        return _disabled("citation_source_mismatch")
    if any(
        not isinstance(item.get("report_dimension"), str)
        or item["report_dimension"] not in ALLOWED_CITATION_DIMENSIONS
        for item in citations
    ):
        return _disabled("citation_dimension_invalid")
    if len({item.get("citation_id") for item in citations}) != len(citations):
        return _disabled("citation_id_duplicate")

    return {
        "enabled": True,
        "available": True,
        "reason": "",
        "version": EXPECTED_VERSION,
        "manifest_sha256": _sha256(manifest_path),
        "segments_count": len(texts),
        "stock_matches": manifest["stock_matches"],
        "stock_credit_counted": 0,
        "total_conservative_count": int(
            manifest.get("total_conservative_count") or 0
        ),
        "citations_count": len(citations),
        "citations": citations,
    }


def clear_cache() -> None:
    _load_cached.cache_clear()


def load_g804_evidence_index(
    manifest_path: str | Path | None = None,
) -> dict[str, Any]:
    """Load and verify the corpus without surfacing local paths."""

    if os.environ.get("G8_04_CORPUS_ENABLED", "1").strip().lower() in {
        "0",
        "false",
        "no",
        "off",
    }:
        return _disabled("disabled_by_environment")
    path, error = _configured_path(manifest_path)
    if error:
        return _disabled(error)
    try:
        stat = path.stat()
    except OSError:
        return _disabled("manifest_missing")
    return _load_cached(str(path.resolve()), stat.st_mtime_ns, stat.st_size)


def _public_card(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "evidence_id": item.get("citation_id"),
        "rule_id": item.get("citation_id"),
        "segment_id": item.get("segment_id"),
        "claim": item.get("claim"),
        "condition": item.get("condition"),
        "source": item.get("source"),
        "source_work": item.get("source_work"),
        "source_section": item.get("source_section"),
        "source_locator": item.get("source_locator"),
        "source_path": item.get("source_path"),
        "quote": item.get("quote"),
        "logic": item.get("logic"),
        "reading": item.get("reading"),
        "direction": item.get("direction"),
        "mapping_note": item.get("mapping_note"),
        "version": item.get("version"),
        "evidence_level": item.get("evidence_level"),
        "source_oldid": item.get("source_oldid"),
        "estimated_page_range": item.get("estimated_page_range"),
        "verified_page": item.get("verified_page"),
        "license_text": "Public domain | CC BY-SA 4.0",
        "attribution_manifest": "attribution/ATTRIBUTION.md",
    }


def select_g804_evidence(
    profile: dict[str, Any],
    dimension_key: str,
    limit: int = 4,
) -> list[dict[str, Any]]:
    if dimension_key not in QUERY_DIMENSIONS:
        raise ValueError("invalid_dimension")
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("invalid_limit")
    if limit < 1 or limit > MAX_LIMIT:
        raise ValueError("invalid_limit")
    index = load_g804_evidence_index()
    if not index.get("enabled"):
        return []
    seed = hashlib.sha256(
        (
            dimension_key
            + "\0"
            + json.dumps(
                profile or {},
                ensure_ascii=False,
                sort_keys=True,
                default=str,
            )
        ).encode("utf-8")
    ).hexdigest()
    candidates = [
        item
        for item in index["citations"]
        if item.get("report_dimension") == dimension_key
    ]
    candidates.sort(
        key=lambda item: hashlib.sha256(
            (
                seed
                + "\0"
                + str(item.get("citation_id") or "")
            ).encode("utf-8")
        ).hexdigest()
    )
    return [_public_card(item) for item in candidates[:limit]]


def get_g804_corpus_summary() -> dict[str, Any]:
    index = load_g804_evidence_index()
    if not index.get("enabled"):
        return index
    citations = index["citations"]
    works = Counter(item["source_work"] for item in citations)
    dimensions = Counter(
        item["report_dimension"] for item in citations
    )
    return {
        "enabled": True,
        "available": True,
        "version": index["version"],
        "manifest_sha256": index["manifest_sha256"],
        "segments_count": index["segments_count"],
        "stock_matches": index["stock_matches"],
        "stock_credit_counted": index["stock_credit_counted"],
        "total_conservative_count": index["total_conservative_count"],
        "citations_count": index["citations_count"],
        "works": dict(sorted(works.items())),
        "dimensions": dict(sorted(dimensions.items())),
        "license_summary": "Public domain | CC BY-SA 4.0",
        "attribution_id": "attribution/ATTRIBUTION.md",
    }


def get_g804_attribution_summary() -> dict[str, Any]:
    summary = get_g804_corpus_summary()
    if not summary.get("enabled"):
        return summary
    return {
        "enabled": True,
        "available": True,
        "attribution_id": summary["attribution_id"],
        "license_summary": summary["license_summary"],
        "works": summary["works"],
        "source_note": (
            "古籍原文按公版；维基文库页面派生文字按 CC BY-SA 4.0。"
        ),
    }
