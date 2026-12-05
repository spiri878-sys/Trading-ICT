"""Prova del "METODO MONEYWAY_FB" (PDF dell'utente) sullo storico: SOLO la parte delle QUOTE.

Le percentuali di soldi Betfair (picco 70%, flusso 50k / 1 mln) NON esistono nello storico gratuito: qui si prova
il movimento di quota, che per il metodo e' la condizione principale. Quote: Bet365 e Pinnacle di football-data
(prima quota = raccolta 1-2 giorni prima, come "il giorno prima"; chiusura = calcio d'inizio). "Favorita" = la
squadra con la quota piu' bassa all'inizio (dove di solito va il grosso dei soldi).

Configurazioni (come nel PDF):
  C1 RIALZO  la quota della favorita SALE di almeno il 7% (e resta su alla chiusura)
             apertura >= 1,70 -> DOPPIA CHANCE contro la favorita (X + sfavorita)
             apertura <  1,70 -> SEGNA LA SFAVORITA (almeno 1 gol)
  C2 DROP3   favorita da 1,50 in su che SCENDE di poco (tra 1% e 3%) -> SEGNA LA SFAVORITA
  C3 FERMA   favorita con quota ferma (variazione < 1%) -> VITTORIA della favorita (solo campionati principali)
  C4 DROP50  la quota della SFAVORITA si dimezza (-50% o piu') -> GOL (entrambe segnano)
Confronto onesto: stessa giocata sulle partite SENZA segnale ma con quote di chiusura simili (base), e per 1X2/DC
anche il rendimento alla quota Bet365 di chiusura (DC stimata dalle quote 1X2 Bet365).

Uso: python football/scripts/moneyway_test.py -> output/moneyway_test.md
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from fb.data import CACHE, ROOT  # noqa: E402

TOP = {"E0", "SP1", "I1", "D1", "F1", "N1", "P1"}


def load():
    rows = []
    for f in sorted((CACHE / "fdco").glob("*.csv")):
        try:
            d = pd.read_csv(f, encoding="utf-8-sig", on_bad_lines="skip")
        except Exception:  # noqa: BLE001
            continue
        need = {"FTHG", "FTAG", "B365H", "B365D", "B365A"}
        if not need <= set(d.columns):
            continue
        d["season"] = f.stem.split("_")[0]
        rows.append(d)
    d = pd.concat(rows, ignore_index=True)
    for c in ("B365H", "B365D", "B365A", "B365CH", "B365CD", "B365CA", "PSH", "PSD", "PSA", "PSCH", "PSCD", "PSCA"):
        d[c] = pd.to_numeric(d.get(c), errors="coerce")
    d = d.dropna(subset=["FTHG", "FTAG", "B365H", "B365A"])
    d["date"] = pd.to_datetime(d["Date"], dayfirst=True, errors="coerce")
    return d


def prepare(d, book):
    o = {"B365": ("B365H", "B365D", "B365A", "B365CH", "B365CD", "B365CA"),
         "PIN": ("PSH", "PSD", "PSA", "PSCH", "PSCD", "PSCA")}[book]
    x = d.dropna(subset=list(o)).copy()
    H, D, A, CH, CD, CA = (x[c].to_numpy(float) for c in o)
    fav_home = H <= A
    x["fav_o"], x["fav_c"] = np.where(fav_home, H, A), np.where(fav_home, CH, CA)
    x["dog_o"], x["dog_c"] = np.where(fav_home, A, H), np.where(fav_home, CA, CH)
    x["dog_g"] = np.where(fav_home, x.FTAG, x.FTHG)
    x["fav_g"] = np.where(fav_home, x.FTHG, x.FTAG)
    x["fav_win"] = x.fav_g > x.dog_g
    x["dog_scores"] = x.dog_g >= 1
    x["btts"] = (x.FTHG >= 1) & (x.FTAG >= 1)
    x["chg"] = x.fav_c / x.fav_o - 1
    x["dog_chg"] = x.dog_c / x.dog_o - 1
    # B365 closing: favourite win odds, double chance (draw + dog) estimated from 1X2 (same margin)
    bh, bd, ba = (x[c].to_numpy(float) for c in ("B365CH", "B365CD", "B365CA"))
    ok = np.isfinite(bh) & np.isfinite(bd) & np.isfinite(ba)
    marg = np.where(ok, 1 / bh + 1 / bd + 1 / ba, np.nan)
    fav_q = np.where(fav_home, bh, ba)
    dog_q = np.where(fav_home, ba, bh)
    x["q_fav"] = fav_q
    x["q_dc"] = 1 / ((1 / bd + 1 / dog_q) / marg * (1 + (marg - 1) / 2))   # DC margin ~ half of 1X2 margin
    x["bucket"] = pd.cut(x.fav_c, [1.0, 1.3, 1.5, 1.7, 1.9, 2.1, 2.5, 3.5, 99])
    return x


def compare(x, sig, outcome, name, q=None):
    s, b = x[sig], x[~sig]
    base = b.groupby("bucket", observed=True)[outcome].mean()
    exp = s["bucket"].map(base).astype(float)
    row = {"config": name, "n": int(sig.sum()), "vinte": float(s[outcome].mean()) if len(s) else np.nan,
           "attese_senza_segnale": float(exp.mean()) if len(s) else np.nan}
    if q is not None and len(s):
        qq = s[q].to_numpy(float)
        okq = np.isfinite(qq)
        r = np.where(s[outcome].to_numpy()[okq], qq[okq] - 1, -1.0)
        row["rend_b365_chiusura"] = float(r.mean()) if okq.any() else np.nan
        row["n_quote"] = int(okq.sum())
        yr = pd.Series(r, index=s["season"].to_numpy()[okq]).groupby(level=0).mean()
        row["stagioni_positive"] = f"{int((yr > 0).sum())}/{len(yr)}"
    return row


def main():
    d = load()
    L = ["# Metodo MONEYWAY sullo storico (solo movimento quote)", "", "```", __doc__.strip(), "```", ""]
    for book in ("B365", "PIN"):
        x = prepare(d, book)
        top = x["Div"].isin(TOP)
        res = []
        for thr in (0.07, 0.10):
            c1 = (x.chg >= thr)
            x["dc_win"] = ~x.fav_win
            res.append(compare(x, c1 & (x.fav_o >= 1.70), "dc_win", f"C1 rialzo >= {thr:.0%}, apertura >= 1,70 -> DC contro favorita", "q_dc"))
            res.append(compare(x, c1 & (x.fav_o < 1.70), "dog_scores", f"C1 rialzo >= {thr:.0%}, apertura < 1,70 -> segna sfavorita"))
        c2 = (x.fav_o >= 1.50) & (x.chg <= -0.01) & (x.chg >= -0.03)
        res.append(compare(x, c2, "dog_scores", "C2 favorita >= 1,50 scende 1-3% -> segna sfavorita"))
        res.append(compare(x, c2 & top, "dog_scores", "C2 solo campionati principali"))
        c3 = (x.chg.abs() < 0.01) & top
        res.append(compare(x, c3, "fav_win", "C3 favorita ferma (campionati principali) -> vittoria favorita", "q_fav"))
        c4 = x.dog_chg <= -0.50
        res.append(compare(x, c4, "btts", "C4 sfavorita dimezzata -> GOL"))
        c4b = x.dog_chg <= -0.30
        res.append(compare(x, c4b, "btts", "C4 (piu' largo) sfavorita -30% -> GOL"))
        L += [f"## Quote {book} (partite con apertura e chiusura: {len(x)})", "",
              "| Configurazione | Partite | Vinte | Vinte SENZA segnale (stesse quote) | Rendimento Bet365 chiusura | Stagioni + |",
              "|---|---|---|---|---|---|"]
        for r in res:
            rend = f"{r['rend_b365_chiusura']:+.1%} ({r['n_quote']})" if "rend_b365_chiusura" in r and r["rend_b365_chiusura"] == r["rend_b365_chiusura"] else "-"
            L.append(f"| {r['config']} | {r['n']} | {r['vinte']:.1%} | {r['attese_senza_segnale']:.1%} | {rend} | {r.get('stagioni_positive', '-')} |")
        L.append("")
    (ROOT / "output" / "moneyway_test.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
