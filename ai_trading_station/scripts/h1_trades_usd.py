"""Operazioni delle famiglie H1 del bot (motore completo, gestione standard, costi Vantage, solo col trend D1),
in dollari con 0,01 lotti (1 oncia). Uso: python scripts/h1_trades_usd.py --csv DIR -> research/h1_trades_usd.csv.gz"""
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
import pandas as pd  # noqa: E402

from xai import lab as L, strategies as SE  # noqa: E402

FAMS = [k for k in SE.STANDARD if k not in ("MACRO_EVENT", "INTERMARKET")]
G = {}


def init(csv):
    g = pd.read_csv(Path(csv) / "XAUUSD_H1.csv.gz")
    g.index = pd.to_datetime(g["utc"], utc=True)
    g = g.rename(columns={"tick_volume": "volume"})[["open", "high", "low", "close", "volume"]]
    G["g"], G["f"], G["bias"], G["d1"] = g, SE.F(g), L.htf_bias(g), L.d1_dir(g)


def run(fam):
    bt = L.BTConfig(max_hold=48, costs=L.Costs(spread=0.12, slippage=0.05, commission=0.07))
    tr = L.backtest(G["f"], [fam], SE.EngineConfig(), bt, G["bias"], None, 210, None, G["d1"])
    print(fam, len(tr), flush=True)
    return [{"family": fam, "t": t.t_entry, "dir": t.direction, "r": t.r, "risk_usd": abs(t.entry - t.sl),
             "usd": t.r * abs(t.entry - t.sl)} for t in tr]


if __name__ == "__main__":
    csv = sys.argv[sys.argv.index("--csv") + 1]
    fams = [f for f in FAMS if f in SE.FAMILIES]
    with Pool(2, initializer=init, initargs=(csv,)) as p:
        rows = [r for part in p.map(run, fams) for r in part]
    pd.DataFrame(rows).to_csv(ROOT / "research" / "h1_trades_usd.csv.gz", index=False)
