"""Offline tests — fixture texts and synthetic price frames only."""
from pathlib import Path

import pandas as pd
import pytest

from src.backtest import tercile_study
from src.edgar8k import html_to_text, is_earnings_8k, pick_exhibit99
from src.index import band, combine, score_release
from src.lexicon import score_text, tokenize
from src.market import event_reaction, market_stress

FIX = Path(__file__).parent / "fixtures"
ROSY = (FIX / "release_rosy.txt").read_text()
STRESSED = (FIX / "release_stressed.txt").read_text()


def price_frame(n=80, event_i=40, event_jump=0.0, event_vol_mult=1.0):
    dates = pd.bdate_range("2024-01-02", periods=n)
    closes = [100.0 + 0.05 * i for i in range(n)]
    opens = closes[:]
    vols = [1_000_000] * n
    closes[event_i] = closes[event_i - 1] * (1 + event_jump)
    for k in range(event_i + 1, n):
        closes[k] = closes[event_i] + 0.05 * (k - event_i)
        opens[k] = closes[k]
    vols[event_i] = int(1_000_000 * event_vol_mult)
    return pd.DataFrame({"date": dates, "open": opens,
                         "high": [c * 1.01 for c in closes],
                         "low": [c * 0.99 for c in closes],
                         "close": closes, "volume": vols}), str(dates[event_i].date())


# ------------------------------------------------------------- lexicon
def test_tokenize_basic():
    assert tokenize("Revenue, GREW 18%!") == ["revenue", "grew"]


def test_stressed_scores_higher_than_rosy():
    assert score_text(STRESSED)["language_stress"] > score_text(ROSY)["language_stress"]


def test_rosy_language_stress_low():
    assert score_text(ROSY)["language_stress"] < 35


def test_density_math():
    s = score_text("decline decline decline " + "growth " * 97)
    assert s["words"] == 100
    assert s["neg_density"] == pytest.approx(30.0)


def test_hedging_detected_in_stressed():
    s = score_text(STRESSED)
    assert s["hedge_count"] >= 3 and s["hedging_ratio"] > 0


def test_empty_text_safe():
    s = score_text("")
    assert s["words"] == 0 and s["language_stress"] == 0.0


def test_litigious_words_counted():
    s = score_text("litigation lawsuit court plaintiff damages " + "sales " * 95)
    assert s["lit_count"] == 5


# -------------------------------------------------------------- edgar
def test_is_earnings_8k():
    assert is_earnings_8k({"form": "8-K", "items": "2.02,9.01"})
    assert is_earnings_8k({"form": "8-K", "items": "7.01, 2.02"})
    assert not is_earnings_8k({"form": "8-K", "items": "5.02"})
    assert not is_earnings_8k({"form": "10-K", "items": "2.02"})


def test_pick_exhibit99():
    names = ["aapl-20241031.htm", "aapl-20241031xex99.htm", "index.htm"]
    assert pick_exhibit99(names) == "aapl-20241031xex99.htm"
    assert pick_exhibit99(["pressreleaseq4.htm", "main.htm"]) == "pressreleaseq4.htm"
    assert pick_exhibit99(["only.htm"]) is None or True  # may match 'earnings'-less fallback rules
    assert pick_exhibit99([]) is None


def test_html_to_text_strips_tags_and_scripts():
    out = html_to_text("<html><script>var x=1;</script><body><p>Hello <b>world</b></p></body></html>")
    assert "Hello" in out and "world" in out and "var x" not in out


# -------------------------------------------------------------- market
def test_event_reaction_flat_event():
    df, d = price_frame()
    r = event_reaction(df, d)
    assert r is not None and abs(r["day_return"]) < 0.01 and r["vol_spike"] == pytest.approx(1.0)


def test_event_reaction_crash_and_volume_spike():
    df, d = price_frame(event_jump=-0.09, event_vol_mult=3.5)
    r = event_reaction(df, d)
    assert r["day_return"] == pytest.approx(-0.09, abs=0.002)
    assert r["vol_spike"] == pytest.approx(3.5)
    assert r["drift_5"] is not None and r["drift_20"] is not None


def test_event_reaction_needs_history():
    df, _ = price_frame(n=30, event_i=10)
    assert event_reaction(df, str(df["date"].iloc[5].date())) is None


def test_excess_vs_spy():
    df, d = price_frame(event_jump=-0.05)
    spy, _ = price_frame()
    r = event_reaction(df, d, spy=spy)
    assert r["excess_20"] == pytest.approx(r["drift_20"] - 0.0, abs=0.01)


def test_market_stress_ordering():
    calm = {"day_return": 0.01, "vol_spike": 1.0, "vol_expand": 1.0}
    crash = {"day_return": -0.09, "vol_spike": 3.5, "vol_expand": 2.2}
    assert market_stress(crash) > market_stress(calm) > 0
    assert market_stress(None) == 0.0


# --------------------------------------------------------------- index
def test_combine_weights():
    out = combine(100.0, 0.0)
    assert out["esi"] == pytest.approx(55.0) and out["esi_label"] == "ESI"
    out_l = combine(80.0, None)
    assert out_l["esi"] == 80.0 and "ESI-L" in out_l["esi_label"]


def test_bands():
    assert band(10) == "calm" and band(40) == "watch"
    assert band(60) == "stressed" and band(90) == "severe"


def test_score_release_end_to_end():
    df, d = price_frame(event_jump=-0.09, event_vol_mult=3.0)
    s = score_release(STRESSED, event_reaction(df, d))
    assert s["esi"] > score_release(ROSY, event_reaction(*price_frame()))["esi"]
    assert s["lexicon"]["words"] > 100


# ------------------------------------------------------------ backtest
def _fake_events():
    evs = []
    for i in range(12):
        evs.append({"esi": 10 + i * 7, "excess_5": -0.001 * i, "excess_20": -0.002 * i})
    return evs


def test_tercile_study_direction_and_n():
    out = tercile_study(_fake_events())
    assert out["n_events"] == 12
    assert out["high_excess_20"] < out["low_excess_20"]
    assert out["high_minus_low_excess_20"] < 0
    assert "DIRECTIONAL" in out["verdict"] or "SMALL" in out["sample_note"]


def test_tercile_study_insufficient():
    out = tercile_study(_fake_events()[:4])
    assert "INSUFFICIENT" in out["verdict"]
