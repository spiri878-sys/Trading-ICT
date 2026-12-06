"""PDF riassuntivo del progetto XAUUSD PREDICT AI (docs/09_TRADER_AI.md) -> docs/XAUUSD_PREDICT_AI_PROGETTO.pdf."""
from __future__ import annotations

import sys
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vps_kit"))
from report_pdf import _fonts  # noqa: E402

BLU, NEON, GRIGIO = colors.HexColor("#0b1f4a"), colors.HexColor("#1e88ff"), colors.HexColor("#5b6b7f")

SEZIONI = [
    ("1. Come ci siamo arrivati", [
        "Abbiamo analizzato tutto il materiale pubblico di ICT RAPTOR AI: 77 video YouTube, il sito e 22 post "
        "Instagram. Il loro bot l'abbiamo ricostruito e provato sull'oro su 9 anni mai visti dal modello.",
        "Risultato: nel 2026 i loro numeri sono credibili (+46/+77% contro il loro +101%). Ma negli 8 anni prima la "
        "stessa prova va a zero o in perdita, con discese fino al 60%. Professionale, ma la prova che funziona nel "
        "tempo è marketing. In rete non c'è nessun conto verificato.",
        "Dal loro sistema abbiamo preso solo quello che migliora i numeri: lasciar correre i trade (4R, fino a 3 "
        "giorni) e il giornale dei perché. I parziali e la soglia viva sui nostri dati peggiorano il risultato.",
        "Abbiamo visto anche un 'AI Gold Command Center' con Gemini: l'impostazione ti è piaciuta, ma il giudizio "
        "era BUY 51 / SELL 52, cioè testa o croce. Da qui l'idea: un trader AI vero, molto più evoluto.",
    ]),
    ("2. Cos'è XAUUSD PREDICT AI", [
        "Un trader AI che lavora giorno e notte solo sull'oro. Studia il grafico, legge notizie e calendario, "
        "decide, entra a mercato, gestisce il trade, esce e impara dai propri errori. Nessuna strategia "
        "preimpostata decide al posto suo: restano soltanto i tuoi limiti di sicurezza.",
    ]),
    ("3. Quando pensa", [
        "Ragiona a ogni chiusura M15, ma studia tutti i timeframe: M1, M5, M15, M30, H1, H4, D1 (più massimi e minimi della settimana).",
        "Si sveglia subito quando esce una notizia, quando l'oro fa uno scatto anomalo, quando rompe un livello "
        "chiave (massimo o minimo di Asia, Londra, NY, di ieri, della settimana) o quando arriva una notizia urgente.",
        "Con un trade aperto controlla ogni 5 minuti.",
    ]),
    ("4. Cosa vede (il fascicolo)", [
        "Grafico su 7 timeframe: struttura, BOS e CHoCH, Order Block, FVG, liquidità, massimi e minimi di "
        "giorno e settimana, sessioni con ora legale, volatilità e forza del trend.",
        "La foto del grafico: gli 'occhi'. Il modello vede il grafico come lo vedi tu.",
        "Calendario completo di tutte le valute (USD, EUR, GBP, JPY, CNY, CHF, CAD, AUD), banche centrali e "
        "discorsi, con previsto, precedente, uscito e conto alla rovescia.",
        "Notizie delle ultime ore da fonti affidabili, ripulite contro i tentativi di manipolare l'AI.",
        "Altri mercati: dollaro, EURUSD, USDJPY, rendimenti USA, argento, petrolio, S&P500, VIX, Bitcoin.",
        "Posizionamento: COT dei grandi fondi, sentiment dei trader privati (da leggere al contrario), flussi "
        "dell'ETF GLD, acquisti di oro delle banche centrali.",
        "Memoria storica: i casi più simili dal 2008 con il loro esito.",
        "Le sue lezioni e il suo pagellino.",
    ]),
    ("5. Come decide: la squadra", [
        "L'analista tecnico legge il grafico. Il macro legge calendario, notizie e altri mercati. Il risk "
        "manager legge conto, rischio e lezioni. Il capo li ascolta e decide BUY, SELL o ATTENDI.",
        "Ogni decisione ha stop, obiettivo, motivo e 'cosa mi farebbe cambiare idea'.",
        "L'avvocato del diavolo, un'altra AI di un fornitore diverso, cerca i motivi per non entrare. Dà un "
        "parere, non un veto: decide il capo.",
        "Prima di ogni entrata, controllo delle altre coppie in tempo reale da MT5: dollaro, EURUSD, GBPUSD, "
        "USDJPY, USDCHF, AUDUSD, USDCNH, oro in euro e yen, argento, rendimenti USA, borse, VIX, petrolio, BTC. "
        "Più le notizie degli ultimi 30 minuti e il prossimo evento di qualsiasi valuta. Esito: conferma, neutro "
        "o contro. Se è contro, l'AI deve spiegare perché entra lo stesso.",
        "Entrata sempre a mercato: niente pendenti, niente limiti.",
    ]),
    ("6. Eventi grossi (NFP, CPI, FOMC, banche centrali)", [
        "Prima del dato scrive il suo scenario: che numero si aspetta e perché, sulla base degli indizi della "
        "settimana (ADP, sussidi, ISM, Fed), com'è andato l'oro le volte simili, BUY o SELL.",
        "Decide se entrare prima (al massimo fino a 15 minuti prima), dopo il dato, o stare fuori. Durante "
        "l'uscita del dato una posizione aperta deve essere già a pareggio, oppure va ridotta o chiusa.",
        "Dopo l'evento controlla se aveva ragione: anche le previsioni finiscono nel pagellino.",
    ]),
    ("7. Gestione del trade", [
        "Ogni 5 minuti sceglie: tenere, parziale, pareggio, trailing (sceglie lui il metodo) o chiusura, "
        "sempre con il motivo scritto.",
        "Ogni trade viene gestito per finta anche in altri due modi (la nostra gestione 4R/72h e solo stop e "
        "obiettivo), per vedere se l'AI gestisce davvero meglio.",
    ]),
    ("8. Diventa più intelligente col tempo", [
        "Lezioni: dopo ogni trade scrive cosa ha sbagliato o azzeccato. Prima di ogni decisione rilegge il "
        "riassunto, diviso per tipo di mercato (trend, laterale, impazzito).",
        "Fiducia tarata: il pagellino gli mostra quanto vince davvero quando dice '8 su 10'.",
        "Occasioni perse: anche le entrate scartate vengono seguite per finta. Se erano buone, impara che è "
        "troppo prudente. Così non diventa un bot che entra una volta l'anno (guida: circa 1-3 entrate al giorno).",
    ]),
    ("8b. Da trader vero (proposte mie)", [
        "Racconto continuo dell'oro: sa sempre cosa sta succedendo e perché, e lo aggiorna invece di ripartire da zero.",
        "Piano di giornata prima di Londra e di New York: livelli, eventi, scenari 'se succede questo, faccio quello'.",
        "Statistiche vere dai nostri dati 2008-2026: reazione dell'oro a ogni NFP, CPI e FOMC, e comportamento "
        "tipico per orario (apertura di Londra e NY, ore morte).",
        "Anti-allucinazione: ogni numero che l'AI cita viene controllato. Se sbaglia i fatti, la decisione è scartata.",
        "L'AI conosce saldo, lotto e valore di ogni dollaro di movimento: sa quanto costa ogni stop.",
        "Al massimo 1 rientro dopo uno stop, e solo se spiega cosa è cambiato. Notte e weekend vanno motivati.",
        "Una lezione diventa regola solo dopo almeno 10 casi. Ogni versione del bot ha un numero, e il pagellino "
        "le confronta. Tasto STOP sul pannello. Una posizione alla volta all'inizio.",
    ]),
    ("8c. Ultimi tocchi da trader", [
        "Momento giusto: decisa la direzione, aspetta la conferma su M1 o M5 ed entra a mercato in quell'istante "
        "(niente pendenti). Se dopo 60 minuti la conferma non arriva, l'idea si annulla.",
        "Stop oltre la liquidità, con un margine legato alla volatilità, mai sul livello ovvio dove lo cacciano.",
        "Prova di coerenza: la decisione si chiede 2 volte, a 2 modelli. Se non concordano, la fiducia scende. "
        "Entra con fiducia almeno 6 su 10.",
        "Trade fermo da 4 ore: lo rivaluta (tenere, ridurre o chiudere) e spiega perché.",
        "Garanzie perché entri: niente veti dell'avvocato del diavolo, soglia di fiducia 6 su 10, nessun "
        "blocco di rischio od orario, occasioni perse misurate, guida di 1-3 entrate al giorno.",
    ]),
    ("8d. Riunione del venerdì e lotto", [
        "Ogni venerdì sera l'AI rilegge tutti i trade della settimana e le occasioni perse, e riscrive il suo "
        "manuale personale sull'oro: cosa funziona, cosa no, errori da non ripetere. È il suo riaddestramento, "
        "perché i modelli gratuiti non si possono riaddestrare davvero.",
        "Con 0,10 lotti l'AI può fare parziali a passi di 0,01. Con 0,01 lotti i parziali non esistono.",
    ]),
    ("9. Decisione tua: protezioni tolte, lotto tuo, H24", [
        "Il lotto lo decidi solo tu (per esempio 0,50 su 1.000 euro): il bot non lo cambia e non lo blocca.",
        "Tolti come hai chiesto (restano come opzioni spente, che puoi riaccendere tu): rischio massimo per "
        "operazione, perdita massima giornaliera, pausa dopo 3 perdite, blocco notizie. Sulle notizie decide l'AI.",
        "H24: nessun orario vietato.",
        "Restano: solo oro e solo a mercato; stop sempre presso il broker (se il PC si spegne non resti "
        "scoperto) e solo da avvicinare; niente martingala, grid, coperture o mediazioni; 1 posizione alla "
        "volta; tasto STOP sul pannello.",
        "Da sapere: a 0,50 lotti ogni dollaro di movimento dell'oro vale 50 $, e uno stop di 20 $ vale circa "
        "tutto il conto da 1.000 euro. L'AI conosce saldo e lotto e ne tiene conto quando mette lo stop. "
        "Prima si prova in demo.",
    ]),
    ("10. Tutto gratis senza blocchi", [
        "Più AI gratuite in fila: Groq (più modelli), Gemini (anche per la foto del grafico), OpenRouter, "
        "Cerebras. Se una non risponde o finisce le richieste, passa da sola alla successiva.",
        "Contatore delle richieste: vicino ai limiti entra in modalità compatta (una chiamata sola invece della "
        "squadra completa, risveglio solo sugli eventi) invece di fermarsi.",
        "Calendario, notizie e mercati si scaricano ogni 5-15 minuti e si riusano. Riserva facoltativa: un "
        "modello locale gratuito sul tuo PC.",
        "Se tutto tace: nessuna nuova entrata. Il trade aperto resta protetto da stop e obiettivo, che sono già "
        "presso il broker.",
        "ChatGPT Go e l'abbonamento Claude non servono: le API si pagano a parte.",
    ]),
    ("11. Il pannello e cosa fa sul grafico", [
        "Stile robot futuristico blu neon con personaggio nostro. Mostra: decisione in grande, motivo in "
        "italiano, scenario del prossimo evento con conto alla rovescia, stato delle AI, pagellino, ultime "
        "lezioni, livelli disegnati e frecce di entrata e uscita.",
        "All'avvio: controlli (Vantage, dati, AI, calendario) verdi o rossi, scritta OSSERVAZIONE, prima "
        "analisi completa, poi le decisioni. 'Rivedi la giornata' ripercorre ogni decisione sul grafico. "
        "La sera scrive il diario, a fine settimana il report.",
    ]),
    ("12. Sul tuo PC acceso H24", [
        "MT5 e il bot ripartono da soli dopo un riavvio. Se cadono internet o il bot, non apre niente di "
        "nuovo. Istruzioni per togliere lo standby e spostare gli aggiornamenti di Windows a mercato chiuso.",
    ]),
    ("13. Le fasi", [
        "A: fascicolo, calendario di tutte le valute, notizie, mercati, casi simili.",
        "B: squadra AI con le AI gratuite in fila e la modalità anti-blocco.",
        "C: gestione del trade e pagellino.",
        "D: lezioni, fiducia tarata, occasioni perse.",
        "E: pannello nel grafico MT5 e pacchetto per il tuo PC, in OSSERVAZIONE.",
        "F: dopo 1-2 mesi di pagellino decidi tu se passare alla demo con ordini.",
        "Ogni fase ha i suoi test e passa alla successiva solo con la tua approvazione.",
    ]),
    ("14. Detto onestamente", [
        "Un'AI non si può provare sul passato: ha già visto i prezzi storici, quindi un backtest sarebbe "
        "falsamente bello. L'unica prova vera è il pagellino in tempo reale. Nessuno sa ancora se un trader AI "
        "così fa soldi sull'oro. Lo scopriamo senza rischiare un euro, e se funziona hai una cosa che davvero "
        "non ha nessuno.",
    ]),
]


def build(out: Path) -> Path:
    F, FB = _fonts()
    st = {
        "t": ParagraphStyle("t", fontName=FB, fontSize=26, leading=30, alignment=TA_CENTER, textColor=colors.white),
        "st": ParagraphStyle("st", fontName=F, fontSize=11, leading=15, alignment=TA_CENTER,
                             textColor=colors.HexColor("#cfe3ff")),
        "h": ParagraphStyle("h", fontName=FB, fontSize=13, leading=16, textColor=BLU, spaceBefore=9, spaceAfter=4),
        "b": ParagraphStyle("b", fontName=F, fontSize=9.6, leading=13, leftIndent=8, bulletIndent=0, spaceAfter=3),
        "f": ParagraphStyle("f", fontName=F, fontSize=7.5, leading=9, textColor=GRIGIO, alignment=TA_CENTER),
    }
    cover = Table([[Paragraph("XAUUSD PREDICT AI", st["t"])],
                   [Paragraph("Il trader AI H24 sull'oro: come l'abbiamo progettato", st["st"])],
                   [Paragraph("VERSIONE DEFINITIVA v1 · 06/12/2026 · solo XAUUSD · fase OSSERVAZIONE, nessun ordine", st["st"])]],
                  colWidths=[170 * mm])
    cover.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), BLU), ("LINEBELOW", (0, -1), (-1, -1), 3, NEON),
                               ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
    flow = [cover, Spacer(1, 8)]
    for title, items in SEZIONI:
        flow.append(KeepTogether([Paragraph(escape(title), st["h"])] +
                                 [Paragraph(escape(t), st["b"], bulletText="•") for t in items]))

    def footer(c, d):
        c.saveState()
        c.setFont(F, 7.5)
        c.setFillColor(GRIGIO)
        c.drawCentredString(A4[0] / 2, 10 * mm, f"XAUUSD PREDICT AI · progetto · pagina {d.page}")
        c.restoreState()

    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=16 * mm,
                            bottomMargin=18 * mm, title="XAUUSD PREDICT AI – progetto")
    doc.build(flow, onFirstPage=footer, onLaterPages=footer)
    return out


if __name__ == "__main__":
    print(build(ROOT / "docs" / "XAUUSD_PREDICT_AI_PROGETTO.pdf"))
