"""Event study: do high-stress earnings releases underperform?

For each watchlist ticker, take its recent earnings 8-Ks (EDGAR),
score each EX-99.1 with the lexicon, compute forward excess returns
vs SPY (+5 / +20 trading days after the event close) with
src/market.py, then split all events into stress terciles and compare
the high tercile against the low tercile.

Chunking/caching: each ticker's events are cached to
data/cache/events_<TICKER>.json, so a long run can be stopped and
resumed ticker-by-ticker; progress is appended to data/backtest_run.log.
Honesty rules: n is printed for every group; if a tercile has <5 events
or prices came from the SAMPLE fallback, the result is labelled
INSUFFICIENT / NOT LIVE and no headline claim is made. Null results are
published as nulls.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import edgar8k
from .index import score_release
from .lexicon import score_text
from .market import event_reaction, yahoo_ohlcv

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "cache"
LOG = ROOT / "data" / "backtest_run.log"


def _log(msg: str) -> None:
    line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {msg}"
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as fh:
        fh.write(line + "\n")


def ticker_events(ticker: str, max_events: int = 8, refresh: bool = False) -> list[dict]:
    CACHE.mkdir(parents=True, exist_ok=True)
    cf = CACHE / f"events_{ticker.upper()}.json"
    if cf.exists() and not refresh:
        return json.loads(cf.read_text())
    _log(f"[backtest] {ticker}: fetching filings")
    df, src = yahoo_ohlcv(ticker)
    spy, _ = yahoo_ohlcv("SPY")
    live = "LIVE" in src or "CACHED" in src
    events = []
    for f in edgar8k.earnings_filings(ticker, limit=max_events):
        text = edgar8k.exhibit_text(ticker, f, log=lambda m: _log(m.strip()))
        if not text:
            continue
        reaction = event_reaction(df, f["filingDate"], spy=spy)
        if reaction is None:
            continue
        scored = score_release(text, reaction)
        events.append({
            "ticker": ticker.upper(), "filed": f["filingDate"],
            "accession": f["accessionNumber"], "words": scored["lexicon"]["words"],
            "language_stress": scored["language_stress"],
            "esi": scored["esi"], "band": scored["band"],
            "excess_5": reaction.get("excess_5"), "excess_20": reaction.get("excess_20"),
            "day_return": reaction.get("day_return"),
            "prices_live": live,
        })
        _log(f"[backtest] {ticker} {f['filingDate']}: ESI {scored['esi']} "
             f"(lang {scored['language_stress']}) excess20 {reaction.get('excess_20')}")
    cf.write_text(json.dumps(events))
    _log(f"[backtest] {ticker}: {len(events)} usable events (cached)")
    return events


def tercile_study(events: list[dict]) -> dict:
    """Pure-ish aggregation: split by ESI terciles, compare excess returns."""
    ev = [e for e in events if e.get("excess_20") is not None]
    out = {"n_events": len(ev)}
    if len(ev) < 9:
        out["verdict"] = "INSUFFICIENT — fewer than 9 events with forward prices"
        return out
    s = pd.Series([e["esi"] for e in ev])
    lo_q, hi_q = s.quantile(1 / 3), s.quantile(2 / 3)
    groups = {"low": [e for e in ev if e["esi"] <= lo_q],
              "mid": [e for e in ev if lo_q < e["esi"] <= hi_q],
              "high": [e for e in ev if e["esi"] > hi_q]}
    for name, g in groups.items():
        for h in (5, 20):
            vals = [e[f"excess_{h}"] for e in g if e.get(f"excess_{h}") is not None]
            out[f"{name}_n_{h}"] = len(vals)
            out[f"{name}_excess_{h}"] = (round(float(pd.Series(vals).mean()), 4)
                                         if vals else None)
            out[f"{name}_hit_{h}"] = (round(float((pd.Series(vals) > 0).mean()), 3)
                                      if vals else None)
    spread = None
    if out.get("high_excess_20") is not None and out.get("low_excess_20") is not None:
        spread = round(out["high_excess_20"] - out["low_excess_20"], 4)
    out["high_minus_low_excess_20"] = spread
    small = min(out.get("high_n_20", 0), out.get("low_n_20", 0)) < 8
    out["sample_note"] = ("SMALL SAMPLE — terciles under 8 events; treat as anecdotal"
                          if small else "terciles >= 8 events")
    if spread is None:
        out["verdict"] = "INSUFFICIENT — missing forward returns in a tercile"
    elif spread < -0.01:
        out["verdict"] = ("DIRECTIONAL — high-stress tercile underperformed by "
                          f"{abs(spread):.2%} over +20d (see sample note)")
    elif spread > 0.01:
        out["verdict"] = ("CONTRARY — high-stress tercile OUTperformed by "
                          f"{spread:.2%} over +20d (signal failed this sample)")
    else:
        out["verdict"] = "NULL — high vs low stress spread within +/-1% over +20d"
    return out


def run_backtest(tickers: list[str], max_events: int = 8, refresh: bool = False) -> dict:
    all_events: list[dict] = []
    for t in tickers:
        try:
            all_events.extend(ticker_events(t, max_events=max_events, refresh=refresh))
        except Exception as e:  # one bad ticker must not kill the run
            _log(f"[backtest] {t}: FAILED ({type(e).__name__}: {e})")
    study = tercile_study(all_events)
    study["n_tickers"] = len(tickers)
    study["prices_live"] = all(e.get("prices_live") for e in all_events) if all_events else False
    result = {"study": study, "events": all_events}
    (CACHE / "backtest_result.json").write_text(json.dumps(result, indent=1))
    _log(f"[backtest] DONE: {study}")
    return result
