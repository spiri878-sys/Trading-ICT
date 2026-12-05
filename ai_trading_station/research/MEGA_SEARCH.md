# MEGA RICERCA ingressi oro (SOLO RICERCA)

```
MEGA RICERCA: ~60 metodologie d'ingresso (Wyckoff, price action, indicatori classici, livelli, ICT, sessioni)
sull'oro M15 e H1, con filtri di trend/sessione e 4 obiettivi. SOLO RICERCA.

Regole (lato acquisto; la vendita e' lo specchio). Tutto con barre CHIUSE, ingresso all'apertura della barra dopo.
  WYCKOFF  SPRING/UPTHRUST (falsa rottura del range di 96 barre con volume tick sotto la media, chiusura dentro),
           SOS_LPS (rottura del range con volume > 1,5x, poi ritorno sul bordo che tiene), CLIMAX (volume > 3x,
           coda lunga all'estremo di 20 barre), ABSORB (volume alto, candela piccola al minimo di 20 barre)
  PRICE ACTION  PIN_BAR, INSIDE_BREAK, ENGULF_LEVEL, TURTLE_SOUP (2B), NR7_BREAK, THREE_BAR, OUTSIDE_REV, ROUND_10
  INDICATORI  MACD_CROSS, MACD_ZERO, STOCH_CROSS, RSI2 (Connors, col trend EMA200), RSI_DIV, BB_SQUEEZE, BB_REVERT,
           KELTNER, DONCHIAN20 (=MOMO_BREAK), DONCHIAN55 (Turtle), SUPERTREND, ICHI_TK, KUMO_BREAK, PSAR, DI_CROSS,
           CCI_100, WILLR, EMA_9_21, EMA_20_50, HEIKIN, ZSCORE_REV
  LIVELLI  PIVOT_S1 (rimbalzo), PIVOT_R1 (rottura), CAMA_L3 (rimbalzo Camarilla), CAMA_H4 (rottura), PDH_BREAK,
           PWH_BREAK (massimo settimana prima), LONDON_ORB, LW_VOLBREAK (Larry Williams), FIB618_PD, VWAP_RECLAIM,
           VWAP_2SD (rimbalzo dalla banda)
  ICT/SESSIONI  FVG_RETEST, OB_RETEST, SWEEP_MSS, BOS, OTE, SILVER_BULLET, NY_ORB, ASIA_BREAK, ASIA_SWEEP, PD_SWEEP,
           PULLBACK_EMA20
Stop: strutturale (minimo/massimo delle ultime 6 barre +/- 0,1 ATR, tra 0,5 e 3 ATR) o quello della regola.
Filtri: none, d1, d1_h4, killzone (2-5 e 7-11 NY), kz_d1. Obiettivi 1/1,5/2/3 R; chiusura dopo 8 ore.
Costi 0,29 $ a giro a 4000 $ (proporzionali). Criteri FISSATI PRIMA (severi perche' si provano ~2.400 combinazioni):
  scoperta 2012-19 >= +0,05 R e n >= 150; conferma 2020-22 >= +0,05 R e n >= 50; con costi DOPPI ancora > 0 in
  entrambi; poi portafoglio scelto SOLO su scoperta+conferma; la prova finale 2023-26 si guarda alla fine.

Uso: python scripts/mega_search.py --dir CARTELLA_CSV -> research/mega_search.json + research/MEGA_SEARCH.md

```

## M15: 1072 combinazioni, passano i criteri: 23
regola           filtro    tp  | scoperta n  op/g  R(x1)  R(x2) | conferma R(x1) R(x2) | FINALE n op/g R(x1) R(x2) anni+
CAMA_H4          d1_h4     3.0 |   769  0.37 +0.136 +0.113 | +0.139 +0.115 | 496 0.5 +0.118 +0.089 2/4
BB_SQUEEZE       kz_d1     3.0 |  1039   0.5 +0.119 +0.066 | +0.088 +0.069 | 438 0.45 -0.018 -0.042 2/4
CAMA_H4          killzone  3.0 |  1386  0.66 +0.080 +0.052 | +0.087 +0.059 | 711 0.72 +0.003 -0.020 2/4
HEIKIN           kz_d1     2.0 |   846  0.41 +0.107 +0.060 | +0.083 +0.051 | 383 0.39 +0.044 +0.015 3/4
THREE_BAR        kz_d1     3.0 |   258  0.12 +0.089 +0.072 | +0.097 +0.051 | 146 0.15 -0.041 -0.054 1/4
CAMA_H4          d1        3.0 |   960  0.46 +0.123 +0.101 | +0.075 +0.050 | 627 0.64 +0.071 +0.050 2/4
ASIA_BREAK       d1_h4     3.0 |   440  0.21 +0.132 +0.073 | +0.066 +0.049 | 193 0.2 +0.022 -0.001 2/4
PIVOT_R1         killzone  3.0 |  1551  0.74 +0.079 +0.045 | +0.098 +0.076 | 769 0.78 +0.096 +0.068 3/4
HEIKIN           kz_d1     3.0 |   846  0.41 +0.091 +0.043 | +0.089 +0.056 | 383 0.39 +0.063 +0.036 3/4
CCI_100          kz_d1     3.0 |  2262  1.08 +0.084 +0.045 | +0.064 +0.042 | 1086 1.1 +0.040 +0.011 2/4
NR7_BREAK        kz_d1     2.0 |  1281  0.61 +0.088 +0.038 | +0.119 +0.079 | 586 0.59 +0.054 +0.028 2/4
ASIA_BREAK       d1_h4     1.5 |   440  0.21 +0.073 +0.037 | +0.117 +0.088 | 193 0.2 -0.018 -0.046 2/4
SWEEP_MSS        kz_d1     3.0 |   783  0.38 +0.061 +0.035 | +0.070 +0.053 | 378 0.38 -0.035 -0.061 1/4
LW_VOLBREAK      kz_d1     3.0 |   482  0.23 +0.124 +0.103 | +0.062 +0.035 | 337 0.34 +0.226 +0.189 3/4
CAMA_H4          d1_h4     2.0 |   769  0.37 +0.110 +0.091 | +0.058 +0.035 | 496 0.5 +0.063 +0.033 2/4
THREE_BAR        kz_d1     2.0 |   258  0.12 +0.114 +0.097 | +0.093 +0.030 | 146 0.15 -0.031 -0.044 2/4
PSAR             kz_d1     3.0 |  2059  0.99 +0.100 +0.063 | +0.060 +0.027 | 1031 1.04 +0.025 -0.006 2/4
CAMA_H4          killzone  2.0 |  1386  0.66 +0.056 +0.028 | +0.057 +0.026 | 711 0.72 -0.018 -0.041 2/4
ICHI_TK          kz_d1     2.0 |   453  0.22 +0.070 +0.021 | +0.155 +0.136 | 266 0.27 +0.096 +0.067 2/4
NR7_BREAK        kz_d1     1.5 |  1281  0.61 +0.085 +0.038 | +0.054 +0.020 | 586 0.59 +0.005 -0.025 2/4
PWH_BREAK        killzone  1.0 |   751  0.36 +0.057 +0.023 | +0.055 +0.013 | 342 0.35 +0.004 -0.023 2/4
NR7_BREAK        kz_d1     3.0 |  1281  0.61 +0.059 +0.011 | +0.168 +0.132 | 586 0.59 +0.040 +0.014 3/4
SILVER_BULLET    kz_d1     3.0 |   425   0.2 +0.075 +0.005 | +0.247 +0.203 | 193 0.2 +0.086 -0.071 3/4

PORTAFOGLIO M15 (scelto solo su 2012-22 con costi doppi): [('CAMA_H4', 'd1_h4', 3.0), ('BB_SQUEEZE', 'kz_d1', 3.0), ('HEIKIN', 'kz_d1', 2.0), ('THREE_BAR', 'kz_d1', 3.0), ('ASIA_BREAK', 'd1_h4', 3.0), ('PIVOT_R1', 'killzone', 3.0), ('CCI_100', 'kz_d1', 3.0), ('NR7_BREAK', 'kz_d1', 2.0), ('LW_VOLBREAK', 'kz_d1', 3.0), ('PSAR', 'kz_d1', 3.0), ('PWH_BREAK', 'killzone', 1.0), ('SILVER_BULLET', 'kz_d1', 3.0)]
  costi x1: S 2.84/g +0.086 $+1545 8/8 dd 51.9R | C 2.98/g +0.104 $+1111 2/3 dd 63.0R | F 2.89/g +0.023 $+677 2/4 dd 97.0R
  per anno (R, $ a 0,01 lotti): 2010: -8R -32$ (167), 2011: -30R -131$ (661), 2012: +30R +74$ (678), 2013: +175R +517$ (749), 2014: +45R +184$ (781), 2015: +127R +244$ (758), 2016: +29R +141$ (727), 2017: +46R +96$ (773), 2018: +24R +72$ (732), 2019: +33R +217$ (732), 2020: +175R +786$ (710), 2021: -14R +57$ (772), 2022: +82R +269$ (851), 2023: -56R -170$ (775), 2024: +36R +124$ (742), 2025: +116R +1188$ (747), 2026: -30R -464$ (603)
  costi x2: S 2.85/g +0.047 $+934 5/8 dd 93.7R | C 2.99/g +0.071 $+811 2/3 dd 83.4R | F 2.9/g -0.018 $-142 2/4 dd 130.0R
  costi x3: S 2.86/g +0.009 $+382 2/8 dd 187.2R | C 2.99/g +0.044 $+542 2/3 dd 111.6R | F 2.91/g -0.052 $-776 1/4 dd 178.4R

## H1: 1052 combinazioni, passano i criteri: 42
regola           filtro    tp  | scoperta n  op/g  R(x1)  R(x2) | conferma R(x1) R(x2) | FINALE n op/g R(x1) R(x2) anni+
MACD_CROSS       kz_d1     1.0 |   236  0.11 +0.147 +0.120 | +0.131 +0.121 | 89 0.09 +0.046 +0.023 2/4
INSIDE_BREAK     kz_d1     3.0 |   194  0.09 +0.203 +0.190 | +0.126 +0.114 | 85 0.09 +0.059 +0.048 3/4
MACD_CROSS       kz_d1     1.5 |   236  0.11 +0.149 +0.108 | +0.108 +0.096 | 89 0.09 +0.071 +0.047 3/4
ICHI_TK          d1_h4     3.0 |   359  0.17 +0.127 +0.096 | +0.183 +0.166 | 152 0.15 +0.157 +0.088 4/4
ASIA_BREAK       d1_h4     3.0 |   289  0.14 +0.132 +0.107 | +0.119 +0.092 | 122 0.12 +0.054 +0.043 3/4
MACD_CROSS       kz_d1     2.0 |   236  0.11 +0.123 +0.089 | +0.139 +0.127 | 89 0.09 +0.067 +0.042 2/4
INSIDE_BREAK     kz_d1     1.5 |   194  0.09 +0.110 +0.081 | +0.097 +0.087 | 85 0.09 +0.032 +0.023 3/4
CAMA_H4          d1_h4     3.0 |   446  0.21 +0.090 +0.077 | +0.100 +0.080 | 286 0.29 +0.149 +0.140 4/4
ICHI_TK          d1        3.0 |   408   0.2 +0.105 +0.076 | +0.152 +0.135 | 181 0.18 +0.111 +0.053 3/4
MACD_ZERO        kz_d1     3.0 |   169  0.08 +0.089 +0.076 | +0.256 +0.245 | 81 0.08 +0.189 +0.177 3/4
ICHI_TK          d1_h4     2.0 |   359  0.17 +0.097 +0.069 | +0.164 +0.145 | 152 0.15 +0.140 +0.087 4/4
MACD_CROSS       d1_h4     1.5 |   288  0.14 +0.108 +0.074 | +0.082 +0.069 | 126 0.13 -0.020 -0.041 3/4
MACD_CROSS       kz_d1     3.0 |   236  0.11 +0.104 +0.066 | +0.149 +0.136 | 89 0.09 +0.128 +0.103 4/4
PIVOT_R1         kz_d1     3.0 |   291  0.14 +0.089 +0.077 | +0.075 +0.065 | 164 0.17 +0.132 +0.122 4/4
MACD_CROSS       d1_h4     2.0 |   288  0.14 +0.096 +0.063 | +0.099 +0.086 | 126 0.13 -0.006 -0.028 2/4
ASIA_BREAK       d1_h4     2.0 |   289  0.14 +0.095 +0.074 | +0.088 +0.062 | 122 0.12 +0.079 +0.069 3/4
MACD_CROSS       d1_h4     3.0 |   288  0.14 +0.095 +0.057 | +0.085 +0.071 | 126 0.13 +0.060 +0.038 2/4
MACD_ZERO        kz_d1     2.0 |   169  0.08 +0.069 +0.057 | +0.201 +0.190 | 81 0.08 +0.131 +0.120 3/4
ICHI_TK          d1_h4     1.5 |   359  0.17 +0.088 +0.057 | +0.217 +0.202 | 152 0.15 +0.138 +0.098 4/4
INSIDE_BREAK     kz_d1     2.0 |   194  0.09 +0.145 +0.132 | +0.067 +0.057 | 85 0.09 +0.029 +0.007 3/4
ASIA_BREAK       kz_d1     3.0 |   397  0.19 +0.079 +0.057 | +0.143 +0.120 | 161 0.16 +0.036 +0.025 3/4
ASIA_BREAK       d1        3.0 |   399  0.19 +0.079 +0.056 | +0.142 +0.119 | 170 0.17 +0.029 +0.019 3/4
PIVOT_R1         d1_h4     3.0 |   519  0.25 +0.069 +0.056 | +0.106 +0.096 | 328 0.33 +0.111 +0.102 4/4
KUMO_BREAK       d1_h4     2.0 |   528  0.25 +0.068 +0.051 | +0.110 +0.069 | 257 0.26 +0.034 +0.008 3/4
LONDON_ORB       kz_d1     2.0 |   557  0.27 +0.092 +0.071 | +0.071 +0.051 | 232 0.24 +0.097 +0.076 3/4
PIVOT_R1         d1        3.0 |   630   0.3 +0.082 +0.069 | +0.060 +0.050 | 399 0.4 +0.074 +0.065 4/4
ICHI_TK          d1        2.0 |   408   0.2 +0.076 +0.048 | +0.130 +0.112 | 181 0.18 +0.086 +0.041 3/4
LONDON_ORB       kz_d1     3.0 |   557  0.27 +0.087 +0.062 | +0.086 +0.045 | 232 0.24 +0.063 +0.051 3/4
MACD_ZERO        d1_h4     3.0 |   281  0.13 +0.059 +0.043 | +0.146 +0.135 | 141 0.14 +0.116 +0.104 2/4
CAMA_H4          killzone  3.0 |   835   0.4 +0.058 +0.046 | +0.057 +0.042 | 421 0.43 -0.038 -0.047 0/4
CAMA_H4          d1_h4     2.0 |   446  0.21 +0.061 +0.048 | +0.061 +0.042 | 286 0.29 +0.130 +0.120 4/4
KUMO_BREAK       kz_d1     2.0 |   286  0.14 +0.059 +0.042 | +0.059 +0.047 | 143 0.15 -0.013 -0.045 2/4
CAMA_H4          d1_h4     1.5 |   446  0.21 +0.052 +0.040 | +0.074 +0.046 | 286 0.29 +0.131 +0.123 4/4
KUMO_BREAK       d1_h4     3.0 |   528  0.25 +0.061 +0.039 | +0.144 +0.102 | 257 0.26 +0.070 +0.042 3/4
MACD_ZERO        d1_h4     1.5 |   281  0.13 +0.062 +0.037 | +0.082 +0.071 | 141 0.14 +0.073 +0.062 2/4
ICHI_TK          d1        1.5 |   408   0.2 +0.066 +0.036 | +0.165 +0.150 | 181 0.18 +0.079 +0.044 3/4
KUMO_BREAK       d1_h4     1.5 |   528  0.25 +0.051 +0.034 | +0.101 +0.064 | 257 0.26 +0.001 -0.020 3/4
LONDON_ORB       kz_d1     1.5 |   557  0.27 +0.061 +0.034 | +0.057 +0.033 | 232 0.24 +0.069 +0.058 3/4
ICHI_TK          none      3.0 |  1059  0.51 +0.058 +0.032 | +0.075 +0.060 | 447 0.45 +0.066 +0.015 3/4
MACD_CROSS       d1        1.5 |   604  0.29 +0.070 +0.038 | +0.053 +0.029 | 301 0.3 -0.015 -0.031 2/4
MACD_CROSS       d1        3.0 |   604  0.29 +0.058 +0.024 | +0.081 +0.056 | 301 0.3 +0.018 +0.001 3/4
CAMA_H4          kz_d1     1.0 |   264  0.13 +0.052 +0.043 | +0.058 +0.009 | 160 0.16 +0.078 +0.066 3/4

PORTAFOGLIO H1 (scelto solo su 2012-22 con costi doppi): [('MACD_CROSS', 'kz_d1', 1.0), ('INSIDE_BREAK', 'kz_d1', 3.0), ('ICHI_TK', 'd1_h4', 3.0), ('ASIA_BREAK', 'd1_h4', 3.0), ('MACD_ZERO', 'kz_d1', 3.0), ('KUMO_BREAK', 'd1_h4', 2.0)]
  costi x1: S 0.7/g +0.124 $+955 7/8 dd 28.4R | C 0.74/g +0.086 $+306 2/3 dd 22.0R | F 0.67/g +0.075 $+468 3/4 dd 19.0R
  per anno (R, $ a 0,01 lotti): 2011: -2R +42$ (140), 2012: +44R +271$ (171), 2013: +48R +393$ (188), 2014: +24R +86$ (189), 2015: +40R +80$ (205), 2016: +6R +28$ (181), 2017: +17R +64$ (163), 2018: -11R -48$ (190), 2019: +13R +82$ (172), 2020: +28R +146$ (186), 2021: -4R -22$ (196), 2022: +26R +182$ (200), 2023: -6R -131$ (177), 2024: +22R +232$ (174), 2025: +29R +299$ (188), 2026: +5R +68$ (127)
  costi x2: S 0.7/g +0.104 $+815 7/8 dd 30.7R | C 0.74/g +0.066 $+234 2/3 dd 25.1R | F 0.67/g +0.043 $+245 3/4 dd 24.6R
  costi x3: S 0.7/g +0.082 $+676 7/8 dd 33.2R | C 0.74/g +0.042 $+157 2/3 dd 27.8R | F 0.67/g +0.029 $+130 3/4 dd 28.4R
