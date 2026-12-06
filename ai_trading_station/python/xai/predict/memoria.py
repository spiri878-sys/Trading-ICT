"""Market memory and self-learning statistics for XAUUSD PREDICT AI.

1. market_memory(): how gold behaved in the past (the broker's own history) in typical situations: London breaking the
   Asian high/low, New York opening with high volatility, a liquidity sweep before a reversal, dollar up with yields
   down. Computed once a day, only on closed bars, numbers in ATR so they compare across years.
2. conditions_now(): which of those situations (and which session / phase / volatility) are true right now: they are
   saved with every BUY/SELL and every discarded idea.
3. own_stats(): win rate and average R of the bot's OWN trades and followed ideas, split by condition: the best and
   the worst setups, and the recurring mistakes. A condition counts only with at least MIN_CASES cases.
4. manual_guard(): the Friday manual is a new "version"; the previous one is kept as the stable version and comes
   back automatically if the new one does worse on enough trades. Lot and stop rules are in the code, never in the
   manual: learning can never mean bigger lots or chasing losses.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import sessions, ta

MIN_CASES = 5


def _r(x, n=2):
    try:
        return None if x is None or not np.isfinite(float(x)) else round(float(x), n)
    except (TypeError, ValueError):
        return None


def _summary(moves: list, label: str) -> dict:
    """moves: outcome in ATR in the direction of the setup (positive = it worked)."""
    if len(moves) < MIN_CASES:
        return {"casi": len(moves), "nota": "pochi casi"}
    a = np.array(moves, float)
    return {"casi": len(a), "riuscita_pct": _r(100 * (a > 0).mean(), 0), "mossa_media_atr": _r(a.mean()),
            "mediana_atr": _r(np.median(a)), "significa": label}


def london_breaks_asia(m15: pd.DataFrame, hours_after: int = 4) -> dict:
    """Days where London (07-10 UTC) breaks the Asian (00-07 UTC) high or low: does the break continue?"""
    if m15 is None or len(m15) < 2000:
        return {"casi": 0}
    a = ta.atr(m15)
    up, dn = [], []
    for day, g in m15.groupby(m15.index.normalize()):
        asia = g[(g.index >= day) & (g.index < day + pd.Timedelta(hours=7))]
        lon = g[(g.index >= day + pd.Timedelta(hours=7)) & (g.index < day + pd.Timedelta(hours=10))]
        if len(asia) < 20 or len(lon) < 8:
            continue
        hi, lo = asia["high"].max(), asia["low"].min()
        for side, lvl, store in ((1, hi, up), (-1, lo, dn)):
            hit = lon[(lon["high"] > lvl)] if side > 0 else lon[(lon["low"] < lvl)]
            if hit.empty:
                continue
            t0 = hit.index[0]
            later = m15[(m15.index > t0) & (m15.index <= t0 + pd.Timedelta(hours=hours_after))]
            atr0 = float(a.loc[t0]) if t0 in a.index else np.nan
            if later.empty or not atr0:
                continue
            store.append(side * (float(later["close"].iloc[-1]) - lvl) / atr0)
            break                                          # only the first break of the day
    return {"rompe_massimo_asia": _summary(up, "dopo la rottura del massimo asiatico, quanto continua su in 4 ore"),
            "rompe_minimo_asia": _summary(dn, "dopo la rottura del minimo asiatico, quanto continua giu in 4 ore")}


def ny_open_volatility(m15: pd.DataFrame) -> dict:
    """New York first hour (13-14 UTC) with a range > 1.5x its 20-day average: does the first-hour direction hold?"""
    if m15 is None or len(m15) < 2000:
        return {"casi": 0}
    a = ta.atr(m15)
    rows = []
    for day, g in m15.groupby(m15.index.normalize()):
        h = g[(g.index >= day + pd.Timedelta(hours=13)) & (g.index < day + pd.Timedelta(hours=14))]
        if len(h) < 3:
            continue
        rows.append((day, float(h["high"].max() - h["low"].min()), float(h["close"].iloc[-1] - h["open"].iloc[0]),
                     h.index[-1]))
    if len(rows) < 40:
        return {"casi": 0}
    rng = pd.Series([r[1] for r in rows])
    avg = rng.rolling(20).mean().shift(1)
    out = []
    for k, (day, r, d, t_end) in enumerate(rows):
        if np.isnan(avg.iloc[k]) or r <= 1.5 * avg.iloc[k] or d == 0:
            continue
        later = m15[(m15.index > t_end) & (m15.index <= t_end + pd.Timedelta(hours=4))]
        atr0 = float(a.loc[t_end]) if t_end in a.index else np.nan
        if later.empty or not atr0:
            continue
        out.append(np.sign(d) * (float(later["close"].iloc[-1]) - float(m15.loc[t_end, "close"])) / atr0)
    return {"ny_apre_con_alta_volatilita": _summary(out, "dopo una prima ora di New York molto ampia, quanto "
                                                         "continua nella stessa direzione in 4 ore")}


def sweep_reversal(h1: pd.DataFrame, bars: int = 8) -> dict:
    """H1 liquidity sweeps (wick beyond a swing, close back inside): how often the reversal follows."""
    if h1 is None or len(h1) < 500:
        return {"casi": 0}
    st = ta.analyse_structure(h1.iloc[-6000:])
    w = h1.iloc[-6000:]
    a = ta.atr(w)
    out = []
    for s in st.sweeps:
        i = s["i"]
        if i + bars >= len(w) or not a.iloc[i]:
            continue
        out.append(s["dir"] * (float(w["close"].iloc[i + bars]) - float(w["close"].iloc[i])) / float(a.iloc[i]))
    return {"sweep_poi_inversione": _summary(out, "dopo uno sweep di liquidita' su H1, quanto va nel verso "
                                                  "dell'inversione in 8 ore")}


def dollar_yields(h1: pd.DataFrame, markets_h1: dict, hours: int = 4) -> dict:
    """Windows where the dollar index rose and US yields fell (or the opposite): what gold did next."""
    dxy = markets_h1.get("DXY") if markets_h1 else None
    yld = (markets_h1.get("US10Y") if markets_h1 else None)
    if dxy is None or yld is None or h1 is None or len(dxy) < 300 or len(yld) < 300:
        return {"dollaro_su_rendimenti_giu": {"casi": 0, "nota": "il broker non fornisce DXY e rendimenti USA"}}
    j = pd.concat({"g": h1["close"], "d": dxy["close"], "y": yld["close"]}, axis=1).dropna()
    a = ta.atr(h1).reindex(j.index)
    cd, cy = j["d"].pct_change(hours), j["y"].pct_change(hours)
    fut = (j["g"].shift(-hours) - j["g"]) / a
    m1 = (cd > 0.001) & (cy < -0.001)
    m2 = (cd < -0.001) & (cy > 0.001)
    return {"dollaro_su_rendimenti_giu": _summary(list(fut[m1].dropna()), "oro nelle 4 ore dopo (positivo = sale)"),
            "dollaro_giu_rendimenti_su": _summary(list(fut[m2].dropna()), "oro nelle 4 ore dopo (positivo = sale)")}


def market_memory(m15: pd.DataFrame, h1: pd.DataFrame, markets_h1: dict | None = None) -> dict:
    out = {}
    for f, args in ((london_breaks_asia, (m15,)), (ny_open_volatility, (m15,)), (sweep_reversal, (h1,)),
                    (dollar_yields, (h1, markets_h1 or {}))):
        try:
            out.update(f(*args))
        except Exception as e:  # noqa: BLE001 - one study failing must not stop the others
            out[f.__name__] = {"errore": type(e).__name__}
    out["nota"] = "storico del broker, mosse in ATR; i dati macro sono in statistiche_eventi"
    return out


def conditions_now(frames: dict, markets_m15: dict | None, now: pd.Timestamp, cal: list | None) -> dict:
    """Tags of the current situation (saved with every trade / idea for the self-learning statistics)."""
    c = {"sessione": sessions.primary(now)}
    h1, m15 = frames.get("H1"), frames.get("M15")
    if h1 is not None and len(h1) > 120:
        from . import fascicolo as F  # noqa: PLC0415 - avoid an import cycle
        b = F.tf_block("H1", h1)
        ph = b.get("fase") or {}
        c["fase"] = str(ph.get("fase_possibile") or ph.get("regime", "")).split(" (")[0]
        c["volatilita"] = ph.get("volatilita", "")
        sw = (b.get("liquidita") or {}).get("ultimo_sweep")
        c["sweep_recente"] = "si" if sw and sw.get("barre_fa", 99) <= 6 else "no"
    if m15 is not None and len(m15):
        day = now.normalize()
        asia = m15[(m15.index >= day) & (m15.index < day + pd.Timedelta(hours=7))]
        after = m15[m15.index >= day + pd.Timedelta(hours=7)]
        if len(asia) >= 8 and len(after):
            c["londra_rompe_asia"] = ("massimo" if after["high"].max() > asia["high"].max() else
                                      "minimo" if after["low"].min() < asia["low"].min() else "no")
    if markets_m15 and "DXY" in markets_m15 and "US10Y" in markets_m15:
        try:
            d = markets_m15["DXY"]["close"]
            y = markets_m15["US10Y"]["close"]
            dd, dy = d.iloc[-1] / d.iloc[-17] - 1, y.iloc[-1] / y.iloc[-17] - 1
            c["dollaro_rendimenti"] = f"{'dxy_su' if dd > 0 else 'dxy_giu'}_{'rend_su' if dy > 0 else 'rend_giu'}"
        except Exception:  # noqa: BLE001
            pass
    if cal:
        near = [e for e in cal if e.impact == "ROSSO" and abs((e.t - now).total_seconds()) <= 3 * 3600]
        c["dato_rosso_vicino"] = "si" if near else "no"
    return c


def _parse_tags(s) -> dict:
    out = {}
    for part in str(s or "").split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def tags_text(c: dict) -> str:
    return ";".join(f"{k}={v}" for k, v in c.items() if v not in (None, ""))


def own_stats(trades: pd.DataFrame, ideas: list) -> dict:
    """The bot's own results split by condition (trades + followed ideas that have an outcome)."""
    rows = []
    if trades is not None and not trades.empty and "condizioni" in trades:
        for _, t in trades.iterrows():
            R = pd.to_numeric(t.get("R"), errors="coerce")
            if pd.notna(R):
                rows.append((_parse_tags(t.get("condizioni")), float(R), str(t.get("verso", ""))))
    for i in ideas or []:
        if i.get("R") is not None and i.get("condizioni"):
            rows.append((_parse_tags(i["condizioni"]), float(i["R"]), "BUY" if i.get("dir", 0) > 0 else "SELL"))
    if not rows:
        return {"casi": 0, "nota": "ancora nessun risultato: le statistiche nascono con i primi trade e idee seguite"}
    groups = {}
    for tags, R, side in rows:
        for k, v in list(tags.items()) + [("verso", side)]:
            groups.setdefault(f"{k}={v}", []).append(R)
    table = []
    for k, rs in groups.items():
        if len(rs) >= MIN_CASES:
            a = np.array(rs)
            table.append({"condizione": k, "casi": len(a), "vinti_pct": _r(100 * (a > 0).mean(), 0), "R_medio": _r(a.mean())})
    table.sort(key=lambda x: x["R_medio"], reverse=True)
    return {"casi": len(rows), "migliori": table[:4], "peggiori": [x for x in table[::-1] if x["R_medio"] < 0][:4],
            "nota": f"conta solo con almeno {MIN_CASES} casi; le peggiori sono gli errori ricorrenti da evitare"}


def manual_guard(history: list, trades: pd.DataFrame, new_manual: list, week: str, min_trades: int = 8) -> tuple[list, list, str]:
    """Versioned manual. history: [{"settimana", "manuale", "dal"}] (last = current). Returns (manual_to_use,
    new_history, note). If the current version did worse than the previous stable one on >= min_trades trades each,
    the stable version comes back; otherwise the new Friday manual becomes the current version."""
    history = list(history or [])
    note = ""
    if len(history) >= 2 and trades is not None and not trades.empty and "chiusa" in trades:
        ch = pd.to_datetime(trades["chiusa"], utc=True, errors="coerce")
        R = pd.to_numeric(trades["R"], errors="coerce")
        cur, prev = history[-1], history[-2]
        r_cur = R[ch >= pd.Timestamp(cur["dal"])].dropna()
        r_prev = R[(ch >= pd.Timestamp(prev["dal"])) & (ch < pd.Timestamp(cur["dal"]))].dropna()
        if len(r_cur) >= min_trades and len(r_prev) >= min_trades and r_cur.mean() < r_prev.mean() - 0.1:
            note = (f"versione {cur['settimana']} peggiore ({r_cur.mean():+.2f}R contro {r_prev.mean():+.2f}R): "
                    f"torno alla versione stabile {prev['settimana']}")
            history.append({**prev, "dal": str(pd.Timestamp.now(tz="UTC")), "ripristino_di": prev["settimana"]})
            return prev["manuale"], history[-8:], note
    history.append({"settimana": week, "manuale": new_manual, "dal": str(pd.Timestamp.now(tz="UTC"))})
    return new_manual, history[-8:], note
