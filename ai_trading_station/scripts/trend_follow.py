"""Trend following classico (rottura del canale di N barre + stop mobile a k ATR), su H4 e D1 dell'oro.
Idea opposta alle famiglie "da trader": poche operazioni, si lascia correre il guadagno, si taglia la perdita.
Prova di robustezza: TUTTA la griglia di parametri, divisa in due periodi (2008-2017 / 2018-2026): conta quante
combinazioni guadagnano in entrambi. Nessuna scelta del parametro migliore.

Ingresso all'apertura della barra dopo la chiusura oltre il canale; stop iniziale k ATR; stop mobile k ATR dal
massimo (minimo) raggiunto, aggiornato a fine barra; uscita all'apertura successiva se la chiusura lo supera
(pessimista: se il minimo tocca lo stop, esce allo stop o all'apertura se peggiore). Costi Vantage per lato.
Risultato in R = multipli del rischio iniziale.

Uso: python scripts/trend_follow.py --csv DIR
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from xai import ta  # noqa: E402

COST = 0.12 / 2 + 0.05          # half spread + slippage per side ($)
COMM = 0.07                     # per round turn ($)


def bars(csv, rule):
    g = pd.read_csv(Path(csv) / "XAUUSD_H1.csv.gz")
    g.index = pd.to_datetime(g["utc"], utc=True)
    if rule == "1D":                                   # trading day = New York 17:00 close
        ny = g.index.tz_convert("America/New_York")
        key = (ny + pd.Timedelta(hours=7)).normalize().tz_localize(None)
        d = g.groupby(key).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"))
        d.index = pd.to_datetime(d.index).tz_localize("UTC")
        return d
    return g.resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()


def run(df, n, k, long_only=False):
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    atr = ta.atr(df).to_numpy()
    hh = pd.Series(h).rolling(n).max().shift(1).to_numpy()
    ll = pd.Series(l).rolling(n).min().shift(1).to_numpy()
    t = df.index
    trades = []
    pos, i = 0, max(n, 20) + 1
    while i < len(df) - 1:
        if pos == 0:
            d = 1 if c[i] > hh[i] else (-1 if c[i] < ll[i] and not long_only else 0)
            if d and np.isfinite(atr[i]):
                e = o[i + 1] + d * COST
                stop = e - d * k * atr[i]
                risk = abs(e - stop)
                best, pos, j0 = e, d, i + 1
                j = i + 1
                while j < len(df):
                    if (d == 1 and l[j] <= stop) or (d == -1 and h[j] >= stop):
                        x = (min(o[j], stop) if d == 1 else max(o[j], stop)) if j > j0 else stop
                        break
                    best = max(best, h[j]) if d == 1 else min(best, l[j])
                    if np.isfinite(atr[j]):
                        stop = max(stop, best - k * atr[j]) if d == 1 else min(stop, best + k * atr[j])
                    j += 1
                else:
                    j, x = len(df) - 1, c[-1]
                x -= d * COST
                trades.append((t[j0], d, ((x - e) * d - COMM) / risk))
                pos, i = 0, j
                continue
        i += 1
    return pd.DataFrame(trades, columns=["t", "dir", "r"])


def stats(tr):
    if not len(tr):
        return {"n": 0}
    r = tr["r"].to_numpy()
    eq = np.cumsum(r)
    yrs = tr.groupby(tr["t"].dt.year)["r"].sum()
    return {"n": len(r), "exp": round(float(r.mean()), 3), "total": round(float(r.sum()), 1),
            "pf": round(float(r[r > 0].sum() / -r[r < 0].sum()), 2) if (r < 0).any() else None,
            "win": round(float((r > 0).mean()), 2), "dd": round(float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq])), 1),
            "years_pos": round(float((yrs > 0).mean()), 2), "by_year": {int(a): round(float(b), 1) for a, b in yrs.items()}}


def main():
    a = sys.argv[1:]
    csv = a[a.index("--csv") + 1]
    split = pd.Timestamp("2018-01-01", tz="UTC")
    out = {}
    for tf, rule in (("H4", "4h"), ("D1", "1D")):
        df = bars(csv, rule)
        for lo in (False, True):
            grid = []
            for n in (20, 40, 55, 100):
                for k in (2.0, 3.0, 4.0):
                    tr = run(df, n, k, lo)
                    s1, s2 = stats(tr[tr.t < split]), stats(tr[tr.t >= split])
                    grid.append({"n": n, "k": k, "A_2008_2017": s1, "B_2018_2026": s2})
            both = sum(1 for g in grid if g["A_2008_2017"].get("exp", -1) > 0 and g["B_2018_2026"].get("exp", -1) > 0)
            key = f"{tf}_{'solo_long' if lo else 'long_short'}"
            out[key] = {"grid": grid, "positive_both_periods": f"{both}/{len(grid)}"}
            print(key, out[key]["positive_both_periods"])
            for g in grid:
                A, B = g["A_2008_2017"], g["B_2018_2026"]
                print(f"  N={g['n']:>3} k={g['k']}: 2008-17 n={A.get('n')} exp={A.get('exp')} tot={A.get('total')} | "
                      f"2018-26 n={B.get('n')} exp={B.get('exp')} tot={B.get('total')} anni+={B.get('years_pos')} dd={B.get('dd')}")
    (ROOT / "research" / "trend_following.json").write_text(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
