"""PDF del kit Fase 2 (reportlab). Riceve il dizionario dei risultati di fase2_check.py: non calcola nulla da solo."""
from __future__ import annotations

import os
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

COL = {"PASS": colors.HexColor("#1f8a4c"), "FAIL": colors.HexColor("#c0392b"),
       "WARNING": colors.HexColor("#d68910"), "NOT TESTED": colors.HexColor("#6c7a89")}


def _fonts():
    cands = [("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
             ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")]
    windir = os.environ.get("WINDIR")
    if windir:
        cands.insert(0, (f"{windir}/Fonts/arial.ttf", f"{windir}/Fonts/arialbd.ttf"))
    for reg, bold in cands:
        if Path(reg).exists() and Path(bold).exists():
            pdfmetrics.registerFont(TTFont("KitF", reg))
            pdfmetrics.registerFont(TTFont("KitB", bold))
            return "KitF", "KitB"
    return "Helvetica", "Helvetica-Bold"


def build(res: dict, path: Path) -> Path:
    F, FB = _fonts()
    ss = getSampleStyleSheet()
    st = {
        "h1": ParagraphStyle("h1", parent=ss["Heading1"], fontName=FB, fontSize=17, spaceAfter=6),
        "h2": ParagraphStyle("h2", parent=ss["Heading2"], fontName=FB, fontSize=12.5, spaceBefore=8, spaceAfter=4),
        "b": ParagraphStyle("b", parent=ss["BodyText"], fontName=F, fontSize=8.8, leading=11.2),
        "s": ParagraphStyle("s", parent=ss["BodyText"], fontName=F, fontSize=7.6, leading=9.4),
        "c": ParagraphStyle("c", parent=ss["BodyText"], fontName=FB, fontSize=8, leading=10, alignment=TA_CENTER,
                            textColor=colors.white),
        "v": ParagraphStyle("v", parent=ss["BodyText"], fontName=FB, fontSize=14, leading=18, alignment=TA_CENTER,
                            textColor=colors.white),
    }
    P = lambda t, s="b": Paragraph(escape(str(t)), st[s])  # noqa: E731
    sim = res.get("simulate")

    def chip(status):
        t = Table([[Paragraph(escape(status), st["c"])]], colWidths=[22 * mm])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), COL.get(status, colors.grey)),
                               ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        return t

    def table(rows, widths, head=True, status_col=None):
        data = [[c if not isinstance(c, str) else P(c, "s") for c in r] for r in rows]
        t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
        sty = [("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b0b7bf")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
               ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
        if head:
            sty.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e8ec")))
        if status_col is not None:
            for i, r in enumerate(rows[1 if head else 0:], start=1 if head else 0):
                c = COL.get(str(r[status_col]))
                if c:
                    sty.append(("TEXTCOLOR", (status_col, i), (status_col, i), c))
        t.setStyle(TableStyle(sty))
        return t

    def deco(canvas, doc):
        canvas.saveState()
        canvas.setFont(F, 7)
        canvas.setFillColor(colors.grey)
        canvas.drawString(15 * mm, 10 * mm, f"AI Trading Station XAUUSD - Fase 2 - kit v{res.get('kit_version')} - "
                                            f"{res.get('created_local', '')[:19]}")
        canvas.drawRightString(195 * mm, 10 * mm, f"pagina {doc.page}")
        if sim:
            canvas.setFont(FB, 44)
            canvas.setFillColor(colors.Color(0.85, 0.1, 0.1, alpha=0.18))
            canvas.translate(105 * mm, 150 * mm)
            canvas.rotate(35)
            canvas.drawCentredString(0, 0, "SIMULAZIONE - NON VALIDO")
        canvas.restoreState()

    E = []
    E.append(P("FASE 2 - Rapporto diagnostico Vantage MT5", "h1"))
    E.append(P(f"AI Trading Station XAUUSD. Kit v{res.get('kit_version')}, eseguito il {res.get('created_local', '')[:19]} "
               f"(UTC {res.get('created_utc', '')[:19]}), durata {res.get('duration_s')} s."))
    E.append(Spacer(1, 4))
    vc = {"TECNICAMENTE PRONTO PER LA FASE 3": COL["PASS"], "PRONTO CON RISERVE": COL["WARNING"]}.get(res["verdict"], COL["FAIL"])
    vt = Table([[Paragraph(escape("VERDETTO: " + res["verdict"]), st["v"])]], colWidths=[180 * mm])
    vt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), vc), ("TOPPADDING", (0, 0), (-1, -1), 6),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    E += [vt, Spacer(1, 3), P(res["verdict_text"])]
    titles = {i["id"]: i["title"] for i in res["items"]}
    if res["blocks"]:
        E.append(P("Blocchi (FAIL o NOT TESTED): " + "; ".join(f"{k}. {titles.get(k, '')}" for k in res["blocks"])))
    if res["warnings"]:
        E.append(P("Avvisi (WARNING): " + "; ".join(f"{k}. {titles.get(k, '')}" for k in res["warnings"])))
    E.append(Spacer(1, 4))
    E.append(P("Garanzie di sicurezza di questa fase: il kit non invia ordini e non modifica posizioni; le prove con "
               "l'Executor partono solo con conto DEMO, pulsante Algo Trading spento e InpEnableTrading=false letti dal "
               "terminale e dall'Executor; lotto e protezioni non vengono toccati; i file gia' presenti nel terminale "
               "sono salvati in backup prima della copia; numero di conto e nome del titolare sono mascherati. Un "
               "controllo non eseguito risulta NOT TESTED, mai PASS.", "s"))
    E.append(P("Riepilogo dei 15 controlli", "h2"))
    rows = [["N.", "Controllo", "Esito", "Sintesi"]]
    for it in res["items"]:
        rows.append([str(it["id"]), it["title"], it["status"], it["summary"]])
    E.append(table(rows, [8 * mm, 55 * mm, 22 * mm, 95 * mm], status_col=2))
    E.append(PageBreak())
    E.append(P("Dettaglio dei controlli", "h1"))
    for it in res["items"]:
        head = Table([[chip(it["status"]), Paragraph(escape(f"{it['id']}. {it['title']}"), st["h2"])]],
                     colWidths=[25 * mm, 155 * mm])
        head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        block = [head, P(it["summary"])]
        if it["subs"]:
            r = [["Prova", "Esito", "Dettaglio"]] + [[a, s, c] for a, s, c in it["subs"]]
            block.append(table(r, [80 * mm, 22 * mm, 78 * mm], status_col=1))
        elif it["details"]:
            for d in it["details"]:
                block.append(P("- " + d, "s"))
        if it["fix"]:
            block.append(P("Correzione proposta / cosa fare:", "b"))
            for f in it["fix"]:
                block.append(P("- " + f, "s"))
        block.append(Spacer(1, 5))
        E.append(KeepTogether(block[:3]))
        E += block[3:]
    # appendices
    E.append(PageBreak())
    E.append(P("Appendice A - Autotest MT5, prova per prova", "h1"))
    if res["selftest"]:
        r = [["Prova", "Esito", "Dettaglio"]] + [[a, b, c] for a, b, c in res["selftest"]]
        E.append(table(r, [70 * mm, 18 * mm, 92 * mm], status_col=1))
    else:
        E.append(P("Autotest non eseguito: NOT TESTED."))
    E.append(P("Appendice B - Compilazione", "h1"))
    if res["compile"]:
        for c in res["compile"]:
            E.append(P(f"{c['file']}: {c['errors']} errori, {c['warnings']} warning, .ex5 nuovo: {c['ex5_fresh']}, "
                       f"log {c['log']}"))
            for x in c["error_lines"][:60]:
                E.append(P("ERRORE " + x, "s"))
            for x in c["warning_lines"][:60]:
                E.append(P("WARNING " + x, "s"))
    else:
        E.append(P("Compilazione non eseguita: NOT TESTED."))
    E.append(P("Appendice C - Storico XAUUSD del broker", "h1"))
    if res["history"]:
        r = [["TF", "Barre", "Dal", "Al", "Anni", "Dupl.", "OHLC errati", "Buchi anomali", "Festivita'", "Picchi",
              "Spread $ med/p95/max"]]
        for tf, q in res["history"].items():
            if "error" in q:
                r.append([tf, "ERRORE", q["error"], "", "", "", "", "", "", "", ""])
                continue
            sp = q.get("spread_usd", {})
            r.append([tf, str(q["bars"]), q["first"][:10], q["last"][:10], str(q["years"]), str(q["duplicates"]),
                      str(q["ohlc_invalid"]), f"{q.get('gaps_abnormal', '-')} ({q.get('gaps_abnormal_pct', '-')}%)",
                      str(q.get("gaps_holiday", "-")), str(q["spikes"]),
                      f"{sp.get('mediana', '-')}/{sp.get('p95', '-')}/{sp.get('max', '-')}"])
        E.append(table(r, [10 * mm, 15 * mm, 17 * mm, 17 * mm, 10 * mm, 10 * mm, 14 * mm, 22 * mm, 15 * mm, 12 * mm,
                           38 * mm]))
        for tf, q in res["history"].items():
            if q.get("gap_list") or q.get("spike_list"):
                E.append(P(f"{tf} - buchi anomali piu' lunghi: " + ("; ".join(q.get("gap_list", [])) or "nessuno"), "s"))
                E.append(P(f"{tf} - variazioni anomale da controllare (non necessariamente errori): "
                           + ("; ".join(q.get("spike_list", [])) or "nessuna"), "s"))
    else:
        E.append(P("Storico non letto: NOT TESTED."))
    E.append(P("Appendice D - Cambi dell'ora legale previsti dalle regole", "h1"))
    for rule, rows_ in (res.get("dst") or {}).items():
        E.append(P(f"Regola {rule}: offset del server rispetto a UTC", "b"))
        if rows_:
            E.append(table([["Dal momento", "Cambio"]] + [list(x) for x in rows_], [60 * mm, 60 * mm]))
    E.append(P("Appendice E - Messaggi di prova Brain -> Executor", "h1"))
    if res["decision_tests"]:
        r = [["Prova", "Id", "Atteso", "Ricevuto", "Tempo s"]]
        for a, b, c, d, e in res["decision_tests"]:
            r.append([a, b, c, str(d), f"{e:.1f}" if isinstance(e, (int, float)) else "-"])
        E.append(table(r, [50 * mm, 32 * mm, 40 * mm, 40 * mm, 18 * mm]))
        E.append(P("Tutte le decisioni di prova usano la strategia FASE2_TEST (in nessuna lista dell'Executor) e "
                   "l'Executor era con InpEnableTrading=false e Algo Trading spento: nessuna poteva diventare un ordine.",
                   "s"))
    else:
        E.append(P("Nessun messaggio di prova inviato (condizioni di sicurezza non verificate o Executor non avviato)."))
    E.append(P("Appendice F - File copiati nel terminale e backup", "h1"))
    E.append(P(f"Copiati {len(res['installed'])} file (sorgenti MQL5 e vettori di prova). Gia' presenti e diversi, "
               f"salvati in backup/terminale/ prima della copia: {', '.join(res['backups']) or 'nessuno'}.", "s"))
    E.append(P("Per ripristinare un file: copia il file da backup/terminale/ nella stessa posizione della cartella "
               "dati di MT5.", "s"))
    E.append(P("Cosa restituire", "h1"))
    E.append(P("Il file FASE2_RISULTATI_<data>.zip creato accanto alla cartella dei risultati: contiene questo PDF, "
               "fase2_risultati.json, la cartella logs/ (compilazione, autotest, console del kit, log MT5 filtrati, "
               "orologio di Windows) e la cartella dati/ con lo storico esportato per la Fase 3."))
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm,
                            bottomMargin=16 * mm, title="FASE2_REPORT_VANTAGE_MT5", author="AI Trading Station XAUUSD")
    doc.build(E, onFirstPage=deco, onLaterPages=deco)
    return path
