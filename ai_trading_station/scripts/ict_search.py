"""Ricerca ENTRATE ICT / SMART MONEY sull'oro M15 + "cervello" che sceglie quali prendere (2-5 operazioni/giorno).

Entrate (tutte con barre CHIUSE, swing frattali confermati 2 barre dopo, ingresso all'apertura della barra dopo):
  FVG_RETEST    fair value gap (>= 0,3 ATR) ripreso entro 24 barre con chiusura a favore; stop oltre il gap
  OB_RETEST     order block: ultima candela contraria prima di una rottura di struttura con spinta; ripresa entro 48
  SWEEP_MSS     presa di liquidita' sotto (sopra) l'ultimo swing + cambio di struttura entro 12 barre (Judas/CHoCH)
  BOS           chiusura oltre l'ultimo swing (rottura di struttura); stop oltre lo swing opposto
  OTE           dopo una BOS, ritracciamento nella zona 62-79% della gamba con chiusura a favore; stop oltre la gamba
  SILVER_BULLET FVG_RETEST solo nelle finestre ICT (3-4, 10-11, 14-15 ora di New York)
  + quelle gia' note (intraday.signals): ASIA_SWEEP, PD_SWEEP, ASIA_BREAK, NY_ORB, PULLBACK_EMA20, MOMO_BREAK ...
Filtri provati: nessuno, trend D1, D1+H4, kill zone (Londra 2-5 / NY 7-11 ora NY), premium/discount (sconto per
gli acquisti sotto la meta' del range del giorno prima, premio per le vendite sopra).
Uscite: stop strutturale (0,5-3 ATR), obiettivo 1 / 1,5 / 2 / 3 R, chiusura dopo 32 barre; stop prima dell'obiettivo
se toccati nella stessa barra. Costi 0,29 $ a giro a 4000 $ (proporzionali al prezzo).
CERVELLO: LightGBM su tutte le occasioni con ~40 caratteristiche di contesto (multi-timeframe, sessione, livelli,
volatilita', struttura, quale entrata); impara sul 2012-2019, la soglia si sceglie sul 2020-2022 (almeno 2 operazioni
al giorno), il 2023-2026 si guarda una volta sola alla fine. Portafoglio: massimo 1 posizione aperta alla volta.

Uso: python scripts/ict_search.py --csv FILE_M15.csv.gz -> research/ict_search.json + stampa
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import numba  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from xai import intraday as ID  # noqa: E402

COST = 0.29
PERIODS = {"scoperta": ("2012-01-01", "2020-01-01"), "conferma": ("2020-01-01", "2023-01-01"),
           "finale": ("2023-01-01", "2027-01-01")}
TPS = (1.0, 1.5, 2.0, 3.0)
HOLD = 32


@numba.njit(cache=True)
def ict_rules(o, h, l, c, a):
    """Returns sig[6, n] (+1/-1/0) and stop[6, n] (raw structural distance) for
    FVG_RETEST, OB_RETEST, SWEEP_MSS, BOS, OTE, and the FVG age (for SILVER_BULLET reuse)."""
    n = len(c)
    sig = np.zeros((5, n), np.int64)
    stp = np.full((5, n), np.nan)
    sh = np.nan
    sl_ = np.nan                       # last confirmed swing high / low
    sh_i = -1
    sl_i = -1
    bf_top = np.nan
    bf_bot = np.nan
    bf_i = -10**9                      # bull FVG zone
    sf_top = np.nan
    sf_bot = np.nan
    sf_i = -10**9                      # bear FVG zone
    bob_h = np.nan
    bob_l = np.nan
    bob_i = -10**9                     # bull order block
    sob_h = np.nan
    sob_l = np.nan
    sob_i = -10**9
    swl_lvl = np.nan
    swl_i = -10**9                     # sweep of a low (for long MSS)
    swh_lvl = np.nan
    swh_i = -10**9
    up_leg_lo = np.nan
    up_leg_hi = np.nan
    up_i = -10**9                      # leg after bullish BOS (for OTE)
    dn_leg_hi = np.nan
    dn_leg_lo = np.nan
    dn_i = -10**9
    bos_up_done = False
    bos_dn_done = False
    for i in range(4, n):
        ai = a[i]
        if not (ai > 0):
            continue
        # swing confirmation: bar k=i-2 is a fractal if it is the extreme of k-2..k+2
        k = i - 2
        if h[k] >= h[k - 1] and h[k] >= h[k - 2] and h[k] > h[k + 1] and h[k] > h[k + 2]:
            sh = h[k]
            sh_i = k
            bos_up_done = False
        if l[k] <= l[k - 1] and l[k] <= l[k - 2] and l[k] < l[k + 1] and l[k] < l[k + 2]:
            sl_ = l[k]
            sl_i = k
            bos_dn_done = False
        bull = c[i] > o[i]
        bear = c[i] < o[i]
        # --- FVG retest (use zones born before this bar) ---
        if i - bf_i <= 24 and l[i] <= bf_top and c[i] > bf_bot and bull and i > bf_i:
            sig[0, i] = 1
            stp[0, i] = c[i] - (bf_bot - 0.1 * ai)
            bf_i = -10**9
        elif i - sf_i <= 24 and h[i] >= sf_bot and c[i] < sf_top and bear and i > sf_i:
            sig[0, i] = -1
            stp[0, i] = (sf_top + 0.1 * ai) - c[i]
            sf_i = -10**9
        # new FVGs formed at this bar
        if l[i] > h[i - 2] and l[i] - h[i - 2] >= 0.3 * ai:
            bf_top = l[i]
            bf_bot = h[i - 2]
            bf_i = i
        if h[i] < l[i - 2] and l[i - 2] - h[i] >= 0.3 * ai:
            sf_top = l[i - 2]
            sf_bot = h[i]
            sf_i = i
        # --- order block retest ---
        if i - bob_i <= 48 and i > bob_i and l[i] <= bob_h and c[i] > bob_l and bull:
            sig[1, i] = 1
            stp[1, i] = c[i] - (bob_l - 0.1 * ai)
            bob_i = -10**9
        elif i - sob_i <= 48 and i > sob_i and h[i] >= sob_l and c[i] < sob_h and bear:
            sig[1, i] = -1
            stp[1, i] = (sob_h + 0.1 * ai) - c[i]
            sob_i = -10**9
        # --- sweep + market structure shift ---
        if sl_ == sl_ and l[i] < sl_ and c[i] > sl_ - 2 * ai:
            swl_lvl = l[i] if (i - swl_i > 12 or not (l[i] > swl_lvl)) else swl_lvl
            swl_i = i
        if sh == sh and h[i] > sh and c[i] < sh + 2 * ai:
            swh_lvl = h[i] if (i - swh_i > 12 or not (h[i] < swh_lvl)) else swh_lvl
            swh_i = i
        # --- BOS (first close beyond the last swing) ---
        bos_up = sh == sh and c[i] > sh and not bos_up_done and sh_i > sl_i - 1000
        bos_dn = sl_ == sl_ and c[i] < sl_ and not bos_dn_done
        if bos_up:
            bos_up_done = True
            if sl_ == sl_:
                sig[3, i] = 1
                stp[3, i] = c[i] - (sl_ - 0.1 * ai)
            if 0 < i - swl_i <= 12 and swl_i > sh_i:
                sig[2, i] = 1
                stp[2, i] = c[i] - (swl_lvl - 0.1 * ai)
            if abs(c[i] - o[i]) > 0.8 * ai:            # displacement -> order block = last bearish candle
                for j in range(i - 1, max(i - 11, 0), -1):
                    if c[j] < o[j]:
                        bob_h = h[j]
                        bob_l = l[j]
                        bob_i = i
                        break
            up_leg_lo = sl_
            up_leg_hi = h[i]
            up_i = i
        if bos_dn:
            bos_dn_done = True
            if sh == sh:
                sig[3, i] = -1
                stp[3, i] = (sh + 0.1 * ai) - c[i]
            if 0 < i - swh_i <= 12 and swh_i > sl_i:
                sig[2, i] = -1
                stp[2, i] = (swh_lvl + 0.1 * ai) - c[i]
            if abs(c[i] - o[i]) > 0.8 * ai:
                for j in range(i - 1, max(i - 11, 0), -1):
                    if c[j] > o[j]:
                        sob_h = h[j]
                        sob_l = l[j]
                        sob_i = i
                        break
            dn_leg_hi = sh
            dn_leg_lo = l[i]
            dn_i = i
        # --- OTE: retracement into 62-79% of the leg after a BOS ---
        if 0 < i - up_i <= 48 and not bos_up:
            if h[i] > up_leg_hi:
                up_leg_hi = h[i]
            elif l[i] < up_leg_lo:
                up_i = -10**9
            else:
                rng = up_leg_hi - up_leg_lo
                z_hi = up_leg_hi - 0.62 * rng
                z_lo = up_leg_hi - 0.79 * rng
                if rng > ai and l[i] <= z_hi and c[i] > z_lo and bull and sig[4, i] == 0:
                    sig[4, i] = 1
                    stp[4, i] = c[i] - (up_leg_lo - 0.1 * ai)
                    up_i = -10**9
        if 0 < i - dn_i <= 48 and not bos_dn:
            if l[i] < dn_leg_lo:
                dn_leg_lo = l[i]
            elif h[i] > dn_leg_hi:
                dn_i = -10**9
            else:
                rng = dn_leg_hi - dn_leg_lo
                z_lo = dn_leg_lo + 0.62 * rng
                z_hi = dn_leg_lo + 0.79 * rng
                if rng > ai and h[i] >= z_lo and c[i] < z_hi and bear and sig[4, i] == 0:
                    sig[4, i] = -1
                    stp[4, i] = (dn_leg_hi + 0.1 * ai) - c[i]
                    dn_i = -10**9
    return sig, stp


@numba.njit(cache=True)
def outcome(o, h, l, c, idx, d, s, cost, tps, hold):
    """Independent outcome (R after costs) of each candidate for every target in tps."""
    m = len(idx)
    n = len(o)
    out = np.full((m, len(tps)), np.nan)
    for q in range(m):
        i = idx[q]
        if i + 1 >= n:
            continue
        e = o[i + 1] + d[q] * cost[q] / 2
        sl = e - d[q] * s[q]
        for t in range(len(tps)):
            tp = e + d[q] * tps[t] * s[q]
            x = np.nan
            last = min(n - 1, i + hold)
            for j in range(i + 1, last + 1):
                if d[q] == 1:
                    if l[j] <= sl:
                        x = min(o[j], sl) if j > i + 1 else sl
                        break
                    if h[j] >= tp:
                        x = max(o[j], tp) if j > i + 1 else tp
                        break
                else:
                    if h[j] >= sl:
                        x = max(o[j], sl) if j > i + 1 else sl
                        break
                    if l[j] <= tp:
                        x = min(o[j], tp) if j > i + 1 else tp
                        break
            if x != x:
                x = c[last]
            x -= d[q] * cost[q] / 2
            out[q, t] = (x - e) * d[q] / s[q]
    return out


@numba.njit(cache=True)
def exit_bar(o, h, l, c, i, d, s, cost, tp_r, hold):
    n = len(o)
    e = o[i + 1] + d * cost / 2
    sl = e - d * s
    tp = e + d * tp_r * s
    last = min(n - 1, i + hold)
    for j in range(i + 1, last + 1):
        if (d == 1 and (l[j] <= sl or h[j] >= tp)) or (d == -1 and (h[j] >= sl or l[j] <= tp)):
            return j
    return last


def build(g):
    x = ID.htf_context(g, ID.m15_context(g))
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = x["atr"].to_numpy()
    sig, stp = ict_rules(o, h, l, c, np.nan_to_num(a, nan=-1.0))
    rules = {}
    for k, name in enumerate(("FVG_RETEST", "OB_RETEST", "SWEEP_MSS", "BOS", "OTE")):
        rules[name] = (sig[k], stp[k])
    nyh = x["ny_h"].to_numpy()
    sb = ((nyh >= 3) & (nyh < 4)) | ((nyh >= 10) & (nyh < 11)) | ((nyh >= 14) & (nyh < 15))
    rules["SILVER_BULLET"] = (np.where(sb, sig[0], 0), stp[0])
    old, sl_l, sl_s = ID.signals(g, x)
    for name, s in old.items():
        if name in ("RSI_PULLBACK", "IMPULSE", "MEAN_REV_BB", "ENGULF_PULLBACK"):
            continue
        rules[name] = (s, np.where(s == 1, sl_l, sl_s))
    return x, rules


def features(g, x, idx, d, rule_id):
    c = g["close"].to_numpy()
    a = x["atr"].to_numpy()
    f = pd.DataFrame({"rule": rule_id, "dir": d})
    pick = lambda col: x[col].to_numpy()[idx]  # noqa: E731
    f["ny_h"], f["lon_h"] = pick("ny_h"), pick("lon_h")
    f["dow"] = g.index[idx].dayofweek
    for k in ("d1", "h4", "h1"):
        f[k] = pick(k) * d
    f["adx"], f["rsi"] = pick("adx"), pick("rsi")
    f["rsi_d"] = (pick("rsi") - 50) * d
    ai = a[idx]
    f["atr_pct"] = ai / c[idx] * 1e4
    f["atr_rel"] = ai / pd.Series(a).rolling(960, min_periods=50).mean().to_numpy()[idx]
    for k in ("ema20", "ema50", "pdh", "pdl", "asia_hi", "asia_lo", "bb_mid"):
        f["dist_" + k] = (c[idx] - pick(k)) / ai * d
    rng = pick("pdh") - pick("pdl")
    f["pd_pos"] = np.where(d == 1, (c[idx] - pick("pdl")) / rng, (pick("pdh") - c[idx]) / rng)
    f["ema_slope"] = (pick("ema20") - pick("ema50")) / ai * d
    for lb in (4, 16, 96):
        prev = np.r_[np.full(lb, np.nan), c[:-lb]][idx]
        f[f"mom{lb}"] = (c[idx] - prev) / ai * d
    hi96 = g["high"].rolling(96).max().to_numpy()[idx]
    lo96 = g["low"].rolling(96).min().to_numpy()[idx]
    f["pos96"] = np.where(d == 1, (c[idx] - lo96), (hi96 - c[idx])) / (hi96 - lo96)
    f["range96_atr"] = (hi96 - lo96) / ai
    body = (g["close"] - g["open"]).abs().to_numpy()[idx]
    f["body_atr"] = body / ai
    return f


def fmt(k, s):
    if not s.get("n"):
        return k[0].upper() + " -"
    return (f"{k[0].upper()} {s['per_day']}/g {s['exp']:+.3f} ${s.get('usd_001', 0):+.0f} {s['years_pos']} "
            f"dd {s['dd']}R")


def period_mask(t, k):
    a, b = PERIODS[k]
    return (t >= pd.Timestamp(a, tz="UTC")) & (t < pd.Timestamp(b, tz="UTC"))


def summarize(t, r, k, usd=None):
    m = period_mask(t, k)
    rr = r[m]
    if len(rr) == 0:
        return {"n": 0}
    a, b = PERIODS[k]
    days = max(1, (min(pd.Timestamp(b, tz="UTC"), t.max()) - pd.Timestamp(a, tz="UTC")).days * 5 / 7)
    yrs = pd.Series(rr, index=t[m].year).groupby(level=0).sum()
    eq = np.cumsum(rr)
    out = {"n": int(len(rr)), "per_day": round(len(rr) / days, 2), "exp": round(float(rr.mean()), 4),
           "win": round(float((rr > 0).mean()), 3), "tot": round(float(rr.sum()), 1),
           "dd": round(float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq])), 1),
           "years_pos": f"{int((yrs > 0).sum())}/{len(yrs)}"}
    if usd is not None:
        out["usd_001"] = round(float(usd[m].sum()), 0)
    return out


def pick_trades(C, take, o, h, l, c, cost_all, tp):
    """Time order, one position at a time (the next candidate is taken only after the previous trade closed)."""
    sel = C[take]
    busy_until = -1
    rows = []
    for q, i, d, sd in zip(sel.index, sel["i"].to_numpy(), sel["d"].to_numpy(), sel["sd"].to_numpy()):
        if i <= busy_until:
            continue
        busy_until = exit_bar(o, h, l, c, i, d, sd, cost_all[i], tp, HOLD)
        rows.append(q)
    return np.array(rows, int)


def brain_walkforward(C, F, t, o, h, l, c, cost_all):
    """Learns year by year like a trader who keeps studying: for year Y it trains only on candidates closed
    before Y (rolling 8 years, 5-day gap) and predicts Y. Nothing of Y is used to choose for Y."""
    import lightgbm as lgb  # noqa: PLC0415
    out = {}
    years = range(2016, 2027)
    for tp in TPS:
        y = C[f"R{tp:g}"].to_numpy()
        pred = np.full(len(C), np.nan)
        for Y in years:
            start = pd.Timestamp(f"{Y}-01-01", tz="UTC")
            tr = (t < start - pd.Timedelta(days=5)) & (t >= start - pd.DateOffset(years=8)) & np.isfinite(y)
            te = (t >= start) & (t < pd.Timestamp(f"{Y + 1}-01-01", tz="UTC"))
            if te.sum() == 0:
                continue
            m = lgb.LGBMRegressor(n_estimators=250, learning_rate=0.02, num_leaves=7, min_child_samples=800,
                                  subsample=0.7, subsample_freq=1, colsample_bytree=0.6, reg_lambda=20.0, verbose=-1)
            m.fit(F[tr], np.clip(y[tr], -1.2, tp), categorical_feature=["rule"])
            pred[te] = m.predict(F[te])
        res = {}
        print(f"\n== CERVELLO WALK-FORWARD tp {tp} R (impara anno per anno, 1 posizione alla volta)", flush=True)
        for thr in np.round(np.arange(-0.05, 0.21, 0.025), 3):
            rows = pick_trades(C, np.nan_to_num(pred, nan=-9) > thr, o, h, l, c, cost_all, tp)
            rr = y[rows]
            usd = rr * C["sd"].to_numpy()[rows]
            st = {p: summarize(t[rows], rr, p, usd) for p in ("conferma", "finale")}
            yrs = pd.Series(rr, index=t[rows].year).groupby(level=0).sum().round(1).to_dict()
            st["anni_R"] = yrs
            res[str(thr)] = st
            print(f"soglia {thr:>6} | " + " | ".join(fmt(k, st[k]) for k in ("conferma", "finale")) + f" | {yrs}", flush=True)
        out[str(tp)] = res
    return out


def main():
    a = sys.argv[1:]
    g = pd.read_csv(a[a.index("--csv") + 1])
    g.index = pd.to_datetime(g["utc"], utc=True)
    g = g[["open", "high", "low", "close"]].astype(float).sort_index()
    g = g[g.index >= pd.Timestamp("2010-06-01", tz="UTC")]
    x, rules = build(g)
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    atr = x["atr"].to_numpy()
    cost_all = COST * c / 4000.0
    nyh, d1, h4 = x["ny_h"].to_numpy(), x["d1"].to_numpy(), x["h4"].to_numpy()
    kz = ((nyh >= 2) & (nyh < 5)) | ((nyh >= 7) & (nyh < 11))
    pd_pos = (c - x["pdl"].to_numpy()) / (x["pdh"].to_numpy() - x["pdl"].to_numpy())
    filters = {"none": lambda s: s != 0, "d1": lambda s: (s != 0) & (s == d1),
               "d1_h4": lambda s: (s != 0) & (s == d1) & (s == h4), "killzone": lambda s: (s != 0) & kz,
               "prem_disc": lambda s: (s != 0) & (((s == 1) & (pd_pos < 0.5)) | ((s == -1) & (pd_pos > 0.5))),
               "kz_d1": lambda s: (s != 0) & kz & (s == d1)}
    report = {"metodo": __doc__, "regole": []}
    cands = []
    names = list(rules)
    for rid, name in enumerate(names):
        s, raw = rules[name]
        sd = np.clip(raw, ID.STOP_MIN_ATR * atr, ID.STOP_MAX_ATR * atr)
        ok = (s != 0) & np.isfinite(sd) & (sd > 0)
        idx = np.nonzero(ok)[0]
        idx = idx[idx < len(c) - 2]
        d = s[idx].astype(np.int64)
        R = outcome(o, h, l, c, idx, d, sd[idx], cost_all[idx], np.array(TPS), HOLD)
        t = g.index[idx + 1]
        cands.append(pd.DataFrame({"i": idx, "d": d, "sd": sd[idx], "rule_id": rid,
                                   **{f"R{tp:g}": R[:, k] for k, tp in enumerate(TPS)}}))
        for fname, fn in filters.items():
            keep = fn(s)[idx]
            for k, tp in enumerate(TPS):
                st = {p: summarize(t[keep], R[keep, k], p) for p in PERIODS}
                report["regole"].append({"rule": name, "filter": fname, "tp": tp, "stats": st})
        print(name, len(idx), "occasioni", flush=True)
    good = [r for r in report["regole"] if r["stats"]["scoperta"].get("n", 0) >= 150 and r["stats"]["scoperta"]["exp"] > 0.03
            and r["stats"]["conferma"].get("n", 0) >= 50 and r["stats"]["conferma"]["exp"] > 0]
    report["passate"] = good
    print("\n== REGOLE SINGOLE: passano scoperta (>= +0,03 R) e conferma (> 0):", len(good), "su", len(report["regole"]))
    for r in sorted(good, key=lambda r: -min(r["stats"]["scoperta"]["exp"], r["stats"]["conferma"]["exp"]))[:30]:
        s = r["stats"]
        print(f"{r['rule']:15} {r['filter']:9} tp{r['tp']:<3} | S {s['scoperta']['n']:5} {s['scoperta']['per_day']:4}/g "
              f"{s['scoperta']['exp']:+.3f} | C {s['conferma']['n']:4} {s['conferma']['exp']:+.3f} | "
              f"F {s['finale'].get('n')} {s['finale'].get('per_day')}/g {s['finale'].get('exp'):+.3f} {s['finale'].get('years_pos')}")

    # ---------------- CERVELLO: sceglie le occasioni con tutto il contesto ----------------
    import lightgbm as lgb  # noqa: PLC0415
    C = pd.concat(cands, ignore_index=True).sort_values(["i", "rule_id"]).reset_index(drop=True)
    F = features(g, x, C["i"].to_numpy(), C["d"].to_numpy(), C["rule_id"].to_numpy())
    t = g.index[C["i"].to_numpy() + 1]
    report["cervello"] = {}
    for tp in (TPS if "--static" in a else ()):
        y = C[f"R{tp:g}"].to_numpy()
        tr = period_mask(t, "scoperta") & np.isfinite(y)
        model = lgb.LGBMRegressor(n_estimators=400, learning_rate=0.02, num_leaves=15, min_child_samples=300,
                                  subsample=0.7, subsample_freq=1, colsample_bytree=0.7, reg_lambda=5.0, verbose=-1)
        model.fit(F[tr], np.clip(y[tr], -1.5, tp), categorical_feature=["rule"])
        pred = model.predict(F)
        res = {}
        for thr in np.round(np.arange(-0.05, 0.31, 0.025), 3):
            take = pred > thr
            sel = C[take]
            # one position at a time: walk forward in time, skip candidates while a trade is open
            busy_until = -1
            rows = []
            for q, row in zip(sel.index, sel.itertuples()):
                if row.i <= busy_until:
                    continue
                busy_until = exit_bar(o, h, l, c, row.i, row.d, row.sd, cost_all[row.i], tp, HOLD)
                rows.append(q)
            rows = np.array(rows, int)
            rr = y[rows]
            usd = rr * C["sd"].to_numpy()[rows]                         # 0.01 lot: 1 $ per 1 $ of price
            tt = t[rows]
            res[str(thr)] = {p: summarize(tt, rr, p, usd) for p in PERIODS}
        report["cervello"][str(tp)] = res
        print(f"\n== CERVELLO tp {tp} R (1 posizione alla volta)")
        for thr, st in res.items():
            print(f"soglia {thr:>6} | " + " | ".join(fmt(k, st[k]) for k in PERIODS), flush=True)
        imp = pd.Series(model.feature_importances_, index=F.columns).sort_values(ascending=False)
        report["cervello"][str(tp) + "_importanza"] = imp.head(15).to_dict()
    report["cervello_wf"] = brain_walkforward(C, F, t, o, h, l, c, cost_all)
    report["nomi_regole"] = names
    (ROOT / "research" / "ict_search.json").write_text(json.dumps(report, default=str))
    print("scritto research/ict_search.json")


if __name__ == "__main__":
    main()
