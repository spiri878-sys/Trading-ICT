# AI TRADING STATION – XAUUSD: analisi, decisioni e architettura

Progetto nuovo, costruito solo sulle specifiche dell'utente:
1. Master Prompt XAUUSD MT5 – Definitivo + Versione 2.0 integrativa (PDF);
2. le integrazioni V3 (10 protezioni, frequenza, lotto, una posizione, matrice di verifica);
3. il Master Prompt della dashboard con robot 3D;
4. il Master Prompt Definitivo "Autonomous AI Trading System" (Global Market Intelligence, Strategy Engine, ecc.).

Tutto il codice del progetto è in `ai_trading_station/`. Nessun codice esterno viene riutilizzato.
Precedenza in caso di conflitto: il prompt più recente prevale; dove resta un'ambiguità la decisione è scritta qui.

## 1. Decisioni sulle contraddizioni tra le specifiche

| # | Contraddizione | Decisione |
|---|---|---|
| C1 | Definitivo: lotto da rischio % predefinito. V2/V3/ultimo prompt: lotto fisso predefinito. | **Lotto fisso predefinito**; rischio % solo se scelto. |
| C2 | Lotto fisso vs rischio massimo per trade. | Il lotto **non viene mai ridotto**: se il rischio, il margine o il tetto non lo permettono, l'ordine è **rifiutato** con il motivo. |
| C3 | Trade al giorno: 3 (Definitivo) vs 5 (V2, ultimo prompt). | **5, configurabile.** Una posizione alla volta. |
| C4 | "Nuova opportunità subito dopo la chiusura" vs cooldown. | Cooldown 0 min dopo un profitto, 15 min dopo una perdita (configurabili); sempre una decisione nuova. |
| C5 | Obiettivo 1-3 opportunità/giorno vs "nessun trade forzato". | L'obiettivo è una **misura**: si registrano opportunità valide, scartate e motivi. Nessuna strategia va live senza validazione. |
| C6 | 7 timeframe vs MN1/W1 nel Definitivo. | 7 obbligatori; MN1/W1 contesto opzionale. |
| C7 | AI dentro l'EA vs "nessuna decisione critica dipende da un'AI in ritardo". | L'AI gira **fuori da MT5** (servizio locale) e scrive pareri con scadenza; Brain ed Executor non la aspettano mai. Le chiamate web dentro MT5 bloccherebbero l'EA e non funzionano nel tester. |
| C8 | AI offline. | Nessun nuovo ingresso che richiede l'AI; opzione `QUANT_ONLY` per strategie approvate senza AI; Position Guardian sempre attivo. |
| C9 | Dashboard nel grafico MT5 (Definitivo) vs web React + Three.js (prompt dashboard). | Entrambe: pannello minimo in MT5 (funziona sempre) + dashboard web completa. Il robot mostra solo lo stato reale. |
| C10 | 10 stati del robot vs 14 stati del Definitivo. | Tabella di corrispondenza (sezione 3.4). |
| C11 | Lotto "solo dal menu MT5" (V2) vs "dalla dashboard o dagli input MT5" (ultimo prompt). | Il lotto si può scegliere **anche dalla dashboard**, con un comando firmato dall'utente, solo entro le regole del broker e il **tetto `MaxLotCap`**, che si imposta solo in MT5. L'AI non può firmare comandi. **DEMO→LIVE solo dagli input MT5.** Dalla dashboard i limiti di rischio si possono solo **stringere**. |
| C12 | Blocco news 30/30 vs 15/5. | Un solo protocollo: nessun ingresso da 15 min prima a 5 min dopo un evento ad alto impatto, poi attesa di spread normale + 2 chiusure M5 coerenti. Eccezioni configurabili per FOMC/NFP/CPI. |
| C13 | Fuso orario di azzeramento dei limiti (non specificato). | **Ora server del broker**: giorno alle 00:00, settimana lunedì 00:00 (coincide con le candele D1/W1). Riferimento = equity a inizio periodo; depositi/prelievi rettificati. |
| C14 | Tipo di ordini. | Solo a mercato nella prima versione. |
| C15 | Backtest dell'AI. | Il core deterministico si testa nel tester; l'AI con replay di snapshot salvati e demo forward. Mai dichiararli equivalenti. |
| C16 | "Sistema autonomo" vs "nessuna strategia live senza approvazione". | Autonomo nell'analisi, nella ricerca e nella gestione; l'attivazione live di una strategia richiede validazione **e** approvazione dell'utente. |
| C17 | Intermarket e news "fondamentali" vs "dimostrare che migliorano". | Il laboratorio confronta A (senza intermarket), B (con intermarket), C (con intermarket + news). Un modulo entra nelle decisioni solo se migliora il fuori campione. |
| C18 | Dati richiesti vs dati disponibili. | DXY, Treasury, TIPS, COMEX, COT, ETF e opzioni spesso **non sono nel broker MT5** o sono a pagamento/ritardati. Ogni serie dichiara fonte, ritardo e qualità; le serie ritardate (FRED giornaliero, COT settimanale) non si usano per decisioni intraday; nessun dato mancante viene inventato. |

## 2. Mappa dei moduli e dipendenze

```
 MT5 (VPS)                                         Servizio locale Python                   Browser
 ┌──────────────────────────────┐                  ┌──────────────────────────────┐        ┌──────────────┐
 │ DataQuality (M3) ◄─ tick/barre│                  │ Intermarket / Correlation (M4)│        │ Dashboard     │
 │ Regime, Struttura, Livelli    │   file atomici   │ News + FOMC/NFP/CPI (M6)      │  WS    │ React + 3D    │
 │ Strategy Engine + Portfolio   │◄────────────────►│ AI adapter + Cost manager (M7)│◄──────►│ Control Room  │
 │ AI Brain (proposte)           │  decisioni (M1)  │ Bridge + server locale (M8)   │ token  │ (solo         │
 │ Risk Manager (M2) ─┐          │  comandi firmati │ Research Lab (M9)             │        │  richieste)   │
 │ Executor ──────────┴─► ordini │                  │ Database decisioni/audit      │        └──────────────┘
 │ Position Guardian, Reconciler │                  └──────────────────────────────┘
 └──────────────────────────────┘
```
Dipendenze: DataQuality → tutto (senza dati VALID nessun ingresso). Protocollo M1 → Brain, Executor, servizio.
Risk Manager → Executor (unico che invia ordini, solo XAUUSD). Intermarket e News → Brain (solo contesto, mai
autorizzazione). AI → Brain (solo pareri). Dashboard → servizio (sola lettura + comandi firmati validati
dall'Executor).

Autorità: **AI = parere · Brain = proposta · Risk Manager/Executor = decisione finale · Dashboard = richieste**.

## 3. Regole operative principali

### 3.1 Ciclo
Ogni tick: qualità quotazione, spread, posizione, stop, comandi. Ogni nuova barra: struttura del timeframe chiuso.
Ogni N secondi: quadro dei 7 timeframe, regime, intermarket. Su evento (news, rottura livello, spike, cambio di
correlazione): rivalutazione immediata. AI solo su trigger e con budget, mai a ogni tick.

### 3.2 Rischio (predefiniti configurabili)
Lotto fisso scelto dall'utente; `MaxLotCap`; rischio per trade max 0,50% (solo controllo); in modalità % 0,25%;
perdita giornaliera 1%, settimanale 3%, drawdown di sistema 5% (kill switch, riarmo solo con "RIARMA"); 3 perdite
di fila = pausa fino al giorno dopo; 5 trade/giorno; una posizione; spread massimo statico e dinamico; margine dopo
l'ordine ≥ 300%. Nessuna martingala, griglia, media o hedging. **Solo XAUUSD** (con suffisso del broker): ogni
altro simbolo è rifiutato.

### 3.3 Notizie come dati, mai come istruzioni
Il testo di una notizia entra nell'AI solo in un blocco "dati non attendibili"; frasi imperative o tentativi di
prompt injection vengono marcati; l'AI risponde solo con un JSON a schema fisso; nessun campo produce un ordine.
Attendibilità per fonte, conferma multi-fonte, scadenza della rilevanza. Fatti, previsioni, indiscrezioni e
interpretazioni sempre separati.

### 3.4 Stati del robot
| Stato del sistema | Robot |
|---|---|
| STARTUP, OBSERVING | ANALYZING |
| ANALYZING (nuova barra, intermarket) | SCANNING |
| WAIT (con il motivo) | WAIT |
| BUY_PROPOSED / SELL_PROPOSED | BUY / SELL |
| NEWS_SHOCK, PRE_EVENT | NEWS ALERT |
| IN_TRADE | POSITION MONITORING |
| laboratorio attivo, nessun ordine | LEARNING |
| DEGRADED, DATA_ERROR, API_ERROR, KILL_SWITCH | ERROR |
| heartbeat MT5/servizio scaduto | DISCONNECTED |

## 4. Fasi (dall'ultimo prompt) e stato

| Fase | Contenuto | Stato |
|---|---|---|
| 1 Audit | analisi delle specifiche, decisioni, architettura | ✅ questo documento |
| 2 Core | protocollo (M1) ✅, Risk Manager + solo XAUUSD (M2) ✅, comandi dashboard firmati ✅ (Python); Brain, Executor, Position Guardian, Reconciler | in corso |
| 3 Multi-timeframe | qualità dati 7 TF (M3) ✅; regime, struttura, livelli | in corso |
| 4 Global Market Intelligence | motore correlazioni (M4) ✅ Python; acquisizione dati reali | in corso |
| 5 News | calendario, breaking news, FOMC/NFP/CPI | da fare |
| 6 Strategy Engine | famiglie di strategie, ciclo di vita | da fare |
| 7 Research & Learning | backtest, walk-forward, Monte Carlo, ablation A/B/C, drift | da fare |
| 8 Security & Recovery | firma comandi ✅; backup, riconciliazione, heartbeat | da fare |
| 9 Dashboard | React + Three.js, robot 3D | da fare |
| 10-12 | integrazione, test MT5/demo, rilascio | da fare |

"✅" = test automatici superati in Python; per i moduli che hanno anche una versione MT5 manca ancora la
compilazione e l'autotest in MetaTrader (vedi `03_AVVIO_E_COLLAUDO.md`).

## 5. Dipendenze e API esterne necessarie

| Dato | Fonte possibile | Costo / limiti |
|---|---|---|
| XAUUSD, coppie FX, XAGUSD, indici, petrolio | simboli del broker MT5 | gratis; dipende dal broker (USDCNH, DXY, VIX, rame spesso assenti) |
| DXY | CFD del broker se c'è, altrimenti ricostruito dalla formula ICE sulle 6 coppie (dichiarato come proxy) | gratis |
| US10Y, US2Y, TIPS 10Y (DGS10, DGS2, DFII10) | FRED API (chiave gratuita) | giornaliero, con ritardo: solo contesto, non intraday |
| Calendario economico | calendario MT5 (live) + archivio storico importato per i backtest | archivio storico point-in-time da acquistare o costruire |
| Dati ufficiali (CPI, NFP, PCE...) | BLS, BEA, Fed (API/RSS gratuite) | orari di pubblicazione da gestire |
| Breaking news | feed professionali a pagamento; RSS gratuiti solo come titoli | da scegliere |
| COT | CFTC (gratis, settimanale, ritardato) | solo contesto |
| COMEX futures, flussi ETF, opzioni/skew | provider a pagamento | opzionali |
| AI | API Anthropic / Google (chiavi a pagamento) | budget giornaliero nel Cost Manager |
