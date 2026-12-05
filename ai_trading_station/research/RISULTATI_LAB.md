# Risultati del laboratorio di ricerca (dati reali)

Generato da `scripts/research_run.py` in 47 s. Dati: futures oro COMEX (GC=F, Yahoo) come **proxy** di XAUUSD (base e orari diversi dallo spot del broker); DXY come driver intermarket. Costi: spread 0,30 $ + slittamento 0,10 $ per lato. Ingresso all'apertura della barra dopo il segnale; se stop e target sono toccati nella stessa barra vince lo stop. Solo risultati **fuori campione** (walk-forward ancorato, 4 finestre, R:R scelto solo sul passato).

Criteri per passare in DEMO (docs/02): >=200 trade OOS, aspettativa >0,10R, PF >1,25, >=70% anni positivi, batte il caso p<0,05, Monte Carlo p5 >0, >=70% varianti di parametri positive.

Attenzione ai test multipli: 18 famiglie x 2 timeframe = 36 prove; con p<0,05 ci si aspetta circa 2 'successi' per puro caso. Un p del caso di 0,03 su una sola famiglia NON basta da solo (Bonferroni: servirebbe p<0,0014). Trade OOS = 0 significa che nel primo periodo di prova la famiglia ha dato meno di 15 trade: campione troppo piccolo per scegliere i parametri, non un risultato.

## Timeframe 1h — 13768 barre, 2024-07-15 → 2026-12-04

| Famiglia | Trade tutto il periodo (in campione) | Aspett. R in campione | Trade OOS | Win% | Aspett. R | PF | Max DD R | Anni + | p caso | MC p5 R | Varianti + | Esito | Criteri mancati |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FAILED_BREAKOUT | 153 | 0.10 | 98 | 41 | 0.35 | 1.58 | 12.3 | 1.00 | 0.03 | 5.5 | 1.00 | NO | n_oos |
| RANGE | 30 | -0.29 | 15 | 40 | 0.25 | 1.38 | 4.3 | 1.00 | 0.24 | -7.4 | 1.00 | NO | n_oos, p_random, mc_p5 |
| FVG | 36 | 0.04 | 20 | 40 | 0.21 | 1.35 | 6.1 | 0.50 | 0.32 | -7.2 | 1.00 | NO | n_oos, years_positive, p_random, mc_p5 |
| VOL_EXPANSION | 89 | 0.09 | 57 | 37 | 0.20 | 1.33 | 7.5 | 1.00 | 0.20 | -8.8 | 1.00 | NO | n_oos, p_random, mc_p5 |
| BREAKOUT_RETEST | 225 | 0.14 | 143 | 39 | 0.17 | 1.28 | 14.0 | 1.00 | 0.09 | -7.4 | 1.00 | NO | n_oos, p_random, mc_p5 |
| SESSION | 323 | 0.07 | 191 | 32 | 0.16 | 1.23 | 26.5 | 1.00 | 0.10 | -9.7 | 1.00 | NO | n_oos, pf, p_random, mc_p5 |
| TREND_CONTINUATION | 137 | 0.08 | 79 | 47 | 0.15 | 1.30 | 10.2 | 0.50 | 0.15 | -6.3 | 1.00 | NO | n_oos, years_positive, p_random, mc_p5 |
| TREND_PULLBACK | 244 | 0.04 | 140 | 34 | 0.13 | 1.21 | 20.3 | 1.00 | 0.20 | -15.0 | 1.00 | NO | n_oos, pf, p_random, mc_p5 |
| REVERSAL | 90 | 0.06 | 53 | 45 | 0.03 | 1.07 | 5.4 | 0.50 | 0.47 | -10.9 | 1.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5 |
| BREAKOUT | 150 | -0.04 | 91 | 27 | 0.00 | 1.01 | 14.7 | 0.50 | 0.60 | -25.0 | 0.22 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| SWEEP_RECLAIM | 625 | -0.07 | 332 | 27 | -0.06 | 0.92 | 39.9 | 0.50 | 0.66 | -70.1 | 0.44 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| MOMENTUM | 95 | -0.05 | 57 | 33 | -0.09 | 0.86 | 11.1 | 0.00 | 0.71 | -21.9 | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| INTERMARKET | 32 | -0.15 | 11 | 36 | -0.11 | 0.83 | 4.2 | 0.00 | 0.47 | -6.3 | 0.25 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| VWAP | 199 | -0.26 | 120 | 21 | -0.30 | 0.64 | 46.6 | 0.50 | 0.99 | -64.0 | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| MEAN_REVERSION | 7 | 0.66 | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| ORDER_BLOCK | 18 | 0.26 | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| BREAKER | 12 | -0.28 | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| MACRO_EVENT | 0 | - | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |

Ablation sul portafoglio di tutte le famiglie (parte fuori campione, R:R 2):

| Variante | Trade | Aspett. R | PF | Max DD R | Trade/settimana |
|---|---|---|---|---|---|
| A_tecnica | 427 | 0.12 | 1.21 | 25.6 | 5.80 |
| B_tecnica+regime+HTF | 442 | 0.12 | 1.20 | 27.2 | 6.01 |
| C_B+intermarket | 453 | 0.10 | 1.16 | 31.2 | 6.16 |

## Timeframe 1d — 6592 barre, 2000-08-30 → 2026-12-04

| Famiglia | Trade tutto il periodo (in campione) | Aspett. R in campione | Trade OOS | Win% | Aspett. R | PF | Max DD R | Anni + | p caso | MC p5 R | Varianti + | Esito | Criteri mancati |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BREAKOUT | 119 | 0.31 | 64 | 36 | 0.21 | 1.31 | 13.4 | 0.67 | 0.27 | -11.3 | 1.00 | NO | n_oos, years_positive, p_random, mc_p5 |
| TREND_CONTINUATION | 55 | -0.03 | 37 | 46 | 0.11 | 1.24 | 5.9 | 0.50 | 0.29 | -7.0 | 1.00 | NO | n_oos, pf, years_positive, p_random, mc_p5 |
| TREND_PULLBACK | 114 | 0.02 | 81 | 40 | 0.11 | 1.20 | 11.2 | 0.50 | 0.45 | -12.7 | 0.67 | NO | n_oos, pf, years_positive, p_random, mc_p5, perturb_share |
| INTERMARKET | 22 | -0.24 | 7 | 43 | 0.11 | 1.18 | 2.1 | 0.50 | - | - | 0.00 | NO | n_oos, pf, years_positive, p_random, mc_p5, perturb_share |
| SWEEP_RECLAIM | 281 | 0.04 | 165 | 31 | 0.08 | 1.12 | 23.5 | 0.31 | 0.38 | -32.6 | 0.78 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5 |
| VOL_EXPANSION | 63 | -0.14 | 36 | 44 | 0.06 | 1.10 | 7.9 | 0.50 | 0.48 | -10.9 | 0.67 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| FVG | 86 | 0.12 | 38 | 37 | -0.02 | 0.97 | 8.0 | 0.44 | 0.54 | -14.7 | 0.89 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5 |
| BREAKOUT_RETEST | 140 | -0.03 | 89 | 31 | -0.04 | 0.94 | 12.7 | 0.31 | 0.70 | -28.0 | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| FAILED_BREAKOUT | 75 | -0.11 | 56 | 32 | -0.12 | 0.82 | 15.1 | 0.50 | 0.79 | -24.1 | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| REVERSAL | 65 | -0.23 | 34 | 32 | -0.31 | 0.41 | 12.2 | 0.31 | 0.97 | -18.0 | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| MOMENTUM | 35 | -0.30 | 18 | 22 | -0.44 | 0.45 | 7.9 | 0.31 | 0.95 | -15.5 | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| RANGE | 26 | 0.05 | 8 | 25 | -0.57 | 0.25 | 4.7 | 0.20 | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| SESSION | 0 | - | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| MEAN_REVERSION | 4 | -1.02 | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| VWAP | 0 | - | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| ORDER_BLOCK | 9 | -1.11 | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| BREAKER | 8 | -0.00 | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| MACRO_EVENT | 0 | - | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |

Ablation sul portafoglio di tutte le famiglie (parte fuori campione, R:R 2):

| Variante | Trade | Aspett. R | PF | Max DD R | Trade/settimana |
|---|---|---|---|---|---|
| A_tecnica | 260 | -0.02 | 0.97 | 27.5 | 0.33 |
| B_tecnica+regime+HTF | 259 | -0.02 | 0.97 | 24.5 | 0.33 |
| C_B+intermarket | 283 | -0.05 | 0.92 | 27.8 | 0.36 |

