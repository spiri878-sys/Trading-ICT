"""Context reconstruction before every BUY/SELL proposal (addendum §6, point 7) and the natural-language
explanation for the dashboard. Pure assembly of facts already computed by history / live / mtf / analogs / news:
it adds no new signal and has no authority (it can only make the Brain wait if the user enables the gates that the
lab has validated, rule C17).

Questions answered (each with the facts behind the answer):
 1. Da dove arriva il prezzo?            2. Cosa è successo prima (24 ore, 5 giorni, 4 settimane)?
 3. Quali livelli sono stati rotti?      4. Quali livelli sono ancora validi (supporti/resistenze, liquidità)?
 5. In che sessione siamo e cosa fa di solito?   6. Volatilità e fase (compressione/espansione, accumulo/distribuzione)?
 7. Cosa dicono i timeframe superiori?   8. Cosa sta succedendo adesso sul grafico (in corso vs confermato)?
 9. Cosa è successo in casi storici comparabili?   10. Ci sono notizie vicine?   11. Cosa invalida lo scenario?
"""
from __future__ import annotations


def _fmt(x, d=2):
    try:
        return f"{float(x):.{d}f}"
    except (TypeError, ValueError):
        return str(x)


def build(analysis: dict, mtf_state: dict | None = None, proposal: dict | None = None, live: dict | None = None,
          analogs: dict | None = None, news_state: dict | None = None, session_now: str = "",
          session_stats: dict | None = None) -> dict:
    a = analysis or {}
    q = {}
    o = a.get("origin", {})
    q["1_origine"] = o.get("text", "non disponibile")
    hz = a.get("horizons", {})
    q["2_prima"] = "; ".join(f"{k.replace('_', ' ')}: {v.get('trend', '?')} ({_fmt(v.get('change_atr'), 1)} ATR, "
                             f"prezzo al {int(100 * (v.get('pos_in_range') or 0))}% del range)"
                             for k, v in hz.items() if isinstance(v, dict)) or "non disponibile"
    brk = a.get("breakouts_h1", [])[-4:]
    q["3_livelli_rotti"] = "; ".join(f"{b['time'][:16]} rottura al {b['dir']} di {_fmt(b['level'])}: {b['esito']}"
                                     for b in brk) or "nessuna rottura recente del range a 20 barre H1"
    zs = sorted(a.get("zones", []), key=lambda z: abs(z.get("dist_atr", 99)))[:4]
    liq = a.get("liquidity", {})
    lv = [f"{z['role']} {_fmt(z['low'])}-{_fmt(z['high'])} ({z['touches']} tocchi su {'/'.join(z['timeframes'])}, "
          f"a {_fmt(z['dist_atr'], 1)} ATR)" for z in zs]
    lv += [f"massimi uguali non presi {_fmt(e['price'])}" for e in liq.get("equal_highs", [])[-2:]]
    lv += [f"minimi uguali non presi {_fmt(e['price'])}" for e in liq.get("equal_lows", [])[-2:]]
    q["4_livelli_validi"] = "; ".join(lv) or "nessuna zona significativa"
    ss = session_stats or {}
    sx = f"sessione {session_now or '?'}"
    lva = ss.get("LONDON_vs_ASIA", {})
    if lva.get("n_days"):
        sx += (f"; storico: Londra supera il massimo asiatico nel {int(100 * (lva.get('takes_high') or 0))}% dei giorni "
               f"e il minimo nel {int(100 * (lva.get('takes_low') or 0))}% (n={lva['n_days']} giorni)")
    sr = liq.get("sessions_today", {})
    if sr:
        sx += "; oggi " + ", ".join(f"{k} {_fmt(v['low'])}-{_fmt(v['high'])} {v['status'].lower()}" for k, v in sr.items())
    q["5_sessione"] = sx
    vol = a.get("volatility", {})
    ph = a.get("phase_h4", {})
    q["6_volatilita_fase"] = (", ".join(f"{k} {v.get('phase', '?')}" for k, v in vol.items()) +
                              f"; H4: {ph.get('label', '?')} (ipotesi, non certezza)")
    m = mtf_state or {}
    q["7_timeframe_superiori"] = (f"bias {m.get('bias', 0):+d}, allineamento {_fmt(m.get('alignment'), 2)}, "
                                  f"conflitti: {', '.join(m.get('conflicts', [])) or 'nessuno'}") if m else "non disponibile"
    lvl = (live or {}).get("levels", [])
    act = [f"{x['name']} {x['state'].lower().replace('_', ' ')}" for x in lvl if x.get("state") not in ("SOPRA", "SOTTO")]
    fb = (live or {}).get("forming", {})
    now_txt = (f"candela in formazione ({fb.get('elapsed_pct')}%) {fb.get('direction')}" if fb.get("available")
               else "dati tick/candela in formazione non disponibili")
    q["8_adesso"] = now_txt + ("; " + "; ".join(act[:4]) if act else "")
    an = analogs or {}
    q["9_casi_storici"] = an.get("verdict", "memoria storica non disponibile per questo setup")
    ns = news_state or {}
    q["10_notizie"] = (f"fase {ns.get('phase')} {ns.get('event', '')}".strip() if ns else "calendario non disponibile")
    p = proposal or {}
    inv = [p["invalidation"]] if p.get("invalidation") else []
    if p.get("sl"):
        inv.append(f"prezzo oltre lo stop {_fmt(p['sl'])}")
    if p:
        d = 1 if p.get("action") == "BUY" else -1
        opp = [z for z in zs if (z["role"] == "resistenza") == (d == 1)]
        if opp:
            inv.append(f"reazione contraria sulla {opp[0]['role']} {_fmt(opp[0]['low'])}-{_fmt(opp[0]['high'])}")
        inv.append("CHOCH contrario su M15 (il Guardian lo segnala)")
    q["11_invalidazione"] = "; ".join(inv) if inv else "nessuna proposta attiva"
    return {"questions": q, "explanation": explain(q, p)}


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def explain(q: dict, p: dict) -> str:
    act = p.get("action", "WAIT") if p else "WAIT"
    head = {"BUY": "Propongo BUY", "SELL": "Propongo SELL"}.get(act, "Resto in ATTESA")
    if p:
        head += f" ({p.get('family')}, punteggio {_fmt(p.get('score'), 0)}, R:R {_fmt(p.get('rr'), 2)})"
    return (f"{head}. {_cap(q['1_origine'])}. Prima: {q['2_prima']}. Livelli rotti: {q['3_livelli_rotti']}. "
            f"Livelli ancora validi: {q['4_livelli_validi']}. {_cap(q['5_sessione'])}. "
            f"Volatilità: {q['6_volatilita_fase']}. Timeframe superiori: {q['7_timeframe_superiori']}. "
            f"Adesso: {q['8_adesso']}. Casi storici: {q['9_casi_storici']}. Notizie: {q['10_notizie']}. "
            f"Cosa invalida: {q['11_invalidazione']}.")
