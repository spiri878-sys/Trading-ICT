# Prove di resistenza, lotto 0,01 (risultati in dollari)

TUTTE le prove, in DOLLARI con lotto 0,01 (1 oncia: 1 $ di movimento = 1 $), per ogni strategia candidata.

Prove (uguali per tutte):
  A. risultato per periodo 2012-19 / 2020-22 / 2023-26 e per anno, costi Vantage fissi 0,29 $ a operazione
  B. costi raddoppiati (0,58 $)
  C. ingresso ritardato di una barra (esecuzione lenta)
  D. parametri vicini (la strategia non deve dipendere da un numero preciso)
  E. Monte Carlo: 10.000 anni simulati rimescolando le operazioni 2020-26
  F. solo acquisti / solo vendite
  G. 2026 con lo spread VERO del conto Vantage (colonna spread dell'export MT5)
Verdetto, regole fissate PRIMA dei risultati:
  TIENE      = positiva in tutti e 3 i periodi (A) + costi doppi positiva 2020-26 (B) + ritardo positiva 2020-26 (C)
               + almeno 60% dei parametri vicini positivi 2020-26 (D) + probabilita' di anno in perdita < 30% (E)
  DEBOLE     = positiva dal 2020 (A, B o C almeno A) ma non regge tutto il resto
  NON TIENE  = tutto il resto

| Strategia | Verdetto | 2012-19 $ | 2020-22 $ | 2023-26 $ | op/giorno | perdita max dal picco $ | anno in perdita (prob.) | costi x2 dal 2020 $ | ritardo dal 2020 $ | vicini + |
|---|---|---|---|---|---|---|---|---|---|---|
| NY_ORB (col trend D1+H4) | **DEBOLE** | -95 | 122 | 1350 | 0.23 | 259 | 0.096 | 1379 | 1980 | 100 |
| PULLBACK_EMA20 (col trend D1+H4) | **DEBOLE** | -472 | 54 | 1234 | 0.98 | 653 | 0.264 | 721 | 1320 | 74 |
| TREND_FOLLOW_H4 (N55, stop 3 ATR) | **DEBOLE** | 523 | 202 | 375 | 0.12 | 689 | 0.413 | 515 | -165 | 100 |
| ORDER_BLOCK H1 (motore del bot, col trend D1) | **DEBOLE** | -4 | 18 | 516 | 0.02 | 69 | 0.253 | 521 | non provato | non provato |
| VOL_EXPANSION H1 (motore del bot, col trend D1) | **DEBOLE** | -32 | 83 | 185 | 0.08 | 180 | 0.35 | 229 | non provato | non provato |
| BREAKOUT H1 (motore del bot, col trend D1) | **DEBOLE** | 41 | 13 | 199 | 0.1 | 293 | 0.403 | 154 | non provato | non provato |
| ASIA_BREAK (col trend D1+H4) | **DEBOLE** | 173 | 32 | 103 | 0.17 | 209 | 0.441 | 68 | 222 | 22 |
| BREAKER H1 (motore del bot, col trend D1) | **DEBOLE** | -9 | 6 | 11 | 0.0 | 51 | None | 15 | non provato | non provato |
| PORTAFOGLIO 3 (ASIA+MOMO+IMPULSE) | **NON TIENE** | -303 | -166 | 2066 | 1.17 | 670 | 0.212 | 1319 | 622 | 100 |
| IMPULSE (col trend D1+H4) | **NON TIENE** | -392 | -230 | 1707 | 1.09 | 969 | 0.276 | 942 | 1149 | 100 |
| PORTAFOGLIO 10 regole col trend | **NON TIENE** | -644 | -511 | 1800 | 2.02 | 1473 | 0.335 | 175 | -2 | 56 |
| TREND_CONTINUATION H1 (motore del bot, col trend D1) | **NON TIENE** | -191 | -72 | 859 | 0.12 | 520 | 0.302 | 721 | non provato | non provato |
| IMPULSE (senza filtro trend) | **NON TIENE** | -1045 | -708 | 1490 | 2.73 | 3010 | 0.426 | -639 | -999 | 11 |
| ASIA_BREAK (senza filtro trend) | **NON TIENE** | -23 | -258 | 1007 | 0.68 | 821 | 0.344 | 408 | 718 | 52 |
| PULLBACK_EMA20 (senza filtro trend) | **NON TIENE** | -1788 | -360 | 998 | 3.16 | 2924 | 0.441 | -1010 | 1154 | 44 |
| MOMO_BREAK (col trend D1+H4) | **NON TIENE** | -201 | -144 | 576 | 0.73 | 713 | 0.405 | 88 | 499 | 89 |
| REVERSAL H1 (motore del bot, col trend D1) | **NON TIENE** | 14 | -62 | 362 | 0.07 | 275 | 0.388 | 265 | non provato | non provato |
| FAILED_BREAKOUT H1 (motore del bot, col trend D1) | **NON TIENE** | -77 | -181 | 473 | 0.17 | 546 | 0.433 | 201 | non provato | non provato |
| TREND_PULLBACK H1 (motore del bot, col trend D1) | **NON TIENE** | -343 | -168 | 386 | 0.23 | 757 | 0.446 | 91 | non provato | non provato |
| ENGULF_PULLBACK (col trend D1+H4) | **NON TIENE** | -712 | -166 | 282 | 1.11 | 1184 | 0.532 | -465 | -719 | 52 |
| MEAN_REV_BB (col trend D1+H4) | **NON TIENE** | 3 | -14 | 22 | 0.06 | 75 | 0.513 | -41 | 26 | 33 |
| MEAN_REVERSION H1 (motore del bot, col trend D1) | **NON TIENE** | 47 | -47 | 32 | 0.02 | 107 | 0.568 | -24 | non provato | non provato |
| BREAKOUT_RETEST H1 (motore del bot, col trend D1) | **NON TIENE** | -146 | -40 | 23 | 0.16 | 273 | 0.527 | -108 | non provato | non provato |
| MOMO_BREAK (senza filtro trend) | **NON TIENE** | -1049 | -543 | 522 | 2.33 | 2631 | 0.501 | -1288 | 184 | 22 |
| SESSION H1 (motore del bot, col trend D1) | **NON TIENE** | 59 | -24 | -13 | 0.25 | 379 | 0.538 | -168 | non provato | non provato |
| FVG H1 (motore del bot, col trend D1) | **NON TIENE** | -10 | -15 | -34 | 0.03 | 136 | 0.57 | -67 | non provato | non provato |
| SWEEP_RECLAIM H1 (motore del bot, col trend D1) | **NON TIENE** | -214 | -532 | 449 | 0.63 | 1166 | 0.536 | -406 | non provato | non provato |
| RANGE H1 (motore del bot, col trend D1) | **NON TIENE** | -119 | -21 | -180 | 0.05 | 341 | 0.704 | -222 | non provato | non provato |
| MEAN_REV_BB (senza filtro trend) | **NON TIENE** | -122 | -41 | -183 | 0.26 | 470 | 0.748 | -383 | -120 | 4 |
| PD_SWEEP (col trend D1+H4) | **NON TIENE** | 93 | -132 | -107 | 0.19 | 524 | 0.629 | -327 | -667 | 33 |
| RSI_PULLBACK (col trend D1+H4) | **NON TIENE** | -524 | -547 | 299 | 1.0 | 1305 | 0.606 | -692 | -411 | 15 |
| MOMENTUM H1 (motore del bot, col trend D1) | **NON TIENE** | -34 | -141 | -149 | 0.07 | 428 | 0.694 | -321 | non provato | non provato |
| NY_ORB (senza filtro trend) | **NON TIENE** | -107 | -152 | -153 | 0.85 | 1171 | 0.535 | -645 | 890 | 19 |
| ASIA_SWEEP (col trend D1+H4) | **NON TIENE** | -183 | -166 | -144 | 0.38 | 657 | 0.637 | -461 | -630 | 15 |
| VWAP H1 (motore del bot, col trend D1) | **NON TIENE** | -2 | -30 | -396 | 0.14 | 602 | 0.71 | -503 | non provato | non provato |
| PD_SWEEP (senza filtro trend) | **NON TIENE** | 57 | -400 | -991 | 1.1 | 1713 | 0.769 | -2497 | -1874 | 0 |
| ENGULF_PULLBACK (senza filtro trend) | **NON TIENE** | -1452 | -787 | -878 | 3.28 | 3967 | 0.727 | -3284 | -1923 | 7 |
| ASIA_SWEEP (senza filtro trend) | **NON TIENE** | -924 | -382 | -2467 | 1.45 | 4090 | 0.948 | -3497 | -2847 | 0 |
| RSI_PULLBACK (senza filtro trend) | **NON TIENE** | -932 | -1175 | -2333 | 3.19 | 5361 | 0.894 | -5084 | -3301 | 0 |
