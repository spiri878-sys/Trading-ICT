# Matrice di verifica V3 e criteri di promozione

Regola: **nessun modulo è dichiarato funzionante solo perché compila.** Ogni riga passa a ✅ solo con la prova
indicata, salvata nel repository (log, CSV, report) o allegata da te dopo il test in MT5.

Stati: ⬜ non iniziato · 🟨 prova in Python superata, manca MT5 · ✅ superata in Python **e** MT5/demo · ❌ fallita.

## 1. Matrice requisiti → prova

| Requisito | Prova richiesta | Dove | Stato |
|---|---|---|---|
| Protocollo decisione (schema, hash, scadenza, duplicati, file parziali) | 20 vettori condivisi + hash identico Python/MT5 | `tests/test_xai_protocol.py`, `XAI_SelfTest.mq5` | 🟨 |
| Lotto scelto dall'utente | vettori: lotto mai modificato, rifiuto se fuori passo/min/cap/rischio/margine | `tests/test_xai_risk.py` (`test_fixed_lot_is_never_changed`), `XAI_SelfTest` | 🟨 |
| Risk Manager blocca ordini non validi | 42 casi di preflight (uno per motivo di rifiuto + confini) | `tests/xai_vectors/risk_cases.csv` | 🟨 |
| Limiti giorno/settimana, fuso di azzeramento | cambio giorno 00:00 server, lunedì 00:00 server, depositi non contati | `test_day_and_week_reset_at_server_midnight`, `test_deposit_is_not_profit` | 🟨 |
| Perdite consecutive, kill switch con riarmo manuale | 3 perdite = pausa fino al giorno dopo; kill solo con "RIARMA" | `test_three_losses_pause_until_next_day`, `test_kill_switch_needs_explicit_rearm` | 🟨 |
| 7 timeframe | log + dashboard con ora dell'ultima barra di ogni TF e qualità | M3 | ⬜ |
| Qualità quotazioni | serie con buchi, prezzo fermo, spike, spread anomalo → nessun ingresso | M3 | ⬜ |
| VPS / riavvio | simulazione riavvio MT5 con posizione aperta: zero ordini duplicati, SL/BE ricostruiti | M4 | ⬜ |
| Modifiche manuali / altri EA | stop spostato a mano, posizione chiusa a mano, posizione di altro magic | M4 | ⬜ |
| Execution intelligence | slippage, latenza, rifiuti, fill parziali registrati per fascia oraria | M4 + demo | ⬜ |
| Strategie | backtest individuali e combinati, walk-forward, Monte Carlo, ablation | M5 + M9 | ⬜ |
| Segnali correlati | 3 setup sullo stesso movimento = 1 decisione | M5 | ⬜ |
| Decadimento strategia | drift monitor sospende e avvisa su dati sintetici con regime cambiato | M9 | ⬜ |
| News live | fonti, orari, aggiornamenti verificabili in `XAI_news.csv` | M6 | ⬜ |
| Notizie false / injection | notizie con comandi o fonti non attendibili → marcate, nessun effetto sugli ordini | M6 | ⬜ |
| FOMC/NFP/CPI | scenari su eventi storici point-in-time (serve dataset storico) | M6 | ⬜ |
| AI | timeout, 429, JSON malformato, dissenso → WAIT; posizioni sempre gestite | M7 | ⬜ |
| Dashboard | heartbeat, riconnessione, messaggi persi, token, comandi rifiutati, lotto non modificabile | M8 | ⬜ |
| Frequenza | opportunità e trade per giorno + giorni senza trade con causa | M9 + demo | ⬜ |
| Storico | replay visivo delle decisioni | M8 | ⬜ |

## 2. Criteri di promozione (scritti PRIMA dei test, non si cambiano dopo)

**Strategia da shadow a demo** (su dati fuori campione, costi realistici):
- almeno 200 trade fuori campione (o 100 se la frequenza è bassa, dichiarandolo);
- expectancy netta > 0,10 R e profit factor > 1,25;
- positiva in almeno il 70% degli anni e in walk-forward;
- meglio di ingressi casuali con stesso rischio e stessa uscita (p < 0,05);
- drawdown massimo simulato a rischio 0,25% < 5%;
- Monte Carlo (ordine dei trade, slippage +50%): 5° percentile del risultato > 0.

**Sistema da demo a reale:**
- demo forward di almeno 8 settimane e almeno 40 trade, parametri invariati;
- expectancy demo non inferiore al 50% di quella fuori campione;
- zero ordini duplicati, zero posizioni senza stop, zero violazioni del lotto;
- test di riavvio/disconnessione/AI offline superati sul conto demo;
- kill switch provato almeno una volta;
- conferma esplicita tua (`InpAllowRealAccount=true`).

Se un criterio non è raggiunto, il sistema resta in demo. Nessuna eccezione.
