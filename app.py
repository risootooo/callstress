"""CallStress — Streamlit app (deploy: share.streamlit.io, main file app.py).

Three tabs: Score a ticker's latest earnings release live, score your
own transcript text, and view the cached event-study backtest.
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from src.cli import score_ticker
from src.index import score_release

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "data" / "cache"

st.set_page_config(page_title="CallStress", layout="wide")
st.title("CallStress — Earnings Stress Index")
st.caption("LM-subset language stress on real EX-99.1 earnings releases + market "
           "reaction. ESI = 0.55 language + 0.45 market. Not financial advice.")

tab1, tab2, tab3 = st.tabs(["Score a ticker", "Score a transcript", "Event study"])

with tab1:
    ticker = st.text_input("Ticker", "AAPL")
    if st.button("Score latest earnings release"):
        with st.spinner("Fetching EDGAR EX-99.1 + Yahoo prices..."):
            s = score_ticker(ticker)
        if s:
            c1, c2, c3 = st.columns(3)
            c1.metric("ESI", s["esi"], s["band"])
            c2.metric("Language stress", s["language_stress"])
            c3.metric("Market stress", s["market_stress"])
            st.json(s["lexicon"])
            st.json(s["reaction"])
        else:
            st.warning("No earnings EX-99.1 found for that ticker.")

with tab2:
    text = st.text_area("Paste earnings call transcript / release text", height=220)
    if st.button("Score text") and text.strip():
        s = score_release(text, None)
        st.metric(f"{s['esi_label']}", s["esi"], s["band"])
        st.json(s["lexicon"])

with tab3:
    f = CACHE / "backtest_result.json"
    if f.exists():
        study = json.loads(f.read_text())["study"]
        st.json(study)
    else:
        st.info("No backtest cached yet — run: python -m src.cli backtest")
