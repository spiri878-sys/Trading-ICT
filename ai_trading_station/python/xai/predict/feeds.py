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
