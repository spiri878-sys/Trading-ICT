"""REPLICA della "cascata dei modelli" di ICT RAPTOR AI PRIME (AutoTrader Forex Club) sull'oro, per provarla onestamente.

Fonte: le 12+6 schede pubbliche del venditore (copertine degli short YouTube), lette una per una:
  01 5 celle ICT (PPK, OTEOF, PO3, UNIOF, LS)   02 ~49.000 segnali storici con esito vero
  03 92 ingressi "solo rapporti, mai prezzi"   04 gradient boosting 1500 alberi, allenato fino al 31/12/2025 e congelato
  05 soglia viva = quantile 80% degli ultimi 1000 punteggi   06 gestione: 20% a +0,7R + pareggio, 20% a +2R, 60% a 4R
  07 rischio che respira: pieno fino a -5% dal massimo, poi giu' fino a x0,25 a -23,75%   08 costi spread/swap
Il venditore NON spiega cosa siano PPK / OTEOF / UNIOF: qui sono interpretati con le definizioni ICT standard
  PPK   pullback in un PD array: ripresa di fair value gap o order block (FVG_RETEST + OB_RETEST)
  OTEOF ritracciamento OTE 62-79% della gamba dopo una rottura di struttura
  PO3   power of three: presa del minimo (massimo) di Asia in Londra/NY e poi rottura di struttura opposta
  UNIOF unicorn: breaker block sovrapposto a un fair value gap, ripreso con chiusura a favore
  LS    liquidity sweep: presa del massimo/minimo del giorno prima o di Asia con chiusura di nuovo dentro
Dati: oro M15 del broker 2010-2026 (non M1: parziali e pareggio decisi sulla chiusura M15, stop toccato dentro la barra,
stop prima di tutto se nella stessa barra). Costi 0,29 $ a giro a 4000 $ (proporzionali) + swap come nella loro
scheda (-79,48 / +34,41 $ per lotto e notte, proporzionali al prezzo; mercoledi' x3). Chiusura forzata dopo 3 giorni.
Prove: (a) come loro: modello allenato fino al 31/12/2025, congelato, provato sul 2026 (gen-ott);
       (b) in piu': la stessa prova ripetuta per ogni anno 2018-2025 (allenato solo sugli anni prima) per vedere se
           il 2026 e' fortuna. Due cervelli: "LORO" (1500 alberi, 127 foglie) e "PRUDENTE" (300 alberi, 7 foglie).
Uso: python scripts/raptor_replica.py --csv XAUUSD_M15.csv.gz -> research/RAPTOR_REPLICA.md + raptor_replica.json
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "scripts"))

import numba  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ict_search import features as base_features, ict_rules  # noqa: E402
from xai import intraday as ID  # noqa: E402

COST = 0.29
SWAP_LONG, SWAP_SHORT = -79.48 / 100 / 4200, 34.41 / 100 / 4200   # per oncia e notte, in frazione del prezzo
HOLD = 288
CELLS = ("PPK", "OTEOF", "PO3", "UNIOF", "LS")
TEST_YEARS = list(range(2018, 2027))


@numba.njit(cache=True)
def unicorn(o, h, l, c, a):
    """Unicorn = breaker block + FVG overlapping it. Bullish: last bullish candle before the leg that made the last
    swing low; when a close breaks above it and a bullish FVG (bar i or i-1) overlaps it, the overlap becomes the zone;
    a retest within 32 bars with a bullish close is the entry; stop below the swing low."""
    n = len(c)
    sig = np.zeros(n, np.int64)
    stp = np.full(n, np.nan)
    bb_h = np.nan
    bb_l = np.nan
    bb_sw = np.nan                 # bullish breaker candidate (from a bull candle before a swing low)
    sb_h = np.nan
    sb_l = np.nan
    sb_sw = np.nan
    uz_t = np.nan
    uz_b = np.nan
    uz_s = np.nan
    uz_i = -10**9
    dz_t = np.nan
    dz_b = np.nan
    dz_s = np.nan
    dz_i = -10**9
    for i in range(5, n):
        ai = a[i]
        if not (ai > 0):
            continue
        k = i - 2
        if l[k] <= l[k - 1] and l[k] <= l[k - 2] and l[k] < l[k + 1] and l[k] < l[k + 2]:
            for j in range(k - 1, max(k - 12, 0), -1):
                if c[j] > o[j]:
                    bb_h = h[j]
                    bb_l = l[j]
                    bb_sw = l[k]
                    break
        if h[k] >= h[k - 1] and h[k] >= h[k - 2] and h[k] > h[k + 1] and h[k] > h[k + 2]:
            for j in range(k - 1, max(k - 12, 0), -1):
                if c[j] < o[j]:
                    sb_h = h[j]
                    sb_l = l[j]
                    sb_sw = h[k]
                    break
        bull = c[i] > o[i]
        bear = c[i] < o[i]
        # retests first (zones born on earlier bars)
        if 0 < i - uz_i <= 32 and l[i] <= uz_t and c[i] > uz_b and bull:
            sig[i] = 1
            stp[i] = c[i] - (uz_s - 0.1 * ai)
            uz_i = -10**9
        elif 0 < i - dz_i <= 32 and h[i] >= dz_b and c[i] < dz_t and bear:
            sig[i] = -1
            stp[i] = (dz_s + 0.1 * ai) - c[i]
            dz_i = -10**9
        if i - uz_i > 0 and uz_i > -10**9 and c[i] < uz_s:
            uz_i = -10**9
        if i - dz_i > 0 and dz_i > -10**9 and c[i] > dz_s:
            dz_i = -10**9
        # breaker broken with a bullish FVG overlapping it
        if bb_h == bb_h and c[i] > bb_h and c[i - 1] <= bb_h:
            for j in (i, i - 1):
                if l[j] > h[j - 2]:
                    top = min(l[j], bb_h)
                    bot = max(h[j - 2], bb_l)
                    if top > bot:
                        uz_t = top
                        uz_b = bot
                        uz_s = bb_sw
                        uz_i = i
                        break
            bb_h = np.nan
        if sb_l == sb_l and c[i] < sb_l and c[i - 1] >= sb_l:
            for j in (i, i - 1):
                if h[j] < l[j - 2]:
                    bot = max(h[j], sb_l)
                    top = min(l[j - 2], sb_h)
                    if top > bot:
                        dz_t = top
                        dz_b = bot
                        dz_s = sb_sw
                        dz_i = i
                        break
            sb_l = np.nan
    return sig, stp


@numba.njit(cache=True)
def manage(o, h, l, c, idx, d, s, cost, roll, hold):
    """Their management on closed bars: 20% at +0.7R and stop to breakeven, 20% at +2R, 60% to the 4R target.
    Returns R after costs and swap, and the exit bar."""
    m = len(idx)
    n = len(o)
    R = np.full(m, np.nan)
    ex = np.zeros(m, np.int64)
    for q in range(m):
        i = idx[q]
        if i + 2 >= n:
            continue
        dd = d[q]
        sd = s[q]
        e = o[i + 1] + dd * cost[q] / 2
        stop = e - dd * sd
        tgt = e + dd * 4.0 * sd
        rem = 1.0
        got = 0.0
        be = False
        p2 = False
        last = min(n - 1, i + hold)
        j = i + 1
        done = False
        while j <= last:
            if roll[j] > 0 and j > i + 1:
                sw = SWAP_LONG if dd == 1 else SWAP_SHORT
                got += rem * roll[j] * sw * c[j]
            if dd == 1:
                if l[j] <= stop:
                    px = min(o[j], stop) if j > i + 1 else stop
                    got += rem * (px - e)
                    done = True
                elif h[j] >= tgt:
                    got += rem * (tgt - e)
                    done = True
            else:
                if h[j] >= stop:
                    px = max(o[j], stop) if j > i + 1 else stop
                    got += rem * (e - px)
                    done = True
                elif l[j] <= tgt:
                    got += rem * (e - tgt)
                    done = True
            if done:
                break
            rc = (c[j] - e) * dd / sd
            if not be and rc >= 0.7:
                got += 0.2 * (c[j] - e) * dd
                rem -= 0.2
                stop = e
                be = True
            if be and not p2 and rc >= 2.0:
                got += 0.2 * (c[j] - e) * dd
                rem -= 0.2
                p2 = True
            j += 1
        if not done:
            j = last
            got += rem * (c[last] - e) * dd
        got -= cost[q] / 2
        R[q] = got / sd
        ex[q] = j
    return R, ex


@numba.njit(cache=True)
def kalman_vel(c, q_lvl, q_vel, r):
    """Local linear trend Kalman filter: returns the estimated velocity (price per bar)."""
    n = len(c)
    out = np.full(n, np.nan)
    x0 = c[0]
    x1 = 0.0
    p00 = 1.0
    p01 = 0.0
    p11 = 1.0
    for i in range(1, n):
        x0 = x0 + x1
        p00 = p00 + 2 * p01 + p11 + q_lvl
        p01 = p01 + p11
        p11 = p11 + q_vel
        y = c[i] - x0
        sk = p00 + r
        k0 = p00 / sk
        k1 = p01 / sk
        x0 += k0 * y
        x1 += k1 * y
        p11 = p11 - k1 * p01
        p01 = p01 - k0 * p01
        p00 = p00 - k0 * p00
        out[i] = x1
    return out


def htf_atr(g, rule):
    b = g.resample(rule, label="left", closed="left").agg({"open": "first", "high": "max", "low": "min",
                                                          "close": "last"}).dropna()
    pc = b["close"].shift(1)
    tr = pd.concat([b["high"] - b["low"], (b["high"] - pc).abs(), (b["low"] - pc).abs()], axis=1).max(axis=1)
    at = tr.ewm(alpha=1 / 14, adjust=False).mean()
    at.index = at.index + pd.Timedelta(rule)
    return at.reindex(g.index + pd.Timedelta(minutes=15), method="ffill").to_numpy()


def build_cells(g, x):
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = x["atr"].to_numpy()
    an = np.nan_to_num(a, nan=-1.0)
    sig, stp = ict_rules(o, h, l, c, an)
    old, sl_l, sl_s = ID.signals(g, x)
    nyh = x["ny_h"].to_numpy()
    cells = {}
    # PPK: FVG or order block retest
    ppk = np.where(sig[0] != 0, sig[0], sig[1])
    cells["PPK"] = (ppk, np.where(sig[0] != 0, stp[0], stp[1]))
    cells["OTEOF"] = (sig[4], stp[4])
    # PO3: Asia low (high) swept earlier today in London/NY, then a bullish (bearish) break of structure 2-12 NY
    day = x["day"].to_numpy()
    lo_sw = pd.Series((l < x["asia_lo"].to_numpy()) & (nyh >= 1) & (nyh < 12)).groupby(day).cummax().to_numpy()
    hi_sw = pd.Series((h > x["asia_hi"].to_numpy()) & (nyh >= 1) & (nyh < 12)).groupby(day).cummax().to_numpy()
    win = (nyh >= 2) & (nyh < 12)
    day_lo = pd.Series(l).groupby(day).cummin().to_numpy()
    day_hi = pd.Series(h).groupby(day).cummax().to_numpy()
    po3 = np.where(win & lo_sw & (sig[3] == 1), 1, np.where(win & hi_sw & (sig[3] == -1), -1, 0))
    cells["PO3"] = (po3, np.where(po3 == 1, c - (day_lo - 0.1 * a), (day_hi + 0.1 * a) - c))
    us, ust = unicorn(o, h, l, c, an)
    cells["UNIOF"] = (us, ust)
    ls = np.where(old["PD_SWEEP"] != 0, old["PD_SWEEP"], old["ASIA_SWEEP"])
    cells["LS"] = (ls, np.where(ls == 1, c - (l - 0.1 * a), (h + 0.1 * a) - c))
    return cells, sig


def extra_features(g, x, F, idx, d, bos, spread):
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = x["atr"].to_numpy()
    ai, ci = a[idx], c[idx]
    a_h1, a_h4, a_d1 = htf_atr(g, "1h"), htf_atr(g, "4h"), htf_atr(g, "1D")
    F["stop_atr"] = F["_sd"] / ai
    F["stop_atr_h1"] = F["_sd"] / a_h1[idx]
    F["stop_atr_h4"] = F["_sd"] / a_h4[idx]
    F["stop_atr_d1"] = F["_sd"] / a_d1[idx]
    F["atr_h1_d1"] = a_h1[idx] / a_d1[idx]
    F["atr_m15_h4"] = ai / a_h4[idx]
    F["spread_atr"] = spread[idx] / ai
    F["spread_stop"] = spread[idx] / F["_sd"]
    up = pd.Series((bos == 1).astype(float)).rolling(48, min_periods=1).sum().to_numpy()
    dn = pd.Series((bos == -1).astype(float)).rolling(48, min_periods=1).sum().to_numpy()
    F["rotture_favore"] = np.where(d == 1, up[idx] - dn[idx], dn[idx] - up[idx])
    for lb, nm in ((12, "spinta_3h"), (32, "spinta_8h"), (192, "spinta_2g")):
        prev = np.r_[np.full(lb, np.nan), c[:-lb]][idx]
        F[nm] = (ci - prev) / ai * d
    for lb, nm in ((16, "pos_4h"), (32, "pos_8h"), (480, "pos_5g")):
        hi = g["high"].rolling(lb).max().to_numpy()[idx]
        lo = g["low"].rolling(lb).min().to_numpy()[idx]
        F[nm] = np.where(d == 1, ci - lo, hi - ci) / np.maximum(hi - lo, 1e-9)
    kv = kalman_vel(c, 1e-3, 1e-5, 1.0)
    F["kalman_vel"] = kv[idx] / ai * d
    wk = g.index.tz_convert("America/New_York").to_period("W")
    wb = g.groupby(wk).agg(high=("high", "max"), low=("low", "min")).shift(1)
    pwh, pwl = wb["high"].reindex(wk).to_numpy(), wb["low"].reindex(wk).to_numpy()
    F["dist_pwh"] = (ci - pwh[idx]) / ai * d
    F["dist_pwl"] = (ci - pwl[idx]) / ai * d
    rng = (h - l)[idx]
    F["wick_contro"] = np.where(d == 1, np.minimum(o, c)[idx] - l[idx], h[idx] - np.maximum(o, c)[idx]) / np.maximum(rng, 1e-9)
    F["rng_atr"] = rng / ai
    vol = g["tick_volume"].astype(float).to_numpy()
    F["vol_rel"] = vol[idx] / pd.Series(vol).rolling(96, min_periods=10).mean().to_numpy()[idx]
    F["n_celle_bar"] = pd.Series(idx).map(pd.Series(idx).value_counts()).to_numpy()
    return F


def select(t_order, score, busy_ex, idx, init_buf, q=0.8, mem=1000):
    """Living threshold: q-quantile of the last `mem` judged scores; one position at a time."""
    buf = list(init_buf[-mem:])
    taken = []
    thr_hist = []
    busy = -1
    for k in t_order:
        thr = np.quantile(buf, q) if len(buf) >= 50 else np.inf
        thr_hist.append(thr)
        if idx[k] > busy and score[k] >= thr:
            taken.append(k)
            busy = busy_ex[k]
        buf.append(score[k])
        if len(buf) > mem:
            buf.pop(0)
    return np.array(taken, int), np.array(thr_hist)


def breathing(R, base, compound=True):
    eq, peak, path, mults = 1.0, 1.0, [1.0], []
    for r in R:
        dd = 1 - eq / peak
        mult = 1.0 if dd <= 0.05 else max(0.25, 1 - 0.75 * (dd - 0.05) / (0.2375 - 0.05))
        risk = base * mult
        eq = eq * (1 + risk * r) if compound else eq + risk * r
        peak = max(peak, eq)
        path.append(eq)
        mults.append(mult)
    p = np.array(path)
    return {"finale_pct": round((p[-1] - 1) * 100, 1),
            "dd_max_pct": round(float(np.max(1 - p / np.maximum.accumulate(p))) * 100, 1)}


def stats(R):
    if len(R) == 0:
        return {"n": 0}
    w, ls = R[R > 0].sum(), -R[R < 0].sum()
    eq = np.cumsum(R)
    return {"n": int(len(R)), "media_R": round(float(R.mean()), 3), "vinte": round(float((R > 0).mean()), 3),
            "PF": round(float(w / ls), 2) if ls > 0 else None, "tot_R": round(float(R.sum()), 1),
            "dd_R": round(float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq])), 1)}


def main():
    import lightgbm as lgb  # noqa: PLC0415
    a = sys.argv[1:]
    g = pd.read_csv(a[a.index("--csv") + 1])
    g.index = pd.to_datetime(g["utc"], utc=True)
    g = g[["open", "high", "low", "close", "tick_volume", "spread"]].astype(float).sort_index()
    g = g[g.index >= pd.Timestamp("2010-06-01", tz="UTC")]
    x = ID.htf_context(g, ID.m15_context(g))
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    atr = x["atr"].to_numpy()
    cost_all = COST * c / 4000.0
    spread = g["spread"].to_numpy() * 0.01
    day = x["day"].to_numpy()
    newday = np.r_[False, day[1:] != day[:-1]]
    dow = pd.DatetimeIndex(day).dayofweek.to_numpy()
    roll = np.where(newday, np.where(dow == 3, 3, 1), 0).astype(np.int64)
    cells, sig = build_cells(g, x)
    frames = []
    for cid, name in enumerate(CELLS):
        s, raw = cells[name]
        sd = np.clip(raw, ID.STOP_MIN_ATR * atr, ID.STOP_MAX_ATR * atr)
        ok = (s != 0) & np.isfinite(sd) & (sd > 0)
        idx = np.nonzero(ok)[0]
        idx = idx[idx < len(c) - 3]
        d = s[idx].astype(np.int64)
        R, ex = manage(o, h, l, c, idx, d, sd[idx], cost_all[idx], roll, HOLD)
        frames.append(pd.DataFrame({"i": idx, "d": d, "sd": sd[idx], "cell": cid, "R": R, "ex": ex}))
        print(name, len(idx), "segnali, media R", round(float(np.nanmean(R)), 3), flush=True)
    C = pd.concat(frames, ignore_index=True).sort_values(["i", "cell"]).reset_index(drop=True)
    C = C[np.isfinite(C.R)].reset_index(drop=True)
    idx, d = C["i"].to_numpy(), C["d"].to_numpy()
    F = base_features(g, x, idx, d, C["cell"].to_numpy())
    F["_sd"] = C["sd"].to_numpy()
    F = extra_features(g, x, F, idx, d, sig[3], spread)
    F = F.drop(columns=["_sd"])
    F = F.replace([np.inf, -np.inf], np.nan)
    t = g.index[idx + 1]
    yr = t.year.to_numpy()
    tx = g.index[C["ex"].to_numpy()]
    y = C["R"].to_numpy()
    print("segnali totali", len(C), "ingressi del modello", F.shape[1], flush=True)
    rep = {"metodo": __doc__, "segnali": int(len(C)), "ingressi": int(F.shape[1]),
           "celle": {n: stats(y[C.cell.to_numpy() == k]) for k, n in enumerate(CELLS)}, "prove": {}}
    brains = {"LORO": dict(n_estimators=1500, learning_rate=0.01, num_leaves=127, min_child_samples=100,
                           subsample=0.8, subsample_freq=1, colsample_bytree=0.7, verbose=-1, n_jobs=4),
              "PRUDENTE": dict(n_estimators=300, learning_rate=0.02, num_leaves=7, min_child_samples=800,
                               subsample=0.7, subsample_freq=1, colsample_bytree=0.6, reg_lambda=20.0, verbose=-1,
                               n_jobs=4)}
    for bname, par in brains.items():
        res = {}
        for Y in TEST_YEARS:
            start = pd.Timestamp(f"{Y}-01-01", tz="UTC")
            tr = (tx < start)                                        # only trades already CLOSED before the year
            te = (yr == Y)
            if te.sum() == 0:
                continue
            m = lgb.LGBMRegressor(**par)
            m.fit(F[tr], np.clip(y[tr], -1.2, 3.0), categorical_feature=["rule"])
            sc = m.predict(F[te])
            init = m.predict(F[tr].iloc[-1000:])                     # warm-up memory (in-sample, so stricter)
            kk = np.nonzero(te)[0]
            taken, thr = select(np.arange(len(kk)), sc, C["ex"].to_numpy()[kk], idx[kk], init)
            Rt = y[kk][taken]
            days = te.sum() and max(1, (t[kk].max() - t[kk].min()).days * 5 / 7)
            allR = y[kk]
            rnd = np.random.default_rng(Y)
            rand_mean = float(np.mean([allR[rnd.choice(len(allR), len(taken), replace=False)].mean()
                                       for _ in range(200)])) if len(taken) else np.nan
            r = {"giudicati": int(len(kk)), "presi": int(len(taken)), "al_giorno": round(len(taken) / days, 2),
                 **stats(Rt), "tutti_i_segnali_media_R": round(float(allR.mean()), 3),
                 "a_caso_stessi_numeri_media_R": round(rand_mean, 3),
                 "conto_1_92pct": breathing(Rt, 0.0192), "conto_0_5pct": breathing(Rt, 0.005),
                 "per_cella": {CELLS[k]: int(v) for k, v in pd.Series(C.cell.to_numpy()[kk][taken]).value_counts().items()}}
            if Y == 2026:
                imp = pd.Series(m.feature_importances_, index=F.columns).sort_values(ascending=False)
                r["ingressi_piu_usati"] = imp.head(15).to_dict()
                tk = kk[taken]
                rep[f"trade_2026_{bname}"] = pd.DataFrame({"t": t[tk].astype(str), "cella": [CELLS[z] for z in C.cell.to_numpy()[tk]],
                                                           "dir": d[tk], "stop": C.sd.to_numpy()[tk].round(2), "R": y[tk].round(3)}).to_dict("records")
            res[str(Y)] = r
            print(bname, Y, {k: r[k] for k in ("giudicati", "presi", "al_giorno", "media_R", "PF", "tot_R",
                                               "tutti_i_segnali_media_R", "a_caso_stessi_numeri_media_R")},
                  r["conto_1_92pct"], flush=True)
        rep["prove"][bname] = res
    (ROOT / "research" / "raptor_replica.json").write_text(json.dumps(rep, default=str, indent=1))
    print("scritto research/raptor_replica.json")


if __name__ == "__main__":
    main()
