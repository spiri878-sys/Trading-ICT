"""Portafoglio delle entrate ICT che reggono da sole (research/ict_search.json): kill zone (Londra 2-5 / NY 7-11 ora NY)
+ trend D1, stop strutturale, obiettivo 3 R, chiusura dopo 32 barre M15. Prove: costi x1/x2/x3, ingresso una barra
dopo, massimo 1 o 2 posizioni insieme. Dollari a 0,01 lotti (1 $ di prezzo = 1 $).
Uso: python scripts/ict_portfolio.py --csv FILE_M15.csv.gz"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "python"))
import numpy as np, pandas as pd  # noqa: E401,E402
import ict_search as S  # noqa: E402
from xai import intraday as ID  # noqa: E402

SETS = {"A_tutte4": ("MOMO_BREAK", "OTE", "SILVER_BULLET", "NY_ORB"),
        "B_+sweep_asia": ("MOMO_BREAK", "OTE", "SILVER_BULLET", "NY_ORB", "SWEEP_MSS", "ASIA_BREAK"),
        "C_solo_momo": ("MOMO_BREAK",), "D_senza_momo": ("OTE", "SILVER_BULLET", "NY_ORB")}


def run(g, x, rules, names, cost_mult, delay, maxpos, tp=3.0):
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    atr = x["atr"].to_numpy(); d1 = x["d1"].to_numpy(); nyh = x["ny_h"].to_numpy()
    kz = ((nyh >= 2) & (nyh < 5)) | ((nyh >= 7) & (nyh < 11))
    cost = S.COST * c / 4000.0 * cost_mult
    ev = []
    for pr, nm in enumerate(names):
        s, raw = rules[nm]
        sd = np.clip(raw, ID.STOP_MIN_ATR * atr, ID.STOP_MAX_ATR * atr)
        ok = (s != 0) & (s == d1) & kz & np.isfinite(sd) & (sd > 0)
        for i in np.nonzero(ok)[0]:
            if i + 1 + delay < len(c) - 1:
                ev.append((i + delay, pr, int(s[i]), float(sd[i]), nm))
    ev.sort()
    open_until = []
    rows = []
    for i, pr, d, sd, nm in ev:
        open_until = [u for u in open_until if u >= i]
        if len(open_until) >= maxpos or any(r[0] == i for r in rows[-3:]):
            continue
        R = S.outcome(o, h, l, c, np.array([i]), np.array([d]), np.array([sd]), np.array([cost[i]]), np.array([tp]), S.HOLD)[0, 0]
        open_until.append(S.exit_bar(o, h, l, c, i, d, sd, cost[i], tp, S.HOLD))
        rows.append((i, nm, d, R, R * sd))
    df = pd.DataFrame(rows, columns=["i", "rule", "d", "R", "usd"])
    df["t"] = g.index[df["i"] + 1]
    return df


def main():
    a = sys.argv[1:]
    g = pd.read_csv(a[a.index("--csv") + 1]); g.index = pd.to_datetime(g["utc"], utc=True)
    g = g[["open", "high", "low", "close"]].astype(float).sort_index()
    g = g[g.index >= pd.Timestamp("2010-06-01", tz="UTC")]
    x, rules = S.build(g)
    for sname, names in SETS.items():
        for cm, dl, mp in ((1, 0, 1), (2, 0, 1), (3, 0, 1), (1, 1, 1), (1, 0, 2), (2, 1, 2)):
            df = run(g, x, rules, names, cm, dl, mp)
            t, r, u = df["t"], df["R"].to_numpy(), df["usd"].to_numpy()
            st = {p: S.summarize(pd.DatetimeIndex(t), r, p, u) for p in S.PERIODS}
            print(f"{sname:14} costi x{cm} ritardo {dl} pos {mp} | " + " | ".join(S.fmt(k, st[k]) for k in S.PERIODS), flush=True)
            if cm == 1 and dl == 0 and mp == 2:
                yr = df.groupby(df["t"].dt.year).agg(n=("R", "size"), R=("R", "sum"), usd=("usd", "sum")).round(1)
                print("   per anno:", yr.to_dict("index"))
                df.to_csv(ROOT / "research" / f"ict_portfolio_{sname}.csv.gz", index=False)


if __name__ == "__main__":
    main()
