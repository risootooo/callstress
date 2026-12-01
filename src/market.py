"""Market reaction around an earnings event — Yahoo chart API, free.

Given daily OHLCV and an event date (the 8-K filing date), compute:
  * gap        — event-day open vs prior close
  * day_return — prior close -> event-day close
  * vol_spike  — event-day volume / median volume of prior 20 sessions
  * drift_5/20 — close-to-close return over the next 5 / 20 sessions
  * fwd excess — drift minus SPY drift over the same window
  * vol_expand — realised vol (10 sessions after) / (20 sessions before)
Prices are cached as CSV under data/cache/. Offline, a labelled SAMPLE
series is returned and callers must check the source label.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

USER_AGENT = "callstress/1.0 (Samrat Banerjee; research project)"
ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "cache"


def yahoo_ohlcv(symbol: str, years: int = 3) -> tuple[pd.DataFrame, str]:
    symbol = symbol.upper()
    CACHE.mkdir(parents=True, exist_ok=True)
    cf = CACHE / f"ohlcv_{symbol}_{years}y.csv"
    if cf.exists():
        return pd.read_csv(cf, parse_dates=["date"]), f"CACHED — Yahoo chart API ({symbol})"
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           + urllib.parse.quote(symbol) + f"?range={years}y&interval=1d")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=25) as resp:  # noqa: S310 fixed host
            payload = json.loads(resp.read())
        r = payload["chart"]["result"][0]
        q = r["indicators"]["quote"][0]
        df = pd.DataFrame({
            "date": pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_localize(None).normalize(),
            "open": q["open"], "high": q["high"], "low": q["low"],
            "close": q["close"], "volume": q["volume"],
        }).dropna(subset=["close"]).sort_values("date").reset_index(drop=True)
        df.to_csv(cf, index=False)
        return df, f"LIVE — Yahoo chart API ({symbol})"
    except Exception:
        return sample_ohlcv(symbol), f"SAMPLE (offline fallback — {symbol})"


def sample_ohlcv(symbol: str, days: int = 800) -> pd.DataFrame:
    import random
    import zlib
    rng = random.Random(zlib.crc32(("callstress-" + symbol.upper()).encode()))
    price, rows = 100.0, []
    dates = pd.bdate_range("2023-01-02", periods=days)
    for d in dates:
        o = price
        price *= 1 + rng.gauss(0.0004, 0.014)
        rows.append({"date": d, "open": o, "high": max(o, price) * 1.005,
                     "low": min(o, price) * 0.995, "close": price,
                     "volume": int(1_000_000 * (1 + abs(rng.gauss(0, 0.35))))})
    return pd.DataFrame(rows)


def _idx_on_or_after(df: pd.DataFrame, date: str) -> int | None:
    d = pd.Timestamp(date)
    pos = df.index[df["date"] >= d]
    return int(pos[0]) if len(pos) else None


def event_reaction(df: pd.DataFrame, event_date: str,
                   spy: pd.DataFrame | None = None) -> dict | None:
    """Pure event math on a price frame. Needs >=21 sessions before and
    at least 1 after; drift fields are None when history is too short."""
    i = _idx_on_or_after(df, event_date)
    if i is None or i < 21 or i >= len(df):
        return None
    prev_close = float(df["close"].iloc[i - 1])
    o, c = float(df["open"].iloc[i]), float(df["close"].iloc[i])
    prior_vol = df["volume"].iloc[i - 20:i].median()
    out = {
        "event_date": str(df["date"].iloc[i].date()),
        "gap": round(o / prev_close - 1, 4),
        "day_return": round(c / prev_close - 1, 4),
        "vol_spike": round(float(df["volume"].iloc[i]) / float(prior_vol), 3) if prior_vol else None,
    }
    closes = df["close"]
    for h in (5, 20):
        out[f"drift_{h}"] = (round(float(closes.iloc[i + h]) / c - 1, 4)
                             if i + h < len(df) else None)
    # realised vol expansion: 10 sessions after vs 20 before (daily returns)
    rets = closes.pct_change()
    before = rets.iloc[i - 20:i].std()
    after = rets.iloc[i + 1:i + 11].std() if i + 10 < len(df) else None
    out["vol_expand"] = (round(float(after) / float(before), 3)
                         if after is not None and before else None)
    if spy is not None:
        j = _idx_on_or_after(spy, str(df["date"].iloc[i].date()))
        if j is not None:
            sc = spy["close"]
            for h in (5, 20):
                spy_drift = (float(sc.iloc[j + h]) / float(sc.iloc[j]) - 1
                             if j + h < len(spy) else None)
                out[f"excess_{h}"] = (round(out[f"drift_{h}"] - spy_drift, 4)
                                      if out[f"drift_{h}"] is not None and spy_drift is not None
                                      else None)
    return out


def market_stress(reaction: dict | None) -> float:
    """0-100 market stress sub-score from a reaction dict.
    Downside moves count; upside pops count at half weight (surprise,
    not stress). Published mapping — see index.py."""
    if not reaction:
        return 0.0
    day = reaction.get("day_return") or 0.0
    downside = min(max(-day, 0.0) / 0.08, 1.0)          # -8% day -> max
    upside = min(max(day, 0.0) / 0.08, 1.0) * 0.5
    spike = min(max((reaction.get("vol_spike") or 1.0) - 1.0, 0.0) / 2.0, 1.0)  # 3x vol -> max
    vex = min(max((reaction.get("vol_expand") or 1.0) - 1.0, 0.0) / 1.0, 1.0)   # 2x vol -> max
    return round((0.45 * downside + 0.15 * upside + 0.25 * spike + 0.15 * vex) * 100, 2)
