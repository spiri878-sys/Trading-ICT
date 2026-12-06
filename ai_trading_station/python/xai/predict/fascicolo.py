"""Phase A of XAUUSD PREDICT AI: the dossier (fascicolo) the AI trader reads at every wake-up.

Everything here is CAUSAL (closed bars / events already published at `now`) and deterministic; no AI is called.
Blocks:
- tf_block / timeframes: the 7 timeframes M1 M5 M15 M30 H1 H4 D1 (direction, ADX, RSI, regime, last BOS/CHoCH,
  nearest open FVG / order block, last swings, ATR) + weekly high/low as context.
- intermarket_check: other pairs and markets on M5 / M15 / H1 windows, each with its usual relation to gold,
  verdict CONFERMA / NEUTRO / CONTRO for a proposed direction (and for both directions when none is proposed).
- calendar: every currency (ForexFactory free weekly feed format + MT5 calendar for the actual value), minutes to
  the next events, red events.
- news_block: sanitized headlines of the last hours (suspicious ones quarantined, never sent to the AI).
- event_reaction_stats: how gold reacted to past releases of an event (pre-drift, move after 15m/1h/4h, whether
  the first move held); the timestamps come from the MT5 calendar history (real dates, no guessed dates).
- hour_stats: typical gold behaviour by UTC hour (range, direction) on completed history.
- account_block: balance, lot chosen by the user, value of a 1 $ move: the AI knows what each stop costs.
- to_text: compact Italian text for the prompt, with a size budget.
"""
from __future__ import annotations

import json
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .. import mtf, sessions, ta
from ..news import sanitize

TF_ORDER = ["D1", "H4", "H1", "M30", "M15", "M5", "M1"]

# usual relation with gold: +1 moves with gold, -1 against gold, 0 informative only (no fixed sign)
RELATION = {"DXY": -1, "EURUSD": 1, "GBPUSD": 1, "AUDUSD": 1, "NZDUSD": 1, "USDJPY": -1, "USDCHF": -1,
            "USDCAD": -1, "USDCNH": -1, "XAGUSD": 1, "US10Y": -1, "US10Y_REAL": -1, "XAUEUR": 1, "XAUJPY": 1,
            "XAUAUD": 1, "VIX": 0, "SPX": 0, "NDX": 0, "WTI": 0, "BTC": 0}
WINDOWS = {"M5": ("5min", 3), "M15": ("15min", 4), "H1": ("1h", 4)}    # (bar, how many bars) = 15m / 1h / 4h


# ------------------------------------------------------------------ timeframes


def _round(x, d=2):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), d)


def tf_block(tf: str, df: pd.DataFrame) -> dict:
    """Reading of one timeframe on CLOSED bars."""
    r = mtf.read_tf(tf, df)
    if not r.ok:
        return {"tf": tf, "ok": False, "nota": r.note}
    win = df.iloc[-600:]
    st = ta.analyse_structure(win)
    a = float(ta.atr(df).iloc[-1])
    c = float(df["close"].iloc[-1])
    base = win.index

    def nearest(items, key_lo, key_hi):
        best = None
        for z in items:
            if z.get("state") != "OPEN":
                continue
            lo, hi = z.get(key_lo), z.get(key_hi)
            if lo is None or hi is None:
                continue
            dist = 0.0 if lo <= c <= hi else min(abs(c - lo), abs(c - hi))
            if best is None or dist < best[0]:
                best = (dist, z)
        if best is None:
            return None
        z = best[1]
        return {"dir": "rialzista" if z.get("dir", 0) > 0 else "ribassista", "da": _round(z[key_lo]),
                "a": _round(z[key_hi]), "distanza_atr": _round(best[0] / a if a else None)}

    ev = st.events[-1] if st.events else None
    sh = st.swings_high[-1] if st.swings_high else None
    sl = st.swings_low[-1] if st.swings_low else None
    return {
        "tf": tf, "ok": True, "chiusura": _round(c), "direzione": {1: "rialzo", -1: "ribasso", 0: "neutra"}[r.direction],
        "adx": _round(r.adx, 1), "rsi": _round(r.rsi, 1), "volatilita_rel": _round(r.vol_ratio), "regime": r.regime,
        "atr": _round(a),
        "ultimo_evento": ({"tipo": ev["type"], "verso": "su" if ev["dir"] > 0 else "giu", "livello": _round(ev["level"]),
                           "barre_fa": len(win) - 1 - ev["i"], "ora": str(base[ev["i"]])} if ev else None),
        "ultimo_massimo_swing": _round(sh[2]) if sh else None,
        "ultimo_minimo_swing": _round(sl[2]) if sl else None,
        "fvg_aperto_vicino": nearest(st.fvgs, "bottom", "top"),
        "order_block_vicino": nearest(st.order_blocks, "low", "high"),
        "liquidita": liquidity(win, st, c, a),
        "fase": phase(win, r.regime, r.vol_ratio, a),
        "pressione": pressure(win),
    }


def liquidity(win: pd.DataFrame, st, c: float, a: float) -> dict:
    """Where the stops are: buy-side liquidity (swing highs / equal highs above the price), sell-side liquidity
    (swing lows / equal lows below), and the last liquidity sweep / stop hunt (wick beyond a swing, close back in)."""
    n = len(win)
    highs = [x[2] for x in st.swings_high[-30:]]
    lows = [x[2] for x in st.swings_low[-30:]]
    tol = 0.1 * a if a else 0.0
    eqh = sorted({round((x + y) / 2, 2) for x, y in ta.equal_levels(highs, tol)})
    eql = sorted({round((x + y) / 2, 2) for x, y in ta.equal_levels(lows, tol)})
    above = sorted(p for p in highs if p > c)
    below = sorted((p for p in lows if p < c), reverse=True)
    sw = st.sweeps[-1] if st.sweeps else None
    return {
        "buy_side_sopra": [_round(x) for x in above[:3]],
        "sell_side_sotto": [_round(x) for x in below[:3]],
        "equal_highs": [x for x in eqh if x > c][:3], "equal_lows": [x for x in eql if x < c][-3:],
        "ultimo_sweep": ({"tipo": "stop hunt sopra (presa liquidita' buy-side)" if sw["dir"] < 0 else
                          "stop hunt sotto (presa liquidita' sell-side)", "livello": _round(sw["level"]),
                          "barre_fa": n - 1 - sw["i"], "profondita_atr": _round(sw["depth_atr"])} if sw else None),
    }


def phase(win: pd.DataFrame, regime: str, vol_ratio: float, a: float) -> dict:
    """Market phase in words: trend up/down, range, high/low volatility, and for a range after a fall or after a
    rise a possible accumulation or distribution (Wyckoff-style reading, a hint, not a certainty)."""
    c = win["close"]
    vol = "alta" if vol_ratio >= 1.4 else "bassa" if vol_ratio <= 0.7 else "normale"
    out = {"regime": regime, "volatilita": vol}
    if regime in ("RANGE", "COMPRESSION") and len(win) >= 120 and a:
        prior = float(c.iloc[-60] - c.iloc[-120])
        rng = win.iloc[-60:]
        if abs(prior) > 3 * a:
            out["fase_possibile"] = ("accumulazione (laterale dopo un calo)" if prior < 0 else
                                     "distribuzione (laterale dopo una salita)")
        out["range"] = {"max": _round(rng["high"].max()), "min": _round(rng["low"].min())}
    elif regime in ("STRONG_TREND", "WEAK_TREND"):
        out["fase_possibile"] = "trend rialzista" if float(c.iloc[-1] - c.iloc[-50]) > 0 else "trend ribassista"
    return out


def pressure(win: pd.DataFrame, n: int = 20) -> dict:
    """Buyers vs sellers on the last n bars. Real order flow does not exist on a CFD: this uses the broker tick volume
    of up vs down bars and where the bars close in their range (a proxy, declared as such)."""
    w = win.iloc[-n:]
    if not len(w):
        return {}
    rng = (w["high"] - w["low"]).replace(0, np.nan)
    pos = ((w["close"] - w["low"]) / rng).mean()
    out = {"chiusura_media_nel_range_pct": _round(100 * pos, 0) if pos == pos else None}
    if "tick_volume" in w and w["tick_volume"].sum() > 0:
        up = w.loc[w["close"] > w["open"], "tick_volume"].sum()
        out["volume_barre_su_pct"] = _round(100 * up / w["tick_volume"].sum(), 0)
    out["nota"] = "stima da volume tick e chiusure (non e' order flow reale)"
    return out


def timeframes(frames: dict) -> dict:
    """frames: tf -> CLOSED bars (UTC). Returns the 7 TF readings + the MTF summary + weekly context."""
    out = {"letture": {tf: tf_block(tf, frames[tf]) if tf in frames else {"tf": tf, "ok": False, "nota": "MANCANTE"}
                       for tf in TF_ORDER}}
    S = mtf.summarise({k: v for k, v in frames.items() if k in TF_ORDER})
    out["sintesi"] = {"punteggio": _round(S.score), "bias_d1_h4": S.bias, "allineamento": _round(S.alignment),
                      "conflitti": S.conflicts, "mancanti": S.missing}
    base = frames.get("H1") if "H1" in frames else frames.get("M15")
    if base is not None and len(base):
        wk = base.resample("W-SUN", label="right", closed="right").agg({"high": "max", "low": "min"}).dropna()
        out["settimana"] = {"corrente": {"max": _round(wk["high"].iloc[-1]), "min": _round(wk["low"].iloc[-1])},
                            "precedente": ({"max": _round(wk["high"].iloc[-2]), "min": _round(wk["low"].iloc[-2])}
                                           if len(wk) > 1 else None)}
    return out


# ------------------------------------------------------------------ other pairs / markets


def _change(df: pd.DataFrame, rule: str, n: int, now: pd.Timestamp) -> float | None:
    d = df[df.index < now]
    if len(d) < 3:
        return None
    step = pd.Series(d.index[-50:]).diff().median()
    if step > pd.Timedelta(rule):                            # data coarser than the window bar: no fake answer
        return None
    s = d["close"].resample(rule, label="left", closed="left").last().dropna()
    s = s[s.index + pd.Timedelta(rule) <= now]               # closed bars only
    if len(s) <= n:
        return None
    a, b = float(s.iloc[-1 - n]), float(s.iloc[-1])
    return (b / a - 1.0) * 100.0 if a else None


def intermarket_check(markets: dict, now: pd.Timestamp, direction: int = 0, gold: pd.DataFrame | None = None,
                      thr_pct: dict | None = None) -> dict:
    """markets: name -> intraday OHLC (UTC). For each market and window: % change and what it says for gold
    (+1 bullish for gold, -1 bearish, 0 nothing). direction: +1 BUY, -1 SELL, 0 = none proposed (both reported).
    A move smaller than the threshold is noise (0). Markets with relation 0 are shown but do not vote."""
    thr = {"M5": 0.03, "M15": 0.06, "H1": 0.12}
    thr.update(thr_pct or {})
    rows, votes = {}, []
    for name, df in markets.items():
        rel = RELATION.get(name, 0)
        row = {"relazione": {1: "con l'oro", -1: "contro l'oro", 0: "solo informativo"}[rel]}
        for w, (rule, n) in WINDOWS.items():
            ch = _change(df, rule, n, now)
            sig = 0
            if ch is not None and rel and abs(ch) >= thr[w]:
                sig = int(np.sign(ch)) * rel
            row[w] = {"var_pct": _round(ch, 3), "per_oro": sig}
            if rel:
                votes.append(sig)
        rows[name] = row
    if gold is not None:
        rows["ORO"] = {w: {"var_pct": _round(_change(gold, r, n, now), 3)} for w, (r, n) in WINDOWS.items()}
    pos, neg = votes.count(1), votes.count(-1)
    tot = len(votes)

    def verdict(d):
        if not tot or d == 0:
            return None
        pro, contro = (pos, neg) if d > 0 else (neg, pos)
        if pro >= 2 * max(contro, 1) and pro >= 0.25 * tot:
            return "CONFERMA"
        if contro >= 2 * max(pro, 1) and contro >= 0.25 * tot:
            return "CONTRO"
        return "NEUTRO"

    out = {"mercati": rows, "voti": {"rialzisti_per_oro": pos, "ribassisti_per_oro": neg, "totale": tot}}
    if direction:
        out["esito"] = verdict(direction)
        out["chi_conferma"] = [k for k, r in rows.items() if k != "ORO" and any(r[w]["per_oro"] == direction
                                                                                 for w in WINDOWS)]
        out["chi_contraddice"] = [k for k, r in rows.items() if k != "ORO" and any(r[w]["per_oro"] == -direction
                                                                                    for w in WINDOWS)]
    else:
        out["esito_buy"], out["esito_sell"] = verdict(1), verdict(-1)
    return out


# ------------------------------------------------------------------ calendar (all currencies)

FF_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
IMPACT = {"High": "ROSSO", "Medium": "ARANCIO", "Low": "GIALLO", "Holiday": "FESTIVO"}


@dataclass
class CalEvent:
    t: pd.Timestamp
    currency: str
    title: str
    impact: str
    forecast: str = ""
    previous: str = ""
    actual: str = ""


def parse_ff(items: list) -> list[CalEvent]:
    out = []
    for x in items or []:
        try:
            t = pd.Timestamp(x["date"]).tz_convert("UTC")
        except Exception:  # noqa: BLE001 - malformed row: skipped
            continue
        out.append(CalEvent(t, str(x.get("country", "")), sanitize(str(x.get("title", "")), 120).text,
                            IMPACT.get(x.get("impact", ""), str(x.get("impact", ""))),
                            str(x.get("forecast", "") or ""), str(x.get("previous", "") or ""),
                            str(x.get("actual", "") or "")))
    return sorted(out, key=lambda e: e.t)


def parse_mt5(cal: dict) -> list[CalEvent]:
    """calendar.json written by the Executor: {"events": [{"time": unix, "currency", "name", "importance",
    "forecast", "previous", "actual"}]} (importance 3 = high)."""
    imp = {3: "ROSSO", 2: "ARANCIO", 1: "GIALLO"}
    out = []
    for x in (cal or {}).get("events", []):
        try:
            t = pd.Timestamp(int(x["time"]), unit="s", tz="UTC")
        except Exception:  # noqa: BLE001
            continue
        out.append(CalEvent(t, str(x.get("currency", "")), sanitize(str(x.get("name", "")), 120).text,
                            imp.get(int(x.get("importance", 0) or 0), "GIALLO"), str(x.get("forecast", "") or ""),
                            str(x.get("previous", "") or ""), str(x.get("actual", "") or "")))
    return sorted(out, key=lambda e: e.t)


def merge_calendars(ff: list[CalEvent], mt5: list[CalEvent], tol_min: int = 2) -> list[CalEvent]:
    """FF gives every currency with forecast/previous; MT5 adds the ACTUAL value. Same currency within tol minutes
    and similar title -> one event."""
    out = list(ff)
    for m in mt5:
        hit = None
        for e in out:
            if e.currency == m.currency and abs((e.t - m.t).total_seconds()) <= tol_min * 60:
                a, b = set(e.title.lower().split()), set(m.title.lower().split())
                if a & b:
                    hit = e
                    break
        if hit:
            hit.actual = hit.actual or m.actual
            hit.forecast = hit.forecast or m.forecast
            hit.previous = hit.previous or m.previous
        else:
            out.append(m)
    return sorted(out, key=lambda e: e.t)


def fetch_ff(cache: Path, max_age_s: int = 900, url: str = FF_URL) -> list:
    """Free weekly calendar, cached (the feed asks for few requests). On error returns the cached copy (or [])."""
    try:
        if cache.exists() and time.time() - cache.stat().st_mtime < max_age_s:
            return json.loads(cache.read_text())
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(data))
        return data
    except Exception:  # noqa: BLE001 - calendar is context: never blocks the dossier
        return json.loads(cache.read_text()) if cache.exists() else []


def calendar_block(events: list[CalEvent], now: pd.Timestamp, past_h: int = 6, ahead_h: int = 36,
                   min_impact: tuple = ("ROSSO", "ARANCIO")) -> dict:
    def row(e):
        m = int(round((e.t - now).total_seconds() / 60))
        return {"ora_utc": e.t.strftime("%a %d/%m %H:%M"), "minuti": m, "valuta": e.currency, "evento": e.title,
                "impatto": e.impact, "previsto": e.forecast, "precedente": e.previous, "uscito": e.actual}

    rec = [row(e) for e in events if now - pd.Timedelta(hours=past_h) <= e.t <= now and e.impact in min_impact]
    nxt = [row(e) for e in events if now < e.t <= now + pd.Timedelta(hours=ahead_h) and e.impact in min_impact]
    red = [r for r in nxt if r["impatto"] == "ROSSO"]
    return {"usciti_ultime_ore": rec, "prossimi": nxt[:25], "prossimo_rosso": red[0] if red else None,
            "valute_coinvolte": sorted({r["valuta"] for r in nxt}), "disponibile": bool(events)}


# ------------------------------------------------------------------ news


def news_block(items: list[dict], now: pd.Timestamp, max_age_h: int = 6, max_items: int = 20) -> dict:
    """items: {"time": iso/unix, "source": str, "headline": str}. Suspicious headlines are quarantined."""
    ok, quarantine = [], []
    for x in items or []:
        try:
            t = pd.Timestamp(x["time"], unit="s", tz="UTC") if isinstance(x["time"], (int, float)) \
                else pd.Timestamp(x["time"]).tz_convert("UTC")
        except Exception:  # noqa: BLE001
            continue
        if t > now or now - t > pd.Timedelta(hours=max_age_h):
            continue
        s = sanitize(str(x.get("headline", "")), 220)
        if s.suspicious:
            quarantine.append({"fonte": x.get("source", ""), "flags": s.flags})
            continue
        ok.append({"minuti_fa": int((now - t).total_seconds() // 60), "fonte": sanitize(str(x.get("source", "")), 40).text,
                   "titolo": s.text})
    ok.sort(key=lambda r: r["minuti_fa"])
    return {"titoli": ok[:max_items], "in_quarantena": len(quarantine)}


# ------------------------------------------------------------------ statistics from our own gold data


def event_reaction_stats(gold_m15: pd.DataFrame, times: list, pre_h: int = 4) -> dict:
    """Reaction of gold to past releases at the given UTC timestamps (real dates from the MT5 calendar history).
    For each release: drift in the pre_h hours before, move after 15m / 1h / 4h ($ and in units of the
    pre-release ATR M15), and whether the direction of the first 15 minutes held at 4h."""
    g = gold_m15.sort_index()
    a = ta.atr(g)
    rows = []
    for t in times:
        t = pd.Timestamp(t)
        t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
        before = g[g.index < t]
        after = g[g.index >= t]
        if len(before) < 20 or len(after) < 16:
            continue
        p0 = float(before["close"].iloc[-1])
        atr0 = float(a.loc[before.index[-1]])
        pre = g[(g.index >= t - pd.Timedelta(hours=pre_h)) & (g.index < t)]
        r = {"t": str(t), "pre": float(p0 - pre["open"].iloc[0]) if len(pre) else np.nan}
        for lab, n in (("15m", 1), ("1h", 4), ("4h", 16)):
            r[lab] = float(after["close"].iloc[n - 1] - p0)
        r["atr"] = atr0
        r["tiene"] = bool(np.sign(r["15m"]) == np.sign(r["4h"]) and r["15m"] != 0)
        rows.append(r)
    if not rows:
        return {"casi": 0}
    d = pd.DataFrame(rows)
    up = (d["15m"] > 0).mean()
    return {"casi": len(d), "primo_scatto_su_pct": _round(100 * up, 0),
            "mossa_media_assoluta_$": {k: _round(d[k].abs().mean()) for k in ("15m", "1h", "4h")},
            "mossa_mediana_in_atr_15m": _round((d["15m"].abs() / d["atr"]).median()),
            "primo_scatto_tiene_4h_pct": _round(100 * d["tiene"].mean(), 0),
            "deriva_prima_media_$": _round(d["pre"].mean()),
            "ultimi": d.tail(6)[["t", "pre", "15m", "1h", "4h"]].round(2).to_dict("records")}


def hour_stats(gold_h1: pd.DataFrame, years: int = 3) -> dict:
    """Typical behaviour of gold per UTC hour on the last `years` of completed H1 bars: mean range ($), share of
    up bars, mean range relative to the day's mean (how 'alive' the hour is)."""
    g = gold_h1[gold_h1.index >= gold_h1.index[-1] - pd.Timedelta(days=365 * years)]
    rng = g["high"] - g["low"]
    rel = rng / rng.groupby(g.index.normalize()).transform("mean")
    up = (g["close"] > g["open"]).astype(float)
    hrs = g.index.hour
    out = {}
    for h in range(24):
        m = hrs == h
        if m.sum() < 50:
            continue
        out[f"{h:02d}"] = {"range_medio_$": _round(rng[m].mean()), "vivacita": _round(rel[m].mean()),
                           "candele_su_pct": _round(100 * up[m].mean(), 0)}
    return out


# ------------------------------------------------------------------ account


def account_block(balance: float, lot: float, currency: str = "EUR", contract_oz: float = 100.0,
                  open_position: dict | None = None) -> dict:
    """The lot is the user's: never changed here. Only facts so the AI knows what a stop costs."""
    v = lot * contract_oz
    return {"saldo": _round(balance), "valuta_conto": currency, "lotto_utente": lot,
            "valore_movimento_1$": _round(v), "costo_stop_10$": _round(10 * v), "costo_stop_20$": _round(20 * v),
            "stop_che_vale_tutto_il_conto_$": _round(balance / v) if v else None,
            "posizione_aperta": open_position}


# ------------------------------------------------------------------ the dossier


def build(now: pd.Timestamp, frames: dict, markets: dict | None = None, calendar: list[CalEvent] | None = None,
          news: list[dict] | None = None, account: dict | None = None, extra: dict | None = None,
          direction: int = 0) -> dict:
    """Assembles the dossier. Missing parts are declared (never invented)."""
    f = {"versione": "A1", "ora_utc": str(now), "sessione": sessions.primary(now)}
    f["timeframe"] = timeframes(frames)
    base = frames.get("M15") if "M15" in frames else frames.get("H1")
    f["sessioni_oggi"] = sessions.session_ranges(base, now) if base is not None else {}
    f["altri_mercati"] = intermarket_check(markets, now, direction, frames.get("M5")) if markets else {"nota": "MANCANTE"}
    f["calendario"] = calendar_block(calendar, now) if calendar else {"disponibile": False}
    f["notizie"] = news_block(news, now) if news is not None else {"nota": "MANCANTE"}
    f["conto"] = account or {"nota": "MANCANTE"}
    f.update(extra or {})
    f["mancanti"] = [k for k in ("altri_mercati", "calendario", "notizie", "conto")
                     if isinstance(f[k], dict) and (f[k].get("nota") == "MANCANTE" or f[k].get("disponibile") is False)]
    return f


def to_text(f: dict, max_chars: int = 14000) -> str:
    """Compact JSON for the prompt (Italian keys). Cut from the least important blocks when over budget."""
    order = ["ora_utc", "sessione", "conto", "calendario", "timeframe", "sessioni_oggi", "altri_mercati", "notizie",
             "racconto", "piano", "statistiche_eventi", "statistiche_orario", "casi_simili", "lezioni", "mancanti"]
    keys = [k for k in order if k in f] + [k for k in f if k not in order and k != "versione"]
    d = {k: f[k] for k in keys}
    s = json.dumps(d, ensure_ascii=False, separators=(",", ":"), default=str)
    drop = ["statistiche_orario", "casi_simili", "notizie", "sessioni_oggi"]
    while len(s) > max_chars and drop:
        k = drop.pop(0)
        if k in d:
            d[k] = "TAGLIATO_PER_SPAZIO"
            s = json.dumps(d, ensure_ascii=False, separators=(",", ":"), default=str)
    return s


# ------------------------------------------------------------------ similar past situations (from the broker's history)


def _features(h1: pd.DataFrame) -> pd.DataFrame:
    c = h1["close"]
    a = ta.atr(h1)
    hi20 = h1["high"].rolling(120).max()
    lo20 = h1["low"].rolling(120).min()
    f = pd.DataFrame({
        "r4": (c - c.shift(4)) / a, "r24": (c - c.shift(24)) / a, "r120": (c - c.shift(120)) / a,
        "pos": (c - lo20) / (hi20 - lo20).replace(0, np.nan), "vol": a / a.rolling(500).mean(),
        "ema": (ta.ema(c, 20) - ta.ema(c, 100)) / a,
    }, index=h1.index)
    return f


def similar_cases(h1: pd.DataFrame, k: int = 40, horizons=(4, 24)) -> dict:
    """The k past H1 situations most similar to now (momentum 4h/1d/5d, position in the 5-day range, volatility,
    trend) and what gold did next (in ATR and $). Only CLOSED history; the last 5 days are excluded as candidates."""
    if h1 is None or len(h1) < 1500:
        return {"casi": 0}
    f = _features(h1).dropna()
    if len(f) < 800:
        return {"casi": 0}
    a = ta.atr(h1).reindex(f.index)
    cur = f.iloc[-1]
    hist = f.iloc[:-(120 + max(horizons))]
    z = (hist - hist.mean()) / hist.std().replace(0, 1)
    zc = (cur - hist.mean()) / hist.std().replace(0, 1)
    d = np.sqrt(((z - zc) ** 2).sum(axis=1))
    idx = d.nsmallest(k * 4).index
    chosen = []
    for t in idx:                                       # avoid near-duplicates (same episode)
        if all(abs((t - u).total_seconds()) > 12 * 3600 for u in chosen):
            chosen.append(t)
        if len(chosen) >= k:
            break
    c = h1["close"]
    pos = {t: c.index.get_loc(t) for t in chosen}
    out = {"casi": len(chosen), "simili_a": {kk: round(float(v), 2) for kk, v in cur.items()}}
    for hz in horizons:
        mv = np.array([(c.iloc[pos[t] + hz] - c.iloc[pos[t]]) / a.loc[t] for t in chosen])
        usd = np.array([c.iloc[pos[t] + hz] - c.iloc[pos[t]] for t in chosen])
        out[f"dopo_{hz}h"] = {"su_pct": round(100 * float((mv > 0).mean())), "media_atr": round(float(mv.mean()), 2),
                              "mediana_$": round(float(np.median(usd)), 1)}
    out["esempi"] = [str(t)[:16] for t in chosen[:5]]
    return out


def reopen_info(m1: pd.DataFrame | None, now: pd.Timestamp, tick: dict | None = None, point: float = 0.01,
                pause_min: int = 45, lookback_h: int = 36) -> dict:
    """Market reopening (weekend or daily pause): close before the pause, first price after, gap in $, whether the gap
    is already filled, minutes since reopening, and the current spread compared with the usual one."""
    out: dict = {"riapertura_recente": False}
    if m1 is None or len(m1) < 3:
        return out
    idx = m1.index
    start = int(idx.searchsorted(now - pd.Timedelta(hours=lookback_h)))
    recent = m1.iloc[max(start - 1, 0):]           # keep the bar before the window: the pause may start before it
    if len(recent) >= 2:
        gaps = recent.index.to_series().diff()
        brk = gaps[gaps > pd.Timedelta(minutes=pause_min)]
        if len(brk):
            t_open = brk.index[-1]
            pos = m1.index.get_loc(t_open)
            before = m1.iloc[pos - 1]
            after = m1.iloc[pos:]
            gap = float(after["open"].iloc[0]) - float(before["close"])
            filled = bool((after["low"].min() <= float(before["close"])) if gap > 0 else
                          (after["high"].max() >= float(before["close"])))
            out = {"riapertura_recente": True, "ora_riapertura_utc": str(t_open),
                   "minuti_da_riapertura": int((now - t_open).total_seconds() // 60),
                   "pausa_ore": round((t_open - m1.index[pos - 1]).total_seconds() / 3600, 1),
                   "chiusura_prima_della_pausa": round(float(before["close"]), 2),
                   "primo_prezzo_dopo": round(float(after["open"].iloc[0]), 2),
                   "gap_dollari": round(gap, 2), "gap_riempito": filled if abs(gap) > 0 else True}
    if tick and "spread" in m1.columns:
        usual = float(m1["spread"].iloc[-1000:].median()) * point
        now_sp = float(tick["ask"] - tick["bid"])
        out["spread_ora"] = round(now_sp, 2)
        out["spread_normale"] = round(usual, 2)
        out["spread_anomalo"] = bool(usual > 0 and now_sp > 3 * usual)
    return out
