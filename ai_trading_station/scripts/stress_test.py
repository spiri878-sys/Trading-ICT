"""TUTTE le prove, in DOLLARI con lotto 0,01 (1 oncia: 1 $ di movimento = 1 $), per ogni strategia candidata.

Prove (uguali per tutte):
  A. risultato per periodo 2012-19 / 2020-22 / 2023-26 e per anno, costi Vantage fissi 0,29 $ a operazione
  B. costi raddoppiati (0,58 $)
  C. ingresso ritardato di una barra (esecuzione lenta)
  D. parametri vicini (la strategia non deve dipendere da un numero preciso)
  E. Monte Carlo: 10.000 anni simulati rimescolando le operazioni 2020-26
  F. solo acquisti / solo vendite
  G. 2026 con lo spread VERO del conto Vantage (colonna spread dell'export MT5)
Verdetto, regole fissate PRIMA dei risultati:
  TIENE      = positiva in tutti e 3 i periodi (A) + costi doppi positiva 2020-26 (B) + ritardo positiva 2020-26 (C)
               + almeno 60% dei parametri vicini positivi 2020-26 (D) + probabilita' di anno in perdita < 30% (E)
  DEBOLE     = positiva dal 2020 (A, B o C almeno A) ma non regge tutto il resto
  NON TIENE  = tutto il resto
Uso: python scripts/stress_test.py --csv DIR -> research/stress_test.json + research/STRESS_TEST.md
"""
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import intraday_search as IS  # noqa: E402
from xai import ta  # noqa: E402

P = {"2012-19": ("2012-01-01", "2020-01-01"), "2020-22": ("2020-01-01", "2023-01-01"), "2023-26": ("2023-01-01", "2027-01-01")}
RECENT = ("2020-01-01", "2027-01-01")
RNG = np.random.default_rng(7)


def ts(a):
    return pd.Timestamp(a, tz="UTC")


def summ(df):
    """df: t, dir, usd."""
    out = {}
    for k, (a, b) in P.items():
        m = df[(df.t >= ts(a)) & (df.t < ts(b))]
        out[k] = round(float(m.usd.sum()), 0) if len(m) else 0.0
    rec = df[(df.t >= ts(RECENT[0]))]
    eq = np.r_[0, np.cumsum(df.usd.to_numpy())]
    yrs = df.groupby(df.t.dt.year).usd.sum()
    days = max(1, (df.t.max() - ts("2012-01-01")).days * 5 / 7) if len(df) else 1
    return {"per_periodo": out, "n": int(len(df)), "al_giorno": round(len(df[df.t >= ts("2012-01-01")]) / days, 2),
            "vincenti": round(float((df.usd > 0).mean()), 2) if len(df) else 0,
            "media_usd": round(float(df.usd.mean()), 2) if len(df) else 0,
            "perdita_media_usd": round(float(df.usd[df.usd < 0].mean()), 1) if (df.usd < 0).any() else 0,
            "rischio_medio_usd": round(float(df.risk.mean()), 1) if "risk" in df and len(df) else 0,
            "dd_max_usd": round(float(np.max(np.maximum.accumulate(eq) - eq)), 0),
            "per_anno": {int(a): round(float(b), 0) for a, b in yrs.items()},
            "dal_2020_usd": round(float(rec.usd.sum()), 0)}


def monte_carlo(df, n_sim=10000):
    rec = df[df.t >= ts(RECENT[0])].usd.to_numpy()
    if len(rec) < 20:
        return {"ok": False}
    years = (df.t.max() - ts(RECENT[0])).days / 365.25
    per_year = max(1, int(round(len(rec) / years)))
    sims = RNG.choice(rec, size=(n_sim, per_year), replace=True)
    tot = sims.sum(1)
    eq = np.cumsum(sims, 1)
    dd = (np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1)
    return {"ok": True, "op_anno": per_year, "prob_anno_in_perdita": round(float((tot < 0).mean()), 3),
            "anno_mediano_usd": round(float(np.median(tot)), 0), "anno_peggiore_5pct_usd": round(float(np.percentile(tot, 5)), 0),
            "dd_95pct_usd": round(float(np.percentile(dd, 95)), 0)}


# ---------------------------------------------------------------- M15 intraday rules
def m15_trades(rules, filt="d1_h4", sl="struct", tp=3.0, hold=48, cost_mult=1.0, delay=0, real_spread=False):
    g, x = IS.G["g"], IS.G["x"]
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = x["atr"].to_numpy()
    X = {k: x[k].to_numpy() for k in ("d1", "h4", "h1")}
    sig = np.zeros(len(c), np.int64)
    for r in rules:
        s = IS.apply_filter(IS.G["sigs"][r], filt, X)
        sig = np.where(sig == 0, s, sig)
    if sl == "struct":
        sd = np.clip(np.where(sig == 1, IS.G["sl_l"], IS.G["sl_s"]), 0.5 * a, 3 * a)
    else:
        sd = float(sl) * a
    sd = np.where(np.isfinite(sd), sd, 0.0)
    if delay:
        sig = np.r_[np.zeros(delay, np.int64), sig[:-delay]]
        sd = np.r_[np.zeros(delay), sd[:-delay]]
    costs = np.full(len(c), IS.COST * cost_mult)
    if real_spread:
        sp = G_SPREAD
        costs = np.where(np.isfinite(sp), sp * 0.01 + 0.10 + 0.07, costs)
    ti, td, tr = IS.simulate(o, h, l, c, sig, sd, tp, hold, costs)
    risk = sd[ti - 1]
    return pd.DataFrame({"t": g.index[ti], "dir": td, "usd": tr * risk, "risk": risk})


def m15_neighbors(rules, base_filter):
    res = []
    for sl, tp, hold in itertools.product(("struct", "1.5", "2.0"), (2.0, 3.0, 4.0), (16, 48, 96)):
        df = m15_trades(rules, base_filter, sl, tp, hold)
        res.append(float(df[df.t >= ts(RECENT[0])].usd.sum()))
    return res


# ---------------------------------------------------------------- H4 trend following
def h4_bars(csv):
    g = pd.read_csv(Path(csv) / "XAUUSD_H1.csv.gz")
    g.index = pd.to_datetime(g["utc"], utc=True)
    return g.resample("4h", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()


def tf_trades(df, n=55, k=3.0, tp_atr=10.0, cost=0.29, delay=0):
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    atr = ta.atr(df).to_numpy()
    hh = pd.Series(h).rolling(n).max().shift(1).to_numpy()
    ll = pd.Series(l).rolling(n).min().shift(1).to_numpy()
    rows, i = [], max(n, 20) + 1
    while i < len(df) - 1 - delay:
        d = 1 if c[i] > hh[i] else (-1 if c[i] < ll[i] else 0)
        if not d or not np.isfinite(atr[i]):
            i += 1
            continue
        j0 = i + 1 + delay
        e = o[j0] + d * cost / 2
        stop = e - d * k * atr[i]
        tp = e + d * tp_atr * atr[i]
        risk, best, j = abs(e - stop), e, j0
        x = np.nan
        while j < len(df):
            if (d == 1 and l[j] <= stop) or (d == -1 and h[j] >= stop):
                x = (min(o[j], stop) if d == 1 else max(o[j], stop)) if j > j0 else stop
                break
            if (d == 1 and h[j] >= tp) or (d == -1 and l[j] <= tp):
                x = (max(o[j], tp) if d == 1 else min(o[j], tp)) if j > j0 else tp
                break
            best = max(best, h[j]) if d == 1 else min(best, l[j])
            if np.isfinite(atr[j]):
                stop = max(stop, best - k * atr[j]) if d == 1 else min(stop, best + k * atr[j])
            j += 1
        if np.isnan(x):
            j, x = len(df) - 1, c[-1]
        rows.append((df.index[j0], d, (x - d * cost / 2 - e) * d, risk))      # e already pays half the cost
        i = j
    return pd.DataFrame(rows, columns=["t", "dir", "usd", "risk"])


# ---------------------------------------------------------------- verdict
def fmt(v):
    return "non provato" if v != v else f"{v:.0f}"


def verdict(base, cost2, delay, neigh, mc):
    p = base["per_periodo"]
    all3 = all(v > 0 for v in p.values())
    rec_ok = p["2020-22"] > 0 and p["2023-26"] > 0
    share = float(np.mean(np.array(neigh) > 0)) if neigh else 0
    checks = {"3_periodi_positivi": all3, "costi_doppi_ok": cost2 > 0, "ritardo_ok": bool(delay > 0),
              "vicini_positivi_pct": round(share * 100), "prob_anno_perdita": mc.get("prob_anno_in_perdita")}
    if all3 and cost2 > 0 and delay > 0 and share >= 0.6 and mc.get("prob_anno_in_perdita", 1) < 0.3:
        return "TIENE", checks
    if rec_ok:
        return "DEBOLE", checks
    return "NON TIENE", checks


def evaluate(name, base_df, cost2_df, delay_df, neigh, real2026=None):
    base = summ(base_df)
    mc = monte_carlo(base_df)
    rec = lambda d: float("nan") if d is None else float(d[d.t >= ts(RECENT[0])].usd.sum())
    v, checks = verdict(base, rec(cost2_df), rec(delay_df), neigh, mc)
    if delay_df is None or not neigh:
        checks["nota"] = "ritardo e parametri vicini NON PROVATI (motore H1): non puo' risultare TIENE"
    r = base_df[base_df.t >= ts(RECENT[0])]
    out = {"nome": name, "verdetto": v, "controlli": checks, **base, "monte_carlo": mc,
           "costi_doppi_dal_2020_usd": round(rec(cost2_df), 0), "ritardo_1_barra_dal_2020_usd": round(rec(delay_df), 0),
           "acquisti_dal_2020_usd": round(float(r[r.dir == 1].usd.sum()), 0),
           "vendite_dal_2020_usd": round(float(r[r.dir == -1].usd.sum()), 0)}
    if real2026 is not None:
        out["2026_spread_vero_usd"] = round(float(real2026[real2026.t >= ts("2026-01-01")].usd.sum()), 0)
    print(f"{name:34} {v:10} {base['per_periodo']} dal2020={base['dal_2020_usd']} dd={base['dd_max_usd']} "
          f"{base['al_giorno']}/g {checks}", flush=True)
    return out


G_SPREAD = None


def main():
    global G_SPREAD
    a = sys.argv[1:]
    csv = a[a.index("--csv") + 1]
    IS.init(csv, "fixed")
    raw = pd.read_csv(Path(csv) / "XAUUSD_M15.csv.gz", usecols=["utc", "spread"])
    raw.index = pd.to_datetime(raw["utc"], utc=True)
    G_SPREAD = raw["spread"].reindex(IS.G["g"].index).to_numpy()
    results = []
    cands = [(f"{r} (col trend D1+H4)", [r], "d1_h4") for r in IS.G["sigs"]]
    cands += [(f"{r} (senza filtro trend)", [r], "none") for r in IS.G["sigs"]]
    cands += [("PORTAFOGLIO 3 (ASIA+MOMO+IMPULSE)", ["ASIA_BREAK", "MOMO_BREAK", "IMPULSE"], "d1_h4"),
              ("PORTAFOGLIO 10 regole col trend", list(IS.G["sigs"]), "d1_h4")]
    for name, rules, f in cands:
        base = m15_trades(rules, f)
        results.append(evaluate(name, base, m15_trades(rules, f, cost_mult=2.0), m15_trades(rules, f, delay=1),
                                m15_neighbors(rules, f), m15_trades(rules, f, real_spread=True)))
    h4 = h4_bars(csv)
    h4 = h4[h4.index >= ts("2010-06-01")]
    base = tf_trades(h4)
    neigh = []
    for n, k in itertools.product((20, 40, 55, 100), (2.0, 3.0, 4.0)):
        d = tf_trades(h4, n, k)
        neigh.append(float(d[d.t >= ts(RECENT[0])].usd.sum()))
    results.append(evaluate("TREND_FOLLOW_H4 (N55, stop 3 ATR)", base, tf_trades(h4, cost=0.58), tf_trades(h4, delay=1), neigh))
    h1 = ROOT / "research" / "h1_trades_usd.csv.gz"
    if h1.exists():
        t = pd.read_csv(h1)
        t["t"] = pd.to_datetime(t["t"], utc=True)
        t = t.rename(columns={"risk_usd": "risk"})
        for fam, d in t.groupby("family"):
            d = d.sort_values("t").reset_index(drop=True)
            d2 = d.assign(usd=d.usd - 0.29)                                     # costs doubled: one more round trip
            results.append(evaluate(f"{fam} H1 (motore del bot, col trend D1)", d, d2, None, [], None))
    out = ROOT / "research"
    (out / "stress_test.json").write_text(json.dumps(results, indent=1, default=str))
    order = {"TIENE": 0, "DEBOLE": 1, "NON TIENE": 2}
    lines = ["# Prove di resistenza, lotto 0,01 (risultati in dollari)", "", __doc__.split("Uso:")[0].strip(), "",
             "| Strategia | Verdetto | 2012-19 $ | 2020-22 $ | 2023-26 $ | op/giorno | perdita max dal picco $ | anno in perdita (prob.) | costi x2 dal 2020 $ | ritardo dal 2020 $ | vicini + |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(results, key=lambda r: (order[r["verdetto"]], -r["dal_2020_usd"])):
        p, c = r["per_periodo"], r["controlli"]
        lines.append(f"| {r['nome']} | **{r['verdetto']}** | {p['2012-19']:.0f} | {p['2020-22']:.0f} | {p['2023-26']:.0f} | "
                     f"{r['al_giorno']} | {r['dd_max_usd']:.0f} | {r['monte_carlo'].get('prob_anno_in_perdita')} | "
                     f"{r['costi_doppi_dal_2020_usd']:.0f} | {fmt(r['ritardo_1_barra_dal_2020_usd'])} | {c['vicini_positivi_pct'] if 'nota' not in c else 'non provato'} |")
    (out / "STRESS_TEST.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
