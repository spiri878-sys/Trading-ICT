"""PDF "come opera" di XAUUSD PREDICT AI: avvio, chiavi, giornata del bot, pannello, apprendimento, regole, limiti.
Uso: python scripts/predict_ai_manuale_pdf.py <uscita.pdf> [immagine_pannello.png]"""
from __future__ import annotations

import sys
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vps_kit"))
from report_pdf import _fonts  # noqa: E402

BLU, NEON, GRIGIO = colors.HexColor("#0b1f4a"), colors.HexColor("#1e88ff"), colors.HexColor("#5b6b7f")

SEZIONI = [
    ("1. Cos'e' in una frase", [
        "Un trader AI che lavora H24 sull'oro: guarda i 7 timeframe, la liquidita', le notizie, il calendario di tutte "
        "le valute, le altre coppie e il proprio passato, decide se comprare, vendere o aspettare, entra solo a mercato, "
        "gestisce il trade da solo e impara dai propri errori. Usa solo AI gratuite.",
        "Funziona con qualsiasi broker (Vantage, Axi...) e qualsiasi conto (demo o reale): lavora sul conto aperto in "
        "MetaTrader 5. Lotto e modalita' li scegli tu.",
    ]),
    ("2. Come si avvia (una volta sola)", [
        "Estrai lo zip in una cartella qualsiasi. Apri MetaTrader 5 e fai il login al conto DEMO.",
        "Doppio clic su AVVIA_PREDICT_AI.bat: la prima volta installa Python e i pacchetti (qualche minuto), copia e "
        "compila l'EA, copia tutto dentro MetaTrader. Le chiavi AI sono gia' nel file CHIAVI.txt.",
        "In MT5: Navigatore > Expert Advisors > tasto destro > Aggiorna. Trascina XAUUSD_PREDICT_AI sul grafico "
        "dell'oro (qualsiasi timeframe).",
        "Nella finestra dell'EA: scheda Dipendenze > spunta 'Consenti importazione DLL' (serve all'avvio automatico). "
        "Scheda Input: Lotto (tuo), Modalita' OSSERVAZIONE (trade virtuali) o TRADING (ordini veri). OK.",
        "Dalla volta dopo basta caricare l'EA sul grafico: avvia lui il cervello AI (finestra ridotta a icona) e lo "
        "riavvia se si ferma. Ne gira sempre uno solo.",
        "Per la modalita' TRADING: pulsante Algo Trading verde in MT5 e, in Strumenti > Opzioni > Expert Advisors, "
        "'Consenti trading algoritmico'.",
        "PC sempre acceso: Impostazioni > Sistema > Alimentazione > Sospensione = Mai. Lo stop di ogni trade e' sul "
        "server del broker: resta anche se il PC si spegne.",
    ]),
    ("3. Le AI gratuite (le chiavi)", [
        "A cosa servono: le notizie, il calendario, i prezzi e le altre coppie il bot li raccoglie da solo, gratis. "
        "L'AI e' il cervello: legge tutto il fascicolo come un trader e decide BUY/SELL/ATTENDI col perche', gestisce "
        "il trade, prevede i dati, scrive le lezioni e il manuale.",
        "Ordine: Groq (decide, veloce) > Mistral > Cerebras > SambaNova > NVIDIA > Gemini > GitHub > OpenRouter > "
        "Pollinations (SENZA chiave, gia' inclusa: ultima riserva, piu' lenta) > Ollama sul PC. L'avvocato del diavolo e' sempre un'AI diversa da quella che ha deciso.",
        "Se un'AI e' lenta, intasata o ha finito le richieste del giorno, il bot passa alla successiva in pochi "
        "secondi e la rimette in pausa per qualche minuto. Se nessuna risponde non apre niente e riprova dopo.",
        "Chiavi gia' dentro: Groq e Gemini (funzionano), Mistral (attiva il piano gratuito Experiment). Scorte "
        "consigliate, tutte gratis: SambaNova, NVIDIA, OpenRouter, Cerebras (scegli 'Limited Credits'), GitHub Models. "
        "Sono facoltative: anche senza nessuna chiave il bot funziona con Pollinations. Come crearle: guida "
        "LEGGIMI_PREDICT_AI.md. Si aggiungono nel file CHIAVI.txt.",
        "Secondo parere: se l'avvocato del diavolo e' contrario la fiducia scende di 2; il bot entra con fiducia "
        "finale 6 o piu'. Se l'AI sbaglia il lato dello stop, il bot le chiede subito di correggere.",
        "Gestione: lo stop si sposta (pareggio o trailing) solo quando il trade guadagna almeno 1R; prima resta "
        "quello iniziale, cosi' il trade non viene strozzato dopo pochi minuti.",
        "Funziona H24 con tutte le sessioni (Asia, Londra, New York): a ogni candela M15 chiusa decide. Se l'orologio "
        "del PC e' sfasato di qualche minuto, capisce comunque che il mercato e' aperto dai prezzi che si muovono.",
    ]),
    ("4. Cosa fa durante la giornata", [
        "Si sveglia: a ogni chiusura M15, alla rottura del massimo/minimo di ieri, su uno scatto M1, 15-25 minuti "
        "prima e 1-4 minuti dopo un dato rosso. Con poche richieste AI rimaste, solo una volta l'ora.",
        "Prepara il fascicolo: 7 timeframe (trend, RSI, ADX, BOS/CHoCH, FVG, order block), liquidita' (buy-side "
        "sopra, sell-side sotto, equal highs/lows, ultimo sweep / stop hunt), fase del mercato (trend, laterale, "
        "accumulazione, distribuzione, volatilita'), pressione compratori/venditori (stima da volume tick), sessione, "
        "calendario di tutte le valute, notizie, altre coppie (dollaro, EURUSD, yen, argento, rendimenti, borse), "
        "COT, casi simili del passato, memoria di mercato, le proprie statistiche e lezioni.",
        "Sala di analisti: tecnico, istituzionale (liquidita'), macro, statistico votano; il capo decide e sceglie la "
        "strategia adatta alla fase. Poi un'altra AI fa l'avvocato del diavolo: se non e' d'accordo la fiducia "
        "scende a 5 e non entra.",
        "Entra solo con fiducia almeno 6/10, sempre a mercato (mai pendenti), con lo stop inviato insieme "
        "all'ordine. Se vuole conferma, aspetta fino a 60 minuti una conferma su M1/M5 e poi entra a mercato.",
        "Controlli anti-errore: il prezzo citato dall'AI deve essere quello vero (anti-allucinazione), lo stop dal "
        "lato giusto e plausibile, niente vendetta dopo una perdita (massimo un rientro nello stesso verso in 4 ore).",
        "Gestisce il trade ogni 5 minuti o quando il prezzo si muove: tiene, chiude una parte, porta a pareggio, "
        "fa trailing, chiude. Lo stop puo' solo avvicinarsi. Prima di un dato rosso puo' mettere a pareggio. Se il "
        "trade e' fermo da 4 ore lo rivaluta.",
        "Notizie importanti (NFP, CPI, FOMC...): prima del dato scrive lo scenario (sopra/sotto le attese, dove va "
        "l'oro, con che probabilita') e decide se entrare PRIMA, DOPO o stare FUORI. Un'ora dopo controlla se aveva "
        "ragione.",
        "Piano della sessione all'apertura di Londra e di New York: livelli chiave e scenari 'se succede X cerco Y'.",
    ]),
    ("5. Come impara (senza toccare lotto e rischio)", [
        "Ogni BUY/SELL e ogni idea scartata vengono salvati con le condizioni del momento (sessione, fase, sweep, "
        "Londra che rompe l'Asia, dollaro e rendimenti, dato rosso vicino). Le idee scartate vengono seguite per "
        "finta: cosi' impara anche se e' troppo prudente.",
        "Dopo ogni trade fa l'autopsia: perche' e' entrato, quali condizioni c'erano, se la previsione era giusta, "
        "bravura o fortuna, quale regola migliorare. La lezione entra nel fascicolo delle decisioni dopo.",
        "Statistiche per condizione: in quali situazioni vince e in quali perde (conta solo con almeno 5 casi); le "
        "peggiori sono gli errori ricorrenti da evitare.",
        "Memoria di mercato (sullo storico del tuo broker, ricalcolata ogni giorno): cosa fa l'oro quando Londra rompe "
        "il massimo/minimo asiatico, quando New York apre molto volatile, dopo uno sweep, con dollaro su e rendimenti "
        "giu' (se il broker ha questi dati), reazioni ai dati macro.",
        "Venerdi' sera: riunione settimanale, riscrive il proprio manuale (una lezione diventa regola solo con 10 "
        "casi). Ogni manuale e' una versione: se la nuova va peggio della precedente su abbastanza trade, torna da "
        "solo alla versione stabile.",
        "Le regole fisse sono nel codice e l'AI non le puo' cambiare: lotto deciso da te, stop obbligatorio, una "
        "posizione alla volta, solo a mercato, niente martingala/grid/hedging/mediazioni.",
    ]),
    ("6. Il pannello sul grafico", [
        "Riquadro principale: modalita', lotto, conto demo/reale, AI collegata, sessione, spread, prossimo dato rosso; "
        "la decisione grande (BUY verde / SELL rosso / ATTENDI giallo) con fiducia, stop e obiettivo; voti dei 4 "
        "analisti e fase; perche'; avvocato del diavolo; cosa sta succedendo all'oro; posizione e gestione; "
        "pagellino; ultima lezione; stato delle AI.",
        "RADAR DELL'ORO: 7 timeframe colorati, previsione sul prossimo dato, calendario di tutte le valute, notizie, "
        "altri mercati, piano della sessione, COT, memoria e auto-apprendimento, ultime decisioni con esito, "
        "risultati di oggi e della settimana, conto.",
        "Sul grafico: linee di entrata, stop, obiettivo; frecce delle decisioni; zone (massimo/minimo di ieri, range "
        "Asia, FVG e order block); linee gialle verticali sui dati rossi in arrivo. Robot animato: blu pensa, verde "
        "BUY, rosso SELL.",
        "Bottone STOP entrate: nessuna nuova entrata (il trade aperto continua a essere gestito). RIPRENDI per ripartire.",
    ]),
    ("7. Detto onestamente", [
        "Verificato qui: 417 test automatici, ciclo completo con le AI vere e le tue chiavi (decisione, avvocato del "
        "diavolo, gestione, chiusura, lezione), notizie, calendario, COT, memoria di mercato.",
        "Non verificabile qui: MetaTrader 5 vero su Windows. La compilazione dell'EA e l'avvio automatico si vedono al "
        "primo avvio: se compare un errore, una foto basta per correggerlo.",
        "Un'AI non si puo' provare sul passato (ha gia' visto i prezzi): la prova vera sono le settimane in "
        "OSSERVAZIONE e il pagellino. Nessuno puo' garantire che guadagni: per questo prima la demo.",
        "Le AI gratuite a volte sono intasate: un ciclo puo' durare da pochi secondi a 1-2 minuti. Order flow reale e "
        "sentiment retail non esistono gratis: il bot usa stime e lo dichiara.",
    ]),
    ("8. Se qualcosa non va", [
        "'AI NON collegata': la finestra nera e' chiusa o bloccata. Con la spunta DLL l'EA la riavvia da solo, "
        "altrimenti doppio clic su AVVIA_PREDICT_AI.bat.",
        "'Nessuna AI disponibile': tutte le AI hanno finito le richieste o sono intasate: riprova da solo.",
        "File utili (MT5: File > Apri cartella dati > MQL5 > Files > PREDICT_AI): decisioni.csv, trade.csv, "
        "lezioni.jsonl, manuale.json, stato.txt. Per un problema mandami la foto della finestra nera e del pannello.",
    ]),
]


def build(out: Path, image: Path | None = None) -> Path:
    F, FB = _fonts()
    st = {
        "t": ParagraphStyle("t", fontName=FB, fontSize=26, leading=30, alignment=TA_CENTER, textColor=colors.white),
        "st": ParagraphStyle("st", fontName=F, fontSize=11, leading=15, alignment=TA_CENTER,
                             textColor=colors.HexColor("#cfe3ff")),
        "h": ParagraphStyle("h", fontName=FB, fontSize=13, leading=16, textColor=BLU, spaceBefore=9, spaceAfter=4),
        "b": ParagraphStyle("b", fontName=F, fontSize=9.6, leading=13, leftIndent=8, bulletIndent=0, spaceAfter=3),
        "c": ParagraphStyle("c", fontName=F, fontSize=8, leading=10, textColor=GRIGIO, alignment=TA_CENTER),
    }
    cover = Table([[Paragraph("XAUUSD PREDICT AI", st["t"])],
                   [Paragraph("Come opera, come si avvia, come impara", st["st"])],
                   [Paragraph("06/12/2026 · qualsiasi broker · demo o reale · AI gratuite", st["st"])]],
                  colWidths=[170 * mm])
    cover.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), BLU), ("LINEBELOW", (0, -1), (-1, -1), 3, NEON),
                               ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
    flow = [cover, Spacer(1, 8)]
    for i, (title, items) in enumerate(SEZIONI):
        flow.append(KeepTogether([Paragraph(escape(title), st["h"])] +
                                 [Paragraph(escape(t), st["b"], bulletText="•") for t in items]))
        if title.startswith("6.") and image and Path(image).exists():
            w = 170 * mm
            from PIL import Image as PI  # noqa: PLC0415
            iw, ih = PI.open(image).size
            flow += [Spacer(1, 4), Image(str(image), width=w, height=w * ih / iw),
                     Paragraph("Esempio del pannello con dati inventati: sul tuo MT5 caratteri e misure possono "
                               "cambiare un po'.", st["c"])]

    def footer(c, d):
        c.saveState()
        c.setFont(F, 7.5)
        c.setFillColor(GRIGIO)
        c.drawCentredString(A4[0] / 2, 10 * mm, f"XAUUSD PREDICT AI · come opera · pagina {d.page}")
        c.restoreState()

    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=16 * mm,
                            bottomMargin=18 * mm, title="XAUUSD PREDICT AI - come opera")
    doc.build(flow, onFirstPage=footer, onLaterPages=footer)
    return out


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "XAUUSD_PREDICT_AI_COME_OPERA.pdf"
    print(build(out, Path(sys.argv[2]) if len(sys.argv) > 2 else None))
