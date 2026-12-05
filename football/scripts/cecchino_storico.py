"""CECCHINO sulle partite VECCHIE (stagioni 2022-23 -> 2026-27): quale singola avrebbe preso e se e' uscita.

Stessa regola di scripts/cecchino.py (una giocata per partita, mercati ammessi, soglie SUPER 82% / CECCHINO 72% /
VALORE 57%, quota minima 1,25-2,20), con le probabilita' FUORI CAMPIONE del walk-forward (models di ogni stagione
addestrati solo sulle stagioni prima, calibrazione anno per anno: data/cache/m4/<stat>.pkl).
Limite onesto: l'elenco dei mercati ammessi e' deciso dal cancello guardando anche 2022-26.
Non esistono quote storiche Bet365 per questi mercati: il guadagno e' calcolato ALLA QUOTA MINIMA (se Bet365 paga di
piu', si guadagna di piu'; se paga meno, la giocata non si fa).

Uso: python football/scripts/cecchino_storico.py -> output/cecchino_storico.md + output/cecchino_storico.csv.gz
"""
import json
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from fb.data import CACHE, ROOT, matches  # noqa: E402
from fb.gate import VER_YEARS, family  # noqa: E402

STATS = ("cor", "sh", "sot", "fou", "yel", "crd")
NAMES = {"cor": "angoli", "sh": "tiri", "sot": "tiri in porta", "fou": "falli", "yel": "gialli", "crd": "cartellini"}
LINES = {("cor", "ou_tot"): [7.5, 8.5, 9.5, 10.5, 11.5, 12.5], ("cor", "ou_home"): [2.5, 3.5, 4.5, 5.5, 6.5, 7.5],
         ("cor", "ou_away"): [1.5, 2.5, 3.5, 4.5, 5.5, 6.5], ("sh", "ou_tot"): [18.5, 20.5, 22.5, 24.5, 26.5, 28.5, 30.5],
         ("sot", "ou_tot"): [5.5, 6.5, 7.5, 8.5, 9.5, 10.5, 11.5], ("fou", "ou_tot"): [18.5, 20.5, 22.5, 24.5, 26.5, 28.5, 30.5],
         ("yel", "ou_tot"): [2.5, 3.5, 4.5, 5.5, 6.5], ("crd", "ou_tot"): [2.5, 3.5, 4.5, 5.5, 6.5]}
ONE_X_TWO = ("cor", "sh", "sot", "fou", "yel")
RANK = {"SUPER CECCHINO": 0, "CECCHINO": 1, "VALORE": 2}


def level(p):
    lv = np.where(p >= 0.82, 0, np.where(p >= 0.72, 1, np.where(p >= 0.57, 2, -1)))
    qmin = np.where(lv <= 1, 1.05 / p, 1.08 / p)
    return lv, qmin


def usable(stat, s):
    if s["kind"] in ("ou_tot", "ou_home", "ou_away"):
        return s["line"] in LINES.get((stat, s["kind"]), [])
    return s["kind"] == "1x2" and stat in ONE_X_TWO and s["o"] in ("H", "A")


def text(stat, s, h, a):
    n = NAMES[stat]
    if s["kind"].startswith("ou_"):
        who = {"ou_tot": "totale", "ou_home": h, "ou_away": a}[s["kind"]]
        return f"{n} {who}: {s['side'].capitalize()} {s['line']}"
    return f"{h if s['o'] == 'H' else a} fa piu' {n}"


def main():
    conf = json.loads((ROOT / "models" / "m4_config.json").read_text())
    ok_fam = {f for f, v in conf["families"].items() if v.get("ammesso")}
    m = matches()
    cand = []
    for stat in STATS:
        f = CACHE / "m4" / f"{stat}.pkl"
        if not f.exists():
            continue
        r = pickle.load(open(f, "rb"))
        idx, yrs, sels, PC, O = r["index"], np.asarray(r["year"]), r["sels"], r["PC"], r["O"]
        v = np.isin(yrs, VER_YEARS)
        for j, s in enumerate(sels):
            if not usable(stat, s) or family(stat, s) not in ok_fam:
                continue
            p = PC[v, j].astype(float)
            lv, qmin = level(p)
            keep = (lv >= 0) & (qmin >= 1.25) & (qmin <= 2.20)
            if keep.any():
                cand.append(pd.DataFrame({"idx": np.asarray(idx)[v][keep], "stat": stat, "j": j, "p": p[keep],
                                          "lv": lv[keep], "qmin": qmin[keep], "win": O[v, j][keep]}))
    C = pd.concat(cand, ignore_index=True)
    C = C.sort_values(["idx", "lv", "p"], ascending=[True, True, False]).drop_duplicates("idx")
    sel_of = {stat: pickle.load(open(CACHE / "m4" / f"{stat}.pkl", "rb"))["sels"] for stat in C.stat.unique()}
    mm = m.loc[C.idx, ["Division", "date", "HomeTeam", "AwayTeam"]].reset_index(drop=True)
    C = pd.concat([C.reset_index(drop=True), mm], axis=1)
    C["livello"] = C.lv.map({0: "SUPER CECCHINO", 1: "CECCHINO", 2: "VALORE"})
    C["giocata"] = [text(s, sel_of[s][j], h, a) for s, j, h, a in zip(C.stat, C.j, C.HomeTeam, C.AwayTeam)]
    C["utile_qmin"] = np.where(C.win > 0.5, C.qmin - 1, -1.0)
    C["stagione"] = np.where(C.date.dt.month >= 7, C.date.dt.year, C.date.dt.year - 1)
    C = C.sort_values("date")
    tot_m = int(m[(m.date >= C.date.min())].shape[0])
    L = ["# CECCHINO sulle partite vecchie (fuori campione)", "", "```", __doc__.strip(), "```", "",
         f"Partite con una singola scelta: {len(C)} (dal {C.date.min():%d/%m/%Y} al {C.date.max():%d/%m/%Y}).", "",
         "## Per livello", "", "| Livello | Giocate | Vinte | Prob. media prevista | Quota minima media | Utile alla quota minima |",
         "|---|---|---|---|---|---|"]
    for lv in ("SUPER CECCHINO", "CECCHINO", "VALORE"):
        g = C[C.livello == lv]
        if g.empty:
            continue
        L.append(f"| {lv} | {len(g)} | {g.win.mean():.1%} | {g.p.mean():.1%} | {g.qmin.mean():.2f} | "
                 f"{g.utile_qmin.sum():+.0f} u ({g.utile_qmin.mean():+.1%} a giocata) |")
    L += ["", "## Per stagione (tutti i livelli)", "", "| Stagione | Giocate | Vinte | Prevista | Utile alla quota minima |",
          "|---|---|---|---|---|"]
    for y, g in C.groupby("stagione"):
        L.append(f"| {y}-{str(y + 1)[2:]} | {len(g)} | {g.win.mean():.1%} | {g.p.mean():.1%} | {g.utile_qmin.sum():+.0f} u |")
    L += ["", "## Per mercato", "", "| Mercato | Giocate | Vinte | Prevista |", "|---|---|---|---|"]
    for s, g in C.groupby("stat"):
        L.append(f"| {NAMES[s]} | {len(g)} | {g.win.mean():.1%} | {g.p.mean():.1%} |")
    L += ["", "## Per campionato (almeno 100 giocate)", "", "| Campionato | Giocate | Vinte | Prevista |", "|---|---|---|---|"]
    for d, g in sorted(C.groupby("Division"), key=lambda z: -len(z[1])):
        if len(g) >= 100:
            L.append(f"| {d} | {len(g)} | {g.win.mean():.1%} | {g.p.mean():.1%} |")
    L += ["", "## Ultime 40 singole (esempi reali)", "", "| Data | Partita | Livello | Giocata | Prob. | Quota min. | Esito |",
          "|---|---|---|---|---|---|---|"]
    for _, x in C.tail(40).iterrows():
        L.append(f"| {x.date:%d/%m/%Y} | {x.Division} {x.HomeTeam} - {x.AwayTeam} | {x.livello} | {x.giocata} | "
                 f"{x.p:.0%} | {x.qmin:.2f} | {'VINTA' if x.win > 0.5 else 'persa'} |")
    (ROOT / "output" / "cecchino_storico.md").write_text("\n".join(L) + "\n")
    C[["date", "Division", "HomeTeam", "AwayTeam", "livello", "giocata", "p", "qmin", "win", "utile_qmin"]].to_csv(
        ROOT / "output" / "cecchino_storico.csv.gz", index=False)
    print("\n".join(L))


if __name__ == "__main__":
    main()
