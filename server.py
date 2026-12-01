"""CallStress dashboard — stdlib http.server, zero installs beyond pandas.

Reads cached scores (data/cache/score_*.json) and the cached backtest
result; ?symbol=AAPL triggers a fresh live score for that ticker.
Run: PORT=8766 python3 server.py  ->  http://localhost:8766/
"""
from __future__ import annotations

import html
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "data" / "cache"


def _load_scores() -> list[dict]:
    out = []
    for f in sorted(CACHE.glob("score_*.json")):
        try:
            out.append(json.loads(f.read_text()))
        except Exception:
            pass
    return out


def _load_study() -> dict | None:
    f = CACHE / "backtest_result.json"
    if f.exists():
        try:
            return json.loads(f.read_text())["study"]
        except Exception:
            return None
    return None


def render(symbol: str | None) -> str:
    fresh = ""
    if symbol:
        try:
            from src.cli import score_ticker
            s = score_ticker(symbol)
            fresh = (f"<p>Fresh live score for {html.escape(symbol.upper())}: "
                     f"<b>{s['esi']}</b> ({s['band']})</p>" if s else
                     f"<p>No earnings EX-99.1 found for {html.escape(symbol.upper())}.</p>")
        except Exception as e:
            fresh = f"<p>Live score failed: {html.escape(type(e).__name__)}</p>"
    scores = _load_scores()
    rows = "".join(
        f"<tr><td>{html.escape(str(s.get('ticker')))}</td><td>{s.get('filed','')}</td>"
        f"<td><b>{s.get('esi')}</b></td><td>{s.get('band','')}</td>"
        f"<td>{s.get('language_stress')}</td><td>{s.get('market_stress')}</td>"
        f"<td>{html.escape(str(s.get('price_source','')))}</td></tr>" for s in scores)
    study = _load_study()
    study_html = "<p>No backtest cached yet.</p>"
    if study:
        study_html = (f"<p>Events: <b>{study.get('n_events')}</b> across "
                      f"{study.get('n_tickers')} tickers. High-stress +20d excess "
                      f"{study.get('high_excess_20')} (n={study.get('high_n_20')}) vs "
                      f"low-stress {study.get('low_excess_20')} (n={study.get('low_n_20')}). "
                      f"High-low: <b>{study.get('high_minus_low_excess_20')}</b>. "
                      f"{html.escape(str(study.get('verdict')))} "
                      f"<i>{html.escape(str(study.get('sample_note','')))}</i></p>")
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>CallStress</title>
<style>body{{font-family:system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem}}
table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:.35rem .6rem}}</style></head>
<body><h1>CallStress — Earnings Stress Index</h1>
<p>Language stress from real SEC 8-K EX-99.1 earnings releases (Loughran-McDonald
subset) + actual market reaction. ESI = 0.55 language + 0.45 market.</p>
<form><input name="symbol" placeholder="AAPL"> <button>Score live</button></form>{fresh}
<h2>Latest scored releases (cached)</h2>
<table><tr><th>Ticker</th><th>Filed</th><th>ESI</th><th>Band</th><th>Language</th>
<th>Market</th><th>Price source</th></tr>{rows}</table>
<h2>Event study</h2>{study_html}
<p><small>Research signal only — not financial advice. Audio/vocal analysis is a
documented stub (docs/AUDIO_MODULE.md), not implemented.</small></p></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        body = render(q.get("symbol", [None])[0]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8766"))
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
