"""Confronta gli ingressi del backtest MT5 di XAI_Strategie (Common\\Files\\XAI_strategie_ingressi.csv) con quelli
della ricerca (research/mega_portafoglio_H1.csv.gz e _M15.csv.gz). Dice quante entrate coincidono (stessa ora,
stessa regola, stessa direzione) per capire se il robot MT5 fa esattamente quello che e' stato provato.

Uso: python scripts/confronta_backtest_mt5.py PERCORSO\\XAI_strategie_ingressi.csv
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
H1 = ["MACD_CROSS", "INSIDE_BREAK", "ICHI_TK", "ASIA_BREAK", "MACD_ZERO", "KUMO_BREAK"]
M15 = ["CAMA_H4", "BB_SQUEEZE", "HEIKIN", "THREE_BAR", "ASIA_BREAK", "PIVOT_R1", "CCI_100", "NR7_BREAK",
       "LW_VOLBREAK", "PSAR", "PWH_BREAK", "SILVER_BULLET"]


def server_to_utc(s):
    ny = (pd.to_datetime(s) - pd.Timedelta(hours=7)).dt.tz_localize("America/New_York", ambiguous="NaT",
                                                                       nonexistent="shift_forward")
    return ny.dt.tz_convert("UTC")


def main():
    ea = pd.read_csv(sys.argv[1], sep=";", encoding="latin-1")
    ea["t"] = server_to_utc(ea["time_server"].str.replace(".", "-", regex=False)).dt.floor("15min")
    for pk, names in (("H1", H1), ("M15", M15)):
        r = pd.read_csv(ROOT / "research" / f"mega_portafoglio_{pk}.csv.gz")
        r["t"] = pd.to_datetime(r["t"], utc=True)
        r["regola"] = [names[m] for m in r["m"]]
        e = ea[ea["pacchetto"] == pk]
        if e.empty:
            print(pk, ": nessun ingresso nel file MT5")
            continue
        r = r[(r["t"] >= e["t"].min()) & (r["t"] <= e["t"].max())]
        key_e = set(zip(e["t"], e["regola"]))
        key_r = set(zip(r["t"], r["regola"]))
        both = key_e & key_r
        print(f"{pk}: MT5 {len(key_e)} ingressi, ricerca {len(key_r)}, coincidono {len(both)} "
              f"({100 * len(both) / max(1, len(key_r)):.0f}% della ricerca, {100 * len(both) / max(1, len(key_e)):.0f}% di MT5)")
        for k in sorted(key_r - key_e)[:10]:
            print("   solo ricerca:", k)
        for k in sorted(key_e - key_r)[:10]:
            print("   solo MT5:    ", k)


if __name__ == "__main__":
    main()
