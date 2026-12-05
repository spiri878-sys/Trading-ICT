# Risultati del laboratorio di ricerca (dati reali)

Generato da `scripts/research_run.py` in 879 s. Dati: storico del broker esportato da MT5 (XAUUSD, cartella /tmp/claude-0/s/682887685309/scratchpad/broker_csv), regola oraria colonna utc, nessun driver intermarket. Costi: spread 0,30 $ + slittamento 0,10 $ per lato. Ingresso all'apertura della barra dopo il segnale; se stop e target sono toccati nella stessa barra vince lo stop. Solo risultati **fuori campione** (walk-forward ancorato, 4 finestre, R:R scelto solo sul passato).

Criteri per passare in DEMO (docs/02): >=200 trade OOS, aspettativa >0,10R, PF >1,25, >=70% anni positivi, batte il caso p<0,05, Monte Carlo p5 >0, >=70% varianti di parametri positive.

Attenzione ai test multipli: 18 famiglie x 2 timeframe = 36 prove; con p<0,05 ci si aspetta circa 2 'successi' per puro caso. Un p del caso di 0,03 su una sola famiglia NON basta da solo (Bonferroni: servirebbe p<0,0014). Trade OOS = 0 significa che nel primo periodo di prova la famiglia ha dato meno di 15 trade: campione troppo piccolo per scegliere i parametri, non un risultato.

## Timeframe 1h — 109607 barre, 2008-01-02 → 2026-10-19

| Famiglia | Trade tutto il periodo (in campione) | Aspett. R in campione | Trade OOS | Win% | Aspett. R | PF | Max DD R | Anni + | p caso | MC p5 R | Varianti + | Esito | Criteri mancati |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ORDER_BLOCK | 186 | -0.01 | 111 | 41 | 0.05 | 1.08 | 13.1 | 0.58 | 0.20 | -17.7 | 1.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5 |
| TREND_CONTINUATION | 881 | -0.01 | 538 | 42 | 0.03 | 1.06 | 23.5 | 0.58 | 0.10 | -29.8 | 1.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5 |
| BREAKER | 42 | -0.14 | 24 | 46 | 0.03 | 1.06 | 4.5 | 0.55 | 0.32 | -8.9 | 0.89 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5 |
| VOL_EXPANSION | 702 | -0.03 | 443 | 34 | -0.00 | 1.00 | 44.0 | 0.50 | 0.18 | -50.6 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| FVG | 279 | -0.02 | 182 | 36 | -0.00 | 1.00 | 11.1 | 0.33 | 0.23 | -29.8 | 0.33 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| REVERSAL | 742 | -0.01 | 428 | 40 | -0.03 | 0.95 | 36.6 | 0.42 | 0.40 | -51.4 | 0.33 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| BREAKOUT | 952 | 0.00 | 680 | 31 | -0.04 | 0.95 | 61.5 | 0.50 | 0.35 | -90.5 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| FAILED_BREAKOUT | 1196 | -0.05 | 723 | 36 | -0.05 | 0.92 | 66.9 | 0.42 | 0.17 | -97.0 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| TREND_PULLBACK | 1701 | -0.06 | 1047 | 37 | -0.05 | 0.92 | 98.4 | 0.25 | 0.42 | -125.7 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| SESSION | 2028 | -0.04 | 1407 | 32 | -0.06 | 0.91 | 129.1 | 0.33 | 0.29 | -181.0 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| BREAKOUT_RETEST | 1391 | -0.05 | 854 | 38 | -0.07 | 0.89 | 73.3 | 0.42 | 0.35 | -119.8 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| MEAN_REVERSION | 166 | -0.11 | 100 | 31 | -0.11 | 0.85 | 33.4 | 0.33 | 0.44 | -35.0 | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| MOMENTUM | 595 | -0.13 | 351 | 37 | -0.11 | 0.83 | 43.1 | 0.25 | 0.66 | -76.4 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| VWAP | 1179 | -0.09 | 958 | 28 | -0.13 | 0.83 | 130.0 | 0.25 | 0.81 | -202.1 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| SWEEP_RECLAIM | 4613 | -0.14 | 2921 | 30 | -0.15 | 0.80 | 463.5 | 0.17 | 0.85 | -560.7 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| RANGE | 401 | -0.23 | 243 | 33 | -0.18 | 0.75 | 56.8 | 0.25 | 0.88 | -76.1 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| MACRO_EVENT | 0 | - | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| INTERMARKET | 0 | - | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |

Ablation sul portafoglio di tutte le famiglie (parte fuori campione, R:R 2):

| Variante | Trade | Aspett. R | PF | Max DD R | Trade/settimana |
|---|---|---|---|---|---|
| A_tecnica | 3432 | -0.12 | 0.83 | 421.4 | 5.87 |
| B_tecnica+regime+HTF | 3698 | -0.09 | 0.87 | 386.8 | 6.32 |
| C_B+intermarket | 3698 | -0.09 | 0.87 | 386.8 | 6.32 |

