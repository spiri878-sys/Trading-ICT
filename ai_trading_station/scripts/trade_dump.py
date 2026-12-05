"""Tutti i segnali grezzi di ogni famiglia (senza filtri di punteggio, regime o bias) con le caratteristiche del
mercato al momento del segnale, per studiare QUANDO una strategia funziona. Nessuna informazione futura: ogni
caratteristica e' calcolata con barre chiuse prima del segnale.

Uso: python scripts/trade_dump.py --csv DIR --tf 1h [--costs vantage] [--procs 2] -> research/trades_<tf>.csv.gz
"""
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from xai import lab as L, sessions as SS, strategies as SE, ta  # noqa: E402

G = {}


def arg(a, k, d=None):
    return a[a.index(k) + 1] if k in a else d


def daily_ctx(g: pd.DataFrame) -> pd.DataFrame:
    """Daily context known at each bar (completed days only, shifted by one day)."""
    d = g.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    c = d["close"]
    out = pd.DataFrame({"d1_above200": (c > ta.ema(c, 200)).astype(int), "d1_above50": (c > ta.ema(c, 50)).astype(int),
                        "d1_adx": ta.adx(d).iloc[:, 0], "d1_ret20": c.pct_change(20),
                        "d1_atr_pct": ta.atr(d) / c}, index=d.index).shift(1)
    day = g.index.normalize()
    return out.reindex(day).set_axis(g.index)


def run(fam):
    f, bias, bt, dctx = G["f"], G["bias"], G["bt"], G["dctx"]
    cfg = SE.EngineConfig(min_score=0, use_regime_filter=False, use_htf_filter=False)
    rows = []
    for t in L.backtest(f, [fam], cfg, bt, bias, None):
        i = t.i_signal
        rows.append({"family": fam, "dir": t.direction, "t": t.t_entry, "r": t.r, "reason": t.reason,
                     "score": t.score, "rr": (t.tp - t.entry) / (t.entry - t.sl) * t.direction if t.entry != t.sl else np.nan,
                     "session": SS.group(f.t[i]), "regime": f.regime[i], "adx": f.adx[i], "atr_ratio": f.atr_ratio[i],
                     "rsi": f.rsi[i], "bias": int(bias[i]), "above_e200": int(f.c[i] > f.e200[i]),
                     **{k: dctx[k].iloc[i] for k in dctx.columns}})
    print(fam, len(rows), flush=True)
    return rows


def init(csv, tf, costs):
    g = pd.read_csv(Path(csv) / ("XAUUSD_%s.csv.gz" % {"1h": "H1", "15m": "M15"}[tf]))
    g.index = pd.to_datetime(g["utc"], utc=True)
    g = g.rename(columns={"tick_volume": "volume"})[["open", "high", "low", "close", "volume"]]
    G["f"] = SE.F(g)
    G["bias"] = L.htf_bias(g)
    G["bt"] = L.BTConfig(max_hold={"1h": 48, "15m": 64}[tf], costs=costs)
    G["dctx"] = daily_ctx(g)


def main():
    a = sys.argv[1:]
    tf = arg(a, "--tf", "1h")
    costs = L.Costs(spread=0.12, slippage=0.05, commission=0.07) if arg(a, "--costs") == "vantage" else L.Costs()
    fams = [k for k in SE.FAMILIES if k not in ("MACRO_EVENT", "INTERMARKET")]
    with Pool(int(arg(a, "--procs", "2")), initializer=init, initargs=(arg(a, "--csv"), tf, costs)) as p:
        rows = [r for part in p.map(run, fams) for r in part]
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "research" / f"trades_{tf}.csv.gz", index=False)
    print(len(df), "trade")


if __name__ == "__main__":
    main()
