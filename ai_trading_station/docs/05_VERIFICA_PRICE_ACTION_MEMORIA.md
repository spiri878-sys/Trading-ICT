# Verifica – Real-time Price Action Intelligence & Historical Market Memory (05/12/2026)

Regola seguita: i moduli già funzionanti NON sono stati riscritti (`ta.py`, `mtf.py`, `strategies.py`, protezioni
MT5 invariate). Le funzioni mancanti sono in moduli NUOVI; nei moduli esistenti solo aggiunte:
`lab.simulate` (estratta da `backtest`, risultati del laboratorio verificati IDENTICI prima/dopo),
`brain.py` (nuovi passi informativi, nuovi metodi `ticks`/`forming` della sorgente MT5), dashboard (nuovo pannello).
Nessun passaggio al LIVE; tutte le protezioni restano.

## A. Situazione PRIMA (ispezione del codice)
| # | Funzionalità | File | Implementazione effettiva | Operativa? |
|---|---|---|---|---|
| 1 | Osservazione in tempo reale (tick, candela in formazione, candele chiuse) | `brain.py` MT5Source | solo candele chiuse (`copy_rates_from_pos(...,1,n)`) e ultimo tick (`symbol_info_tick`); nessuno storico tick, nessuna candela in formazione | PARZIALE, mai provata su MT5 reale |
| 2 | Price action precedente su ore/sessioni/giorni/settimane/mesi | `mtf.py`, `brain.py` | 700 barre per TF (H1 ≈ 1 mese); nessuna lettura per orizzonte | PARZIALE |
| 3 | Memoria di strutture, swing, rotture, falsi breakout, retest, sweep, BOS/CHOCH, FVG, OB, reazioni ai livelli | `ta.py` | calcolati in memoria a ogni ciclo, mai salvati; falsi breakout/retest solo come segnali | ASSENTE (la memoria) |
| 4 | Confronto automatico con configurazioni storiche simili (casi, risultati, aspettativa, PF, DD, affidabilità) | – | nessuno | ASSENTE |
| 5 | Simili a vista vs statisticamente comparabili, niente probabilità inventate | – | nessuno | ASSENTE |
| 6 | Sessioni Asia, Londra, New York, overlap | `ta.levels`, `s_session` | orari UTC fissi (senza ora legale), nessun overlap, nessuna statistica | PARZIALE |
| 7 | Contesto prima di BUY/SELL (da dove arriva, cosa è successo, livelli rotti/validi, invalidazione) | `brain.py`, `ai.py` | MTF, regime, notizie, intermarket, invalidazione del segnale; niente origine e niente livelli rotti/validi | PARZIALE |
| 8 | Memoria persistente, ricercabile, aggiornata senza rianalizzare tutto | – | solo `decisions.jsonl` (registro decisioni) | ASSENTE |
| 9 | Priorità allo storico XAUUSD del broker; COMEX separato | `research_run.py --mt5`, `datafeed.mt5_bars` | percorso `--mt5` scritto ma MAI eseguito; risultati attuali su futures COMEX (dichiarati proxy) | PARZIALE, non operativo |
| 10 | Integrazione nel Brain e nella dashboard con casi comparabili | – | nessuna | ASSENTE |

## B. Situazione DOPO
| # | Funzionalità | File responsabile | Implementazione effettiva | Test eseguiti | Risultato |
|---|---|---|---|---|---|
| 1 | Tempo reale | `live.py` (nuovo); `brain.py` MT5Source.`ticks()` (`copy_ticks_from`, COPY_TICKS_ALL), `.forming()` (posizione 0) | velocità/intensità tick, spread ora/mediano/max, salti; candela in formazione IN_CORSO; stato dei livelli ROTTURA/RECLAIM IN_CORSO vs CONFERMATO, SWEEP; nuovi massimi/minimi giorno/settimana. Solo informativo: le entrate restano a candela chiusa | `test_xai_memory.py`: rottura in corso vs confermata, reclaim, sweep, statistiche tick su serie nota, candela in formazione, osservazione senza azione | 4/4 ok. **Chiamate MT5 reali NON provate** (qui non c'è MetaTrader) |
| 2 | Orizzonti storici | `history.py` (nuovo): `horizons`, `origin`, `significant_swings`, `volatility_phase`, `accumulation_distribution`; Brain legge D1 2000 / H4 3000 / H1 6000 barre, ricalcolo solo a nuova H1 | 24 ore, 3 sessioni, 5 giorni, 4 settimane, 6 mesi, tutto lo storico disponibile | `test_xai_history.py` (report completo, swing alternati, fase di accumulo, nessun look-ahead) | ok |
| 3 | Memoria delle strutture | `memory.py` tabella `events` (swing, BOS, CHOCH, FVG, OB, SWEEP) e `zones` (zone S/R con tocchi, rotture, reazione media; liquidità; rotture H1 con esito FALLITA / RETEST_TENUTO / CONTINUATA) | salvate su SQLite, senza duplicati | `test_memory_events_stored_once`, `test_breakout_fates_known_path` | ok |
| 4 | Confronto con casi storici | `analogs.py` (nuovo) + `memory.py` tabella `cases` | ogni segnale di ogni famiglia con esito simulato dal laboratorio (costi, stop prima del target, uno per famiglia alla volta); n, positivi, aspettativa R, PF, DD max, IC 90% bootstrap, periodo, mesi distinti | `test_stats_known_values`, `test_memory_outcome_equals_lab_simulation` | ok |
| 5 | Simili vs comparabili, niente probabilità | `analogs.compare` | "simili a vista" = stessa famiglia e direzione; "comparabili" = stesso regime, sessione, allineamento HTF e struttura + vicini sulle caratteristiche numeriche; affidabilità INSUFFICIENTE (<30) / NON_SIGNIFICATIVO (IC contiene 0) / INDICATIVO; nessuna probabilità | `test_compare_visual_vs_comparable_and_no_probability` | ok |
| 6 | Sessioni | `sessions.py` (nuovo): Asia, Londra (apertura/chiusura), New York (apertura/chiusura), overlap, con ora legale reale (zoneinfo); range di oggi PROVVISORIO/CONFERMATO; statistiche Londra vs Asia, NY vs Londra con n giorni | 10 casi inverno/estate, range, statistiche | ok. `ta.levels` (UTC fissi) lasciato invariato: sessioni nuove usate da memoria, Brain, dashboard |
| 7 | Contesto prima di BUY/SELL | `context.py` (nuovo): 11 domande + spiegazione in linguaggio naturale; inviata anche all'AI e salvata in `decisions.jsonl` | `test_context_answers_all_questions`, `test_brain_market_memory_and_context` | ok |
| 8 | Memoria persistente e incrementale | `memory.py` (SQLite): `update` elabora solo le barre nuove (+ riscaldamento indicatori), completa i casi rimasti aperti | `test_memory_incremental_equals_full_build` (a pezzi = tutto insieme, identico), nessun doppione rieseguendo; su dati reali COMEX: 13.768 barre in 2,5 s, aggiornamento 0,2 s | ok |
| 9 | Broker prima di tutto, COMEX separato | `memory.SOURCES` BROKER_MT5 / COMEX_FUTURES, mai mescolate (fonte obbligatoria in ogni ricerca); Brain usa `memory_source="BROKER_MT5"`; `scripts/build_memory.py --mt5 XAUUSD` (priorità) / `--comex` | `test_memory_no_overlap_per_family_and_sources_separate` | ok il codice. **Storico del broker MAI scaricato** (serve il VPS): oggi in memoria solo COMEX |
| 10 | Brain + dashboard | `brain.py` `_market`, `_setup_context`, `_analogs_negative`; config `memory_path`, `memory_source`, `analog_gate` (default OFF, C17); `dashboard/src/Memory.tsx` pannello "HISTORICAL PRICE ACTION & MARKET MEMORY" | 3 test d'integrazione: stato completo, filtro analoghi blocca solo se attivato, guasto dell'analisi non blocca le protezioni; build dashboard + screenshot senza errori | ok |

| 11 | Pannello "Come l'AI confronta il mercato attuale con il passato" (richiesta successiva) | `analogs.forward`, `by_session`, `by_timeframe`, somiglianza %; `memory.py` colonne `fwd_atr` (movimento dopo 12 barre in ATR), `risk_atr`, `fwd_t`; `brain._watch_analogs` (anche sul miglior candidato scartato); `dashboard/src/Compare.tsx` | numero di configurazioni simili, periodo dell'archivio, somiglianza media e metodo, salite/discese dopo il setup, movimento medio in ATR, MFE/MAE in R e ATR, risultati per sessione e timeframe, affidabilità; **nessuna percentuale sotto 30 casi** | 4 test (movimento verificato a mano, percentuali nascoste sotto 30, movimento nascosto finché non noto, sessioni/timeframe/somiglianza, migrazione di un file memoria vecchio) + screenshot | ok |

Totale test Python: **335 passati** (erano 298). Dashboard: build ok, 2 test firma ok.

## C. Cosa resta vero (limiti onesti)
- Tick, candela in formazione e storico del broker: codice pronto, **mai eseguito su MT5 reale**.
- I casi in memoria oggi sono futures COMEX (3.177 casi H1, `research/MEMORIA.md`): servono per provare il
  meccanismo, NON per validare XAUUSD spot. La validazione finale va fatta con `build_memory.py --mt5 XAUUSD`.
- I casi "comparabili" con filtri di contesto stretti sono spesso pochi (< 30): il sistema lo dice
  (INSUFFICIENTE) invece di dare numeri inventati.
- Il filtro analoghi (`analog_gate`) è spento: entra nelle decisioni solo se il laboratorio dimostra fuori
  campione che migliora i risultati (regola C17). Non ancora dimostrato.
