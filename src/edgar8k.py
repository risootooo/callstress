"""SEC EDGAR 8-K earnings-release fetcher — free, no key.

Pipeline: ticker -> CIK (company_tickers.json, cached) -> submissions
JSON (data.sec.gov) -> recent 8-K filings whose items include 2.02
(Results of Operations) -> filing directory listing -> EX-99.1 exhibit
-> plain text (HTML stripped). Everything is cached under data/cache/
and requests are rate-limited politely (SEC fair access: <=10 req/s;
we sleep 0.15s between calls). Progress is printed and can be logged.
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

USER_AGENT = "callstress/1.0 (Samrat Banerjee; research project)"
HEADERS = {"User-Agent": USER_AGENT, "Accept": "application/json, text/html, */*"}
ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "cache"
_TIMEOUT = 30
_SLEEP = 0.15

KNOWN_CIK = {
    "AAPL": 320193, "MSFT": 789019, "NVDA": 1045810, "AMZN": 1018724,
    "GOOGL": 1652044, "META": 1326801, "TSLA": 1318605, "JPM": 19617,
    "XOM": 34088, "WMT": 104169, "AMD": 2488, "INTC": 50863, "CRM": 1108524,
    "ORCL": 1341439, "NFLX": 1065280, "COST": 909832, "HD": 354950,
    "UNH": 731766, "LLY": 59478, "AVGO": 1730168, "SPY": 884394,
}


def _get(url: str) -> bytes:
    time.sleep(_SLEEP)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:  # noqa: S310 fixed host
        return resp.read()


def ticker_to_cik(ticker: str) -> int | None:
    t = ticker.upper()
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / "company_tickers.json"
    try:
        if not f.exists():
            f.write_bytes(_get("https://www.sec.gov/files/company_tickers.json"))
        raw = json.loads(f.read_text())
        for row in raw.values():
            if row["ticker"].upper() == t:
                return int(row["cik_str"])
    except Exception:
        pass
    return KNOWN_CIK.get(t)


def _recent(sub: dict) -> list[dict]:
    r = sub.get("filings", {}).get("recent", {})
    keys = r.get("accessionNumber", [])
    out = []
    for i in range(len(keys)):
        out.append({k: (r.get(k, [""] * len(keys))[i]) for k in
                    ("accessionNumber", "filingDate", "form", "primaryDocument", "items")})
    return out


def is_earnings_8k(filing: dict) -> bool:
    """Pure: an 8-K is an earnings release if its items include 2.02
    (or 7.01/9.01 alongside it); pure earnings 8-Ks almost always do."""
    if filing.get("form") != "8-K":
        return False
    items = (filing.get("items") or "").replace(" ", "")
    return "2.02" in items.split(",")


def earnings_filings(ticker: str, limit: int = 8) -> list[dict]:
    """Recent earnings 8-K filings for a ticker, newest first."""
    cik = ticker_to_cik(ticker)
    if cik is None:
        return []
    cf = CACHE / f"submissions_{cik}.json"
    try:
        if cf.exists():
            sub = json.loads(cf.read_text())
        else:
            sub = json.loads(_get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))
            cf.write_text(json.dumps(sub))
    except Exception:
        return []
    hits = [f for f in _recent(sub) if is_earnings_8k(f)]
    return hits[:limit]


_EX99_PATTERNS = [
    re.compile(r"ex.*99", re.I), re.compile(r"99.*\.htm", re.I),
    re.compile(r"exhibit99", re.I), re.compile(r"press", re.I),
    re.compile(r"earnings", re.I),
]


def pick_exhibit99(filenames: list[str]) -> str | None:
    """Pure: choose the most likely EX-99.1 file from a filing directory."""
    htmls = [f for f in filenames if f.lower().endswith((".htm", ".html", ".txt"))]
    for pat in _EX99_PATTERNS:
        for f in htmls:
            if pat.search(f):
                return f
    return None


class _TextStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_text(raw: str) -> str:
    p = _TextStripper()
    try:
        p.feed(raw)
    except Exception:
        pass
    text = " ".join(p.parts)
    return re.sub(r"\s+", " ", text).strip()


def exhibit_text(ticker: str, filing: dict, log=print) -> str | None:
    """Fetch (cached) EX-99.1 plain text for one filing."""
    cik = ticker_to_cik(ticker)
    if cik is None:
        return None
    acc = filing["accessionNumber"]
    acc_nodash = acc.replace("-", "")
    cf = CACHE / f"ex99_{acc_nodash}.txt"
    if cf.exists():
        return cf.read_text(errors="ignore")
    base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nodash}"
    try:
        idx = json.loads(_get(f"{base}/index.json"))
        names = [it["name"] for it in idx["directory"]["item"]]
        pick = pick_exhibit99(names)
        if not pick:
            log(f"  [edgar] {ticker} {acc}: no EX-99.1 candidate in {names[:6]}")
            return None
        raw = _get(f"{base}/{pick}").decode("utf-8", errors="ignore")
        text = html_to_text(raw) if "<" in raw[:2000] else raw
        if len(text) < 200:  # exhibit index stubs etc.
            log(f"  [edgar] {ticker} {acc}: exhibit text too short ({len(text)} chars)")
            return None
        cf.write_text(text)
        return text
    except Exception as e:  # network, 404s, malformed index
        log(f"  [edgar] {ticker} {acc}: fetch failed ({type(e).__name__})")
        return None


def latest_earnings(ticker: str, log=print) -> dict | None:
    """Newest earnings 8-K + its EX-99.1 text for a ticker."""
    filings = earnings_filings(ticker, limit=6)
    for f in filings:
        text = exhibit_text(ticker, f, log=log)
        if text:
            return {"ticker": ticker.upper(), "accession": f["accessionNumber"],
                    "filed": f["filingDate"], "items": f.get("items", ""), "text": text}
    return None
