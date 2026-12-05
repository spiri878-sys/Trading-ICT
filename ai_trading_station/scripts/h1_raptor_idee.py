"""Le 4 idee utili di ICT RAPTOR AI provate sul NOSTRO pacchetto H1 (oro), stesso metodo severo. SOLO RICERCA.

Pacchetto H1 (research/mega_search.json, scelto su 2012-22): MACD_CROSS kz_d1 1R, INSIDE_BREAK kz_d1 3R, ICHI_TK d1_h4 3R,
ASIA_BREAK d1_h4 3R, MACD_ZERO kz_d1 3R, KUMO_BREAK d1_h4 2R; chiusura dopo 8 ore; massimo 2 posizioni insieme.
Idee provate (una per volta, poi insieme):
  PARZIALI   gestione Raptor: 20% chiuso a +0,7R e stop a pareggio, 20% a +2R (se l'obiettivo e' oltre), resto
             all'obiettivo della regola. Variante PARZIALI_4R: come loro, resto a 4R e fino a 3 giorni.
  SOGLIA     cervello LightGBM (riallenato ogni anno solo su operazioni gia' chiuse) + soglia viva: prende i segnali
             il cui voto supera il quantile q degli ultimi 300 voti (q = 0,3 / 0,5).
  FUORI_SCALA monitor: un segnale e' "fuori scala" se almeno 2 ingressi sono fuori dall'1-99% di tutto lo storico
             visto fino a quel momento; si controlla come vanno e si prova a saltarli.
  Prove di controllo (per capire DA DOVE viene un eventuale miglioramento): SOLO_4R_72H (obiettivo 4R e 3 giorni,
             senza parziali), TP_REGOLA_72H (obiettivo della regola ma 3 giorni), PARZIALI_TP_72H, PARZIALI_4R_8H.
  GIORNALE   per ogni segnale scartato dal cervello, i 2 motivi principali (contributo di ogni ingresso al voto);
             tabella dei motivi piu' frequenti. E' uno strumento di trasparenza, non cambia i risultati.
Regola per adottare un'idea (fissata PRIMA di guardare): media R migliore del pacchetto sia nella conferma 2020-22
sia nella finale 2023-26, con costi x1 E x2, senza scendere sotto 0,4 operazioni al giorno. Il cervello si giudica
solo dal 2016 (prima non ha abbastanza storia), confrontato col pacchetto sugli stessi anni.
Costi 0,29 $ a giro a 4000 $ (proporzionali), swap Vantage della loro scheda per le notti. Stop prima di tutto se
nella stessa barra; parziali e pareggio decisi sulla chiusura della barra H1.
Uso: python scripts/h1_raptor_idee.py --dir CARTELLA_CSV -> research/H1_RAPTOR_IDEE.md + h1_raptor_idee.json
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

import ict_search as S  # noqa: E402
import mega_search as M  # noqa: E402
from raptor_replica import SWAP_LONG, SWAP_SHORT  # noqa: E402
from xai import intraday as ID  # noqa: E402

PERIODS = {"scoperta": (2012, 2019), "conferma": (2020, 2022), "finale": (2023, 2026)}


@numba.njit(cache=True)
def manage(o, h, l, c, i, d, sd, cost, roll, tgt_r, hold, partial):
    """One trade. partial=0: stop / target / time exit (as the research). partial=1: 20% at +0.7R and stop to
    breakeven, 20% at +2R if the target is beyond, rest at the target. Returns (R, exit bar, breakeven bar)."""
    n = len(o)
    e = o[i + 1] + d * cost / 2
    stop = e - d * sd
    tgt = e + d * tgt_r * sd
    rem = 1.0
    got = 0.0
    be = False
    p2 = tgt_r <= 2.0
    bej = -1
    last = min(n - 1, i + hold)
    j = i + 1
    done = False
    while j <= last:
        if roll[j] > 0 and j > i + 1:
            got += rem * roll[j] * (SWAP_LONG if d == 1 else SWAP_SHORT) * c[j]
        if d == 1:
            if l[j] <= stop:
                got += rem * ((min(o[j], stop) if j > i + 1 else stop) - e)
                done = True
            elif h[j] >= tgt:
                got += rem * ((max(o[j], tgt) if j > i + 1 else tgt) - e)
                done = True
        else:
            if h[j] >= stop:
                got += rem * (e - (max(o[j], stop) if j > i + 1 else stop))
                done = True
            elif l[j] <= tgt:
                got += rem * (e - (min(o[j], tgt) if j > i + 1 else tgt))
                done = True
        if done:
            break
        if partial == 1:
            rc = (c[j] - e) * d / sd
            if not be and rc >= 0.7:
                got += 0.2 * (c[j] - e) * d
                rem -= 0.2
                stop = e
                be = True
                bej = j
            if be and not p2 and rc >= 2.0:
                got += 0.2 * (c[j] - e) * d
                rem -= 0.2
                p2 = True
        j += 1
    if not done:
        j = last
        got += rem * (c[last] - e) * d
    got -= cost / 2
    return got / sd, j, bej


def stats(t, R, lo, hi):
    m = (t.year >= lo) & (t.year <= hi)
    r = R[m]
    if len(r) == 0:
        return {"n": 0}
    days = (hi - lo + 1) * 260 if hi < 2026 else (7 * 260 // 12 + (hi - lo) * 260)
    yrs = pd.Series(r, index=t[m].year).groupby(level=0).sum()
    eq = np.cumsum(r)
    return {"n": int(len(r)), "al_giorno": round(len(r) / days, 2), "media_R": round(float(r.mean()), 4),
            "tot_R": round(float(r.sum()), 1), "anni_pos": f"{int((yrs > 0).sum())}/{len(yrs)}",
            "dd_R": round(float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq])), 1)}


def main():
    import lightgbm as lgb  # noqa: PLC0415
    a = sys.argv[1:]
    d0 = Path(a[a.index("--dir") + 1])
    g = pd.read_csv(d0 / "XAUUSD_H1.csv.gz")
    g.index = pd.to_datetime(g["utc"], utc=True)
    g = g.sort_index()
    g = g[g.index >= pd.Timestamp("2010-06-01", tz="UTC")]
    vol = g["tick_volume"].astype(float).to_numpy()
    g = g[["open", "high", "low", "close"]].astype(float)
    x = ID.htf_context(g, ID.m15_context(g))
    rules = M.all_rules(g, x, vol, 1)
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    at = x["atr"].to_numpy()
    nyh, d1, h4 = x["ny_h"].to_numpy(), x["d1"].to_numpy(), x["h4"].to_numpy()
    kz = ((nyh >= 2) & (nyh < 5)) | ((nyh >= 7) & (nyh < 11))
    filt = {"d1_h4": lambda s: (s != 0) & (s == d1) & (s == h4), "kz_d1": lambda s: (s != 0) & kz & (s == d1)}
    members = json.loads((ROOT / "research" / "mega_search.json").read_text())["portafogli"]["H1"]["membri"]
    day = x["day"].to_numpy()
    newday = np.r_[False, day[1:] != day[:-1]]
    roll = np.where(newday, np.where(pd.DatetimeIndex(day).dayofweek.to_numpy() == 3, 3, 1), 0).astype(np.int64)
    ev = []
    for pr, (name, fname, tp) in enumerate(members):
        s, raw = rules[name]
        sd = np.clip(raw, ID.STOP_MIN_ATR * at, ID.STOP_MAX_ATR * at)
        ok = (s != 0) & np.isfinite(sd) & (sd > 0) & filt[fname](s)
        for i in np.nonzero(ok)[0]:
            if i < len(c) - 2:
                ev.append((int(i), pr, int(s[i]), float(sd[i]), float(tp)))
    ev.sort()
    E = pd.DataFrame(ev, columns=["i", "m", "d", "sd", "tp"]).drop_duplicates("i").reset_index(drop=True)
    print("segnali del pacchetto", len(E), flush=True)

    def outcomes(mode, mult):
        """Independent outcome of every signal under a management mode."""
        R = np.zeros(len(E))
        ex = np.zeros(len(E), np.int64)
        be = np.zeros(len(E), np.int64)
        for k, (i, d, sd, tp) in enumerate(zip(E.i, E.d, E.sd, E.tp)):
            cost = S.COST * c[i] / 4000.0 * mult
            if mode == "BASE":
                r = manage(o, h, l, c, i, d, sd, cost, roll, tp, 8, 0)
            elif mode == "PARZIALI":
                r = manage(o, h, l, c, i, d, sd, cost, roll, tp, 8, 1)
            elif mode == "PARZIALI_4R":                               # as Raptor
                r = manage(o, h, l, c, i, d, sd, cost, roll, 4.0, 72, 1)
            elif mode == "SOLO_4R_72H":                               # ablation: no partials
                r = manage(o, h, l, c, i, d, sd, cost, roll, 4.0, 72, 0)
            elif mode == "TP_REGOLA_72H":                             # ablation: rule target, longer hold
                r = manage(o, h, l, c, i, d, sd, cost, roll, tp, 72, 0)
            elif mode == "PARZIALI_TP_72H":                           # ablation: partials, rule target, longer hold
                r = manage(o, h, l, c, i, d, sd, cost, roll, tp, 72, 1)
            else:                                                     # PARZIALI_4R_8H: Raptor exits, our hold
                r = manage(o, h, l, c, i, d, sd, cost, roll, 4.0, 8, 1)
            R[k], ex[k], be[k] = r
        return R, ex, be

    def book(take, ex, maxpos=2):
        """Time order, at most maxpos open positions (as the package)."""
        rows, open_ = [], []
        for k in np.nonzero(take)[0]:
            i = E.i[k]
            open_ = [u for u in open_ if u >= i]
            if len(open_) >= maxpos:
                continue
            rows.append(k)
            open_.append(ex[k])
        return np.array(rows, int)

    t_all = g.index[E.i.to_numpy() + 1]
    out = {"metodo": __doc__, "segnali": int(len(E)), "varianti": {}}
    OUT = {}
    MODES = ("BASE", "PARZIALI", "PARZIALI_4R", "SOLO_4R_72H", "TP_REGOLA_72H", "PARZIALI_TP_72H", "PARZIALI_4R_8H")
    for mode in MODES:
        OUT[mode] = {m: outcomes(mode, m) for m in (1, 2, 3)}

    def report(name, mode, take):
        res = {}
        for mult in (1, 2, 3):
            R, ex, _ = OUT[mode][mult]
            rows = book(take, ex)
            tt = t_all[rows]
            res[f"x{mult}"] = {p: stats(tt, R[rows], lo, hi) for p, (lo, hi) in PERIODS.items()}
            res[f"x{mult}"]["dal_2016"] = stats(tt, R[rows], 2016, 2026)
            if mult == 1:
                res["anni"] = pd.Series(R[rows], index=tt.year).groupby(level=0).agg(["size", "sum"]).round(1).to_dict("index")
        out["varianti"][name] = res
        r1 = res["x1"]
        print(f"{name:22} " + " | ".join(f"{p[:4]} {r1[p].get('n')} {r1[p].get('al_giorno')}/g {r1[p].get('media_R')}"
                                          for p in ("scoperta", "conferma", "finale", "dal_2016"))
              + f" | x2 conf {res['x2']['conferma'].get('media_R')} fin {res['x2']['finale'].get('media_R')}"
              + f" | x3 conf {res['x3']['conferma'].get('media_R')} fin {res['x3']['finale'].get('media_R')}", flush=True)
        return res

    alltake = np.ones(len(E), bool)
    for mode in MODES:
        report(mode, mode, alltake)

    # ---------------- cervello + soglia viva ----------------
    idx, dd = E.i.to_numpy(), E.d.to_numpy()
    F = S.features(g, x, idx, dd, E.m.to_numpy())
    F["stop_atr"] = E.sd.to_numpy() / at[idx]
    F = F.replace([np.inf, -np.inf], np.nan)
    yrs = t_all.year.to_numpy()
    par = dict(n_estimators=300, learning_rate=0.02, num_leaves=7, min_child_samples=100, subsample=0.7,
               subsample_freq=1, colsample_bytree=0.6, reg_lambda=20.0, verbose=-1, n_jobs=4)
    for mode in ("BASE", "PARZIALI", "PARZIALI_4R"):
        R1, ex1, _ = OUT[mode][1]
        tx = g.index[ex1]
        score = np.full(len(E), np.nan)
        contrib = np.zeros((len(E), F.shape[1]))
        for Y in range(2016, 2027):
            st = pd.Timestamp(f"{Y}-01-01", tz="UTC")
            te = yrs == Y
            tr = tx < st
            m = lgb.LGBMRegressor(**par)
            m.fit(F[tr], np.clip(R1[tr], -1.2, 3.0), categorical_feature=["rule"])
            score[te] = m.predict(F[te])
            contrib[te] = m.predict(F[te], pred_contrib=True)[:, :-1]
        for q in (0.3, 0.5):
            buf, take = [], np.zeros(len(E), bool)
            for k in np.nonzero(yrs >= 2016)[0]:
                thr = np.quantile(buf, q) if len(buf) >= 50 else -np.inf
                take[k] = score[k] >= thr
                buf = (buf + [score[k]])[-300:]
            report(f"SOGLIA_{int(q * 100)}_{mode}", mode, take)
        if mode == "BASE":
            # giornale dei perche': the 2 features that pulled the score down most, for rejected signals (q=0.5)
            buf, why = [], []
            for k in np.nonzero(yrs >= 2016)[0]:
                thr = np.quantile(buf, 0.5) if len(buf) >= 50 else -np.inf
                if score[k] < thr:
                    worst = np.argsort(contrib[k])[:2]
                    why += [F.columns[w] for w in worst]
                buf = (buf + [score[k]])[-300:]
            out["giornale_motivi"] = pd.Series(why).value_counts().head(12).to_dict()

    # ---------------- monitor fuori scala ----------------
    num = [col for col in F.columns if col not in ("rule", "dir")]
    fuori = np.zeros(len(E), int)
    for Y in range(2016, 2027):
        st = pd.Timestamp(f"{Y}-01-01", tz="UTC")
        hist = F[num][t_all < st]
        lo_, hi_ = hist.quantile(0.01), hist.quantile(0.99)
        te = yrs == Y
        fz = ((F[num][te] < lo_) | (F[num][te] > hi_)).sum(axis=1).to_numpy()
        fuori[te] = fz
    R1, ex1, _ = OUT["BASE"][1]
    rows = book((yrs >= 2016), ex1)
    sc_ = fuori[rows] >= 2
    out["fuori_scala"] = {"segnali_dal_2016": int(len(rows)), "fuori_scala": int(sc_.sum()),
                          "media_R_fuori_scala": round(float(R1[rows][sc_].mean()), 3) if sc_.any() else None,
                          "media_R_normali": round(float(R1[rows][~sc_].mean()), 3)}
    print("fuori scala", out["fuori_scala"], flush=True)
    report("SALTA_FUORI_SCALA", "BASE", fuori < 2)
    (ROOT / "research" / "h1_raptor_idee.json").write_text(json.dumps(out, default=str, indent=1))
    print("scritto research/h1_raptor_idee.json")


if __name__ == "__main__":
    main()
