"""Build / update the persistent market memory.

PRIORITY: the XAUUSD history of YOUR MT5 broker (source BROKER_MT5), on the Windows VPS:
    python scripts/build_memory.py --mt5 XAUUSD --tf M15 H1 --bars 100000
Additional research only (gold futures COMEX from the cached Yahoo files, source COMEX_FUTURES, never mixed):
    python scripts/build_memory.py --comex
Re-running only adds the new bars (incremental). Writes research/MEMORIA.md with the stored cases per family.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from xai import analogs as A, datafeed, memory as M, mtf  # noqa: E402
from xai.servertime import ServerClock  # noqa: E402


def report(con, out: Path):
    lines = ["# Memoria storica di mercato (generato da scripts/build_memory.py)", "",
             "Casi = ogni segnale grezzo di ogni famiglia, esito con il modello pessimista del laboratorio (costi, "
             "stop prima del target). Uno alla volta per famiglia. NON sono risultati di trading: sono la base per "
             "il confronto con i casi simili. Le fonti non vengono mai mescolate.", ""]
    for s in M.summary(con):
        lines += [f"## {s['source']} · {s['symbol']} · {s['tf']}", f"{s['provenance']}  ",
                  f"barre {s['first']} → {s['last']} ({s['n_bars']}), casi {s['cases']} (risolti {s['resolved']}), "
                  f"eventi di struttura {s['events']}", "",
                  "| Famiglia | Dir | Casi | Positivi | Aspettativa R | PF | DD max R | IC 90% | Affidabilità |",
                  "|---|---|---|---|---|---|---|---|---|"]
        c = M.cases(con, s["source"], s["symbol"], s["tf"])
        for (fam, d), g in c.groupby(["family", "dir"]):
            st = A.stats(g["r"].to_numpy(float))
            lines.append(f"| {fam} | {'BUY' if d == 1 else 'SELL'} | {st['n']} | {st['wins']} | {st['expectancy_r']:+.3f} | "
                         f"{st['profit_factor']} | {st['max_dd_r']} | {st.get('ci90', '-')} | {st['reliability']} |")
        lines.append("")
    out.write_text("\n".join(lines) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "research" / "market_memory.sqlite"))
    ap.add_argument("--mt5")
    ap.add_argument("--tf", nargs="+", default=["M15", "H1"])
    ap.add_argument("--bars", type=int, default=100000)
    ap.add_argument("--comex", action="store_true")
    ap.add_argument("--server-time", default="NY_CLOSE", help="regola dell'orologio del server MT5 (servertime.py)")
    a = ap.parse_args(argv)
    con = M.connect(a.db)
    if a.mt5:
        clock = ServerClock(a.server_time)
        with datafeed.mt5_session(a.mt5):                   # initialize + symbol check + shutdown (A2)
            for tf in a.tf:
                df = datafeed.mt5_bars(a.mt5, tf, a.bars, clock).rename(columns={"tick_volume": "volume"})
                print(tf, M.update(con, df, "BROKER_MT5", a.mt5, tf,
                                   provenance=f"broker MT5 {a.mt5} {tf} bid OHLC, orari UTC da regola {clock.rule}"))
            fr = {tf: datafeed.mt5_bars(a.mt5, tf, n, clock) for tf, n in (("D1", 3000), ("H4", 6000), ("H1", 20000))}
        M.store_zones(con, "BROKER_MT5", a.mt5, fr, fr["H1"].index[-1] + pd.Timedelta(hours=1))
    if a.comex:
        h1 = datafeed.load("GOLD_FUT", "1h")
        print("H1", M.update(con, h1, "COMEX_FUTURES", "GC=F", "H1"))
        fr = {"H1": h1, "H4": mtf.resample(h1, "H4"), "D1": datafeed.load("GOLD_FUT", "1d")}
        M.store_zones(con, "COMEX_FUTURES", "GC=F", fr, h1.index[-1] + pd.Timedelta(hours=1))
    if not (a.mt5 or a.comex):
        ap.error("usare --mt5 SIMBOLO (priorità) e/o --comex")
    report(con, ROOT / "research" / "MEMORIA.md")
    print("ok:", a.db)


if __name__ == "__main__":
    main()
