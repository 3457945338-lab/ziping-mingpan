"""Render a self-contained evidence-linked Chinese report for G3 review."""

from __future__ import annotations

from html import escape
from typing import Any

import chart_method


def _html(value: Any) -> str:
    return escape(str(value or ""), quote=True)


def _text(value: Any) -> str:
    return _html(value).replace("\n", "<br>")


def render_evidence_page(report: dict[str, Any]) -> str:
    dimensions = report.get("dimensions") or {}
    nav = "".join(
        f'<a href="#dim-{_html(key)}">{_html(item.get("label"))}</a>'
        for key, item in dimensions.items()
    )
    sections: list[str] = []
    for key, dimension in dimensions.items():
        evidence_items = (dimension.get("evidence") or {}).get("items") or []
        evidence_by_id = {
            item["evidence_id"]: item
            for item in evidence_items
            if item.get("evidence_id")
        }
        backlinks: dict[str, list[dict[str, Any]]] = {
            evidence_id: [] for evidence_id in evidence_by_id
        }
        claims_html: list[str] = []
        for claim in dimension.get("claims") or []:
            references = "".join(
                (
                    f'<a class="evidence-link" data-evidence-link="{_html(evidence_id)}" '
                    f'href="#evidence-{_html(evidence_id)}">{_html(evidence_id)}</a>'
                )
                for evidence_id in claim.get("evidence_refs") or []
            )
            facts = "".join(
                f'<code>{_html(reference)}</code>'
                for reference in claim.get("fact_refs") or []
            )
            for evidence_id in claim.get("evidence_refs") or []:
                if evidence_id in backlinks:
                    backlinks[evidence_id].append(claim)
            basis = claim.get("basis", "")
            fact_line = (
                f'<div class="claim-refs"><span>命盘事实：</span>{facts}</div>'
                if facts
                else ""
            )
            evidence_line = (
                f'<div class="claim-refs"><span>规则证据：</span>{references}</div>'
                if references
                else ""
            )
            claims_html.append(
                f'<article class="claim basis-{_html(basis)}" '
                f'id="claim-{_html(claim.get("claim_id"))}" '
                f'data-claim-id="{_html(claim.get("claim_id"))}" '
                f'data-basis="{_html(basis)}">'
                f'<div class="claim-meta"><code>{_html(claim.get("claim_id"))}</code>'
                f'<span>{_html(claim.get("basis_label"))}</span>'
                f'<span>{_html(claim.get("kind"))}</span></div>'
                f'<p>{_text(claim.get("text"))}</p>{fact_line}{evidence_line}</article>'
            )

        evidence_html: list[str] = []
        for evidence_id, item in evidence_by_id.items():
            claim_links = " ".join(
                f'<a href="#claim-{_html(claim.get("claim_id"))}">'
                f'{_html(claim.get("claim_id"))}</a>'
                for claim in backlinks.get(evidence_id, [])
            )
            evidence_html.append(
                f'<article class="evidence-item" id="evidence-{_html(evidence_id)}" '
                f'data-evidence-id="{_html(evidence_id)}">'
                f'<header><code>{_html(evidence_id)}</code>'
                f'<code>{_html(item.get("rule_id"))}</code></header>'
                f'<p><strong>命中条件</strong>{_text(item.get("condition"))}</p>'
                f'<p><strong>出处</strong>{_text(item.get("source"))}</p>'
                f'<blockquote>{_text(item.get("quote"))}</blockquote>'
                f'<p><strong>读法</strong>{_text(item.get("reading") or item.get("logic"))}</p>'
                f'<p><strong>版本</strong>{_text(item.get("version"))}</p>'
                f'<p class="backlinks"><strong>引用段落</strong>{claim_links}</p>'
                f'</article>'
            )

        sections.append(
            f'<section class="dimension" id="dim-{_html(key)}">'
            f'<header class="dimension-head"><div><code>{_html(dimension.get("code"))}</code>'
            f'<h2>{_html(dimension.get("label"))}</h2></div>'
            f'<span>{len(dimension.get("claims") or [])} 个可回查段落 · '
            f'{len(evidence_items)} 条证据</span></header>'
            f'<div class="claims">{"".join(claims_html)}</div>'
            f'<details open class="evidence"><summary>本维证据与出处</summary>'
            f'<p class="mapping">{_text((dimension.get("evidence") or {}).get("mapping_basis"))}</p>'
            f'{"".join(evidence_html)}</details></section>'
        )

    birth = report.get("birth") or {}
    hour_text = chart_method.format_birth_time(birth)
    born_at = (
        f"{birth.get('y', '未提供')}年{birth.get('m', '未提供')}月"
        f"{birth.get('d', '未提供')}日{hour_text}，"
        f"{birth.get('地点', '地点未提供')}"
    )
    metadata = report.get("metadata") or {}
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>子平命盘 · 逐段证据链</title>
<style>
:root{{--ink:#251f19;--muted:#766b5f;--paper:#f6f0e5;--card:#fffaf1;--line:#d8c8b1;--red:#8f2f25;--gold:#9b6a1e}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font-family:"Noto Serif SC","Songti SC",serif;line-height:1.75}}
header.top{{padding:44px 24px 28px;background:#241b14;color:#fff5df}}header.top p{{max-width:900px;margin:8px 0;color:#d8c8a9}}
.page{{max-width:1120px;margin:0 auto;padding:24px}}nav.dims{{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:24px}}
nav.dims a{{padding:7px 11px;border:1px solid var(--line);border-radius:999px;background:var(--card);color:var(--ink);text-decoration:none}}
.dimension{{margin:30px 0;padding:24px;background:var(--card);border:1px solid var(--line);border-radius:16px}}
.dimension-head{{display:flex;justify-content:space-between;gap:20px;align-items:end;border-bottom:2px solid var(--red);padding-bottom:12px}}
.dimension-head h2{{margin:2px 0 0}}.dimension-head span,.claim-meta,.mapping,.backlinks{{color:var(--muted);font-size:13px}}
.claim{{margin:16px 0;padding:14px 16px;border-left:4px solid var(--gold);background:#fff}} .claim.basis-fact{{border-color:#2f6480}}
.claim.basis-editorial{{border-color:#756a5d;background:#fbf7f0}}.claim-meta{{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:6px}}
.claim p{{margin:0 0 8px}}.claim-refs{{display:flex;flex-wrap:wrap;gap:7px;align-items:center;margin-top:8px;font-size:13px}}
.claim-refs a,.backlinks a{{color:var(--red);font-weight:700}}code{{font-family:ui-monospace,Consolas,monospace;font-size:12px}}
.evidence{{margin-top:18px;padding-top:14px;border-top:1px dashed var(--line)}}summary{{font-weight:700;cursor:pointer}}
.evidence-item{{margin:14px 0;padding:14px;background:#f8f2e8;border:1px solid var(--line);border-radius:10px}}
.evidence-item header{{display:flex;justify-content:space-between;gap:12px}}.evidence-item p{{margin:7px 0}}
blockquote{{margin:10px 0;padding:9px 13px;border-left:3px solid var(--red);background:#fff;color:#473b31}}
.backlinks{{display:flex;flex-wrap:wrap;gap:8px}}@media(max-width:700px){{.dimension-head{{display:block}}.page{{padding:14px}}.dimension{{padding:16px}}}}
</style>
</head>
<body>
<header class="top">
<h1>子平命盘 · 逐段证据链</h1>
<p>出生：{_html(born_at)} · 性别：{_html(birth.get("gender"))}</p>
<p>报告版本：{_html(report.get("version"))} · 内容版本：{_html(metadata.get("content_version"))} · 证据链：{_html(metadata.get("evidence_chain_version"))}</p>
<p>每个正文段落都有稳定编号；规则段可跳到证据条目，编辑建议和现实边界不伪装成古籍原句。</p>
</header>
<main class="page"><nav class="dims">{nav}</nav>{"".join(sections)}</main>
</body>
</html>
"""
