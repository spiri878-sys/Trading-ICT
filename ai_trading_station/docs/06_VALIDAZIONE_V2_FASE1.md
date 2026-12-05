# Validazione V2 — Fase 1: correzione dei difetti (05/12/2026)

Punto di ripristino: commit `b85e20f` (stato prima della Fase 1) e tag locale `xai-ripristino-pre-v2`.
Per tornare indietro: `git checkout b85e20f -- ai_trading_station`.

Test Python: **353 superati, 0 falliti** (prima della fase: 335). Tutti eseguiti qui, su Linux, con dati simulati o
COMEX. **Nulla di questa fase è stato provato sul VPS né con il terminale MT5 vero.**

| Difetto | Correzione | Prova eseguita | Stato |
|---|---|---|---|
| **A1** ora server MT5 etichettata come UTC | Nuovo `xai/servertime.py`: dentro Python tutto è UTC. L'ora del server si converte con una regola (`NY_CLOSE` = New York + 7 h, GMT+2/+3 con le date USA, predefinita; `EU_DST`; `FIXED:+secondi`). Brain (`MT5Source`), `build_memory.py --mt5` e `research_run.py --mt5` usano la stessa regola (`--server-time`, `BrainConfig.server_time`). `live_check` confronta l'ultimo tick con l'orologio del PC: se la regola è sbagliata (MISMATCH) il Brain va in ERROR e non apre nulla. `infer_rule` ricava la regola dallo storico del broker (ora della riapertura settimanale, settimane di marzo/novembre). | 16 test con un finto modulo MetaTrader5 che imita un server con orologio NY_CLOSE / EU_DST / fisso: conversioni note, settimana di marzo, riconoscimento della regola, regola sbagliata → MISMATCH, memoria costruita dallo script = barre lette dal Brain. | CORRETTO, TESTATO in simulazione. **Regola di Vantage da verificare sul VPS.** |
| **A2** `build_memory.py --mt5` senza `initialize()` | `datafeed.mt5_session()`: initialize, controllo simbolo, errore chiaro, `shutdown()` sempre (anche in caso di errore). | Test: initialize fallito → errore leggibile; simbolo assente → errore; shutdown chiamato in tutti i casi. | CORRETTO, TESTATO in simulazione |
| **A3** un driver disallineato annullava tutti i driver | `intermarket.align` allinea ogni driver con l'oro separatamente; un driver con poche barre in comune viene escluso come `MISALIGNED` e gli altri restano. | Test nuovo + dati reali COMEX: DXY −0,28, EURUSD +0,27, argento +0,86, VIX −0,39 calcolati; US10Y e SPX esclusi (17/24 barre in comune) invece di cancellare tutto. | CORRETTO, TESTATO |
| **A4** famiglia INTERMARKET mai attiva live | Il Brain passa il primo driver (DXY se configurato) alla strategia, spostato all'ora di **chiusura** della barra H1 (nessuna informazione futura su barre M15). La famiglia resta in RICERCA (perdente nel laboratorio): non può aprire operazioni. | Test di causalità (la chiusura H1 delle 10:00 è visibile solo alla barra M15 che chiude alle 11:00). | CORRETTO, TESTATO |
| **A5** due definizioni delle sessioni | Una sola: `sessions.py` (ora legale di Londra e New York). `ta.levels`, strategie SESSION/VWAP (ore locali di Londra), statistiche di esecuzione, memoria e casi simili usano gli stessi gruppi ASIA / LONDON / OVERLAP / NEW_YORK / OFF. Tolta la funzione oraria fissa duplicata in `ExecStats.mqh`. | Test esistenti aggiornati; laboratorio COMEX rieseguito (sotto). | CORRETTO, TESTATO |
| **A6** commento di `InpManualSlPolicy` fuori posto | Commento rimesso sulla sua riga. | Solo controllo visivo: **il file MQL5 non è mai stato compilato.** | CORRETTO, NON COMPILATO |
| **A7** dati Yahoo H1 con buchi | Non si corregge sui dati Yahoo: si supera con lo storico del broker e il controllo di qualità previsto nelle fasi 3 e 5 (buchi, duplicati, spread, anomalie). | — | APERTO (richiede il VPS) |

## Effetto della correzione A5 sul laboratorio (COMEX H1, fuori campione)

| Famiglia | Prima | Dopo | Esito |
|---|---|---|---|
| SESSION | 191 trade, +0,16 R, PF 1,23, p caso 0,10 | 184 trade, +0,21 R, PF 1,31, p caso 0,04 | ancora **NO** (meno di 200 trade, Monte Carlo p5 negativo; con 36 prove p 0,04 non è significativo) |
| VWAP | 120 trade, −0,30 R | 126 trade, −0,29 R | NO |

Il cambiamento è una correzione di orario (ora legale), non una ricerca di parametri. Nessuna strategia supera i
criteri: il sistema resta in osservazione.

## Altri difetti segnalati nel rapporto tecnico

- Zone S/R: la "reazione media" usa il prezzo migliore dopo il tocco → ottimistica. Aperto, informativo (non usata per
  aprire operazioni). Da misurare nel laboratorio sui dati del broker (Fase 5).
- Casi della memoria che si sovrappongono (finestre di 12 barre consecutive): i casi vicini nel tempo non sono
  indipendenti → l'intervallo al 90% è troppo stretto. Aperto; si corregge nella Fase 7 (casi distanziati / errore a
  blocchi) prima di usarli in qualsiasi filtro. Il filtro analoghi resta spento.

## Cosa serve per la Fase 2 (sul VPS)

Compilazione di `XAI_Executor.mq5` e `XAI_SelfTest.mq5`, autotest, scambio file reale Brain↔Executor, verifica della
regola dell'ora del server di Vantage con `infer_rule` e `live_check`. Senza accesso al VPS non posso eseguirli: o li
esegui tu con un kit di comandi che preparo, oppure attivi Remote Control nell'app desktop di Claude sul VPS.

## Fase 2 – kit di verifica (preparato il 05/12/2026, approvato dall'utente)

`vps_kit/` (ZIP pronto: `vps_kit/dist/FASE2_KIT_XAI.zip`, istruzioni `vps_kit/LEGGIMI_FASE2.md`). Funziona su un
qualsiasi PC Windows con MT5 Vantage DEMO (non serve un VPS per la Fase 2). Doppio clic su `ESEGUI_FASE2.bat`:
15 controlli PASS / FAIL / WARNING / NOT TESTED, `FASE2_REPORT_VANTAGE_MT5.pdf`, log, storico del broker esportato,
ZIP da restituire. Nessun ordine: le prove con l'Executor partono solo con conto DEMO + Algo Trading spento +
`InpEnableTrading=false` letti dal terminale e dall'Executor.

Modifica all'Executor (motivo: rendere verificabile dall'esterno che non può operare): `exec_state.json` ora
riporta `enable_trading`, `terminal_trade_allowed`, `ea_trade_allowed`. Nessun'altra logica cambiata.
`config/service.example.json`: aggiunto `"server_time": "NY_CLOSE"` (valore già predefinito).

Collaudo del kit qui: solo in **simulazione** (`--simulate`, finto MT5 + finto Executor in Python), che percorre
tutti i passi e produce il PDF con la scritta SIMULAZIONE e verdetto NON VALIDO. Il file `.bat`, la compilazione,
l'autotest e il vero Executor **non sono mai stati eseguiti**: lo fa il kit sul PC dell'utente.
