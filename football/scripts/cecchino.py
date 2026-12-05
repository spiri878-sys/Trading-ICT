"""CECCHINO senza abbonamento quote: per ogni partita del giorno (calendario gratis da ESPN) la singola piu' solida
su angoli, tiri, tiri in porta, falli e cartellini, con probabilita' calibrata e QUOTA MINIMA Bet365.

Solo mercati AMMESSI dal cancello di qualita' (models/m4_config.json: calibrati e migliori della media in tutte le
stagioni 2022-26). Questi mercati non hanno quote storiche: soglie alzate di 2 punti (regola del progetto):
  SUPER CECCHINO  p >= 82%   quota minima = 1,05 / p   (valore >= 5%)
  CECCHINO        p >= 72%   quota minima = 1,05 / p
  VALORE          p >= 57%   quota minima = 1,08 / p   (valore >= 8%)
Una giocata per partita (la piu' probabile tra quelle giocabili, quota minima tra 1,25 e 2,20). L'utente gioca
SOLO se Bet365 paga almeno la quota minima. Esito: python football/scripts/cecchino.py --esiti GIORNO (ESPN).

Uso: python football/scripts/cecchino.py [AAAA-MM-GG] [--campionati E0,I1,...]
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402

from fb import espn  # noqa: E402
from fb.data import ROOT  # noqa: E402
from fb.predict import evaluate_quote, predict  # noqa: E402
from fb.teams import resolve  # noqa: E402

LINES = {45: [7.5, 8.5, 9.5, 10.5, 11.5, 12.5], 57: [2.5, 3.5, 4.5, 5.5, 6.5, 7.5], 58: [1.5, 2.5, 3.5, 4.5, 5.5, 6.5],
         211: [18.5, 20.5, 22.5, 24.5, 26.5, 28.5, 30.5], 87: [5.5, 6.5, 7.5, 8.5, 9.5, 10.5, 11.5],
         173: [18.5, 20.5, 22.5, 24.5, 26.5, 28.5, 30.5], 153: [2.5, 3.5, 4.5, 5.5, 6.5],
         80: [2.5, 3.5, 4.5, 5.5, 6.5]}
THREE = {55: "angoli", 340: "tiri", 176: "tiri in porta", 175: "falli", 158: "gialli"}
NAMES = {"cor": "angoli", "sh": "tiri", "sot": "tiri in porta", "fou": "falli", "yel": "gialli", "crd": "cartellini"}
REGISTRO = ROOT / "output" / "cecchino_registro.csv"


def level(p):
    if p >= 0.82:
        return "SUPER CECCHINO", 1.05 / p
    if p >= 0.72:
        return "CECCHINO", 1.05 / p
    if p >= 0.57:
        return "VALORE", 1.08 / p
    return None, None


def describe(stat, kind, sel, home, away):
    s = NAMES[stat]
    if kind.startswith("ou_"):
        who = {"ou_tot": "totale", "ou_home": home, "ou_away": away}[kind]
        return f"{s} {who}: {sel['side'].capitalize()} {sel['line']}"
    o = {"H": f"{home} fa piu' {s}", "D": f"stesso numero di {s}", "A": f"{away} fa piu' {s}"}
    return o[sel["o"]]


def ora_it(iso):
    try:
        return pd.Timestamp(iso).tz_convert("Europe/Rome").strftime("%H:%M")
    except Exception:  # noqa: BLE001
        return ""


def fixtures(day, only):
    out, skip = [], []
    for div in espn.LEAGUES:
        if only and div not in only:
            continue
        try:
            evs = espn.scoreboard(div, day)
        except Exception as e:  # noqa: BLE001
            skip.append(f"{div}: ESPN non risponde ({e})")
            continue
        for e in evs:
            h = resolve(f"espn:{e['home']}", e["home"], div, save=False)
            a = resolve(f"espn:{e['away']}", e["away"], div, save=False)
            if not h or not a:
                skip.append(f"{div} {e['home']} - {e['away']}: nome squadra incerto")
                continue
            out.append(dict(div=div, date=day, home=h, away=a, arbitro="", mk={}, espn=e["id"],
                            ora=ora_it(e.get("inizio")), home_espn=e["home"], away_espn=e["away"]))
    return out, skip


def best_for(pred, i, f):
    cands = []
    quotes = [(b, f"Over {x}") for b, ls in LINES.items() for x in ls] + \
             [(b, f"Under {x}") for b, ls in LINES.items() for x in ls] + \
             [(b, v) for b in THREE for v in ("Home", "Away")]
    for bet, val in quotes:
        r = evaluate_quote(pred, i, {"bet_id": bet, "value": val, "best": 2.0})
        if not r or not r["ammesso"] or not r["verificato"] or r["p_push"] > 0.01:
            continue
        lvl, qmin = level(r["p"])
        if lvl is None or not (1.25 <= qmin <= 2.20):
            continue
        from fb.markets import API_BETS  # noqa: PLC0415
        kind = API_BETS[bet][1]
        cands.append(dict(lvl=lvl, p=r["p"], qmin=qmin, stat=r["stat"], famiglia=r["famiglia"],
                          giocata=describe(r["stat"], kind, r["sel"], f["home_espn"], f["away_espn"])))
    rank = {"SUPER CECCHINO": 0, "CECCHINO": 1, "VALORE": 2}
    return sorted(cands, key=lambda c: (rank[c["lvl"]], -c["p"]))


FINITE = ("STATUS_FULL_TIME", "STATUS_FINAL", "STATUS_FULL_PEN", "STATUS_AET")


def esito(fam, giocata, c):
    """VINTA/PERSA dai conteggi ESPN, None se la statistica manca."""
    stat, kind, sel = fam.split("|")
    if stat not in c:
        return None
    h, a = c[stat]
    if kind == "1x2":
        real = "H" if h > a else "A" if a > h else "D"
        return "VINTA" if real == sel else "PERSA"
    v = {"ou_tot": h + a, "ou_home": h, "ou_away": a}[kind]
    line = float(giocata.rsplit(" ", 1)[1])
    return "VINTA" if (v > line) == (sel == "over") else "PERSA"


def esiti(day):
    reg = pd.read_csv(REGISTRO, dtype=str).fillna("")
    sel = reg.index[reg["data"] == day]
    for i in sel:
        if reg.at[i, "esito"]:
            continue
        try:
            c = espn.counts(reg.at[i, "campionato"], reg.at[i, "espn"])
        except Exception as e:  # noqa: BLE001
            print(f"ESPN non risponde per {reg.at[i, 'partita']}: {e}")
            continue
        if c.get("_stato") in FINITE:
            reg.at[i, "esito"] = esito(reg.at[i, "famiglia"], reg.at[i, "giocata"], c) or ""
    reg.to_csv(REGISTRO, index=False)
    d = reg.loc[sel]
    done = d[d.esito != ""]
    print(f"# Esiti CECCHINO del {day}\n")
    for _, r in d.iterrows():
        print(f"- {r.ora} {r.campionato} {r.partita}: {r.giocata} ({float(r.prob):.0%}, min {r.quota_minima}) -> "
              f"{r.esito or 'non ancora finita'}")
    if len(done):
        w = (done.esito == "VINTA").sum()
        q = done.quota_minima.astype(float)
        ut = ((done.esito == "VINTA") * q).sum() - len(done)
        print(f"\nFinite {len(done)}/{len(d)}: vinte {w} ({w / len(done):.0%}), prevista media "
              f"{done.prob.astype(float).mean():.0%}. Utile alla quota minima: {ut:+.2f} u.")


def main(argv):
    if "--esiti" in argv:
        return esiti(next(a for a in argv if a[:2] == "20"))
    day = next((a for a in argv if a[:2] == "20"), str(date.today()))
    only = set(argv[argv.index("--campionati") + 1].split(",")) if "--campionati" in argv else None
    fx, skip = fixtures(day, only)
    L = [f"# CECCHINO del {day}", "",
         "Una singola per partita. Gioca SOLO se Bet365 paga **almeno la quota minima**. Importo fisso (1 unita').",
         "Probabilita' calibrate sulle stagioni 2022-26; questi mercati non hanno quote storiche: il guadagno lo "
         "dimostra il registro.", ""]
    rows = []
    if fx:
        pred = predict(fx)
        for i, f in enumerate(fx):
            c = best_for(pred, i, f)
            if c:
                rows.append((f, c[0], c[1:3]))
    rank = {"SUPER CECCHINO": 0, "CECCHINO": 1, "VALORE": 2}
    rows.sort(key=lambda r: (rank[r[1]["lvl"]], -r[1]["p"]))
    for lvl in ("SUPER CECCHINO", "CECCHINO", "VALORE"):
        g = [r for r in rows if r[1]["lvl"] == lvl]
        L += [f"## {lvl} ({len(g)})", ""]
        for f, b, alt in g:
            alts = "; ".join(f"{a['giocata']} {a['p']:.0%} (min {a['qmin']:.2f})" for a in alt)
            L.append(f"- **{f['ora']} {f['div']} {f['home_espn']} - {f['away_espn']}**: {b['giocata']} - "
                     f"probabilita' {b['p']:.0%}, **quota minima {b['qmin']:.2f}**" + (f"  _(alternative: {alts})_" if alts else ""))
        L.append("" if g else "- nessuna\n")
    L += [f"Partite analizzate: {len(fx)}."]
    if skip:
        L += ["", "Saltate: " + "; ".join(skip[:40])]
    out = ROOT / "output" / f"cecchino_{day}.md"
    out.write_text("\n".join(L) + "\n")
    reg = pd.DataFrame([dict(data=day, ora=f["ora"], campionato=f["div"], espn=f["espn"],
                             partita=f"{f['home_espn']} - {f['away_espn']}", livello=b["lvl"], giocata=b["giocata"],
                             famiglia=b["famiglia"], prob=round(b["p"], 3), quota_minima=round(b["qmin"], 2),
                             quota_bet365="", esito="") for f, b, _ in rows])
    if not reg.empty:
        old = pd.read_csv(REGISTRO) if REGISTRO.exists() else pd.DataFrame()
        if not old.empty:
            old = old[old["data"] != day]
        pd.concat([old, reg]).to_csv(REGISTRO, index=False)
    print("\n".join(L))


if __name__ == "__main__":
    main(sys.argv[1:])
