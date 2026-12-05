"""Portafoglio multi-strategia sul grafico: il motore guarda tutte le famiglie ammesse a ogni barra e apre la migliore
(come il Brain dal vivo). Prova onesta con separazione nel tempo:
  1. SCELTA delle famiglie solo sugli anni di studio (prima di --split): tiene quelle con aspettativa > 0 e
     almeno 30 trade (regola fissata prima di guardare il periodo di verifica);
  2. VERIFICA del portafoglio scelto sugli anni dopo --split, mai usati per la scelta.
Mostra anche il portafoglio "a mano" (--manual) sullo stesso periodo: e' scelto guardando risultati che includono
quel periodo, quindi e' ottimista (dichiarato nel rapporto).

Uso: python scripts/portfolio_test.py --csv DIR --tf 1h --split 2018-01-01 [--costs vantage] [--manual A,B,C]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from xai import lab as L, sessions as SS, strategies as SE  # noqa: E402

OUT = ROOT / "research"


def arg(a, k, d=None):
    return a[a.index(k) + 1] if k in a else d


def load(d, tf):
    g = pd.read_csv(Path(d) / ("XAUUSD_%s.csv.gz" % {"1h": "H1", "15m": "M15"}[tf]))
    g.index = pd.to_datetime(g["utc"], utc=True)
    return g.rename(columns={"tick_volume": "volume"})[["open", "high", "low", "close", "volume"]]


def summary(tr):
    m = L.metrics(tr)
    if not m.get("n"):
        return m
    sess = pd.Series([t.r for t in tr], index=[SS.group(t.t_entry) for t in tr]).groupby(level=0).agg(["count", "mean", "sum"])
    fam = pd.Series([t.r for t in tr], index=[t.family for t in tr]).groupby(level=0).agg(["count", "mean", "sum"])
    m["by_session"] = {k: [int(v["count"]), round(v["mean"], 3), round(v["sum"], 1)] for k, v in sess.iterrows()}
    m["by_family"] = {k: [int(v["count"]), round(v["mean"], 3), round(v["sum"], 1)] for k, v in fam.iterrows()}
    m["mc"] = L.monte_carlo(tr)
    return m


def main():
    a = sys.argv[1:]
    tf = arg(a, "--tf", "1h")
    hold = {"1h": 48, "15m": 64}[tf]
    costs = L.Costs(spread=0.12, slippage=0.05, commission=0.07) if arg(a, "--costs") == "vantage" else L.Costs()
    bt = L.BTConfig(max_hold=hold, costs=costs)
    g = load(arg(a, "--csv"), tf)
    f = SE.F(g)
    bias = L.htf_bias(g)
    d1 = L.d1_dir(g) if "--d1-filter" in a else None      # only in the direction of the daily trend
    split = int(np.searchsorted(g.index, pd.Timestamp(arg(a, "--split", "2018-01-01"), tz="UTC")))
    fams = [k for k in SE.STANDARD if k not in ("MACRO_EVENT", "INTERMARKET")]
    study = {}
    for fam in ([] if "--no-study" in a else fams):
        m = L.metrics(L.backtest(f, [fam], SE.EngineConfig(), bt, bias, None, 210, split, d1))
        study[fam] = {"n": m.get("n", 0), "exp": round(m.get("expectancy_r", 0) or 0, 3), "pf": m.get("pf")}
        print(fam, study[fam], flush=True)
    chosen = [k for k, v in study.items() if v["n"] >= 30 and v["exp"] > 0]
    res = {"d1_filter": d1 is not None, "tf": tf, "split": str(g.index[split]), "costs": costs.__dict__, "study": study, "chosen": chosen}
    if chosen:
        res["chosen_verify"] = summary(L.backtest(f, chosen, SE.EngineConfig(), bt, bias, None, split, f.n - 1, d1))
    man = arg(a, "--manual")
    if man:
        res["manual"] = man.split(",")
        res["manual_verify"] = summary(L.backtest(f, res["manual"], SE.EngineConfig(), bt, bias, None, split, f.n - 1, d1))
        res["manual_study_period"] = summary(L.backtest(f, res["manual"], SE.EngineConfig(), bt, bias, None, 210, split, d1))
    tag = arg(a, "--tag", f"{tf}")
    (OUT / f"portafoglio_{tag}.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if k != "study"}, indent=1, default=str))


if __name__ == "__main__":
    main()
