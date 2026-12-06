# 09 – XAUUSD PREDICT AI: trader AI H24 sull'oro (progetto, 06/12/2026)

Richiesta dell'utente: un trader AI che studia il grafico giorno e notte e decide tutto da solo.
- Decide quando entrare, sempre **a mercato**: niente ordini pendenti, niente limiti.
- Gestisce il trade: tenere, parziale, pareggio, trailing, chiusura.
- Legge il calendario completo di tutte le valute, le notizie e gli altri mercati.
- Impara dai propri errori.
- Usa AI gratuite.
- Niente regole preimpostate che decidono al posto suo.

**Stato:** solo progetto. Fase OSSERVAZIONE: nessun ordine al broker finché il pagellino non convince l'utente e lui non approva esplicitamente.

## 1. Quando pensa

Il trader non guarda una sola candela. A ogni risveglio studia tutti i 7 timeframe richiesti dall'utente: M1, M5, M15, M30, H1, H4, D1. In più riceve, come solo contesto, massimo e minimo della settimana in corso e di quella precedente.

Si risveglia:

| Quando | Perché |
|---|---|
| a ogni chiusura M15 | ritmo di base. Ogni minuto sarebbero 1.440 richieste al giorno, oltre i limiti gratuiti, e decisioni sul rumore |
| subito, su **evento** | pubblicazione di una notizia del calendario, movimento M1 anomalo (oltre 2×ATR M1), rottura di un livello chiave (massimo o minimo di Asia, Londra, NY, ieri, settimana), spread anomalo, notizia urgente |
| ogni 5 minuti con un trade aperto | gestione più stretta |

## 2. Il fascicolo (cosa vede a ogni risveglio)

- **Prezzo**, su 7 timeframe:
  - struttura (HH/HL, BOS, CHoCH);
  - livelli ICT (OB, FVG, liquidità, PDH/PDL, PWH/PWL);
  - sessioni (Asia, Londra, NY) con ora legale;
  - ATR, ADX, distanza dalle medie.
- **Calendario completo, tutte le valute**:
  - USD, EUR, GBP, JPY, CNY, CHF, CAD, AUD;
  - banche centrali e discorsi;
  - impatto, previsto, precedente e uscito;
  - minuti mancanti al prossimo evento forte.
- **Notizie**: titoli delle ultime ore da fonti affidabili, ripuliti contro l'iniezione di comandi (`news.py`). Temi: Fed e banche centrali, geopolitica, Cina, dazi, acquisti di oro delle banche centrali.
- **Altri mercati**: DXY, EURUSD, USDJPY, rendimenti USA 10 anni e reali, argento, petrolio, S&P500, VIX, BTC. Per ciascuno, la variazione e se conferma o contraddice il movimento dell'oro.
- **Memoria storica**: i casi più simili dal 2008 con il loro esito (`memory.py`, `analogs.py`).
- **Le sue lezioni**: il riassunto aggiornato dei propri errori e successi (sezione 5).
- **Stato del conto**: posizione aperta, R corrente, perdita del giorno, spread, swap.

## 2b. Eventi grossi (NFP, CPI, FOMC...): previsione prima dell'evento

Prima di ogni evento rosso, sia la mattina sia 1-2 ore prima, l'AI scrive uno **scenario**:
- quale numero si aspetta rispetto al previsto, e perché;
- gli indizi della settimana: ADP, richieste di sussidio, ISM occupazione, sondaggi, dichiarazioni Fed;
- come si è mosso l'oro le volte simili;
- le reazioni probabili con le loro probabilità.

Gli scenari vengono registrati e valutati: il pagellino misura se le sue previsioni sugli eventi ci prendono.

**Entrare prima dell'evento:**
- È permesso **fino a 15 minuti prima**. La protezione già esistente vieta le entrate da 15 minuti prima a 5 minuti dopo, e resta: non si toglie senza la decisione esplicita dell'utente.
- Una posizione aperta prima dell'evento può restare aperta durante l'uscita del dato solo se lo stop è già a pareggio o oltre. Altrimenti, prima dell'evento, l'AI deve scegliere tra chiudere e ridurre.
- Rischio da sapere: all'uscita del dato lo spread si allarga e lo stop può essere eseguito a un prezzo peggiore.
- Prova storica dedicata, sui dati H1 2008-2026: deriva del prezzo prima degli NFP e reazione dopo.

## 3. Cosa risponde (JSON verificato)

- **Senza posizione:**
  - `BUY` / `SELL` / `ATTENDI`;
  - stop (obbligatorio) e obiettivo;
  - motivo;
  - prove a favore e contro;
  - "cosa mi farebbe cambiare idea";
  - fiducia.
- **Con posizione aperta:**
  - `TIENI` / `PARZIALE x%` / `PAREGGIO` / `TRAILING nuovo_stop` / `CHIUDI`;
  - motivo.

Una risposta che non è un JSON valido, oppure che viola i limiti della sezione 4, è scartata. Al suo posto vale `ATTENDI` o `TIENI`.

## 4. Limiti di ferro (nel codice, l'AI non li può toccare)

- solo XAUUSD, solo **ordini a mercato**;
- lotto fisso scelto dall'utente;
- stop obbligatorio, che si può **solo avvicinare**;
- niente martingala, grid, hedging, mediazioni o aggiunte;
- tetto di perdita giornaliera;
- niente entrate da 15 minuti prima a 5 minuti dopo una notizia rossa;
- spread massimo;
- se nessuna AI risponde: nessuna entrata, e la posizione resta con il suo stop e il suo obiettivo;
- protezioni esistenti di `XAI_Executor.mq5` invariate.

## 5. Impara dai propri errori

- **Dopo ogni trade chiuso** (vero o osservato), l'AI scrive una lezione: cosa ha visto, cosa è successo, errore o merito. La lezione è salvata con il contesto (sessione, regime, notizie).
- **Ogni giorno** un riassunto compatto delle lezioni, con le statistiche vere del pagellino per tipo di situazione, entra nel fascicolo.
- **Le lezioni non cambiano i limiti di ferro.** Una lezione che contraddice i numeri del pagellino viene marcata come tale.

## 6. Pagellino (il giudice)

- Ogni decisione è registrata con ora, prezzo, stop, obiettivo e motivo.
- L'esito si calcola sui prezzi veri, con spread e swap.
- Ogni trade viene gestito in parallelo in 3 modi:
  - AI;
  - gestione fissa 4R/72h;
  - solo stop e obiettivo.
- Confronto con l'entrata a caso.
- Numeri riportati: R medio, profit factor, discesa massima, operazioni al giorno, anni-equivalenti.
- Pannello nel grafico MT5 e file `research/TRADER_AI_PAGELLA.md`.

## 7. AI gratuite in fila

1. Groq (es. gpt-oss-120b): circa 1.000 richieste al giorno per modello sul piano gratuito.
2. Gemini.
3. OpenRouter (modelli :free).
4. Cerebras.

Rotazione automatica quando un servizio non risponde o ha finito le richieste. Ogni chiave sta nella variabile d'ambiente del PC dell'utente: **mai** nel repository né nei log. Uso stimato: 150-300 richieste al giorno.

## 8. Fasi (ognuna con test, poi approvazione dell'utente)

| Fase | Cosa |
|---|---|
| A | fascicolo completo + calendario di tutte le valute + altri mercati, con test |
| B | trader AI (prompt, JSON, limiti di ferro, AI in fila), con risposte registrate nei test |
| C | gestione del trade + pagellino a 3 gestioni |
| D | lezioni dai propri errori |
| E | pannello nel grafico MT5 + pacchetto per il PC dell'utente, in OSSERVAZIONE |
| F | dopo 1-2 mesi di pagellino: decisione dell'utente su demo con ordini |

Limite onesto: un'AI non si può provare sul passato, perché ha visto i prezzi storici durante l'addestramento. Il pagellino in tempo reale è l'unica prova valida.

## 9. Aggiunte scelte dall'utente (06/12/2026)

- **Avvocato del diavolo.** Una seconda AI gratuita, di un fornitore diverso, cerca i motivi per NON entrare. Si entra solo se la prima risponde in modo convincente.
- **Diario serale e report settimanale** scritti dall'AI: cosa ha fatto, perché, cosa ha imparato.
- **Posizionamento degli altri:**
  - COT, cioè i grandi fondi;
  - sentiment dei trader privati, da leggere al contrario;
  - flussi dell'ETF GLD;
  - acquisti delle banche centrali.
- **Pausa dopo una serie storta.** Dopo 3 perdite di fila o il tetto di perdita giornaliera, stop fino al giorno dopo. Il lotto non cambia.
- **Rivedi la giornata.** Ogni decisione resta sul grafico con freccia e motivo, rivedibile dal pannello.
- **Pannello** in stile robot futuristico blu neon, con personaggio e nome **nostri**: niente marchi o personaggi di altri.

## 10. Gira H24 sul PC dell'utente (niente VPS)

- **Stop sempre presso il broker.** Lo stop è inviato insieme all'ordine: se il PC si spegne, la posizione resta protetta.
- **Avvio automatico** di MT5 e del servizio all'accensione e dopo un riavvio.
- **Controllo di vita.** Se il servizio o il collegamento cadono: nessuna nuova entrata, avviso.
- Istruzioni per togliere sospensione e ibernazione e per spostare i riavvii di Windows Update fuori dagli orari di mercato.

## 11. Nome e intelligenza in più (06/12/2026)

- **Nome:** XAUUSD PREDICT AI.
- **Scartati dall'utente:** giorni da non toccare e controllo del broker. Il filtro notizie già esistente resta.
- **Proposti per renderlo più intelligente** (da confermare):
  - **squadra di specialisti**: tecnico, macro e notizie, rischio, poi un capo che decide;
  - **occhi**: immagine del grafico a un modello che legge le immagini (Gemini);
  - **fiducia tarata**: il pagellino gli mostra quanto vince davvero a ogni livello di fiducia dichiarato;
  - **regime**: trend, range o volatile, con lezioni separate per ciascuno.
- **Approvati dall'utente:** squadra di specialisti, occhi, fiducia tarata, regime. Telegram: NO.

## 12. Contro la paralisi (deve entrare, non una volta l'anno)

- **L'avvocato del diavolo dà un parere, non un veto.** Decide il capo. Bloccano da soli solo i limiti di ferro e la finestra notizie (15 minuti prima / 5 minuti dopo).
- **Occasioni perse.** Anche ogni ATTENDI e ogni segnale scartato viene seguito per finta. Il pagellino mostra quanto avrebbero reso, e il bot impara sia quando è troppo prudente sia quando è troppo aggressivo.
- **Frequenza guida:** circa 1-3 entrate al giorno. Il pagellino la misura. Se per 3 giorni di mercato non entra mai e le occasioni perse sono positive, il riassunto delle lezioni glielo dice.

## 13. Tutto gratis senza blocchi

- **Più fornitori e più modelli in fila:** Groq (diversi modelli, ognuno con il suo limite giornaliero), Gemini, OpenRouter (:free), Cerebras. Passa da sola al successivo quando uno non risponde (timeout 20 s, nuovo tentativo con attesa crescente) o quando ha finito le richieste.
- **Contatore delle richieste** per fornitore e modello, azzerato all'orario di ciascuno:
  - vicino al limite passa al successivo;
  - se tutti sono bassi entra in **modalità compatta**: una sola chiamata con tutti i ruoli invece di 5, e risveglio solo sugli eventi.
- **Niente richieste inutili.** Calendario, notizie e altri mercati si scaricano una volta ogni 5-15 minuti e si riusano. La foto del grafico parte solo nei momenti di decisione.
- **Ultima riserva (facoltativa):** un modello locale gratuito sul PC (Ollama). Senza limiti, ma meno intelligente e solo se il PC regge.
- **Se tutto tace:** nessuna nuova entrata. La posizione aperta resta con stop e obiettivo già presso il broker. Il pannello lo mostra in rosso.
- Stima con la squadra completa: circa 500-700 richieste al giorno, divise su più fornitori. Va misurata nella prima settimana.

## 14. Controllo prima di ogni entrata: altre coppie e notizie

Prima di ogni BUY o SELL, il bot fa un controllo dedicato. I dati sono presi in tempo reale dai simboli del broker in MT5, con i nomi Vantage (per esempio con il suffisso "+").

- **Dollaro e valute legate all'oro:** DXY (o il paniere ricostruito), EURUSD, GBPUSD, USDJPY, USDCHF, AUDUSD, USDCNH. Su M5, M15 e H1 si guarda se confermano o contraddicono l'entrata. Per esempio, un BUY sull'oro con il dollaro che sale forte è contro corrente.
- **Oro in altre valute:** XAUEUR, XAUJPY, XAUAUD, se il broker li ha. Servono a distinguere un movimento dell'oro da un semplice movimento del dollaro.
- **Mercati fratelli:**
  - argento (XAGUSD) e rapporto oro/argento;
  - rendimenti USA (US10Y), anche dai future se presenti;
  - S&P500 e Nasdaq;
  - VIX;
  - petrolio;
  - BTC.
- **Notizie degli ultimi 30 minuti** e prossimo evento del calendario di **qualsiasi valuta**. Una notizia improvvisa contraria va citata nella decisione.
- **Esito del controllo nel JSON:** `conferma` / `neutro` / `contro`, con l'elenco di chi conferma e chi contraddice. L'AI deve spiegare perché entra se il controllo dice `contro`. Il pagellino misura il risultato per ciascun esito del controllo.

## 15. Aggiunte proposte da me (06/12/2026), dopo la giusta osservazione dell'utente

1. **Racconto continuo dell'oro.** Un testo breve sempre aggiornato: cosa sta succedendo all'oro, perché si è mosso oggi e questa settimana, chi lo muove, in che regime è. Il bot lo rilegge e lo corregge a ogni risveglio, invece di ripartire da zero ogni 15 minuti.
2. **Piano di giornata, come un trader vero:**
   - prima di Londra e prima di New York: livelli chiave, eventi, scenari ("se rompe 3.820 con il dollaro debole cerco BUY fino a..., se perde 3.760...");
   - entrare fuori piano va spiegato.
3. **Notizie importanti** (già in 2b): previsione prima del dato, poi entrata prima (fino a 15 minuti prima), dopo il dato, oppure stare fuori.
4. **Statistiche vere sugli eventi.** Dai nostri dati 2008-2026 calcolo come ha reagito l'oro a ogni NFP, CPI e FOMC: direzione, ampiezza, se il primo scatto tiene o si gira. Con lo storico gratuito di previsto e uscito, se si trova, anche la reazione per sorpresa. Il bot riceve questi numeri veri, non ricordi vaghi.
5. **Statistiche dell'orario.** Come si muove di solito l'oro all'apertura di Londra, all'apertura di NY e nelle ore morte (falsi movimenti, inversioni), calcolato sui nostri dati.
6. **Rischio coerente con il lotto fisso.** Se lo stop richiesto dall'AI, con il lotto scelto dall'utente, supera il rischio massimo per operazione (InpMaxRiskPerTradePct), il bot NON entra e annota il motivo. Il lotto non si cambia mai.
7. **Anti-allucinazione.** Ogni numero che l'AI cita (prezzi, livelli, eventi) viene controllato sui dati veri. Se sbaglia i fatti, la decisione è scartata e si annota.
8. **Rientri senza vendetta.** Dopo uno stop può rientrare sulla stessa idea al massimo 1 volta, e solo se spiega cosa è cambiato.
9. **Notte e weekend.** La decisione di tenere aperto di notte (swap) o nel weekend (gap del lunedì) fa parte della gestione AI e va motivata.
10. **Lezioni con il buon senso.** Una lezione diventa regola solo dopo almeno 10 casi simili. Con meno casi resta un'ipotesi, così il bot non si costruisce superstizioni.
11. **Versioni.** Ogni cambio di prompt, modello o fascicolo ha un numero di versione. Il pagellino confronta le versioni, così si sa se una modifica ha migliorato o peggiorato.
12. **Tasto STOP sul pannello** (senza Telegram): ferma subito le nuove entrate. Le posizioni aperte restano con il loro stop.
13. **Massimo 1 posizione aperta alla volta** all'inizio. Più posizioni solo se il pagellino lo giustifica e l'utente approva.

## 16. Ultimi accorgimenti e VERSIONE DEFINITIVA v1 (06/12/2026)

1. **Il momento giusto, sempre a mercato.** Quando il capo decide la direzione, il bot aspetta la conferma su M1 o M5 (rottura di una piccola struttura o candela di rifiuto) ed entra **a mercato** in quell'istante. Non usa ordini pendenti. Se la conferma non arriva entro 60 minuti, l'idea si annulla e finisce tra le occasioni perse.
2. **Stop dove non lo cacciano.** Lo stop va oltre la liquidità vicina, con un margine legato all'ATR, mai esattamente sul livello ovvio dove stanno tutti.
3. **Prova di coerenza.** Per le entrate la domanda al capo si fa 2 volte, con 2 modelli diversi quando possibile. Se le risposte non concordano sulla direzione, la fiducia scende. Si entra solo se la fiducia resta almeno 6 su 10.
4. **Trade che non si muove.** Se dopo 4 ore H1 il trade è ancora vicino all'entrata, l'AI deve rivalutarlo (tenere, ridurre o chiudere) e motivare la scelta.

**Garanzie contro la paralisi** (deve entrare):
- l'avvocato del diavolo non ha veto;
- la soglia di fiducia è 6 su 10, non di più;
- a bloccare da sole sono solo le protezioni (finestra notizie, rischio con il lotto fisso, tetto giornaliero, pausa dopo 3 perdite);
- le occasioni perse vengono misurate;
- la guida è 1-3 entrate al giorno, controllata dal pagellino settimanale.

**Da qui il progetto è CONGELATO come v1.** Le nuove idee vanno in una lista "v2" e si valutano solo con i numeri del pagellino, dopo almeno 4 settimane di osservazione.

## 17. Revisione finale prima di partire (06/12/2026)

**Correzioni trovate:**
1. **Lotto 0,10 e rischio massimo.** Con 0,10 lotti, 1 $ di movimento dell'oro vale 10 $. Uno stop di 15 $ costa quindi 150 $. Il limite già esistente InpMaxRiskPerTradePct 0,5%, con un conto da 1.000 €, ammette circa 5 € a operazione: il bot non entrerebbe MAI.
   - L'utente deve indicare il saldo del conto e la perdita massima per operazione e al giorno, in euro.
   - Il limite non si cambia da solo (regola dell'utente).
   - Riferimento: con 1.000 € a 0,10 lotti la simulazione storica ha portato alla rovina. A 0,01 lotti no.
2. **I parziali richiedono lotti divisibili.** Con 0,10 lotti l'AI può chiudere a passi di 0,01 (10%). Con 0,01 lotti i parziali non esistono: restano pareggio, trailing e chiusura.
3. **"Riaddestrare".** I modelli gratuiti non si possono riaddestrare. L'apprendimento avviene con la memoria: lezioni, statistiche del pagellino e manuale.

**Aggiunte AI:**
- **Riunione del venerdì sera.** L'AI rilegge tutti i trade della settimana, comprese le occasioni perse, e riscrive il suo **manuale personale**: cosa funziona sull'oro, cosa no, errori da non ripetere, con i numeri del pagellino. Il manuale entra nel fascicolo di ogni decisione. È il suo "riaddestramento".
- **Calendario da due fonti:**
  - feed gratuito settimanale di tutte le valute (USD, EUR, GBP, JPY, AUD, NZD, CNY, CHF, CAD), verificato il 06/12: 103 eventi, con previsto e precedente;
  - calendario MT5 di Vantage per il valore uscito.

**Fine revisione: si parte con la fase A.**

## 18. Decisione dell'utente (06/12/2026): protezioni tolte, lotto suo, H24

Sono ordini espliciti dell'utente. Prima la prova in demo.

- **Lotto: lo decide solo l'utente.** Input `InpLotto`, per esempio 0,50 su 1.000 €. Il bot non lo cambia e non lo blocca.
- **Rimosse dal bot** (input, di serie SPENTI come chiesto, riaccendibili solo dall'utente):
  - rischio massimo per operazione;
  - tetto di perdita giornaliera;
  - pausa dopo 3 perdite;
  - finestra notizie di 15 minuti prima / 5 dopo: l'AI decide da sola se entrare prima o dopo il dato.
- **H24:** nessun orario vietato. Opera in qualsiasi sessione, se l'AI lo ritiene giusto.
- **Restano** (fanno parte delle regole dell'utente o del funzionamento, non sono limiti di rischio):
  - solo XAUUSD, solo a mercato;
  - stop sempre inviato al broker insieme all'ordine, deciso dall'AI: se il PC si spegne, la posizione non resta scoperta;
  - lo stop si può solo avvicinare;
  - niente martingala, grid, hedging o mediazioni;
  - 1 posizione alla volta;
  - tasto STOP sul pannello.
- **Numeri messi nel fascicolo,** perché l'AI li conosca: a 0,50 lotti 1 $ di movimento dell'oro vale 50 $, e uno stop di 20 $ vale circa 1.000 $, cioè circa tutto il conto da 1.000 €. L'AI riceve saldo, lotto e valore di 1 $, così sa quanto costa ogni stop.
