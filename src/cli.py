"""CallStress CLI.

  python -m src.cli score AAPL                # latest earnings release, full score
  python -m src.cli transcript notes.txt AAPL # score your own transcript text
  python -m src.cli scan AAPL MSFT NVDA       # latest release for each ticker
  python -m src.cli backtest --watchlist watchlist.txt
  python -m src.cli brief                     # MD+HTML brief from latest cached runs
Results are also written as JSON under data/cache/ for the dashboard.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import backtest as bt
from . import edgar8k
from .brief import brief_html, brief_markdown
from .index import score_release
from .market import event_reaction, yahoo_ohlcv

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "cache"


def score_ticker(ticker: str) -> dict | None:
    rel = edgar8k.latest_earnings(ticker)
    if not rel:
        print(f"{ticker}: no earnings EX-99.1 found")
        return None
    df, src = yahoo_ohlcv(ticker)
    spy, _ = yahoo_ohlcv("SPY")
    reaction = event_reaction(df, rel["filed"], spy=spy)
    scored = score_release(rel["text"], reaction)
    scored.update({"ticker": ticker.upper(), "filed": rel["filed"],
                   "accession": rel["accession"], "price_source": src,
                   "text_chars": len(rel["text"])})
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / f"score_{ticker.upper()}.json").write_text(json.dumps(scored, indent=1, default=str))
    print(f"{ticker.upper()} filed {rel['filed']}: {scored['esi_label']} {scored['esi']} "
          f"({scored['band']}) — language {scored['language_stress']}, "
          f"market {scored['market_stress']}, words {scored['lexicon']['words']}, "
          f"neg/1000 {scored['lexicon']['neg_density']}, unc/1000 {scored['lexicon']['unc_density']}")
    return scored


def main() -> None:
    ap = argparse.ArgumentParser(prog="callstress")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("score"); p.add_argument("ticker")
    p = sub.add_parser("transcript"); p.add_argument("file"); p.add_argument("ticker", nargs="?", default="")
    p = sub.add_parser("scan"); p.add_argument("tickers", nargs="+")
    p = sub.add_parser("backtest"); p.add_argument("--watchlist", default=str(ROOT / "watchlist.txt"))
    p.add_argument("--max-events", type=int, default=8); p.add_argument("--refresh", action="store_true")
    sub.add_parser("brief")
    args = ap.parse_args()

    if args.cmd == "score":
        score_ticker(args.ticker)
    elif args.cmd == "transcript":
        text = Path(args.file).read_text(errors="ignore")
        reaction = None
        if args.ticker:
            df, _ = yahoo_ohlcv(args.ticker)
            spy, _ = yahoo_ohlcv("SPY")
            import datetime as dt
            reaction = event_reaction(df, str(dt.date.today()), spy=spy)
        scored = score_release(text, reaction)
        print(json.dumps({k: scored[k] for k in
                          ("esi", "esi_label", "band", "language_stress", "market_stress", "lexicon")},
                         indent=1))
    elif args.cmd == "scan":
        for t in args.tickers:
            score_ticker(t)
    elif args.cmd == "backtest":
        tickers = [ln.strip() for ln in Path(args.watchlist).read_text().splitlines()
                   if ln.strip() and not ln.startswith("#")]
        res = bt.run_backtest(tickers, max_events=args.max_events, refresh=args.refresh)
        print(json.dumps(res["study"], indent=1))
    elif args.cmd == "brief":
        scored = []
        for f in sorted(CACHE.glob("score_*.json")):
            scored.append(json.loads(f.read_text()))
        study = None
        rf = CACHE / "backtest_result.json"
        if rf.exists():
            study = json.loads(rf.read_text())["study"]
        title = "CallStress Earnings Brief"
        sources = "SEC EDGAR EX-99.1 texts; Yahoo chart API prices"
        md = brief_markdown(title, scored, study, sources)
        ht = brief_html(title, scored, study, sources)
        out = ROOT / "briefs"
        out.mkdir(exist_ok=True)
        (out / "earnings-brief.md").write_text(md)
        (out / "earnings-brief.html").write_text(ht)
        print(f"brief written: briefs/earnings-brief.md / .html ({len(scored)} scored releases)")


if __name__ == "__main__":
    main()
