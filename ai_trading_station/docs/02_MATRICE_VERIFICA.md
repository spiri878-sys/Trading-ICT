# Matrice di verifica e criteri di promozione

Regola: **nessun modulo è dichiarato funzionante solo perché esiste o compila.** Serve il test indicato.

Stati: ⬜ non iniziato · 🟨 test Python superati, manca MT5 · 🟦 solo Python per progetto (servizio locale) e test
superati · ✅ superato anche in MT5/demo · ❌ fallito.

| Requisito | Prova | Dove | Stato |
|---|---|---|---|
| Decisioni firmate, scadenza, duplicati, file parziali | 20 vettori condivisi Python/MT5, hash identico | `tests/test_xai_protocol.py`, `XAI_SelfTest.mq5` | 🟨 |
| Solo XAUUSD negoziabile | EURUSD, XAGUSD, XAUEUR, USDJPY rifiutati; suffissi broker accettati | `risk_cases.csv` | 🟨 |
| Lotto scelto dall'utente mai modificato | test su tutti i casi + rifiuto se passo/min/tetto/rischio/margine non validi | `test_fixed_lot_is_never_changed` | 🟨 |
| Risk Manager blocca ordini non validi | 50 casi, un motivo di rifiuto per caso + confini | `risk_cases.csv` | 🟨 |
| Limiti giorno/settimana con fuso dichiarato | 00:00 server, lunedì 00:00 server, depositi esclusi | `test_xai_risk.py` | 🟨 |
| Perdite consecutive, kill switch | pausa fino al giorno dopo; riarmo solo con "RIARMA" | `test_xai_risk.py` | 🟨 |
| Qualità dati 7 TF e quotazioni | 15 serie (buchi, spike, prezzo fermo, barra vecchia, OHLC errati) + quotazioni | `quality_cases.csv`, `test_xai_quality.py` | 🟨 |
| Correlazioni intermarket | stabilità, cambio di correlazione, anticipo (falsi allarmi ≤ 3%), divergenza, nessun look-ahead, feed esclusi | `test_xai_intermarket.py` (serie sintetiche) | 🟦 |
| Intermarket non autorizza trade | `authorizes_trade` sempre falso | `test_xai_intermarket.py` | 🟦 |
| Dashboard non aggira l'Executor | ordini inesistenti, LIVE non comandabile, firma, scadenza, replay, tetto lotto, limiti solo più stretti | `test_xai_commands.py` | 🟦 |
| Intermarket su dati reali | correlazioni oro/driver su 2,4 anni H1 e 26 anni D1 (Yahoo/FRED, con provenienza); live solo simboli del broker | `datafeed.py`, `RISULTATI_LAB.md` | 🟦 |
| VPS / riavvio | riavvio con posizione aperta: nessun ordine doppio, stop ricostruito dal commento, diario intenti | `test_xai_executor.py` + vettori `reconcile_cases.csv` | 🟨 |
| Modifiche manuali / altri EA | stop allargato a mano (ripristino), chiusura manuale, altro magic non toccato | `test_xai_executor.py` | 🟨 |
| Position Guardian | BE +1R, parziale +1,5R, trailing +2R, mai stop allargato, time stop, invalidazione, notizie, freeze/stop level | `guardian_cases.csv` | 🟨 |
| Execution intelligence | classi retcode, ritentativi solo sicuri, R:R dopo l'esecuzione, statistiche per sessione, blocco anomalie | `test_xai_executor.py` | 🟨 (dati reali solo in demo) |
| Analisi tecnica | regime con isteresi, BOS/CHOCH, FVG, OB/breaker, sweep, livelli UTC, 7 TF; **nessun look-ahead** | `test_xai_ta.py` | 🟦 |
| Strategie | 18 famiglie con ingresso/stop/target/invalidazione; nessun look-ahead per ogni famiglia; fusione segnali correlati | `test_xai_strategies.py` | 🟦 |
| Laboratorio | modello di esecuzione pessimista verificato a mano (TP, SL, entrambi nella barra, gap, costi, BE, limiti) | `test_xai_lab.py` | 🟦 |
| Strategie su dati reali | walk-forward, Monte Carlo, caso, perturbazione, ablation A/B/C | `research/RISULTATI_LAB.md` | 🟦 eseguito: **0 strategie promosse** |
| A/B/C intermarket | confronto fuori campione | `RISULTATI_LAB.md` | 🟦 eseguito: l'intermarket NON migliora (C17: resta fuori dalle decisioni) |
| News, false notizie | fasi (vettori condivisi), filtro calendario MT5, conferma multi-fonte, injection marcata e messa in quarantena | `test_xai_news.py`, `news_phase_cases.csv` | 🟦 + 🟨 |
| FOMC/NFP/CPI | sorpresa, componenti, revisioni, conferma dalla reazione, nessuna probabilità inventata | `test_xai_news.py` | 🟦 (manca archivio storico point-in-time per backtest) |
| AI | timeout, errore, rifiuto, JSON errato, budget, dissenso → WAIT, secondo parere, politica C8 | `test_xai_ai.py` | 🟦 (chiamata reale mai fatta: serve la chiave sul VPS) |
| Brain | dati → decisione firmata valida per l'Executor, commento ≤ 31, kill switch, posizione aperta, news, AI | `test_xai_brain.py` | 🟦 |
| Dashboard e robot | stato reale, token, solo 127.0.0.1, comandi firmati nel browser identici a Python, path traversal | `test_xai_service.py`, `sign.test.ts`, prova nel browser | 🟦 |
| Frequenza | trade/settimana misurati nel laboratorio; in demo dal registro decisioni | `RISULTATI_LAB.md`, `decisions.jsonl` | 🟦 / ⬜ demo |
| Compilazione MT5 + autotest | 0 errori, `XAI_SelfTest` 0 FAIL | sul tuo VPS | ⬜ |
| Demo ≥ 8 settimane | criteri sotto | sul tuo VPS | ⬜ |

## Criteri di promozione (fissati prima dei test)

**Strategia → demo** (fuori campione, costi realistici): ≥ 200 trade (o ≥ 100 dichiarando la bassa frequenza);
expectancy netta > 0,10 R; profit factor > 1,25; positiva in ≥ 70% degli anni e nel walk-forward; meglio di ingressi
casuali con stesso rischio e uscita (p < 0,05); drawdown simulato < 5% a rischio 0,25%; Monte Carlo con slippage +50%:
5° percentile > 0.

**Sistema → reale:** demo ≥ 8 settimane e ≥ 40 trade a parametri fermi; expectancy demo ≥ 50% di quella fuori
campione; zero ordini doppi, zero posizioni senza stop, zero violazioni del lotto; test di riavvio, disconnessione e
AI offline superati in demo; kill switch provato; `InpAllowRealAccount=true` impostato dall'utente.
