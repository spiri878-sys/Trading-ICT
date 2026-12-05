"""Prova della meccanica "Hybrid System" (bot venduto su Telegram) su XAUUSD e BTCUSD. SOLO RICERCA: non tocca il bot.

Meccanica ricostruita dalle schermate/video dell'utente:
  - ingresso a ROTTURA con ordini pendenti: buy stop sul massimo e sell stop sul minimo delle ultime N barre M15;
  - stop FISSO (sul BTC 400 punti = ~0,57% del prezzo; qui in % del prezzo, cosi' vale per ogni anno);
  - dopo un piccolo movimento a favore (B) lo stop va in PAREGGIO + piccolo guadagno (L, sul BTC ~17 punti);
  - poi stop che segue il prezzo (trailing, distanza T); nessun obiettivo fisso; una posizione alla volta.
Simulazione pessimista: barre base BTC M1 (Binance), oro M15 (broker 2008-2026); se nella stessa barra il prezzo
tocca ingresso e stop, conta la perdita; pareggio/trailing si applicano solo dalla barra successiva; gap -> prezzo
d'apertura. Costi per giro: oro 0,29 $ a 4000 $ (proporzionale al prezzo), BTC 0,03% del prezzo (spread CFD tipico).
Metodo: SCOPERTA / CONFERMA scelgono; la PROVA FINALE si guarda solo alla fine.

Uso: python scripts/hybrid_test.py --gold FILE_M15.csv.gz --btc DIR_ZIP_BINANCE_1m -> research/hybrid_test.json
"""
import itertools
import json
import sys
import zipfile
from pathlib import Path

import numba
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

MARKETS = {
    "XAUUSD": dict(cost_frac=0.29 / 4000, usd_per_point_001=1.0,
                   periods={"scoperta": ("2012-01-01", "2020-01-01"), "conferma": ("2020-01-01", "2023-01-01"),
                            "finale": ("2023-01-01", "2027-01-01")}),
    "BTCUSD": dict(cost_frac=0.0003, usd_per_point_001=0.01,
                   periods={"scoperta": ("2018-01-01", "2022-01-01"), "conferma": ("2022-01-01", "2024-01-01"),
                            "finale": ("2024-01-01", "2027-01-01")}),
}
GRID = dict(N=(4, 8, 16, 32, 96), stop_pct=(0.15, 0.25, 0.4, 0.57, 0.8, 1.2), be=(0.1, 0.25, 0.5),
            lock=(0.0425, 0.1), trail=(0.0, 0.5, 1.0), hold=(96, 10_000))


@numba.njit(cache=True)
def simulate(o, h, l, c, up, dn, stop_pct, be, lock, trail, hold, cost_frac):
    """Returns entry index, direction, pnl in price points (after costs), stop distance, max favourable move."""
    n = len(o)
    oi = np.empty(n, np.int64)
    od = np.empty(n, np.int64)
    op = np.empty(n, np.float64)
    os_ = np.empty(n, np.float64)
    k = 0
    j = 1
    while j < n - 1:
        U, D = up[j], dn[j]
        if not (U > 0 and D > 0):
            j += 1
            continue
        hu, hd = h[j] >= U, l[j] <= D
        if hu == hd:                       # nothing, or both sides in one bar (ambiguous -> skip)
            j += 1
            continue
        d = 1 if hu else -1
        lvl = U if hu else D
        px = max(o[j], lvl) if d == 1 else min(o[j], lvl)
        half = cost_frac * px / 2
        e = px + d * half
        S = stop_pct / 100 * px
        sl = e - d * S
        peak = e
        bed = False
        x = np.nan
        # fill bar: stop touched in the same bar = loss (pessimistic)
        if (d == 1 and l[j] <= sl) or (d == -1 and h[j] >= sl):
            x = sl
            jj = j
        else:
            jj = j + 1
            last = min(n - 1, j + hold)
            while jj <= last:
                if d == 1 and l[jj] <= sl:
                    x = min(o[jj], sl)
                    break
                if d == -1 and h[jj] >= sl:
                    x = max(o[jj], sl)
                    break
                peak = max(peak, h[jj]) if d == 1 else min(peak, l[jj])
                fav = (peak - e) * d
                if not bed and fav >= be * S:
                    bed = True
                    nsl = e + d * lock * S
                    sl = max(sl, nsl) if d == 1 else min(sl, nsl)
                if bed and trail > 0:
                    nsl = peak - d * trail * S
                    sl = max(sl, nsl) if d == 1 else min(sl, nsl)
                jj += 1
            if np.isnan(x):
                jj = min(jj, last)
                x = c[jj]
        x -= d * half
        oi[k] = j
        od[k] = d
        op[k] = (x - e) * d
        os_[k] = S
        k += 1
        j = jj + 1
    return oi[:k], od[:k], op[:k], os_[:k]


def load_gold(p):
    g = pd.read_csv(p)
    g.index = pd.to_datetime(g["utc"], utc=True)
    return g[["open", "high", "low", "close"]].astype(float).sort_index()


def load_btc(d):
    parts = []
    for z in sorted(Path(d).glob("BTCUSDT-1m-*.zip")):
        with zipfile.ZipFile(z) as f:
            x = pd.read_csv(f.open(f.namelist()[0]), header=None, usecols=[0, 1, 2, 3, 4])
        t = x[0].astype("int64")
        t = np.where(t > 1e14, t // 1000, t)                       # 2025+: microseconds
        x.index = pd.to_datetime(t, unit="ms", utc=True)
        parts.append(x[[1, 2, 3, 4]].set_axis(["open", "high", "low", "close"], axis=1))
    return pd.concat(parts).sort_index().astype(float)


def channels(base, N):
    """Highest high / lowest low of the last N COMPLETED M15 bars, usable from the next base bar."""
    m = base.resample("15min", label="left", closed="left").agg({"high": "max", "low": "min"}).dropna()
    hh, ll = m["high"].rolling(N).max(), m["low"].rolling(N).min()
    hh.index = hh.index + pd.Timedelta(minutes=15)
    ll.index = ll.index + pd.Timedelta(minutes=15)
    return (hh.reindex(base.index, method="ffill").to_numpy(), ll.reindex(base.index, method="ffill").to_numpy())


def stats(idx, ti, td, pnl, sd, price, periods, usd001):
    t = idx[ti]
    out = {}
    for k, (a, b) in periods.items():
        m = (t >= pd.Timestamp(a, tz="UTC")) & (t < pd.Timestamp(b, tz="UTC"))
        if m.sum() == 0:
            out[k] = {"n": 0}
            continue
        r = pnl[m] / sd[m]
        usd = pnl[m] * usd001
        end = min(pd.Timestamp(b, tz="UTC"), idx[-1])
        days = max(1.0, (end - pd.Timestamp(a, tz="UTC")).days)
        eq = np.cumsum(r)
        dd = float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]))
        loss = r < 0
        streak = cur = 0
        for v in loss:
            cur = cur + 1 if v else 0
            streak = max(streak, cur)
        yrs = pd.Series(r, index=t[m].year).groupby(level=0).sum()
        out[k] = {"n": int(m.sum()), "per_day": round(m.sum() / days, 2), "exp_R": round(float(r.mean()), 4),
                  "tot_R": round(float(r.sum()), 1), "win": round(float((r > 0).mean()), 3),
                  "small_win": round(float(((r > 0) & (r < 0.15)).mean()), 3),
                  "avg_win_R": round(float(r[r > 0].mean()), 3) if (r > 0).any() else 0.0,
                  "avg_loss_R": round(float(r[r < 0].mean()), 3) if loss.any() else 0.0,
                  "dd_R": round(dd, 1), "max_loss_streak": int(streak), "usd_001": round(float(usd.sum()), 0),
                  "years_pos": f"{int((yrs > 0).sum())}/{len(yrs)}"}
    return out


def run_market(name, base):
    cfg = MARKETS[name]
    o, h, l, c = (base[k].to_numpy() for k in ("open", "high", "low", "close"))
    step = 15 if name == "XAUUSD" else 1                             # base bar in minutes
    res = []
    for N in GRID["N"]:
        up, dn = channels(base, N)
        for sp, be, lk, tr, hd in itertools.product(GRID["stop_pct"], GRID["be"], GRID["lock"], GRID["trail"],
                                                    GRID["hold"]):
            ti, td, pnl, sd = simulate(o, h, l, c, up, dn, sp, be, lk, tr, hd * 15 // step, cfg["cost_frac"])
            res.append({"N": N, "stop_pct": sp, "be": be, "lock": lk, "trail": tr, "hold": hd,
                        "stats": stats(base.index, ti, td, pnl, sd, c, cfg["periods"], cfg["usd_per_point_001"])})
        print(name, "N", N, "fatto", flush=True)
    return res


def literal_btc(base):
    """Copia letterale (punti BTC fissi, ultimi anni): stop 400, pareggio +17 dopo B punti, trailing T punti."""
    o, h, l, c = (base[k].to_numpy() for k in ("open", "high", "low", "close"))
    px = float(np.median(c[base.index >= pd.Timestamp("2024-01-01", tz="UTC")]))
    out = []
    for N in GRID["N"]:
        up, dn = channels(base, N)
        for B, T in itertools.product((40, 80, 150, 250), (0, 200, 400)):
            sp = 400 / px * 100
            ti, td, pnl, sd = simulate(o, h, l, c, up, dn, sp, B / 400, 17 / 400, T / 400, 10_000, 0.0003)
            st = stats(base.index, ti, td, pnl, sd, c, {"2024-2026": ("2024-01-01", "2027-01-01")}, 0.01)
            out.append({"N": N, "be_punti": B, "trail_punti": T, "stats": st})
    return out


def main():
    a = sys.argv[1:]
    out = {"metodo": __doc__, "griglia": GRID}
    if "--gold" in a:
        out["XAUUSD"] = run_market("XAUUSD", load_gold(a[a.index("--gold") + 1]))
    if "--btc" in a:
        b = load_btc(a[a.index("--btc") + 1])
        print("BTC barre", len(b), b.index[0], b.index[-1], flush=True)
        out["BTCUSD"] = run_market("BTCUSD", b)
        out["BTCUSD_letterale"] = literal_btc(b)
    tag = "_".join(k for k in ("XAUUSD", "BTCUSD") if k in out)
    (ROOT / "research" / f"hybrid_test_{tag}.json").write_text(json.dumps(out))
    print("scritto", tag)


if __name__ == "__main__":
    main()
