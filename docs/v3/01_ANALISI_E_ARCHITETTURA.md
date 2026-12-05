# AI TRADING STATION XAUUSD — V3: analisi, lacune, contraddizioni, architettura

Data: 05/12/2026. Fonti: `MASTER_PROMPT_XAUUSD_MT5_DEFINITIVO_V2.pdf` (V2 integrativa, 8 pagine + Definitivo, 11 pagine),
le 10 integrazioni V3 del messaggio dell'utente, il master prompt della dashboard con robot 3D, e il repository attuale.

Regola di precedenza usata in tutto il documento: **V3 (messaggio utente) > V2 integrativa > Definitivo**. Dove resta
un'ambiguità è presa una decisione esplicita (sezione 3), modificabile dall'utente.

---

## 1. Cosa c'è oggi nel progetto (inventario onesto)

| Area | File | Stato reale |
|---|---|---|
| EA consigliato dalla ricerca | `mql5/Experts/XauTrendRegime/XauTrendRegime.mq5` | Breakout H4 55 barre, solo long, regime D1 EMA50 + struttura H4. Simulazione Python con costi: +42% 2018-26, PF 2,08, ~1,3 trade/mese. **Mai compilato né provato in MT5.** |
| EA ricostruzione ICT | `mql5/Experts/RaptorRecon/` + `Include/RaptorRecon/*` | Struttura/FVG/liquidità/celle ICT, rischio, gestione posizione, log CSV, Telegram, filtro news MT5. Le celle ICT **non hanno vantaggio dopo i costi** (`reports/FINAL_REPORT.md`). |
| EA breakout OCO | `mql5/Experts/XauOcoBreakout/` | Ricerca OCO, risultati misti (`reports/OCO_REPORT.md`). |
| EA cesto | `mql5/Experts/CestoTopBottom/` | **Martingala + griglia + hedging.** Vietato dalla nuova specifica: resta nel repository (non si cancella nulla) ma è **escluso** dal nuovo sistema. |
| Terze parti | `mql5/Experts/ThirdParty/*` | Ricostruzioni di EA altrui, solo confronto. |
| Ricerca Python | `python/raptor/*` (motore M1, costi, metriche, feature causali, ML, walk-forward) | Funzionante, con test pytest. Riutilizzabile come banco di backtest del core quantitativo. |
| Filtro AI (LightGBM) | `models/`, `reports/ai_comparison.json` | Nel test 2023-26 i trade "accettati dall'AI" valgono 0,00R: **nessun vantaggio dimostrato**. |
| Dati | `data/manifest/*` | Barre M1 XAUUSD 2018-2026 (non nel repository, solo hash). **Nessun tick reale, nessun ask, nessun calendario storico point-in-time.** |
| Strumenti | `tools/mql5_static_check.py` | Controllo statico MQL5 (non è un compilatore). |
| Dashboard / robot / backend | — | **Non esistono.** |

Vincolo d'ambiente: questo container **non ha MetaTrader 5, MetaEditor né Wine**. Il codice MQL5 qui si può solo
scrivere e controllare staticamente; la compilazione, lo Strategy Tester e la demo si fanno sul tuo PC/VPS Windows.
Per questo ogni modulo ha una **gemella Python di riferimento con test automatici** e un **file di vettori di prova
condiviso**: gli stessi casi vengono eseguiti qui (Python) e in MT5 (script `XAI_SelfTest.mq5`). Un modulo è
"funzionante" solo quando entrambi passano.

## 2. Funzioni mancanti rispetto alle specifiche

Legenda: ✅ esiste e riusabile · 🟡 esiste in parte / da adattare · ❌ manca.

### 2.1 Architettura e protocollo
| Requisito | Stato | Nota |
|---|---|---|
| Separazione Brain / Executor / Dashboard / State Store | ❌ | Oggi ogni EA fa tutto da solo. |
| Decision JSON versionato (id, created/expires UTC, hash) | ❌ | |
| Scrittura atomica file, rifiuto file parziali/duplicati/scaduti | ❌ | |
| Heartbeat separati (Brain, Executor, AI, news, dati) | ❌ | |
| Reason codes standard | 🟡 | Solo testi liberi nei log RaptorRecon. |

### 2.2 Dati e timeframe
| Requisito | Stato | Nota |
|---|---|---|
| 7 timeframe obbligatori con ruolo (D1…M1) + MN1/W1 contesto | 🟡 | XauTrendRegime usa D1/H4/M1; RaptorRecon H4/H1/M15/M5. Nessuno ne usa 7. |
| Qualità dati per TF: VALID/DEGRADED/STALE/INVALID | ❌ | |
| Controllo quotazioni (prezzo bloccato, spike, buchi, ritardo, spread anomalo, feed non sincronizzati) — V3 n.2 | ❌ | |
| Gestione server/UTC/DST robusta | 🟡 | Oggi offset fisso `InpNyOffsetHours`: la specifica lo vieta. |

### 2.3 Analisi
| Requisito | Stato | Nota |
|---|---|---|
| Motore regime 7 stati con isteresi | 🟡 | Esiste solo trend/no-trend. |
| Struttura: swing, BOS, CHoCH, FVG, OB, displacement, sweep, livelli PDH/PDL/PWH/PWL/sessioni | 🟡 | `MarketModel.mqh` copre swing/BOS/FVG/liquidità; mancano OB, CHoCH esplicito, livelli sessione/settimana. |
| Setup A-F + nuove famiglie | 🟡 | A (breakout) validato solo nella forma TrendRegime long H4; C (sweep) e E (pullback) esistono come celle ICT ma **non validati**. |
| Scoring BUY/SELL separato 100 punti | ❌ | |
| Portafoglio strategie / segnali correlati = una decisione — V3 n.5 | ❌ | |
| Drift monitor / decadimento strategia — V3 n.6 | ❌ | |
| Shadow / paper mode | ❌ | |

### 2.4 News e macro
| Requisito | Stato | Nota |
|---|---|---|
| Calendario MT5 | 🟡 | Solo blocco orario in RaptorRecon. |
| Fasi PREPARATION/PRE_EVENT/SHOCK/STABILIZING/READABLE/FOLLOW_THROUGH | ❌ | |
| Feed notizie improvvise multi-fonte + attendibilità | ❌ | |
| Protezione notizie false / prompt injection — V3 n.1 | ❌ | |
| Scenari FOMC/NFP/CPI, sorpresa standardizzata | ❌ | |
| Event study storico point-in-time | ❌ | Manca il dataset storico: va importato. |
| Intermarket (DXY, EURUSD, yields, argento) | ❌ | |

### 2.5 AI
| Requisito | Stato | Nota |
|---|---|---|
| Adapter provider intercambiabile, timeout, budget, costi | ❌ | |
| Second opinion, dissenso = WAIT, fallback — V3 n.9 | ❌ | |
| Ricerca autonoma strategie solo in laboratorio | 🟡 | La ricerca Python esiste ma è manuale. |
| Apprendimento controllato (lezioni = ipotesi, A/B) | ❌ | |

### 2.6 Esecuzione e rischio
| Requisito | Stato | Nota |
|---|---|---|
| Lotto fisso dal menu, mai modificato | ✅ | `RRLot` rifiuta invece di cambiare: da riusare. |
| MaxLotCap | ❌ | |
| Rischio complessivo (giorno/settimana/DD/margine/perdite di fila/esposizione) — V3 n.4 | 🟡 | `CRRAccountGuard` ha giorno e DD da picco; mancano settimana, fuso di azzeramento, esposizione, rischio residuo. |
| Kill switch manuale con riarmo esplicito | ❌ | |
| Executor: schema, hash, scadenza, idempotenza, tick fresco, stop level, freeze level, filling mode | 🟡 | Solo stop level e margine. |
| Execution intelligence (slippage, latenza, rifiuti, fill parziali) — V3 n.3 | ❌ | |
| Riconciliazione dopo riavvio, mai ordini doppi — V3 n.4 | 🟡 | Stato in GlobalVariables, nessuna riconciliazione con lo storico. |
| Modifiche manuali, altri EA, gap, stop non eseguiti, rollover — V3 n.7 | 🟡 | Rilevato solo "posizione altrui sul simbolo". |
| Gestione posizione BE/parziale/trailing/invalidazione/time stop | 🟡 | `PositionManager.mqh` ha BE/parziali/trailing; mancano invalidazione e news in posizione. |
| PROTECT_ONLY / safe mode | ❌ | |

### 2.7 Dashboard, log, test
| Requisito | Stato | Nota |
|---|---|---|
| Dashboard web con robot 3D, 10 stati, grafico, 7 TF, news, rischio, statistiche, Control Room | ❌ | |
| Backend locale autenticato, WebSocket, heartbeat, versioni dati | ❌ | |
| "Perché non entra" — V3 n.10 | ❌ | |
| File XAI_decision/result/state/exec_state/trades/rejected/api_costs/news | ❌ | |
| Replay visivo delle decisioni | ❌ | |
| Matrice di verifica e criteri di promozione scritti prima | ❌ | Nuovo: `docs/v3/02_MATRICE_VERIFICA.md`. |

## 3. Contraddizioni tecniche e decisione presa

| # | Contraddizione | Decisione |
|---|---|---|
| C1 | Lotto: il Definitivo vuole rischio % predefinito e lotto fisso "solo opzione"; V2 e V3 vogliono **FIXED_LOT predefinito**. | **FIXED_LOT predefinito** (V2/V3 prevalgono). RISK_PERCENT disponibile solo se scelto. |
| C2 | Lotto fisso vs rischio massimo 0,25%: con lotto fisso lo stop può far rischiare di più. | Il lotto **non viene mai ridotto**: se il rischio stimato supera `MaxRiskPerTradePct` l'ordine è **rifiutato** con il motivo. Lo stesso per margine e `MaxLotCap`. |
| C3 | Trade al giorno: Definitivo 3, V2 5. | **5 configurabile** (V2). Una sola posizione alla volta. |
| C4 | "Cerca subito una nuova opportunità dopo la chiusura" vs cooldown adattivo. | Cooldown dopo chiusura in profitto **0 min**, dopo perdita **15 min** (configurabili); la nuova operazione deve avere una **nuova decisione** su una barra successiva, mai la stessa ripetuta. |
| C5 | Obiettivo 1-3 opportunità al giorno vs evidenza: l'unica strategia validata fa ~1,3 trade **al mese**; le celle ICT e lo short perdono. | L'obiettivo resta una **misura**, non una quota. Le nuove famiglie partono in **shadow mode** e passano al reale solo se superano i criteri della matrice. Finché non passano, la frequenza reale sarà bassa: lo si dichiara, non si abbassano i filtri. |
| C6 | 7 timeframe (V2) vs MN1/W1 nel Definitivo. | I 7 sono obbligatori; MN1/W1 sono contesto opzionale. |
| C7 | AI dentro l'EA (WebRequest) vs "nessuna decisione critica dipende da un'AI in ritardo": `WebRequest` è sincrona, blocca `OnTick` e non funziona nello Strategy Tester. | **L'AI non gira dentro MT5.** Gira in un servizio Python separato che scrive proposte/pareri su file con scadenza. Brain ed Executor non aspettano mai l'AI. |
| C8 | AI offline: "il sistema deve funzionare senza API" vs "dissenso o timeout = WAIT". | Policy `AiOfflinePolicy`: **predefinito = nessun nuovo ingresso** che richiede l'AI; la gestione delle posizioni aperte continua sempre. Opzione `QUANT_ONLY` per le strategie validate senza AI. |
| C9 | Dashboard: il Definitivo prevede `XAU_AI_Dashboard.mq5` sul grafico e robot "solo decorativo"; il master prompt vuole web React + Three.js con robot protagonista. | Entrambi: **pannello minimo MQL5** sul grafico (funziona sempre) + **dashboard web** ricca. Il robot è protagonista visivo ma il suo stato è **solo letto** dai dati reali. |
| C10 | Stati: 10 del robot vs 14 del Definitivo. | Tabella di corrispondenza unica (sezione 5.4). |
| C11 | Control Room web (START/STOP, lotto, DEMO/LIVE) vs "il lotto si sceglie nel menu" e "la dashboard non aggira l'Executor". | Dal web si possono **solo chiedere** PAUSE/STOP/kill switch e abilitare/disabilitare strategie. **Il lotto e il passaggio a LIVE si cambiano solo negli input MT5** (`InpAllowRealAccount`). Il web mostra il lotto, non lo modifica. Ogni comando web è firmato, ha scadenza ed è validato dall'Executor. |
| C12 | Blocco news 30/30 vs 15/5. | Unico protocollo: no ingressi da 15 min prima a 5 min dopo (high impact), poi SHOCK/STABILIZING fino a spread normale + 2 chiusure M5 coerenti (READABLE). Override per FOMC/NFP/CPI. |
| C13 | Azzeramento dei limiti giornalieri/settimanali: non specificato. | **Ora server del broker**: giorno = 00:00 server, settimana = lunedì 00:00 server (coincide con le candele D1/W1 del broker). Riferimento = equity all'inizio del periodo, persistita; depositi/prelievi rettificati. |
| C14 | Ordini solo a mercato (Definitivo) vs ricerche passate con ordini stop/OCO. | Solo **mercato** nella prima versione. Ordini pendenti in una fase futura separata. |
| C15 | Backtest dell'AI live. | Core quantitativo testato nel tester; l'AI si valuta solo con **replay** di snapshot salvati e forward demo. Mai dichiararli equivalenti. |
| C16 | Ora server = NY+7 fisso (codice attuale) vs gestione robusta DST. | Ora UTC = `TimeGMT()` in live; nel tester offset dichiarato e verificato con l'orario delle sessioni. |
| C17 | Branch: `CLAUDE.md` indica il lavoro calcio su un altro branch. | Il lavoro V3 è sul branch `claude/festive-feynman-c6j94e`; il calcio non viene toccato. |

## 4. Rischi dichiarati (da non nascondere)

1. Oggi **nessuna** strategia ad alta frequenza ha un vantaggio dimostrato su XAUUSD dopo i costi. La V3 migliora
   sicurezza, misura e spiegabilità; **non crea vantaggio da sola**.
2. Senza tick reali e calendario storico point-in-time, news-trading e scalping M1 **non sono validabili** qui.
3. Nessun modulo MQL5 è compilato finché non lo compili tu in MetaEditor (istruzioni in `03_PIANO_E_AVVIO.md`).

## 5. Architettura definitiva

### 5.1 Componenti

```
            ┌────────────────────── MetaTrader 5 (VPS Windows) ──────────────────────┐
            │                                                                         │
  tick/barre│  XAI_Brain.mq5 (grafico H1)          XAI_Executor.mq5 (grafico M5)      │
  ─────────►│  • DataQuality (7 TF + quote)         • RiskManager (indipendente)       │
            │  • Regime, Structure, Levels          • Preflight (schema/hash/scadenza) │
            │  • Setup families + Portfolio         • Esecuzione + ExecutionStats      │
            │  • Score BUY/SELL, DriftMonitor       • PositionGuardian (BE/TS/parz.)   │
            │  • NewsGate (calendario MT5)          • Reconciler (riavvio, manuali)    │
            │  • Diagnostica "perché non entra"     • Kill switch, PROTECT_ONLY        │
            │        │  scrive                        ▲ legge          │ scrive         │
            │        ▼                                │                ▼                │
            │   Common\Files\XAI\  ── decision.json ──┘   result.json, exec_state.json  │
            │   (scrittura atomica: tmp → verifica → rename; hash SHA-256; versioni)    │
            │        ▲ ai_opinion.json, news.json, command.json (firmati, con scadenza) │
            │        │                                                                  │
            │  XAI_Panel.mq5: pannello minimo sul grafico (sempre disponibile)          │
            └────────┼──────────────────────────────────────────────────────────────────┘
                     │ file locali (nessuna porta aperta da MT5)
            ┌────────┴────────────────── servizio Python locale (stessa macchina) ─────┐
            │  xai/bridge   : legge/scrive i file, controlla versioni e messaggi persi   │
            │  xai/ai       : adapter provider (Claude/Gemini/…), timeout, budget,       │
            │                 second opinion, fallback; risposte = pareri con scadenza   │
            │  xai/news     : calendario + feed, verifica fonti, anti-injection          │
            │  xai/lab      : ricerca strategie, backtest, walk-forward, shadow (mai live)│
            │  xai/server   : HTTP+WebSocket solo su 127.0.0.1, token locale, heartbeat  │
            │  SQLite       : storico decisioni, trade, news, costi AI (replay)          │
            └────────┬──────────────────────────────────────────────────────────────────┘
                     │ ws://127.0.0.1 + token
            ┌────────┴──────── Dashboard web (React + TypeScript + Three.js) ──────────┐
            │ Home/robot 3D · grafico · 7 TF · Strategy Center · News · Posizione ·      │
            │ Rischio · Statistiche · Control Room (solo richieste) · AI Log · Replay   │
            └───────────────────────────────────────────────────────────────────────────┘
```

Principio di autorità: **AI → parere; Brain → proposta; Executor/RiskManager → decisione finale; Dashboard → solo
richieste**. Nessun componente fuori dall'Executor invia ordini.

### 5.2 Moduli MQL5 (`mql5/Include/XAI/`)
`Common.mqh` (costanti, reason codes, stati) · `Json.mqh` · `Hash.mqh` (SHA-256 via `CryptEncode`) · `StateStore.mqh`
(file atomici, heartbeat) · `TimeUtil.mqh` (server/UTC/periodi) · `DataQuality.mqh` · `Regime.mqh` · `Structure.mqh`
(riusa `RaptorRecon/MarketModel.mqh`) · `Levels.mqh` · `Setups.mqh` · `Portfolio.mqh` · `Score.mqh` · `NewsGate.mqh`
· `RiskManager.mqh` · `Preflight.mqh` · `ExecStats.mqh` · `PositionGuardian.mqh` · `Reconciler.mqh` · `Logger.mqh`.

### 5.3 Ciclo operativo
- **Ogni tick (Executor):** qualità quote, spread, posizione, stop presente, kill switch, comandi.
- **Ogni nuova barra (Brain):** indicatori e struttura del TF chiuso; setup sul TF pertinente.
- **Ogni N secondi:** quadro 7 TF, regime, diagnostica, heartbeat.
- **Su evento:** news, rottura livello, spike, chiusura posizione → rivalutazione immediata.
- **AI:** solo su trigger e con budget; mai per tick; mai attesa sincrona.

### 5.4 Stati (robot ↔ sistema)
| Stato sistema | Robot | Quando |
|---|---|---|
| STARTUP, OBSERVING | ANALYZING | avvio, osservazione normale |
| ANALYZING | SCANNING | nuova barra/evento, ricerca setup |
| WAIT | WAIT | nessun setup valido (motivo sempre visibile) |
| BUY_PROPOSED / SELL_PROPOSED | BUY / SELL | proposta valida inviata all'Executor |
| NEWS_SHOCK | NEWS ALERT | fase PRE_EVENT/SHOCK/STABILIZING |
| IN_TRADE | POSITION MONITORING | posizione del sistema aperta |
| (lab attivo, nessun ordine) | LEARNING | ricerca/analisi offline |
| DEGRADED, DATA_ERROR, API_ERROR, KILL_SWITCH | ERROR | dati/AI/esecuzione non affidabili o blocco |
| heartbeat MT5/bridge scaduto | DISCONNECTED | collegamento perso |

### 5.5 Rischio complessivo (input predefiniti)
`LotMode=FIXED_LOT`, `FixedLot` scelto da te, `MaxLotCap`, `MaxRiskPerTradePct=0,50` (solo controllo, mai
ridimensiona), `DailyLossPct=1,0`, `WeeklyLossPct=3,0`, `MaxDrawdownPct=5,0` (da picco, kill switch),
`MaxConsecutiveLosses=3` (pausa fino al giorno dopo), `MaxTradesPerDay=5`, `OnePositionOnly=true`,
`MinFreeMarginPct=200`, `MaxSpread` statico + dinamico, `MaxSlippagePoints`, `DecisionTtlSec=180`.
Nessuna martingala, griglia, media o hedging: l'Executor rifiuta per costruzione un secondo ordine con posizione aperta.

### 5.6 Notizie come dati, mai come istruzioni (V3 n.1)
Il testo di una notizia non viene mai eseguito né concatenato alle istruzioni del modello: entra nel prompt solo
dentro un blocco delimitato "dati non attendibili"; un filtro marca come sospette le notizie che contengono frasi
imperative o tentativi di injection; l'AI può restituire solo un JSON con schema fisso (bias, attendibilità,
motivi), validato; nessun campo dell'AI può generare un ordine. Attendibilità per fonte (ufficiale > agenzia >
media > social/rumor), conferma multi-fonte per le notizie critiche, scadenza della rilevanza.

## 6. Piano per moduli (ognuno con test specifico)

| Fase | Modulo | Test che lo dichiara funzionante |
|---|---|---|
| **M1** | Protocollo comune: schema decisione, hash, validazione, file atomici, reason codes | vettori di prova condivisi Python+MT5, file parziali/duplicati/scaduti rifiutati |
| **M2** | RiskManager + Preflight Executor (lotto fisso, cap, rischio, limiti giorno/settimana/DD, perdite di fila, kill switch, spread, dati stantii, una posizione) | vettori di blocco ordini non validi, azzeramento al cambio giorno/settimana server |
| M3 | DataQuality (7 TF + quote) | serie con buchi, spike, prezzo fermo, spread anomalo |
| M4 | Reconciler + PositionGuardian | simulazione riavvio, stop modificato a mano, posizione di altro EA, fill parziale |
| M5 | Regime, struttura, livelli, setup A-F, portafoglio correlato, score | parità Python↔MT5 sui log del tester, test no look-ahead |
| M6 | NewsGate + servizio news + anti-injection | calendario finto con fasi, notizie con injection |
| M7 | Adapter AI, second opinion, fallback | timeout, 429, JSON malformato, dissenso |
| M8 | Bridge + server WebSocket + dashboard + robot | heartbeat, riconnessione, messaggi persi, token, comandi rifiutati |
| M9 | Lab: walk-forward, Monte Carlo, ablation, shadow, drift monitor | report riproducibili |
| M10 | Demo forward 8-12 settimane con criteri scritti prima | `02_MATRICE_VERIFICA.md` |

Questa consegna contiene **M1 e M2**.
