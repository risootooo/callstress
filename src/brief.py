"""Earnings brief generator — Markdown + HTML from real scored runs."""
from __future__ import annotations

import html
from datetime import datetime, timezone


def _rows_md(scored: list[dict]) -> str:
    lines = ["| Ticker | Filed | ESI | Band | Language | Market | Day move | Vol spike |",
             "|---|---|---|---|---|---|---|---|"]
    for s in scored:
        r = s.get("reaction") or {}
        lines.append(
            f"| {s['ticker']} | {s.get('filed','')} | **{s['esi']}** | {s['band']} "
            f"| {s['language_stress']} | {s.get('market_stress')} "
            f"| {r.get('day_return','')} | {r.get('vol_spike','')} |")
    return "\n".join(lines)


def brief_markdown(title: str, scored: list[dict], study: dict | None,
                   sources: str) -> str:
    top = max(scored, key=lambda s: s["esi"]) if scored else None
    md = [f"# {title}", "",
          f"_Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} "
          f"— CallStress. Sources: {sources}._", ""]
    if top:
        md += [f"**Highest stress: {top['ticker']} — ESI {top['esi']} ({top['band']})**, "
               f"filed {top.get('filed','')}. Language stress {top['language_stress']}, "
               f"market stress {top.get('market_stress')}.", ""]
    md += ["## Latest earnings releases scored", "", _rows_md(scored), ""]
    if study:
        md += ["## Event study (all cached events)", "",
               f"- Events with forward prices: **{study.get('n_events')}** "
               f"across {study.get('n_tickers')} tickers",
               f"- High-stress tercile +20d excess vs SPY: {study.get('high_excess_20')} "
               f"(n={study.get('high_n_20')})",
               f"- Low-stress tercile +20d excess vs SPY: {study.get('low_excess_20')} "
               f"(n={study.get('low_n_20')})",
               f"- High minus low: **{study.get('high_minus_low_excess_20')}**",
               f"- Verdict: {study.get('verdict')}",
               f"- {study.get('sample_note','')}", ""]
    md += ["---", "_Research signal only — not financial advice. Language scored with a "
           "curated Loughran-McDonald subset on the EX-99.1 press release text; "
           "see README for the published index formula and limitations._"]
    return "\n".join(md)


def brief_html(md_title: str, scored: list[dict], study: dict | None, sources: str) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(s['ticker'])}</td><td>{s.get('filed','')}</td>"
        f"<td><b>{s['esi']}</b></td><td>{s['band']}</td><td>{s['language_stress']}</td>"
        f"<td>{s.get('market_stress')}</td></tr>" for s in scored)
    study_html = ""
    if study:
        study_html = (f"<h2>Event study</h2><p>Events: <b>{study.get('n_events')}</b>. "
                      f"High-stress +20d excess {study.get('high_excess_20')} "
                      f"(n={study.get('high_n_20')}); low-stress {study.get('low_excess_20')} "
                      f"(n={study.get('low_n_20')}). Verdict: {html.escape(str(study.get('verdict')))}</p>")
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(md_title)}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:820px;margin:2rem auto;padding:0 1rem}}
table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:.35rem .6rem}}</style></head>
<body><h1>{html.escape(md_title)}</h1><p><i>Sources: {html.escape(sources)}</i></p>
<table><tr><th>Ticker</th><th>Filed</th><th>ESI</th><th>Band</th><th>Language</th><th>Market</th></tr>
{rows}</table>{study_html}
<p><small>Research signal only — not financial advice.</small></p></body></html>"""
