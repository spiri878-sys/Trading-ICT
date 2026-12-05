# Rapporto finale – AI TRADING STATION XAUUSD (05/12/2026)

In breve: **il software è completo per la demo, ma nessuna strategia è ancora dimostrata redditizia.** I controlli
di sicurezza (rischio, lotto, solo XAUUSD, notizie, riconciliazione, comandi firmati) sono scritti e verificati in
Python; in MetaTrader 5 vanno ancora compilati e collaudati sul tuo VPS. Il conto reale resta chiuso.

## 1. Architettura
Vedi `01_ANALISI_E_ARCHITETTURA.md` §2. In sintesi:
- **MT5 (EA `XAI_Executor`)**: unico che invia ordini. Risk Manager, solo XAUUSD, lotto fisso tuo, Position
  Guardian, Reconciler con diario degli intenti, statistiche di esecuzione, filtro notizie dal calendario MT5.
  Funziona anche se Python è spento: protegge la posizione e non apre nulla.
- **Servizio Python sul VPS**: Brain (dati MT5 → qualità → 7 timeframe → 18 famiglie di strategie → notizie → AI →
  decisione firmata con scadenza 120 s), audit di ogni decisione, laboratorio di ricerca, server locale.
- **Dashboard** React + Three.js: robot 3D con i 10 stati reali, Control Room; i comandi si firmano nel browser
  con il tuo segreto, l'Executor li verifica. Il passaggio DEMO → REALE non è un comando.
- Autorità: AI = parere · Brain = proposta · Risk Manager/Executor = decisione · Dashboard = richieste.

## 2. Moduli implementati
| Modulo | Cosa fa | Verifica |
|---|---|---|
| M1 Protocollo | decisioni JSON con SHA-256, scadenza, anti-duplicato, scrittura atomica | 23 test + vettori condivisi con MT5 |
| M2 Risk Manager | 25 controlli in ordine fisso; lotto mai modificato (ordine rifiutato, non ridotto); giorno/settimana su ora server; 3 perdite = pausa; kill switch con RIARMA | 57 test, 50 vettori |
| M3 Qualità dati | barre 7 TF e quotazione: buchi, spike, prezzo fermo, barra vecchia, OHLC errati | 17 test + vettori |
| M4 Intermarket | correlazioni con intervalli di confidenza, stabilità, anticipo, divergenze; mai autorizza un trade | 8 test |
| M5 Executor / Guardian / Reconciler / esecuzione | BE +1R, parziale +1,5R, trailing +2R, mai stop allargato; riavvio senza ordini doppi; ritentativi solo sicuri; blocco su anomalie | 49 test + vettori |
| Comandi firmati | HMAC, scadenza ≤ 60 s, anti-replay, lotto entro MaxLotCap, limiti solo più stretti | 30 vettori; firma browser = Python |
| M6 Analisi tecnica | regime con isteresi, BOS/CHOCH, FVG, order block/breaker, sweep, livelli UTC, lettura 7 TF | 27 test, incluso nessun look-ahead |
| M7 Strategy Engine | 18 famiglie (17 attive, MACRO_EVENT senza storico), punteggio trasparente 0-100, fusione dei segnali correlati, segnali opposti = WAIT, ciclo di vita a 13 stadi (APPROVED solo da te) | 7 test, nessun look-ahead per ogni famiglia |
| M8 Laboratorio | esecuzione pessimista con costi, walk-forward, Monte Carlo, confronto col caso, perturbazione, ablation A/B/C, drift, cancello | 11 test su casi calcolati a mano + esecuzione su dati reali |
| M9 News | fasi dell'evento, filtro in MT5, FOMC/NFP/CPI (sorpresa, componenti, revisioni, conferma dalla reazione, nessuna probabilità inventata), fonti, anti prompt-injection | 26 test + vettori |
| M10 AI | Claude Opus 5.5 (parere), Sonnet 5.5 (secondo parere nei casi dubbi), Haiku 5.5 (controllo rapido); JSON a schema fisso; timeout 30 s; dissenso = WAIT; budget giorno/mese; AI assente = solo strategie QUANT_ONLY | 21 test (senza chiamate reali) |
| M11 Servizio + dashboard | solo 127.0.0.1, token, aggiornamenti continui, comandi firmati | 10 + 2 test, prova nel browser senza errori |
| M12 Brain | ciclo completo, hint per il Guardian, registro decisioni | 12 test d'integrazione |

## 3. Risultati della ricerca su dati reali (come va)
Dati: futures oro COMEX (proxy di XAUUSD) H1 luglio 2024 → dicembre 2026 e D1 dal 2000; costi 0,30 $ di spread +
0,10 $ di slittamento per lato; solo risultati fuori campione. Dettagli in `research/RISULTATI_LAB.md`.
- **Nessuna famiglia supera tutti i criteri per la demo.**
- La migliore è **FAILED_BREAKOUT su H1**: 98 trade fuori campione, +0,35 R a trade, profit factor 1,58, batte il
  caso (p = 0,03), Monte Carlo positivo, stabile ai cambi di parametri. Ma: meno di 100 trade, e con 36 prove un
  p = 0,03 può uscire per fortuna; su D1 la stessa idea perde. **Promettente, non provata.**
- Seguono BREAKOUT_RETEST, VOL_EXPANSION, SESSION, TREND_PULLBACK (aspettativa +0,13/+0,20 R, ma non battono il
  caso in modo affidabile). In perdita: VWAP, MOMENTUM, SWEEP_RECLAIM (H1), REVERSAL (D1).
- Tutte le famiglie insieme (H1): 427 trade, +0,12 R a trade, PF 1,21, circa 6 trade a settimana (≈ 1,2 al
  giorno, dentro l'obiettivo 1-3). Sotto la soglia PF 1,25.
- Ablation: filtro regime + bias D1/H4 = nessun miglioramento; **intermarket (DXY) = peggiora** → per la regola C17
  resta solo informativo (non entra nel punteggio).

## 4. Moduli non implementati e perché
- **Strategia su eventi macro (MACRO_EVENT)**: serve un archivio storico del calendario con dati e attese al
  momento dell'uscita; non esiste gratis. Il motore FOMC/NFP/CPI c'è, ma non è ancora collegato alle decisioni live.
- **Breaking news in tempo reale**: le funzioni (fonti, conferma, anti-injection) ci sono; nessun feed collegato
  (quelli affidabili sono a pagamento: da scegliere).
- **Provider AI Google**: solo l'interfaccia; implementato Anthropic.
- **Rendimenti/TIPS (FRED) nelle decisioni live**: giornalieri e in ritardo, usati solo nella ricerca.
- **Regola C12 "2 chiusure M5 coerenti dopo la notizia"**: non implementata; c'è il blocco 15/5 minuti e, se lo
  attivi, anche nella fase di stabilizzazione.
- **Backtest dentro il tester MT5**: il Brain è in Python (C19), quindi il tester MT5 prova solo Executor/Guardian;
  le strategie si provano nel laboratorio Python.

## 5. Errori e rischi aperti
1. **Codice MQL5 mai compilato** (qui non c'è MetaTrader): possibili errori di compilazione da sistemare.
2. **Chiamata reale all'AI mai eseguita** (nessuna chiave qui): formato verificato, risposta reale no.
3. **Dati della ricerca = futures, non lo spot del tuo broker**: rifare il laboratorio con `--mt5 XAUUSD`.
4. Storico intraday corto (2,4 anni H1): pochi trade per famiglia, statistiche deboli.
5. Dashboard provata con dati simulati, non con MT5 vero.
6. L'ora server del broker per il Brain è stimata dal tick (arrotondata alla mezz'ora): da controllare il primo giorno.

## 6. Dipendenze e API
Python 3.11+ (numpy, pandas, pyarrow, MetaTrader5, anthropic), Node 20+ (React, Three.js, Vite), MetaTrader 5.
Dati: broker MT5 (live), Yahoo Finance e FRED (solo ricerca, gratuiti, non ufficiali/ritardati), calendario MT5.
AI: API Anthropic (a pagamento; budget predefinito 2 $/giorno, 30 $/mese).

## 7. Installazione e avvio
Passi completi in `03_AVVIO_E_COLLAUDO.md`: test → copia in MT5 → compila → `XAI_SelfTest` → Executor in demo →
servizio Python → dashboard → laboratorio sui dati del broker → prove di collaudo.

## 8. Checklist DEMO → REALE (tutte obbligatorie)
- [ ] `XAI_Executor` e `XAI_SelfTest` compilati con 0 errori; autotest 0 FAIL.
- [ ] Laboratorio rifatto sui dati del broker: almeno una famiglia con "Esito DEMO".
- [ ] Demo ≥ 8 settimane e ≥ 40 trade a parametri fermi.
- [ ] Aspettativa in demo ≥ 50% di quella fuori campione; nessun allarme di drift.
- [ ] Zero ordini doppi, zero posizioni senza stop, zero violazioni del lotto (`XAI_trades.csv`, `XAI_events.csv`).
- [ ] Prove superate: riavvio VPS con posizione, Python spento, rete staccata, stop spostato a mano, notizia ad
      alto impatto, AI spenta/senza budget, kill switch e riarmo.
- [ ] Slippage e rifiuti reali accettabili per sessione (statistiche di esecuzione).
- [ ] Tu sposti la strategia in `InpApprovedStrategies` (APPROVED solo da te) e imposti `InpAllowRealAccount=true`.
- [ ] Primo periodo reale con il lotto minimo.
