"""Static original curriculum for the G8-05 academy."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from g8_05_contracts import G805Error


CONTENT_DIR = Path(__file__).parent / "content" / "g8-05-academy"
ALLOWED_ROUTE_PREFIXES = (
    "/guides/",
    "/library/",
    "/glossary/",
    "/preview/g6c/evidence",
    "/preview/g6c/single",
    "/preview/g6c/pair",
)
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _load_raw() -> tuple[list[dict[str, Any]], dict[str, str]]:
    lessons: list[dict[str, Any]] = []
    for filename in ("stage1.json", "stage2.json", "stage3.json"):
        payload = json.loads((CONTENT_DIR / filename).read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            raise ValueError(f"{filename} must contain a list")
        lessons.extend(payload)
    deep_read = json.loads(
        (CONTENT_DIR / "deep_read.json").read_text(encoding="utf-8")
    )
    if not isinstance(deep_read, dict):
        raise ValueError("deep_read.json must contain an object")
    return lessons, deep_read


def _merge_lessons() -> list[dict[str, Any]]:
    lessons, deep_read = _load_raw()
    merged: list[dict[str, Any]] = []
    for lesson in lessons:
        item = dict(lesson)
        item["body"] = "\n\n".join(
            part
            for part in (
                str(item.get("body") or "").strip(),
                str(deep_read.get(item.get("slug")) or "").strip(),
                str(
                    deep_read.get(
                        str(item.get("slug") or "") + "-supplement"
                    )
                    or ""
                ).strip(),
            )
            if part
        ).strip()
        merged.append(item)
    merged.sort(key=lambda item: (int(item["stage"]), int(item["order"])))
    return merged


LESSONS = _merge_lessons()
BY_SLUG = {str(item["slug"]): item for item in LESSONS}


def _cjk_count(text: str) -> int:
    return len(_CJK_RE.findall(text))


def _route_exists(href: str) -> bool:
    value = str(href or "").split("?", 1)[0]
    if not value.startswith(ALLOWED_ROUTE_PREFIXES):
        return False
    if value.startswith("/preview/g6c/"):
        return True
    relative = value.lstrip("/")
    candidate = Path(__file__).parent / f"{relative}.html"
    return candidate.is_file()


def validate_catalog() -> dict[str, Any]:
    failures: list[str] = []
    if len(LESSONS) != 24:
        failures.append(f"lesson_count:{len(LESSONS)}")
    slugs = [str(item.get("slug") or "") for item in LESSONS]
    if len(set(slugs)) != 24:
        failures.append("slug_duplicate")
    if {int(item.get("stage") or 0) for item in LESSONS} != {1, 2, 3}:
        failures.append("stage_missing")
    total_cjk = 0
    paragraphs: dict[str, str] = {}
    for lesson in LESSONS:
        slug = str(lesson.get("slug") or "")
        body = str(lesson.get("body") or "")
        body_count = _cjk_count(body)
        total_cjk += body_count
        if not 500 <= body_count <= 900:
            failures.append(f"body_length:{slug}:{body_count}")
        for field in ("summary", "example", "exercise", "answer", "safety"):
            if not str(lesson.get(field) or "").strip():
                failures.append(f"field_missing:{slug}:{field}")
        if not len(lesson.get("objectives") or []) >= 3:
            failures.append(f"objectives_missing:{slug}")
        for reference in lesson.get("references") or []:
            href = str(reference.get("href") or "")
            if not _route_exists(href):
                failures.append(f"dead_link:{slug}:{href}")
            if not (reference.get("claim_id") or reference.get("evidence_id")):
                failures.append(f"citation_missing:{slug}:{href}")
        for paragraph in re.split(r"[。！？\n]+", body):
            key = re.sub(r"\s+", "", paragraph)
            if len(key) < 25:
                continue
            if key in paragraphs and paragraphs[key] != slug:
                failures.append(f"paragraph_duplicate:{slug}:{paragraphs[key]}")
            paragraphs[key] = slug
    if total_cjk < 14_000:
        failures.append(f"total_cjk:{total_cjk}")
    return {
        "ok": not failures,
        "lesson_count": len(LESSONS),
        "total_cjk": total_cjk,
        "failures": failures,
    }


def catalog() -> dict[str, Any]:
    validation = validate_catalog()
    if not validation["ok"]:
        raise G805Error("课程内容校验未通过。", code="course_content_invalid", status=500)
    items = [
        {
            "slug": item["slug"],
            "stage": item["stage"],
            "order": item["order"],
            "title": item["title"],
            "summary": item["summary"],
            "objectives": item["objectives"],
        }
        for item in LESSONS
    ]
    return {
        "ok": True,
        "lesson_count": len(items),
        "total_cjk": validation["total_cjk"],
        "stages": [
            {
                "stage": stage,
                "title": {
                    1: "看懂四柱",
                    2: "读懂报告",
                    3: "实战与审计",
                }[stage],
                "lessons": [
                    item for item in items if item["stage"] == stage
                ],
            }
            for stage in (1, 2, 3)
        ],
    }


def lesson(slug: str) -> dict[str, Any]:
    item = BY_SLUG.get(str(slug or ""))
    if item is None:
        raise G805Error("课程不存在。", code="course_not_found", status=404)
    return {"ok": True, "lesson": item}
