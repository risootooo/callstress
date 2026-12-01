"""The Earnings Stress Index (ESI) — published formula, no black box.

    ESI = 0.55 * LanguageStress + 0.45 * MarketStress        (both 0-100)

LanguageStress (src/lexicon.py), from Loughran-McDonald subset densities
per 1,000 words in the actual EX-99.1 earnings release:
    0.45 * min(negative_density / 10, 1)
  + 0.30 * min(uncertainty_density / 20, 1)
  + 0.10 * min(litigious_density / 3, 1)
  + 0.15 * min(hedging_ratio / 0.02, 1)          (all x 100)

MarketStress (src/market.py), from the event-day reaction:
    0.45 * downside day-return term (full at -8%)
  + 0.15 * upside term (half weight — surprise, not stress)
  + 0.25 * volume-spike term (full at 3x normal volume)
  + 0.15 * volatility-expansion term (full at 2x)  (all x 100)

Bands: 0-25 calm, 25-50 watch, 50-75 stressed, 75-100 severe.
If market data is unavailable the ESI is language-only and is labelled
ESI-L wherever it is shown. The index is a research signal, NOT a
trading recommendation — see README's limitations.
"""
from __future__ import annotations

WEIGHTS = {"language": 0.55, "market": 0.45}


def band(esi: float) -> str:
    if esi < 25:
        return "calm"
    if esi < 50:
        return "watch"
    if esi < 75:
        return "stressed"
    return "severe"


def combine(language_stress: float, market_stress: float | None) -> dict:
    if market_stress is None:
        esi = round(language_stress, 2)
        return {"esi": esi, "esi_label": "ESI-L (language only)",
                "band": band(esi), "language_stress": language_stress,
                "market_stress": None, "weights": WEIGHTS}
    esi = round(WEIGHTS["language"] * language_stress
                + WEIGHTS["market"] * market_stress, 2)
    return {"esi": esi, "esi_label": "ESI", "band": band(esi),
            "language_stress": language_stress,
            "market_stress": market_stress, "weights": WEIGHTS}


def score_release(text: str, reaction: dict | None) -> dict:
    """Full pipeline for one release: lexicon + market + index."""
    from .lexicon import score_text
    from .market import market_stress
    lang = score_text(text)
    ms = market_stress(reaction) if reaction else None
    out = combine(lang["language_stress"], ms)
    out["lexicon"] = lang
    out["reaction"] = reaction
    return out
