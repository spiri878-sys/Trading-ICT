"""Ricerca delle ENTRATE intraday di qualita' (obiettivo dell'utente: 3-5 operazioni al giorno, non a caso).

Metodo anti-illusione (fissato PRIMA di guardare i risultati):
  - SCOPERTA  2012-2019: si provano tutte le regole d'ingresso x tutte le uscite della griglia;
  - CONFERMA  2020-2022: passano solo le combinazioni positive in scoperta (>= +0,05 R, >= 150 trade) E in conferma;
  - PROVA FINALE 2023-2026: mai usata per scegliere; si guarda una volta sola, alla fine.
Tutte le caratteristiche sono calcolate con barre GIA' CHIUSE; ingresso all'apertura della barra M15 successiva;
se nella stessa barra si toccano stop e obiettivo, conta lo stop (pessimista). Costi per giro: spread + 2 x
slittamento + commissione (Vantage 0,12 + 0,10 + 0,07 = 0,29 $): --cost-mode fixed = 0,29 $ anche negli anni vecchi
(prudente); --cost-mode rel = 0,29 $ x prezzo / 4000 (stesso peso dei costi di oggi, oro a ~4000 $).

Uso: python scripts/intraday_search.py --csv DIR [--procs 4] [--cost-mode fixed|rel] -> research/intraday_search_<mode>.json
"""
import itertools
import json
import sys
from multiprocessing import Pool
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
G = {}


@numba.njit(cache=True)
def simulate(o, h, l, c, sig, sl_dist, tp_r, max_hold, costs):
    """sig[i] = +1/-1 at the close of bar i. One position at a time. Returns (entry bar, dir, R)."""
    n = len(o)
    out_i = np.empty(n, np.int64)
    out_d = np.empty(n, np.int64)
    out_r = np.empty(n, np.float64)
    k = 0
    i = 0
    while i < n - 2:
        d = sig[i]
        s = sl_dist[i]
        if d == 0 or not (s > 0):
            i += 1
            continue
        cost = costs[i]
        e = o[i + 1] + d * cost / 2
        sl = e - d * s
        tp = e + d * tp_r * s
        x = np.nan
        j = i + 1
        last = min(n - 1, i + max_hold)
        while j <= last:
            if d == 1:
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
            j += 1
        if np.isnan(x):
            j = last
            x = c[j]
        x -= d * cost / 2
        out_i[k] = i + 1
        out_d[k] = d
        out_r[k] = (x - e) * d / s
        k += 1
        i = j + 1
    return out_i[:k], out_d[:k], out_r[:k]


def load(csv):
    g = pd.read_csv(Path(csv) / "XAUUSD_M15.csv.gz")
    g.index = pd.to_datetime(g["utc"], utc=True)
    return g[["open", "high", "low", "close"]].astype(float)


def context(g):
    """Every column is known at the CLOSE of the bar it is on (rules in python/xai/intraday.py)."""
    return ID.htf_context(g, ID.m15_context(g))


def signals(g, x):
    return ID.signals(g, x)



FILTERS = ("none", "d1", "d1_h4", "h1_h4")
EXITS = [dict(sl=s, tp=t, hold=hd) for s, t, hd in itertools.product(("1.0", "1.5", "struct"), (1.0, 1.5, 2.0, 3.0), (16, 48))]


def apply_filter(sig, f, X):
    if f == "none":
        return sig
    if f == "d1":
        return np.where(sig == X["d1"], sig, 0)
    if f == "d1_h4":
        return np.where((sig == X["d1"]) & (sig == X["h4"]), sig, 0)
    return np.where((sig == X["h1"]) & (sig == X["h4"]), sig, 0)


def stats(t, r, idx):
    out = {}
    tt = idx[t]
    for k, (a, b) in PERIODS.items():
        m = (tt >= pd.Timestamp(a, tz="UTC")) & (tt < pd.Timestamp(b, tz="UTC"))
        rr = r[m]
        if len(rr) == 0:
            out[k] = {"n": 0}
            continue
        days = max(1, (min(pd.Timestamp(b, tz="UTC"), idx[-1]) - pd.Timestamp(a, tz="UTC")).days * 5 / 7)
        yrs = pd.Series(rr, index=tt[m].year).groupby(level=0).sum()
        eq = np.cumsum(rr)
        out[k] = {"n": int(len(rr)), "per_day": round(len(rr) / days, 2), "exp": round(float(rr.mean()), 4),
                  "tot": round(float(rr.sum()), 1), "win": round(float((rr > 0).mean()), 3),
                  "dd": round(float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq])), 1),
                  "years_pos": f"{int((yrs > 0).sum())}/{len(yrs)}"}
    return out


def job(name):
    g, x, sigs, sl_l, sl_s = G["g"], G["x"], G["sigs"], G["sl_l"], G["sl_s"]
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    X = {k: x[k].to_numpy() for k in ("d1", "h4", "h1")}
    a = x["atr"].to_numpy()
    res = []
    for f in FILTERS:
        sig = apply_filter(sigs[name], f, X)
        for ex in EXITS:
            if ex["sl"] == "struct":
                sd = np.where(sig == 1, sl_l, sl_s)
                sd = np.clip(sd, 0.5 * a, 3.0 * a)
            else:
                sd = float(ex["sl"]) * a
            sd = np.where(np.isfinite(sd), sd, 0.0)
            ti, td, tr = simulate(o, h, l, c, sig.astype(np.int64), sd, ex["tp"], ex["hold"], G["costs"])
            res.append({"rule": name, "filter": f, **ex, "stats": stats(ti, tr, g.index)})
    print(name, "fatto", flush=True)
    return res


def init(csv, mode="fixed"):
    G["mode"] = mode
    g = load(csv)
    g = g[g.index >= pd.Timestamp("2010-06-01", tz="UTC")]
    x = context(g)
    G["g"], G["x"] = g, x
    G["sigs"], G["sl_l"], G["sl_s"] = signals(g, x)
    c = g["close"].to_numpy()
    G["costs"] = COST * c / 4000.0 if G.get("mode") == "rel" else np.full(len(c), COST)


def main():
    a = sys.argv[1:]
    csv = a[a.index("--csv") + 1]
    procs = int(a[a.index("--procs") + 1]) if "--procs" in a else 4
    mode = a[a.index("--cost-mode") + 1] if "--cost-mode" in a else "fixed"
    init(csv, mode)
    names = list(G["sigs"])
    with Pool(procs, initializer=init, initargs=(csv, mode)) as p:
        res = [r for part in p.map(job, names) for r in part]
    passed = [r for r in res if r["stats"]["scoperta"].get("n", 0) >= 150 and r["stats"]["scoperta"]["exp"] >= 0.05
              and r["stats"]["conferma"].get("n", 0) >= 50 and r["stats"]["conferma"]["exp"] > 0]
    out = {"metodo": __doc__, "cost": COST, "cost_mode": mode, "n_combinazioni": len(res), "passate": passed, "tutte": res}
    (ROOT / "research" / f"intraday_search_{mode}.json").write_text(json.dumps(out, default=str))
    print(len(res), "combinazioni,", len(passed), "passano scoperta+conferma")
    for r in sorted(passed, key=lambda r: -r["stats"]["conferma"]["exp"])[:40]:
        s = r["stats"]
        print(f"{r['rule']:16} {r['filter']:6} sl={r['sl']:6} tp={r['tp']} hold={r['hold']:2} | "
              f"S {s['scoperta']['n']:5} {s['scoperta']['exp']:+.3f} {s['scoperta']['per_day']} | "
              f"C {s['conferma']['n']:4} {s['conferma']['exp']:+.3f} | "
              f"F {s['finale'].get('n')} {s['finale'].get('exp')} anni+ {s['finale'].get('years_pos')}")


if __name__ == "__main__":
    main()
