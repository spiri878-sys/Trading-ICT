# Memoria storica di mercato (generato da scripts/build_memory.py)

Casi = ogni segnale grezzo di ogni famiglia, esito con il modello pessimista del laboratorio (costi, stop prima del target). Uno alla volta per famiglia. NON sono risultati di trading: sono la base per il confronto con i casi simili. Le fonti non vengono mai mescolate.

## COMEX_FUTURES · GC=F · H1
futures oro COMEX GC=F da Yahoo (strumento diverso: solo ricerca aggiuntiva)  
barre 2024-07-15 04:00:00 → 2026-12-04 20:00:00 (13768), casi 3177 (risolti 3176), eventi di struttura 9690

| Famiglia | Dir | Casi | Positivi | Aspettativa R | PF | DD max R | IC 90% | Affidabilità |
|---|---|---|---|---|---|---|---|---|
| BREAKER | SELL | 8 | 1 | -0.646 | 0.27 | 5.17 | [-1.021, 0.092] | INSUFFICIENTE |
| BREAKER | BUY | 7 | 2 | -0.171 | 0.76 | 2.04 | [-1.013, 0.674] | INSUFFICIENTE |
| BREAKOUT | SELL | 70 | 16 | -0.360 | 0.54 | 34.62 | [-0.594, -0.125] | INDICATIVO |
| BREAKOUT | BUY | 96 | 36 | +0.070 | 1.11 | 13.33 | [-0.175, 0.31] | NON_SIGNIFICATIVO |
| BREAKOUT_RETEST | SELL | 111 | 37 | -0.056 | 0.92 | 19.92 | [-0.271, 0.163] | NON_SIGNIFICATIVO |
| BREAKOUT_RETEST | BUY | 151 | 68 | +0.216 | 1.39 | 7.17 | [0.024, 0.404] | INDICATIVO |
| FAILED_BREAKOUT | SELL | 249 | 91 | +0.029 | 1.05 | 19.82 | [-0.113, 0.18] | NON_SIGNIFICATIVO |
| FAILED_BREAKOUT | BUY | 157 | 54 | -0.048 | 0.93 | 27.55 | [-0.227, 0.129] | NON_SIGNIFICATIVO |
| FVG | SELL | 11 | 5 | +0.385 | 1.76 | 2.58 | [-0.341, 1.161] | INSUFFICIENTE |
| FVG | BUY | 28 | 10 | -0.086 | 0.87 | 6.1 | [-0.484, 0.328] | INSUFFICIENTE |
| MEAN_REVERSION | SELL | 25 | 7 | -0.281 | 0.63 | 8.16 | [-0.67, 0.153] | INSUFFICIENTE |
| MEAN_REVERSION | BUY | 18 | 5 | -0.090 | 0.88 | 9.15 | [-0.672, 0.516] | INSUFFICIENTE |
| MOMENTUM | SELL | 59 | 21 | +0.041 | 1.06 | 8.56 | [-0.261, 0.345] | NON_SIGNIFICATIVO |
| MOMENTUM | BUY | 65 | 25 | +0.027 | 1.04 | 11.88 | [-0.254, 0.322] | NON_SIGNIFICATIVO |
| ORDER_BLOCK | SELL | 14 | 6 | +0.181 | 1.31 | 6.15 | [-0.376, 0.822] | INSUFFICIENTE |
| ORDER_BLOCK | BUY | 18 | 8 | +0.260 | 1.46 | 3.06 | [-0.286, 0.807] | INSUFFICIENTE |
| RANGE | SELL | 85 | 25 | -0.201 | 0.72 | 27.62 | [-0.451, 0.054] | NON_SIGNIFICATIVO |
| RANGE | BUY | 37 | 8 | -0.504 | 0.35 | 18.65 | [-0.754, -0.234] | INDICATIVO |
| REVERSAL | SELL | 61 | 20 | -0.174 | 0.72 | 12.76 | [-0.413, 0.075] | NON_SIGNIFICATIVO |
| REVERSAL | BUY | 52 | 23 | +0.111 | 1.23 | 4.03 | [-0.171, 0.394] | NON_SIGNIFICATIVO |
| SESSION | SELL | 196 | 74 | +0.071 | 1.11 | 17.7 | [-0.093, 0.24] | NON_SIGNIFICATIVO |
| SESSION | BUY | 259 | 88 | -0.047 | 0.93 | 28.03 | [-0.189, 0.092] | NON_SIGNIFICATIVO |
| SWEEP_RECLAIM | SELL | 463 | 157 | -0.057 | 0.92 | 58.75 | [-0.161, 0.048] | NON_SIGNIFICATIVO |
| SWEEP_RECLAIM | BUY | 412 | 142 | +0.025 | 1.04 | 36.56 | [-0.109, 0.161] | NON_SIGNIFICATIVO |
| TREND_CONTINUATION | SELL | 50 | 19 | -0.050 | 0.92 | 9.3 | [-0.325, 0.241] | NON_SIGNIFICATIVO |
| TREND_CONTINUATION | BUY | 93 | 42 | +0.168 | 1.32 | 8.03 | [-0.05, 0.396] | NON_SIGNIFICATIVO |
| TREND_PULLBACK | SELL | 110 | 41 | +0.061 | 1.1 | 11.61 | [-0.154, 0.281] | NON_SIGNIFICATIVO |
| TREND_PULLBACK | BUY | 160 | 57 | +0.002 | 1.0 | 17.68 | [-0.17, 0.187] | NON_SIGNIFICATIVO |
| VOL_EXPANSION | SELL | 58 | 18 | -0.156 | 0.77 | 12.95 | [-0.409, 0.117] | NON_SIGNIFICATIVO |
| VOL_EXPANSION | BUY | 53 | 23 | +0.169 | 1.29 | 8.13 | [-0.147, 0.488] | NON_SIGNIFICATIVO |

