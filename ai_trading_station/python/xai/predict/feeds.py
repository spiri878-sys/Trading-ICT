"""Free news headlines (RSS) for XAUUSD PREDICT AI. Several sources; any can fail without stopping the bot.
Headlines are untrusted DATA: they are sanitized (and suspicious ones quarantined) by fascicolo.news_block."""
from __future__ import annotations

import time
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import pandas as pd

GN = "https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q="
FEEDS = [
    ("fxstreet.com", "https://www.fxstreet.com/rss/news"),
    ("google:gold", GN + "gold+price+when:1d"),
    ("google:fed", GN + "Federal+Reserve+OR+Powell+OR+FOMC+when:1d"),
    ("google:dollar", GN + "US+dollar+OR+Treasury+yields+when:1d"),
    ("google:geo", GN + "geopolitical+OR+tariffs+OR+sanctions+OR+central+bank+gold+when:1d"),
    ("google:ecb_boj", GN + "ECB+OR+%22Bank+of+Japan%22+OR+%22Bank+of+England%22+OR+PBOC+when:1d"),
]


def parse_rss(xml_bytes: bytes, source: str) -> list[dict]:
    out = []
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return out
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        pub = it.findtext("pubDate") or ""
        src = it.find("source")
        dom = (src.text.strip() if src is not None and src.text else source)
        try:
            t = pd.Timestamp(parsedate_to_datetime(pub)).tz_convert("UTC")
        except Exception:  # noqa: BLE001
            continue
        if title:
            out.append({"time": t.isoformat(), "source": dom, "headline": title})
    return out


class News:
    def __init__(self, every_s: int = 600, feeds=FEEDS, fetch=None):
        self.every, self.feeds = every_s, feeds
        self.items, self.last = [], 0.0
        self.fetch = fetch or self._fetch
        self.status = {}

    @staticmethod
    def _fetch(url: str) -> bytes:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (predict-ai)"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.read()

    def get(self, force: bool = False) -> list[dict]:
        if not force and time.time() - self.last < self.every and self.items:
            return self.items
        items = []
        for name, url in self.feeds:
            try:
                got = parse_rss(self.fetch(url), name)
                items += got
                self.status[name] = len(got)
            except Exception as e:  # noqa: BLE001
                self.status[name] = f"errore {type(e).__name__}"
        if items:
            seen, uniq = set(), []
            for x in sorted(items, key=lambda r: r["time"], reverse=True):
                k = x["headline"].lower()[:80]
                if k not in seen:
                    seen.add(k)
                    uniq.append(x)
            self.items = uniq[:120]
        self.last = time.time()
        return self.items


COT_URL = ("https://publicreporting.cftc.gov/resource/6dca-aqww.json?$where=market_and_exchange_names%20like%20"
           "'GOLD%20-%20COMMODITY%20EXCHANGE%25'&$order=report_date_as_yyyy_mm_dd%20DESC&$limit=12")


def cot_summary(rows: list) -> dict:
    """CFTC Commitments of Traders, gold futures (weekly, free): net position of the big speculators (non
    commercial) and its change; extreme readings are often contrarian."""
    out = []
    for r in rows or []:
        try:
            lo, sh = float(r["noncomm_positions_long_all"]), float(r["noncomm_positions_short_all"])
            oi = float(r["open_interest_all"])
            out.append({"data": str(r["report_date_as_yyyy_mm_dd"])[:10], "netto_speculatori": int(lo - sh),
                        "netto_pct_open_interest": round(100 * (lo - sh) / oi, 1) if oi else None})
        except (KeyError, ValueError, TypeError):
            continue
    if not out:
        return {"disponibile": False}
    last = out[0]
    prev = out[1] if len(out) > 1 else None
    nets = [x["netto_speculatori"] for x in out]
    return {"disponibile": True, "ultimo": last,
            "variazione_settimana": last["netto_speculatori"] - prev["netto_speculatori"] if prev else None,
            "posizione_nelle_ultime_12_settimane_pct": round(100 * (last["netto_speculatori"] - min(nets)) /
                                                             max(1, max(nets) - min(nets))),
            "nota": "grandi speculatori sui future oro COMEX (CFTC, settimanale)"}


class Positioning:
    """Weekly/daily data, cached for 12 hours. Retail sentiment and ETF flows have no reliable free source without
    an account: declared as not available instead of guessed."""

    def __init__(self, fetch=None, every_s: int = 12 * 3600):
        self.fetch = fetch or News._fetch
        self.every, self.last, self.data = every_s, 0.0, {}

    def get(self) -> dict:
        if self.data and time.time() - self.last < self.every:
            return self.data
        import json  # noqa: PLC0415
        try:
            cot = cot_summary(json.loads(self.fetch(COT_URL).decode("utf-8", errors="ignore")))
        except Exception:  # noqa: BLE001
            cot = self.data.get("cot_oro", {"disponibile": False})
        self.data = {"cot_oro": cot, "sentiment_retail": "non disponibile gratis senza account",
                     "etf_gld": "non disponibile gratis in formato leggibile",
                     "banche_centrali": "vedi notizie (acquisti di oro delle banche centrali)"}
        self.last = time.time()
        return self.data
