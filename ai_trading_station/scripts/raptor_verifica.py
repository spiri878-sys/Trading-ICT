"""VERIFICA SERIA della replica di ICT RAPTOR AI PRIME sull'oro: e' buono davvero o il 2026 e' fortuna?

Parte dalla replica (scripts/raptor_replica.py: 5 celle ICT, gestione 20% a +0,7R + pareggio / 20% a +2R / 60% a 4R,
soglia viva = quantile degli ultimi 1000 punteggi, rischio che respira) e la prova in tutte le varianti che il loro
menu permette o che le loro schede descrivono, su OGNI anno dal 2018 al 2026 con modelli che non hanno mai visto
l'anno provato (come fanno loro col 2026, ma 9 volte invece di 1). La memoria della soglia continua da un anno
all'altro, come sul conto vero.
  BASE        modello riallenato a inizio anno e congelato, soglia 80%, una posizione alla volta
  POSTO       "BE + parziale libera il posto": nuova posizione solo se quelle aperte sono gia' a pareggio (max 3)
  SOGLIA_90   piu' selettivo: prende solo il 10% migliore
  AUTO        "modello che si allena da solo": riallenato ogni mese con le operazioni gia' chiuse
  MEDIO       cervello piu' grande (600 alberi, 31 foglie)
  COSTI_X2    BASE con costi doppi (spread/commissioni peggiori)
Per ogni variante: risultato anno per anno, quanti anni positivi, e per il 2026 la probabilita' di fare altrettanto
scegliendo a caso lo stesso numero di segnali (se e' alta, il risultato non dimostra niente).
Dati: oro M15 del broker 2010-2026 (le barre M1 non sono su questo server: parziali e pareggio sulla chiusura M15,
stop dentro la barra, stop prima di tutto se nella stessa barra).
Uso: python scripts/raptor_verifica.py --csv XAUUSD_M15.csv.gz -> research/RAPTOR_VERIFICA.md + raptor_verifica.json
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "scripts"))

import numba  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ict_search import features as base_features  # noqa: E402
from raptor_replica import CELLS, COST, HOLD, SWAP_LONG, SWAP_SHORT, breathing, build_cells, extra_features  # noqa: E402
from xai import intraday as ID  # noqa: E402

YEARS = list(range(2018, 2027))


@numba.njit(cache=True)
def manage2(o, h, l, c, idx, d, s, cost, roll, hold):
    """Same management as raptor_replica.manage, plus the bar where the stop went to breakeven (-1 = never)."""
    m = len(idx)
    n = len(o)
    R = np.full(m, np.nan)
    ex = np.zeros(m, np.int64)
    bej = np.full(m, -1, np.int64)
    for q in range(m):
        i = idx[q]
        if i + 2 >= n:
            continue
        dd = d[q]
        sd = s[q]
        e = o[i + 1] + dd * cost[q] / 2
        stop = e - dd * sd
        tgt = e + dd * 4.0 * sd
        rem = 1.0
        got = 0.0
        be = False
        p2 = False
        last = min(n - 1, i + hold)
        j = i + 1
        done = False
        while j <= last:
            if roll[j] > 0 and j > i + 1:
                sw = SWAP_LONG if dd == 1 else SWAP_SHORT
                got += rem * roll[j] * sw * c[j]
            if dd == 1:
                if l[j] <= stop:
                    px = min(o[j], stop) if j > i + 1 else stop
                    got += rem * (px - e)
                    done = True
                elif h[j] >= tgt:
                    got += rem * (tgt - e)
                    done = True
            else:
                if h[j] >= stop:
                    px = max(o[j], stop) if j > i + 1 else stop
                    got += rem * (e - px)
                    done = True
                elif l[j] <= tgt:
                    got += rem * (e - tgt)
                    done = True
            if done:
                break
            rc = (c[j] - e) * dd / sd
            if not be and rc >= 0.7:
                got += 0.2 * (c[j] - e) * dd
                rem -= 0.2
                stop = e
                be = True
                bej[q] = j
            if be and not p2 and rc >= 2.0:
                got += 0.2 * (c[j] - e) * dd
                rem -= 0.2
                p2 = True
            j += 1
        if not done:
            j = last
            got += rem * (c[last] - e) * dd
        got -= cost[q] / 2
        R[q] = got / sd
        ex[q] = j
    return R, ex, bej


def select(score, idx, ex, bej, init_buf, q, maxpos):
    """Living threshold (q-quantile of the last 1000 judged scores). maxpos=1: one position at a time;
    maxpos>1: a new position only when every open one is already at breakeven."""
    buf = list(init_buf[-1000:])
    taken = []
    open_ = []
    for k in range(len(score)):
        i = idx[k]
        thr = np.quantile(buf, q)
        open_ = [p for p in open_ if ex[p] >= i]
        free = len(open_) == 0 or (len(open_) < maxpos and all(0 <= bej[p] < i for p in open_))
        if free and score[k] >= thr:
            taken.append(k)
            open_.append(k)
        buf.append(score[k])
        if len(buf) > 1000:
            buf.pop(0)
    return np.array(taken, int)


def year_stats(R, base=0.0192):
    if len(R) == 0:
        return {"n": 0}
    w, ls = R[R > 0].sum(), -R[R < 0].sum()
    return {"n": int(len(R)), "media_R": round(float(R.mean()), 3), "PF": round(float(w / ls), 2) if ls > 0 else None,
            "tot_R": round(float(R.sum()), 1), "vinte": round(float((R > 0).mean()), 3),
            "conto_1_92": breathing(R, base)["finale_pct"], "dd_1_92": breathing(R, base)["dd_max_pct"]}


def main():
    import lightgbm as lgb  # noqa: PLC0415
    a = sys.argv[1:]
    g = pd.read_csv(a[a.index("--csv") + 1])
    g.index = pd.to_datetime(g["utc"], utc=True)
    g = g[["open", "high", "low", "close", "tick_volume", "spread"]].astype(float).sort_index()
    g = g[g.index >= pd.Timestamp("2010-06-01", tz="UTC")]
    x = ID.htf_context(g, ID.m15_context(g))
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    atr = x["atr"].to_numpy()
    cost1 = COST * c / 4000.0
    spread = g["spread"].to_numpy() * 0.01
    day = x["day"].to_numpy()
    newday = np.r_[False, day[1:] != day[:-1]]
    dow = pd.DatetimeIndex(day).dayofweek.to_numpy()
    roll = np.where(newday, np.where(dow == 3, 3, 1), 0).astype(np.int64)
    cells, sig = build_cells(g, x)
    frames = []
    for cid, name in enumerate(CELLS):
        s, raw = cells[name]
        sd = np.clip(raw, ID.STOP_MIN_ATR * atr, ID.STOP_MAX_ATR * atr)
        ok = (s != 0) & np.isfinite(sd) & (sd > 0)
        idx = np.nonzero(ok)[0]
        idx = idx[idx < len(c) - 3]
        d = s[idx].astype(np.int64)
        R1, ex, bej = manage2(o, h, l, c, idx, d, sd[idx], cost1[idx], roll, HOLD)
        R2, _, _ = manage2(o, h, l, c, idx, d, sd[idx], 2 * cost1[idx], roll, HOLD)
        frames.append(pd.DataFrame({"i": idx, "d": d, "sd": sd[idx], "cell": cid, "R": R1, "R2": R2, "ex": ex, "be": bej}))
    C = pd.concat(frames, ignore_index=True).sort_values(["i", "cell"]).reset_index(drop=True)
    C = C[np.isfinite(C.R)].reset_index(drop=True)
    idx, d = C["i"].to_numpy(), C["d"].to_numpy()
    F = base_features(g, x, idx, d, C["cell"].to_numpy())
    F["_sd"] = C["sd"].to_numpy()
    F = extra_features(g, x, F, idx, d, sig[3], spread).drop(columns=["_sd"]).replace([np.inf, -np.inf], np.nan)
    t = g.index[idx + 1]
    tx = g.index[C["ex"].to_numpy()]
    ex, bej = C["ex"].to_numpy(), C["be"].to_numpy()
    print("segnali", len(C), "ingressi", F.shape[1], flush=True)
    prud = dict(n_estimators=300, learning_rate=0.02, num_leaves=7, min_child_samples=800, subsample=0.7,
                subsample_freq=1, colsample_bytree=0.6, reg_lambda=20.0, verbose=-1, n_jobs=4)
    medio = dict(n_estimators=600, learning_rate=0.02, num_leaves=31, min_child_samples=300, subsample=0.7,
                 subsample_freq=1, colsample_bytree=0.6, reg_lambda=10.0, verbose=-1, n_jobs=4)

    def scores(par, ycol, every="Y"):
        """Out-of-sample score of every signal 2018-2026: retrain at each period start on CLOSED trades only."""
        y = C[ycol].to_numpy()
        sc = np.full(len(C), np.nan)
        first = None
        starts = pd.date_range("2018-01-01", "2026-11-01", freq="YS" if every == "Y" else "MS", tz="UTC")
        for k, st in enumerate(starts):
            en = starts[k + 1] if k + 1 < len(starts) else pd.Timestamp("2027-01-01", tz="UTC")
            te = (t >= st) & (t < en)
            if te.sum() == 0:
                continue
            tr = tx < st
            m = lgb.LGBMRegressor(**par)
            m.fit(F[tr], np.clip(y[tr], -1.2, 3.0), categorical_feature=["rule"])
            sc[te] = m.predict(F[te])
            if first is None:
                first = m.predict(F[tr].iloc[-1000:])
        return sc, first

    cache = {}

    def get(par_name, ycol, every):
        key = (par_name, ycol, every)
        if key not in cache:
            cache[key] = scores(prud if par_name == "PRUDENTE" else medio, ycol, every)
            print("modelli pronti", key, flush=True)
        return cache[key]

    variants = {"BASE": ("PRUDENTE", "R", "Y", 0.8, 1), "POSTO": ("PRUDENTE", "R", "Y", 0.8, 3),
                "SOGLIA_90": ("PRUDENTE", "R", "Y", 0.9, 1), "AUTO": ("PRUDENTE", "R", "M", 0.8, 1),
                "MEDIO": ("MEDIO", "R", "Y", 0.8, 1), "COSTI_X2": ("PRUDENTE", "R2", "Y", 0.8, 1)}
    live = t >= pd.Timestamp("2018-01-01", tz="UTC")
    kk = np.nonzero(live)[0]
    yrs = t.year.to_numpy()
    rep = {"metodo": __doc__, "segnali": int(len(C)), "varianti": {}}
    rng = np.random.default_rng(7)
    for vname, (pn, ycol, every, q, maxpos) in variants.items():
        sc, init = get(pn, ycol, every)
        taken = kk[select(sc[kk], idx[kk], ex[kk], bej[kk], init, q, maxpos)]
        y = C[ycol].to_numpy()
        res = {}
        for Y in YEARS:
            tk = taken[yrs[taken] == Y]
            st = year_stats(y[tk])
            allY = np.nonzero(yrs == Y)[0]
            st["tutti_media_R"] = round(float(y[allY].mean()), 3)
            if len(tk):
                draws = np.array([y[rng.choice(allY, len(tk), replace=False)].mean() for _ in range(2000)])
                st["caso_media_R"] = round(float(draws.mean()), 3)
                st["prob_caso_fa_meglio"] = round(float((draws >= y[tk].mean()).mean()), 3)
                st["per_giorno"] = round(len(tk) / (len(np.unique(day[idx[allY]])) or 1), 2)
            res[str(Y)] = st
        all_old = taken[yrs[taken] < 2026]
        tot = {"2018_2025": year_stats(y[all_old]), "2018_2026": year_stats(y[taken]),
               "anni_positivi_2018_2025": int(sum(res[str(Y)].get("media_R", -1) > 0 for Y in YEARS[:-1])),
               "conto_2018_2026_rischio_0_5": breathing(y[taken], 0.005),
               "conto_2018_2026_rischio_1_92": breathing(y[taken], 0.0192)}
        rep["varianti"][vname] = {"anni": res, "totale": tot}
        print(vname, {Y: (res[str(Y)].get("n"), res[str(Y)].get("media_R"), res[str(Y)].get("conto_1_92"),
                          res[str(Y)].get("prob_caso_fa_meglio")) for Y in YEARS}, tot["2018_2025"], flush=True)
        if vname == "BASE":
            tk = taken[yrs[taken] == 2026]
            m = pd.Series(y[tk], index=t[tk].strftime("%Y-%m")).groupby(level=0).agg(["count", "sum"]).round(1)
            rep["base_2026_mesi"] = m.to_dict("index")
            rep["base_2026_trade"] = pd.DataFrame({"t": t[tk].astype(str), "cella": [CELLS[z] for z in C.cell.to_numpy()[tk]],
                                                   "dir": d[tk], "stop_$": C.sd.to_numpy()[tk].round(2),
                                                   "R": y[tk].round(3)}).to_dict("records")
            ty = pd.DataFrame({"y": yrs[taken], "R": y[taken]})
            rep["base_concentrazione"] = {str(Y): round(float(np.sort(g2.R.to_numpy())[::-1][:10].sum() / max(g2.R.sum(), 1e-9)), 2)
                                          for Y, g2 in ty.groupby("y") if g2.R.sum() > 0}
    (ROOT / "research" / "raptor_verifica.json").write_text(json.dumps(rep, default=str, indent=1))
    print("scritto research/raptor_verifica.json")


if __name__ == "__main__":
    main()
