# Risultati del laboratorio di ricerca (dati reali)

Generato da `scripts/research_run.py` in 864 s. Dati: storico del broker esportato da MT5 (XAUUSD, cartella /tmp/claude-0/s/682887685309/scratchpad/broker_csv), regola oraria colonna utc, nessun driver intermarket. Costi: spread 0.12 $ + slittamento 0.05 $ per lato + commissione 0.07 $ a operazione. Ingresso all'apertura della barra dopo il segnale; se stop e target sono toccati nella stessa barra vince lo stop. Solo risultati **fuori campione** (walk-forward ancorato, 4 finestre, R:R scelto solo sul passato).

Criteri per passare in DEMO (docs/02): >=200 trade OOS, aspettativa >0,10R, PF >1,25, >=70% anni positivi, batte il caso p<0,05, Monte Carlo p5 >0, >=70% varianti di parametri positive.

Attenzione ai test multipli: 18 famiglie x 2 timeframe = 36 prove; con p<0,05 ci si aspetta circa 2 'successi' per puro caso. Un p del caso di 0,03 su una sola famiglia NON basta da solo (Bonferroni: servirebbe p<0,0014). Trade OOS = 0 significa che nel primo periodo di prova la famiglia ha dato meno di 15 trade: campione troppo piccolo per scegliere i parametri, non un risultato.

## Timeframe 1h — 109607 barre, 2008-01-02 → 2026-10-19

| Famiglia | Trade tutto il periodo (in campione) | Aspett. R in campione | Trade OOS | Win% | Aspett. R | PF | Max DD R | Anni + | p caso | MC p5 R | Varianti + | Esito | Criteri mancati |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ORDER_BLOCK | 186 | 0.02 | 111 | 41 | 0.07 | 1.13 | 11.7 | 0.58 | 0.23 | -15.0 | 1.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5 |
| BREAKER | 42 | -0.11 | 24 | 46 | 0.06 | 1.10 | 4.2 | 0.55 | 0.33 | -8.4 | 0.89 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5 |
| TREND_CONTINUATION | 881 | 0.01 | 538 | 42 | 0.05 | 1.10 | 17.2 | 0.67 | 0.13 | -18.9 | 1.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5 |
| FVG | 279 | 0.01 | 182 | 37 | 0.03 | 1.05 | 9.2 | 0.50 | 0.27 | -24.4 | 0.56 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| VOL_EXPANSION | 702 | 0.00 | 443 | 34 | 0.03 | 1.04 | 34.9 | 0.50 | 0.24 | -38.8 | 0.22 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| BREAKOUT | 952 | 0.04 | 680 | 31 | -0.00 | 0.99 | 45.4 | 0.50 | 0.39 | -69.1 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| REVERSAL | 742 | 0.02 | 428 | 40 | -0.00 | 0.99 | 30.9 | 0.50 | 0.43 | -42.7 | 0.33 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| FAILED_BREAKOUT | 1196 | -0.01 | 723 | 36 | -0.01 | 0.98 | 47.5 | 0.50 | 0.26 | -70.6 | 0.22 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| SESSION | 2028 | -0.00 | 1407 | 32 | -0.02 | 0.97 | 76.9 | 0.42 | 0.39 | -125.1 | 0.22 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| TREND_PULLBACK | 1701 | -0.03 | 1047 | 37 | -0.03 | 0.96 | 78.9 | 0.33 | 0.52 | -98.5 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| BREAKOUT_RETEST | 1391 | -0.01 | 854 | 38 | -0.03 | 0.95 | 52.5 | 0.42 | 0.45 | -90.0 | 0.22 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| MEAN_REVERSION | 166 | -0.06 | 100 | 31 | -0.06 | 0.92 | 30.1 | 0.42 | 0.48 | -31.1 | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| MOMENTUM | 595 | -0.10 | 351 | 37 | -0.08 | 0.88 | 32.6 | 0.33 | 0.76 | -65.5 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| VWAP | 1178 | -0.05 | 958 | 28 | -0.09 | 0.88 | 93.7 | 0.25 | 0.88 | -165.7 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| SWEEP_RECLAIM | 4612 | -0.09 | 2921 | 30 | -0.10 | 0.86 | 342.0 | 0.25 | 0.93 | -422.4 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| RANGE | 401 | -0.20 | 243 | 33 | -0.14 | 0.80 | 50.0 | 0.25 | 0.90 | -68.1 | 0.00 | NO | expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| MACRO_EVENT | 0 | - | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |
| INTERMARKET | 0 | - | 0 | - | - | - | - | - | - | - | 0.00 | NO | n_oos, expectancy_r, pf, years_positive, p_random, mc_p5, perturb_share |

Ablation sul portafoglio di tutte le famiglie (parte fuori campione, R:R 2):

| Variante | Trade | Aspett. R | PF | Max DD R | Trade/settimana |
|---|---|---|---|---|---|
| A_tecnica | 3432 | -0.08 | 0.88 | 293.6 | 5.87 |
| B_tecnica+regime+HTF | 3698 | -0.05 | 0.93 | 262.3 | 6.32 |
| C_B+intermarket | 3698 | -0.05 | 0.93 | 262.3 | 6.32 |

