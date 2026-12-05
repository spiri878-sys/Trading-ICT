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

from xai import ta  # noqa: E402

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
    """Every column is known at the CLOSE of the bar it is on."""
    c = g["close"]
    x = pd.DataFrame(index=g.index)
    x["atr"] = ta.atr(g)
    x["ema20"], x["ema50"] = ta.ema(c, 20), ta.ema(c, 50)
    x["rsi"] = ta.rsi(c)
    x["adx"] = ta.adx(g).iloc[:, 0]
    mid = c.rolling(20).mean()
    sd = c.rolling(20).std()
    x["bb_lo"], x["bb_hi"], x["bb_mid"] = mid - 2.5 * sd, mid + 2.5 * sd, mid
    x["hh20"], x["ll20"] = g["high"].rolling(20).max().shift(1), g["low"].rolling(20).min().shift(1)
    x["sw_lo"], x["sw_hi"] = g["low"].rolling(6).min(), g["high"].rolling(6).max()
    # H1 / H4 trend: EMA50 of completed higher-TF bars, slope over 5 bars
    for tf, rule in (("h1", "1h"), ("h4", "4h")):
        hb = g.resample(rule, label="left", closed="left").agg({"close": "last"}).dropna()
        e = ta.ema(hb["close"], 50)
        tr = np.sign(hb["close"] - e) * (np.sign(e.diff(5)) == np.sign(hb["close"] - e))
        tr.index = tr.index + pd.Timedelta(rule)                       # usable from the end of the bar
        x[tf] = tr.reindex(g.index + pd.Timedelta(minutes=15), method="ffill").to_numpy()
    # D1 (New York 17:00 day): close vs EMA200 and 20-day momentum, completed days only
    ny = g.index.tz_convert("America/New_York")
    day = (ny + pd.Timedelta(hours=7)).normalize().tz_localize(None)
    d = g.groupby(day).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    e200 = ta.ema(d["close"], 200)
    mom = d["close"].pct_change(20)
    d1 = np.where((d["close"] > e200) & (mom > 0), 1, np.where((d["close"] < e200) & (mom < 0), -1, 0))
    prev = pd.DataFrame({"d1": d1, "pdh": d["high"], "pdl": d["low"]}, index=d.index).shift(1)
    prev.loc[prev.index[:220], "d1"] = 0
    for k in prev:
        x[k] = prev[k].reindex(day).to_numpy()
    # sessions (local clocks, daylight saving included)
    lo = g.index.tz_convert("Europe/London")
    x["lon_h"] = lo.hour + lo.minute / 60
    nyh = ny.hour + ny.minute / 60
    x["ny_h"] = nyh
    ldate = lo.normalize().tz_localize(None)
    asia = (lo.hour < 7)
    ah = g["high"].where(asia).groupby(ldate).transform("max")
    al = g["low"].where(asia).groupby(ldate).transform("min")
    after = lo.hour >= 7
    x["asia_hi"], x["asia_lo"] = ah.where(after), al.where(after)
    orb = (nyh >= 9.5) & (nyh < 10)
    nd = ny.normalize().tz_localize(None)
    oh = g["high"].where(orb).groupby(nd).transform("max")
    ol = g["low"].where(orb).groupby(nd).transform("min")
    x["orb_hi"], x["orb_lo"] = oh.where(nyh >= 10), ol.where(nyh >= 10)
    x["day"] = day
    return x


def signals(g, x):
    """Entry rules: name -> (sig array, structural stop distance)."""
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = x["atr"].to_numpy()
    X = {k: x[k].to_numpy() for k in x.columns if k != "day"}
    bull, bear = c > o, c < o
    rng = h - l
    out = {}

    def add(name, long_, short_):
        s = np.where(long_, 1, np.where(short_, -1, 0)).astype(np.int64)
        s[~np.isfinite(a)] = 0
        out[name] = s

    up20 = np.r_[False, c[1:] > X["ema20"][1:]]
    # 1 pullback to EMA20 with rejection candle
    add("PULLBACK_EMA20", (l <= X["ema20"]) & (c > X["ema20"]) & bull & (X["ema20"] > X["ema50"]),
        (h >= X["ema20"]) & (c < X["ema20"]) & bear & (X["ema20"] < X["ema50"]))
    # 2 RSI back from pullback
    r, rp = X["rsi"], np.r_[np.nan, X["rsi"][:-1]]
    add("RSI_PULLBACK", (rp < 40) & (r >= 40), (rp > 60) & (r <= 60))
    # 3 London breakout of the Asian range (07-10 London)
    lon = (X["lon_h"] >= 7) & (X["lon_h"] < 10)
    cp = np.r_[np.nan, c[:-1]]
    add("ASIA_BREAK", lon & (c > X["asia_hi"]) & (cp <= X["asia_hi"]), lon & (c < X["asia_lo"]) & (cp >= X["asia_lo"]))
    # 4 New York opening range breakout (10:00-12:00 NY)
    nyw = (X["ny_h"] >= 10) & (X["ny_h"] < 12)
    add("NY_ORB", nyw & (c > X["orb_hi"]) & (cp <= X["orb_hi"]), nyw & (c < X["orb_lo"]) & (cp >= X["orb_lo"]))
    # 5 liquidity sweep of previous day low/high and close back inside
    add("PD_SWEEP", (l < X["pdl"]) & (c > X["pdl"]) & bull, (h > X["pdh"]) & (c < X["pdh"]) & bear)
    # 6 sweep of the Asian range during London/NY morning and reclaim
    ses = (X["lon_h"] >= 7) & (X["ny_h"] < 12)
    add("ASIA_SWEEP", ses & (l < X["asia_lo"]) & (c > X["asia_lo"]) & bull, ses & (h > X["asia_hi"]) & (c < X["asia_hi"]) & bear)
    # 7 momentum break of the 20-bar range
    add("MOMO_BREAK", (c > X["hh20"]) & (cp <= X["hh20"]), (c < X["ll20"]) & (cp >= X["ll20"]))
    # 8 mean reversion at 2.5 sigma when the market is not trending
    calm = X["adx"] < 20
    add("MEAN_REV_BB", calm & (c < X["bb_lo"]) & (r < 30), calm & (c > X["bb_hi"]) & (r > 70))
    # 9 engulfing after a 3-bar pullback
    dn3 = (np.r_[0, 0, 0, (c[:-3] > c[1:-2]) & (c[1:-2] > c[2:-1])] == 1) if len(c) > 3 else np.zeros(len(c), bool)
    up3 = (np.r_[0, 0, 0, (c[:-3] < c[1:-2]) & (c[1:-2] < c[2:-1])] == 1) if len(c) > 3 else np.zeros(len(c), bool)
    op, cpp = np.r_[np.nan, o[:-1]], cp
    add("ENGULF_PULLBACK", dn3 & bull & (c > op) & (o <= cpp), up3 & bear & (c < op) & (o >= cpp))
    # 10 strong close (body > 60% of the range, range > 1.2 ATR) - impulse continuation
    imp = (rng > 1.2 * a) & (np.abs(c - o) > 0.6 * rng)
    add("IMPULSE", imp & bull, imp & bear)
    del up20
    stop_struct_long = c - (X["sw_lo"] - 0.1 * a)
    stop_struct_short = (X["sw_hi"] + 0.1 * a) - c
    return out, stop_struct_long, stop_struct_short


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
