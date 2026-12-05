"""MEGA RICERCA: ~60 metodologie d'ingresso (Wyckoff, price action, indicatori classici, livelli, ICT, sessioni)
sull'oro M15 e H1, con filtri di trend/sessione e 4 obiettivi. SOLO RICERCA.

Regole (lato acquisto; la vendita e' lo specchio). Tutto con barre CHIUSE, ingresso all'apertura della barra dopo.
  WYCKOFF  SPRING/UPTHRUST (falsa rottura del range di 96 barre con volume tick sotto la media, chiusura dentro),
           SOS_LPS (rottura del range con volume > 1,5x, poi ritorno sul bordo che tiene), CLIMAX (volume > 3x,
           coda lunga all'estremo di 20 barre), ABSORB (volume alto, candela piccola al minimo di 20 barre)
  PRICE ACTION  PIN_BAR, INSIDE_BREAK, ENGULF_LEVEL, TURTLE_SOUP (2B), NR7_BREAK, THREE_BAR, OUTSIDE_REV, ROUND_10
  INDICATORI  MACD_CROSS, MACD_ZERO, STOCH_CROSS, RSI2 (Connors, col trend EMA200), RSI_DIV, BB_SQUEEZE, BB_REVERT,
           KELTNER, DONCHIAN20 (=MOMO_BREAK), DONCHIAN55 (Turtle), SUPERTREND, ICHI_TK, KUMO_BREAK, PSAR, DI_CROSS,
           CCI_100, WILLR, EMA_9_21, EMA_20_50, HEIKIN, ZSCORE_REV
  LIVELLI  PIVOT_S1 (rimbalzo), PIVOT_R1 (rottura), CAMA_L3 (rimbalzo Camarilla), CAMA_H4 (rottura), PDH_BREAK,
           PWH_BREAK (massimo settimana prima), LONDON_ORB, LW_VOLBREAK (Larry Williams), FIB618_PD, VWAP_RECLAIM,
           VWAP_2SD (rimbalzo dalla banda)
  ICT/SESSIONI  FVG_RETEST, OB_RETEST, SWEEP_MSS, BOS, OTE, SILVER_BULLET, NY_ORB, ASIA_BREAK, ASIA_SWEEP, PD_SWEEP,
           PULLBACK_EMA20
Stop: strutturale (minimo/massimo delle ultime 6 barre +/- 0,1 ATR, tra 0,5 e 3 ATR) o quello della regola.
Filtri: none, d1, d1_h4, killzone (2-5 e 7-11 NY), kz_d1. Obiettivi 1/1,5/2/3 R; chiusura dopo 8 ore.
Costi 0,29 $ a giro a 4000 $ (proporzionali). Criteri FISSATI PRIMA (severi perche' si provano ~2.400 combinazioni):
  scoperta 2012-19 >= +0,05 R e n >= 150; conferma 2020-22 >= +0,05 R e n >= 50; con costi DOPPI ancora > 0 in
  entrambi; poi portafoglio scelto SOLO su scoperta+conferma; la prova finale 2023-26 si guarda alla fine.

Uso: python scripts/mega_search.py --dir CARTELLA_CSV -> research/mega_search.json + research/MEGA_SEARCH.md
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import ict_search as S  # noqa: E402
from xai import intraday as ID  # noqa: E402
from xai import ta  # noqa: E402

TPS = (1.0, 1.5, 2.0, 3.0)
HOLD_H = 8                         # hours


def cross_up(a, b):
    return (a > b) & (np.r_[np.nan, a[:-1]] <= np.r_[np.nan, b[:-1]])


def cross_dn(a, b):
    return (a < b) & (np.r_[np.nan, a[:-1]] >= np.r_[np.nan, b[:-1]])


def prev(a, k=1):
    return np.r_[np.full(k, np.nan), a[:-k]]


def supertrend(g, n=10, m=3.0):
    h, l, c = (g[k].to_numpy() for k in ("high", "low", "close"))
    a = ta.atr(g, n).to_numpy()
    mid = (h + l) / 2
    ub, lb = mid + m * a, mid - m * a
    d = np.zeros(len(c))
    fu, fl = ub.copy(), lb.copy()
    for i in range(1, len(c)):
        fu[i] = ub[i] if (ub[i] < fu[i - 1] or c[i - 1] > fu[i - 1] or not np.isfinite(fu[i - 1])) else fu[i - 1]
        fl[i] = lb[i] if (lb[i] > fl[i - 1] or c[i - 1] < fl[i - 1] or not np.isfinite(fl[i - 1])) else fl[i - 1]
        d[i] = 1 if c[i] > fu[i - 1] else (-1 if c[i] < fl[i - 1] else d[i - 1])
    return d


def psar(g, step=0.02, mx=0.2):
    h, l = g["high"].to_numpy(), g["low"].to_numpy()
    n = len(h)
    d = np.zeros(n)
    up, sar, ep, af = True, l[0], h[0], step
    for i in range(1, n):
        sar = sar + af * (ep - sar)
        if up:
            sar = min(sar, l[i - 1], l[i - 2] if i > 1 else l[i - 1])
            if l[i] < sar:
                up, sar, ep, af = False, ep, l[i], step
            elif h[i] > ep:
                ep, af = h[i], min(af + step, mx)
        else:
            sar = max(sar, h[i - 1], h[i - 2] if i > 1 else h[i - 1])
            if h[i] > sar:
                up, sar, ep, af = True, ep, h[i], step
            elif l[i] < ep:
                ep, af = l[i], min(af + step, mx)
        d[i] = 1 if up else -1
    return d


def daily_levels(g, x):
    """Previous NY-close day levels (pivots, Camarilla, open of the day), previous week high/low; mapped per bar."""
    day = x["day"]
    d = g.groupby(day).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"))
    P = (d["high"] + d["low"] + d["close"]) / 3
    rng = d["high"] - d["low"]
    lv = pd.DataFrame({"P": P, "R1": 2 * P - d["low"], "S1": 2 * P - d["high"],
                       "H3": d["close"] + rng * 1.1 / 4, "L3": d["close"] - rng * 1.1 / 4,
                       "H4": d["close"] + rng * 1.1 / 2, "L4": d["close"] - rng * 1.1 / 2, "rng": rng}).shift(1)
    lv["dopen"] = d["open"]
    out = {k: lv[k].reindex(day).to_numpy() for k in lv}
    wk = pd.Series(pd.to_datetime(day.to_numpy()), index=g.index).dt.to_period("W-FRI")
    w = g.groupby(wk.to_numpy()).agg(high=("high", "max"), low=("low", "min")).shift(1)
    out["pwh"] = w["high"].reindex(wk.to_numpy()).to_numpy()
    out["pwl"] = w["low"].reindex(wk.to_numpy()).to_numpy()
    return out


def all_rules(g, x, vol, bars_per_hour):
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = x["atr"].to_numpy()
    cs = g["close"]
    bull, bear = c > o, c < o
    rng = h - l
    R = {}
    _, sl_l, sl_s = ID.signals(g, x)

    def add(name, lg, sh, st_l=None, st_s=None):
        lg = np.nan_to_num(lg, nan=0).astype(bool)
        sh = np.nan_to_num(sh, nan=0).astype(bool) & ~lg
        s = np.where(lg, 1, np.where(sh, -1, 0))
        sd = np.where(s == 1, sl_l if st_l is None else st_l, sl_s if st_s is None else st_s)
        R[name] = (s, sd)

    with np.errstate(invalid="ignore", divide="ignore"):
        vavg = pd.Series(vol).rolling(20 * bars_per_hour // 4 + 20).mean().to_numpy()
        hh20, ll20 = prev(pd.Series(h).rolling(20).max().to_numpy()), prev(pd.Series(l).rolling(20).min().to_numpy())
        # ---------------- WYCKOFF ----------------
        W = 96 if bars_per_hour == 4 else 48
        rh = prev(pd.Series(h).rolling(W).max().to_numpy(), 3)
        rl = prev(pd.Series(l).rolling(W).min().to_numpy(), 3)
        tr_ok = (rh - rl) < 8 * a
        add("WY_SPRING", tr_ok & (l < rl) & (c > rl) & bull & (vol < vavg), tr_ok & (h > rh) & (c < rh) & bear & (vol < vavg),
            c - (l - 0.1 * a), (h + 0.1 * a) - c)
        sos_up = pd.Series(np.where(tr_ok & (c > rh) & (vol > 1.5 * vavg), rh, np.nan)).ffill(limit=12).to_numpy()
        sos_dn = pd.Series(np.where(tr_ok & (c < rl) & (vol > 1.5 * vavg), rl, np.nan)).ffill(limit=12).to_numpy()
        add("WY_SOS_LPS", (l <= sos_up + 0.2 * a) & (c > sos_up) & bull & ~(prev(c) < sos_up),
            (h >= sos_dn - 0.2 * a) & (c < sos_dn) & bear & ~(prev(c) > sos_dn))
        add("WY_CLIMAX", (vol > 3 * vavg) & (l <= ll20) & ((np.minimum(o, c) - l) > 0.5 * rng),
            (vol > 3 * vavg) & (h >= hh20) & ((h - np.maximum(o, c)) > 0.5 * rng))
        add("WY_ABSORB", (vol > 2 * vavg) & (rng < 0.7 * a) & (l <= ll20 + 0.2 * a) & bull,
            (vol > 2 * vavg) & (rng < 0.7 * a) & (h >= hh20 - 0.2 * a) & bear)
        # ---------------- PRICE ACTION ----------------
        lw, uw = np.minimum(o, c) - l, h - np.maximum(o, c)
        add("PIN_BAR", (lw > 0.66 * rng) & (rng > 0.8 * a) & (l <= ll20 + 0.2 * a),
            (uw > 0.66 * rng) & (rng > 0.8 * a) & (h >= hh20 - 0.2 * a))
        ins = (prev(h) < prev(h, 2)) & (prev(l) > prev(l, 2))
        add("INSIDE_BREAK", ins & (c > prev(h, 2)), ins & (c < prev(l, 2)))
        add("ENGULF_LEVEL", bull & (prev(c) < prev(o)) & (c > prev(o)) & (o <= prev(c)) & (np.minimum(l, prev(l)) <= ll20 + 0.2 * a),
            bear & (prev(c) > prev(o)) & (c < prev(o)) & (o >= prev(c)) & (np.maximum(h, prev(h)) >= hh20 - 0.2 * a))
        add("TURTLE_SOUP", (l < ll20) & (c > ll20), (h > hh20) & (c < hh20), c - (l - 0.1 * a), (h + 0.1 * a) - c)
        rr = pd.Series(rng)
        nr7 = prev((rr <= rr.rolling(7).min()).to_numpy().astype(float)) > 0
        add("NR7_BREAK", nr7 & (c > prev(h)), nr7 & (c < prev(l)))
        big = (prev(rng, 3) > 1.5 * prev(a, 3)) & (prev(c, 3) > prev(o, 3))
        bigd = (prev(rng, 3) > 1.5 * prev(a, 3)) & (prev(c, 3) < prev(o, 3))
        small = (np.maximum(prev(rng), prev(rng, 2)) < 0.6 * prev(rng, 3))
        add("THREE_BAR", big & small & (c > prev(h, 3)), bigd & small & (c < prev(l, 3)))
        outside = (h > prev(h)) & (l < prev(l))
        add("OUTSIDE_REV", outside & bull & (l <= ll20) & (c > prev(h)), outside & bear & (h >= hh20) & (c < prev(l)))
        r10 = np.floor(c / 10) * 10
        add("ROUND_10", (l <= r10 + 0.05 * a) & (c > r10 + 0.3 * a) & bull & (lw > 0.4 * rng),
            (h >= r10 + 10 - 0.05 * a) & (c < r10 + 10 - 0.3 * a) & bear & (uw > 0.4 * rng))
        # ---------------- INDICATORS ----------------
        macd = (ta.ema(cs, 12) - ta.ema(cs, 26)).to_numpy()
        sig = pd.Series(macd).ewm(span=9, adjust=False).mean().to_numpy()
        add("MACD_CROSS", cross_up(macd, sig) & (macd < 0), cross_dn(macd, sig) & (macd > 0))
        add("MACD_ZERO", cross_up(macd, 0 * macd), cross_dn(macd, 0 * macd))
        k = 100 * (cs - g["low"].rolling(14).min()) / (g["high"].rolling(14).max() - g["low"].rolling(14).min())
        k = k.rolling(3).mean().to_numpy()
        dd = pd.Series(k).rolling(3).mean().to_numpy()
        add("STOCH_CROSS", cross_up(k, dd) & (prev(k) < 20), cross_dn(k, dd) & (prev(k) > 80))
        r2 = ta.rsi(cs, 2).to_numpy()
        e200 = ta.ema(cs, 200).to_numpy()
        add("RSI2", (r2 < 10) & (c > e200), (r2 > 90) & (c < e200))
        r14 = x["rsi"].to_numpy()
        rmin = prev(pd.Series(r14).rolling(20).min().to_numpy())
        rmax = prev(pd.Series(r14).rolling(20).max().to_numpy())
        add("RSI_DIV", (l <= ll20) & (r14 > rmin + 5) & (r14 < 40) & bull, (h >= hh20) & (r14 < rmax - 5) & (r14 > 60) & bear)
        bbw = ta.bb_width(cs).to_numpy()
        sq = pd.Series(bbw <= pd.Series(bbw).rolling(120).quantile(0.1).to_numpy()).rolling(5).max().to_numpy() > 0
        mid, sd = cs.rolling(20).mean().to_numpy(), cs.rolling(20).std().to_numpy()
        add("BB_SQUEEZE", sq & (c > mid + 2 * sd), sq & (c < mid - 2 * sd))
        add("BB_REVERT", (prev(c) < prev(mid - 2 * sd)) & (c > mid - 2 * sd) & bull,
            (prev(c) > prev(mid + 2 * sd)) & (c < mid + 2 * sd) & bear)
        e20 = x["ema20"].to_numpy()
        add("KELTNER", cross_up(c, e20 + 2 * a), cross_dn(c, e20 - 2 * a))
        add("DONCHIAN20", cross_up(c, hh20), cross_dn(c, ll20))
        hh55, ll55 = prev(pd.Series(h).rolling(55).max().to_numpy()), prev(pd.Series(l).rolling(55).min().to_numpy())
        add("DONCHIAN55", cross_up(c, hh55), cross_dn(c, ll55))
        st = supertrend(g)
        add("SUPERTREND", (st == 1) & (prev(st) == -1), (st == -1) & (prev(st) == 1))
        tk = ((g["high"].rolling(9).max() + g["low"].rolling(9).min()) / 2).to_numpy()
        kj = ((g["high"].rolling(26).max() + g["low"].rolling(26).min()) / 2).to_numpy()
        sa = prev((tk + kj) / 2, 26)
        sb = prev(((g["high"].rolling(52).max() + g["low"].rolling(52).min()) / 2).to_numpy(), 26)
        ctop, cbot = np.fmax(sa, sb), np.fmin(sa, sb)
        add("ICHI_TK", cross_up(tk, kj) & (c > ctop), cross_dn(tk, kj) & (c < cbot))
        add("KUMO_BREAK", cross_up(c, ctop), cross_dn(c, cbot))
        ps = psar(g)
        add("PSAR", (ps == 1) & (prev(ps) == -1), (ps == -1) & (prev(ps) == 1))
        ad = ta.adx(g)
        pdi, mdi, adxv = ad["pdi"].to_numpy(), ad["mdi"].to_numpy(), ad["adx"].to_numpy()
        add("DI_CROSS", cross_up(pdi, mdi) & (adxv > 20), cross_dn(pdi, mdi) & (adxv > 20))
        tp_ = (g["high"] + g["low"] + cs) / 3
        cci = ((tp_ - tp_.rolling(20).mean()) / (0.015 * tp_.rolling(20).apply(lambda w: np.abs(w - w.mean()).mean(), raw=True))).to_numpy()
        add("CCI_100", cross_up(cci, 100 + 0 * cci), cross_dn(cci, -100 + 0 * cci))
        wr = (-100 * (g["high"].rolling(14).max() - cs) / (g["high"].rolling(14).max() - g["low"].rolling(14).min())).to_numpy()
        add("WILLR", cross_up(wr, -80 + 0 * wr), cross_dn(wr, -20 + 0 * wr))
        e9, e21, e50 = ta.ema(cs, 9).to_numpy(), ta.ema(cs, 21).to_numpy(), x["ema50"].to_numpy()
        add("EMA_9_21", cross_up(e9, e21), cross_dn(e9, e21))
        add("EMA_20_50", cross_up(e20, e50), cross_dn(e20, e50))
        hac = (o + h + l + c) / 4
        hao = np.empty_like(c)
        hao[0] = o[0]
        for i in range(1, len(c)):
            hao[i] = (hao[i - 1] + hac[i - 1]) / 2
        habull = hac > hao
        hb = habull.astype(float)
        add("HEIKIN", habull & (prev(hb) == 0) & (np.abs(np.minimum(hao, hac) - l) < 0.1 * a),
            (~habull) & (prev(hb) == 1) & (np.abs(h - np.maximum(hao, hac)) < 0.1 * a))
        z = ((cs - cs.rolling(50).mean()) / cs.rolling(50).std()).to_numpy()
        add("ZSCORE_REV", (prev(z) < -2) & (z > prev(z)) & bull, (prev(z) > 2) & (z < prev(z)) & bear)
        # ---------------- LEVELS ----------------
        L = daily_levels(g, x)
        add("PIVOT_S1", (l <= L["S1"]) & (c > L["S1"]) & bull, (h >= L["R1"]) & (c < L["R1"]) & bear)
        add("PIVOT_R1", cross_up(c, L["R1"]), cross_dn(c, L["S1"]))
        add("CAMA_L3", (l <= L["L3"]) & (c > L["L3"]) & bull, (h >= L["H3"]) & (c < L["H3"]) & bear)
        add("CAMA_H4", cross_up(c, L["H4"]), cross_dn(c, L["L4"]))
        add("PDH_BREAK", cross_up(c, x["pdh"].to_numpy()), cross_dn(c, x["pdl"].to_numpy()))
        add("PWH_BREAK", cross_up(c, L["pwh"]), cross_dn(c, L["pwl"]))
        lon = x["lon_h"].to_numpy()
        lo_idx = g.index.tz_convert("Europe/London")
        ld = lo_idx.normalize().tz_localize(None)
        first = (lon >= 7) & (lon < 8)
        lh = pd.Series(np.where(first, h, np.nan)).groupby(ld).transform("max").to_numpy()
        ll_ = pd.Series(np.where(first, l, np.nan)).groupby(ld).transform("min").to_numpy()
        win = (lon >= 8) & (lon < 11)
        add("LONDON_ORB", win & cross_up(c, lh), win & cross_dn(c, ll_))
        add("LW_VOLBREAK", cross_up(c, L["dopen"] + 0.5 * L["rng"]), cross_dn(c, L["dopen"] - 0.5 * L["rng"]))
        pdh, pdl = x["pdh"].to_numpy(), x["pdl"].to_numpy()
        d1 = x["d1"].to_numpy()
        f618l, f618s = pdh - 0.618 * (pdh - pdl), pdl + 0.618 * (pdh - pdl)
        add("FIB618_PD", (d1 == 1) & (l <= f618l) & (c > f618l) & bull, (d1 == -1) & (h >= f618s) & (c < f618s) & bear)
        day = x["day"].to_numpy()
        pv = pd.Series(tp_.to_numpy() * vol)
        cv = pd.Series(vol.astype(float))
        vw = (pv.groupby(day).cumsum() / cv.groupby(day).cumsum()).to_numpy()
        vsd = np.sqrt(np.maximum(0, (pd.Series(tp_.to_numpy() ** 2 * vol).groupby(day).cumsum() / cv.groupby(day).cumsum()).to_numpy() - vw ** 2))
        add("VWAP_RECLAIM", cross_up(c, vw) & (d1 == 1), cross_dn(c, vw) & (d1 == -1))
        add("VWAP_2SD", (l <= vw - 2 * vsd) & (c > vw - 2 * vsd) & bull, (h >= vw + 2 * vsd) & (c < vw + 2 * vsd) & bear)
    # ---------------- ICT / SESSIONS (existing) ----------------
    _, ict = S.build(g)
    for k, v in ict.items():
        if k not in R:
            R[k] = v
    R.pop("MOMO_BREAK", None)                                  # = DONCHIAN20
    return R


def run_tf(tf, g, vol):
    bph = 4 if tf == "M15" else 1
    x = ID.htf_context(g, ID.m15_context(g))
    rules = all_rules(g, x, vol, bph)
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = x["atr"].to_numpy()
    nyh, d1, h4 = x["ny_h"].to_numpy(), x["d1"].to_numpy(), x["h4"].to_numpy()
    kz = ((nyh >= 2) & (nyh < 5)) | ((nyh >= 7) & (nyh < 11))
    filters = {"none": lambda s: s != 0, "d1": lambda s: (s != 0) & (s == d1),
               "d1_h4": lambda s: (s != 0) & (s == d1) & (s == h4), "killzone": lambda s: (s != 0) & kz,
               "kz_d1": lambda s: (s != 0) & kz & (s == d1)}
    hold = HOLD_H * bph
    res, cand = [], {}
    for name, (s, raw) in rules.items():
        sd = np.clip(raw, ID.STOP_MIN_ATR * a, ID.STOP_MAX_ATR * a)
        base_ok = (s != 0) & np.isfinite(sd) & (sd > 0)
        for fname, fn in filters.items():
            ok = base_ok & fn(s)
            idx = np.nonzero(ok)[0]
            idx = idx[idx < len(c) - 2]
            if len(idx) < 30:
                continue
            d = s[idx].astype(np.int64)
            t = g.index[idx + 1]
            row = {"tf": tf, "rule": name, "filter": fname, "by_tp": {}}
            for mult in (1, 2):
                cost = S.COST * c[idx] / 4000.0 * mult
                Rm = S.outcome(o, h, l, c, idx, d, sd[idx], cost, np.array(TPS), hold)
                for k, tp in enumerate(TPS):
                    row["by_tp"].setdefault(str(tp), {})[f"x{mult}"] = {p: S.summarize(t, Rm[:, k], p) for p in S.PERIODS}
            res.append(row)
            cand[(tf, name, fname)] = (idx, d, sd[idx])
        print(tf, name, "fatto", flush=True)
    return res, cand, (o, h, l, c), x


def passes(st):
    s1, c1 = st["x1"]["scoperta"], st["x1"]["conferma"]
    s2, c2 = st["x2"]["scoperta"], st["x2"]["conferma"]
    return (s1.get("n", 0) >= 150 and s1["exp"] >= 0.05 and c1.get("n", 0) >= 50 and c1["exp"] >= 0.05
            and s2["exp"] > 0 and c2["exp"] > 0)


def portfolio(members, cand, bars, idx_time, tf, maxpos=2, mult=1):
    """Union of members (same tf), max `maxpos` positions together, outcomes path-by-path."""
    o, h, l, c = bars
    hold = HOLD_H * (4 if tf == "M15" else 1)
    ev = []
    for pr, (name, fname, tp) in enumerate(members):
        idx, d, sd = cand[(tf, name, fname)]
        ev += [(int(i), pr, int(dd), float(s), tp) for i, dd, s in zip(idx, d, sd)]
    ev.sort()
    open_until, rows, last_i = [], [], -1
    for i, pr, d, sd, tp in ev:
        if i == last_i:
            continue
        open_until = [u for u in open_until if u >= i]
        if len(open_until) >= maxpos:
            continue
        cost = S.COST * c[i] / 4000.0 * mult
        R = S.outcome(o, h, l, c, np.array([i]), np.array([d]), np.array([sd]), np.array([cost]), np.array([tp]), hold)[0, 0]
        open_until.append(S.exit_bar(o, h, l, c, i, d, sd, cost, tp, hold))
        rows.append((i, R, R * sd, pr))
        last_i = i
    df = pd.DataFrame(rows, columns=["i", "R", "usd", "m"])
    df["t"] = idx_time[df["i"].to_numpy() + 1]
    return df


def pstats(df):
    t = pd.DatetimeIndex(df["t"])
    return {p: S.summarize(t, df["R"].to_numpy(), p, df["usd"].to_numpy()) for p in S.PERIODS}


def main():
    a = sys.argv[1:]
    d = Path(a[a.index("--dir") + 1])
    out = {"metodo": __doc__, "combinazioni": [], "portafogli": {}}
    lines = []
    for tf in ("M15", "H1"):
        g = pd.read_csv(d / f"XAUUSD_{tf}.csv.gz")
        g.index = pd.to_datetime(g["utc"], utc=True)
        g = g.sort_index()
        g = g[g.index >= pd.Timestamp("2010-06-01", tz="UTC")]
        vol = g["tick_volume"].astype(float).to_numpy()
        g = g[["open", "high", "low", "close"]].astype(float)
        res, cand, bars, x = run_tf(tf, g, vol)
        out["combinazioni"] += res
        good = []
        for r in res:
            for tp, st in r["by_tp"].items():
                if passes(st):
                    good.append((r["rule"], r["filter"], float(tp), st))
        lines.append(f"\n## {tf}: {len(res) * len(TPS)} combinazioni, passano i criteri: {len(good)}")
        lines.append("regola           filtro    tp  | scoperta n  op/g  R(x1)  R(x2) | conferma R(x1) R(x2) | FINALE n op/g R(x1) R(x2) anni+")
        for rule, f, tp, st in sorted(good, key=lambda z: -min(z[3]["x2"]["scoperta"]["exp"], z[3]["x2"]["conferma"]["exp"])):
            s1, c1, f1 = st["x1"]["scoperta"], st["x1"]["conferma"], st["x1"]["finale"]
            lines.append(f"{rule:16} {f:9} {tp:<3} | {s1['n']:5} {s1['per_day']:5} {s1['exp']:+.3f} {st['x2']['scoperta']['exp']:+.3f} | "
                         f"{c1['exp']:+.3f} {st['x2']['conferma']['exp']:+.3f} | {f1.get('n')} {f1.get('per_day')} {f1.get('exp', 0):+.3f} "
                         f"{st['x2']['finale'].get('exp', 0):+.3f} {f1.get('years_pos')}")
        # portfolio: best (rule) variant each, greedy on scoperta+conferma total R at double costs
        best = {}
        for rule, f, tp, st in good:
            sc = min(st["x2"]["scoperta"]["exp"], st["x2"]["conferma"]["exp"])
            if rule not in best or sc > best[rule][0]:
                best[rule] = (sc, (rule, f, tp))
        order = [v[1] for v in sorted(best.values(), key=lambda z: -z[0])]
        chosen, score = [], -1e9
        for m in order:
            trial = chosen + [m]
            df = portfolio(trial, cand, bars, g.index, tf, mult=2)
            st = pstats(df)
            sc = st["scoperta"].get("tot", 0) + st["conferma"].get("tot", 0)
            if sc > score + 5:
                chosen, score = trial, sc
        lines.append(f"\nPORTAFOGLIO {tf} (scelto solo su 2012-22 con costi doppi): {chosen}")
        out["portafogli"][tf] = {"membri": chosen}
        for mult in (1, 2, 3):
            df = portfolio(chosen, cand, bars, g.index, tf, mult=mult) if chosen else None
            if df is None or df.empty:
                continue
            st = pstats(df)
            out["portafogli"][tf][f"x{mult}"] = st
            lines.append(f"  costi x{mult}: " + " | ".join(S.fmt(k, st[k]) for k in S.PERIODS))
            if mult == 1:
                yr = df.groupby(df["t"].dt.year).agg(n=("R", "size"), R=("R", "sum"), usd=("usd", "sum")).round(1)
                lines.append("  per anno (R, $ a 0,01 lotti): " + ", ".join(f"{y}: {v['R']:+.0f}R {v['usd']:+.0f}$ ({v['n']})" for y, v in yr.to_dict("index").items()))
                df.to_csv(ROOT / "research" / f"mega_portafoglio_{tf}.csv.gz", index=False)
        print("\n".join(lines[-8:]), flush=True)
    (ROOT / "research" / "mega_search.json").write_text(json.dumps(out, default=str))
    (ROOT / "research" / "MEGA_SEARCH.md").write_text("# MEGA RICERCA ingressi oro (SOLO RICERCA)\n\n```\n" + __doc__ + "\n```\n" + "\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
