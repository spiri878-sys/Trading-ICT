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
| Intermarket su dati reali | correlazioni con timestamp e fonte su dati del broker | M4 + dati | ⬜ |
| VPS / riavvio | riavvio con posizione aperta: zero ordini doppi, stop ricostruiti | M5 Reconciler | ⬜ |
| Modifiche manuali / altri EA | stop spostato a mano, chiusura manuale, altro magic | M5 | ⬜ |
| Execution intelligence | slippage, latenza, rifiuti per fascia oraria | M5 + demo | ⬜ |
| Strategie | backtest individuali e combinati, walk-forward, Monte Carlo, ablation | Lab | ⬜ |
| A/B/C intermarket e news | confronto fuori campione | Lab | ⬜ |
| News live, false notizie | fonti/orari verificabili; injection marcata e senza effetto | M6 | ⬜ |
| FOMC/NFP/CPI | scenari su archivio point-in-time | M6 | ⬜ |
| AI | timeout, 429, JSON errato, dissenso → WAIT | M7 | ⬜ |
| Dashboard e robot | stato reale, heartbeat, riconnessione, messaggi persi | M8 | ⬜ |
| Frequenza | opportunità/trade per giorno e giorni senza trade con causa | Lab + demo | ⬜ |
| Replay decisioni | grafico con decisioni e motivi | M8 | ⬜ |

## Criteri di promozione (fissati prima dei test)

**Strategia → demo** (fuori campione, costi realistici): ≥ 200 trade (o ≥ 100 dichiarando la bassa frequenza);
expectancy netta > 0,10 R; profit factor > 1,25; positiva in ≥ 70% degli anni e nel walk-forward; meglio di ingressi
casuali con stesso rischio e uscita (p < 0,05); drawdown simulato < 5% a rischio 0,25%; Monte Carlo con slippage +50%:
5° percentile > 0.

**Sistema → reale:** demo ≥ 8 settimane e ≥ 40 trade a parametri fermi; expectancy demo ≥ 50% di quella fuori
campione; zero ordini doppi, zero posizioni senza stop, zero violazioni del lotto; test di riavvio, disconnessione e
AI offline superati in demo; kill switch provato; `InpAllowRealAccount=true` impostato dall'utente.
