# Prova della meccanica "Hybrid System" su XAUUSD e BTCUSD (05/12/2026) - SOLO RICERCA

Script: `scripts/hybrid_test.py` (descrizione della meccanica e del metodo in testa al file).
Dati: oro M15 del broker 2008-2026; Bitcoin M1 Binance 2018-01 -> 2026-10 (4,6 milioni di barre).
Periodi: oro scoperta 2012-19 / conferma 2020-22 / finale 2023-26; BTC 2018-21 / 2022-23 / 2024-26.
Griglia: 1080 combinazioni per mercato (canale N barre M15, stop %, pareggio, lucchetto, trailing, chiusura 24h o mai).
Il file JSON completo (research/hybrid_test_*.json) NON e' nel repository: si ricrea col comando nello script.

## Verdetto
- **Stile del venditore** (pareggio+17 punti subito, poi trailing, tante operazioni): BTC 0 varianti su 120 positive
  in TUTTI i periodi (20-30 operazioni/giorno, 56-68% vincenti, ma perde). Oro: mediana negativa, conferma 11% positive.
  Copia letterale BTC 2024-26 (stop 400, +17, trailing 200/400 punti): tutte le varianti col trailing in perdita.
  -> Le tante piccole vincite delle schermate sono vere, ma non bastano a pagare gli stop: la meccanica non regge.
- Le combinazioni "vincenti" senza chiusura tengono la posizione per mesi (cavalcano il trend 2020-21 / 2023-26):
  scartate, non sono trading giornaliero.
- **Unica variante che regge sull'oro**: rottura del massimo/minimo delle ultime 24 ore (96 barre M15), stop 1,2%
  del prezzo, pareggio a meta' stop, trailing 1 stop, chiusura entro 24 ore: positiva in tutti e 3 i periodi anche con
  costi tripli; ~0,6 operazioni/giorno; vantaggio piccolo (+0,03/+0,08 R a operazione). NON e' Hybrid System.
- BTC: le migliori (stesso schema 24 ore senza trailing) muoiono con costi doppi. Nessuna versione BTC regge.

## Numeri (chiusura entro 24 ore)
```

== XAUUSD chiusura entro 24h: 540 combinazioni, passano scoperta+conferma: 104
  scoperta: positive 47%, mediana -0.001 R
  conferma: positive 21%, mediana -0.029 R
  finale: positive 40%, mediana -0.010 R
  N 96 sl0.57% be0.25 lk0.0425 tr0.0 | S  0.93/g +0.038R win0.72 $  +813 serie5 anni+7/8 | C  1.07/g +0.040R win0.72 $  +488 serie4 anni+2/3 | F  1.08/g +0.038R win0.66 $  +923 serie7 anni+4/4
  N 96 sl0.57% be0.5 lk0.0425 tr0.0 | S  0.74/g +0.035R win0.64 $  +612 serie7 anni+6/8 | C  0.84/g +0.036R win0.62 $  +326 serie10 anni+3/3 | F  0.87/g +0.070R win0.61 $ +1452 serie8 anni+4/4
  N 32 sl0.57% be0.5 lk0.1 tr0.0 | S  1.07/g +0.032R win0.64 $  +789 serie9 anni+7/8 | C  1.23/g +0.032R win0.63 $  +451 serie7 anni+2/3 | F  1.36/g +0.019R win0.61 $  +271 serie11 anni+2/4
  N 96 sl 1.2% be0.5 lk0.1 tr1.0 | S  0.55/g +0.032R win0.58 $  +759 serie12 anni+7/8 | C   0.6/g +0.031R win0.59 $  +456 serie7 anni+2/3 | F  0.62/g +0.076R win0.61 $ +2627 serie7 anni+4/4
  N 96 sl 1.2% be0.5 lk0.0425 tr1.0 | S  0.54/g +0.031R win0.58 $  +740 serie12 anni+7/8 | C  0.59/g +0.030R win0.59 $  +446 serie7 anni+2/3 | F  0.61/g +0.083R win0.61 $ +2856 serie7 anni+4/4
  N 96 sl 1.2% be0.5 lk0.1 tr0.0 | S  0.54/g +0.030R win0.58 $  +737 serie12 anni+7/8 | C  0.59/g +0.037R win0.60 $  +526 serie7 anni+2/3 | F  0.61/g +0.066R win0.61 $ +2134 serie7 anni+4/4
  N 96 sl 0.8% be0.25 lk0.0425 tr0.0 | S  0.79/g +0.030R win0.73 $  +799 serie5 anni+6/8 | C  0.89/g +0.033R win0.73 $  +463 serie5 anni+2/3 | F   0.9/g +0.065R win0.73 $ +2066 serie7 anni+4/4
  N 96 sl 1.2% be0.5 lk0.0425 tr0.0 | S  0.54/g +0.030R win0.58 $  +722 serie12 anni+7/8 | C  0.58/g +0.042R win0.60 $  +577 serie7 anni+2/3 | F   0.6/g +0.077R win0.60 $ +2536 serie7 anni+4/4
  -- stile venditore (be 0.1, trailing) --
  scoperta: 120 varianti, positive 42%, mediana -0.002 R, vincenti 68%, op/giorno 3.0700000000000003
  conferma: 120 varianti, positive 11%, mediana -0.030 R, vincenti 64%, op/giorno 3.745
  finale: 120 varianti, positive 27%, mediana -0.012 R, vincenti 63%, op/giorno 3.95

== BTCUSD chiusura entro 24h: 540 combinazioni, passano scoperta+conferma: 22
  scoperta: positive 6%, mediana -0.077 R
  conferma: positive 6%, mediana -0.049 R
  finale: positive 12%, mediana -0.027 R
  N 96 sl 0.8% be0.5 lk0.0425 tr0.0 | S  2.61/g +0.060R win0.63 $   +14 serie8 anni+3/4 | C  1.93/g +0.055R win0.65 $  +215 serie7 anni+2/2 | F  1.82/g +0.047R win0.67 $  +409 serie5 anni+2/3
  N 96 sl 1.2% be0.25 lk0.0425 tr0.0 | S  2.77/g +0.050R win0.74 $   +99 serie8 anni+3/4 | C  2.13/g +0.047R win0.76 $  +265 serie5 anni+2/2 | F  2.03/g +0.023R win0.78 $  +300 serie5 anni+2/3
  N 96 sl 0.8% be0.25 lk0.0425 tr0.0 | S  3.51/g +0.045R win0.69 $   +15 serie8 anni+3/4 | C  2.69/g +0.045R win0.72 $  +223 serie5 anni+2/2 | F  2.68/g +0.015R win0.76 $  +202 serie5 anni+2/3
  N 96 sl 1.2% be0.5 lk0.0425 tr0.0 | S  1.92/g +0.071R win0.66 $  +137 serie8 anni+3/4 | C  1.49/g +0.042R win0.65 $  +189 serie5 anni+2/2 | F  1.39/g +0.047R win0.67 $  +539 serie7 anni+3/3
  N 96 sl 0.8% be0.5 lk0.1 tr0.0 | S  2.83/g +0.042R win0.62 $   -54 serie11 anni+3/4 | C  2.05/g +0.050R win0.65 $  +199 serie7 anni+2/2 | F  1.93/g +0.045R win0.67 $  +409 serie5 anni+2/3
  N 96 sl0.57% be0.5 lk0.0425 tr0.0 | S  3.33/g +0.041R win0.58 $  -165 serie13 anni+3/4 | C   2.5/g +0.033R win0.62 $  +154 serie6 anni+1/2 | F  2.36/g +0.032R win0.66 $  +243 serie6 anni+2/3
  N 96 sl 1.2% be0.5 lk0.1 tr0.0 | S  2.07/g +0.053R win0.66 $   +90 serie10 anni+3/4 | C  1.57/g +0.030R win0.65 $  +149 serie5 anni+2/2 | F  1.46/g +0.041R win0.67 $  +498 serie7 anni+3/3
  N 96 sl 0.8% be0.25 lk0.1 tr0.0 | S  3.97/g +0.027R win0.68 $  -193 serie11 anni+3/4 | C  3.11/g +0.036R win0.72 $  +203 serie6 anni+2/2 | F  3.05/g +0.012R win0.76 $  +116 serie5 anni+2/3
  -- stile venditore (be 0.1, trailing) --
  scoperta: 120 varianti, positive 0%, mediana -0.074 R, vincenti 56%, op/giorno 29.475
  conferma: 120 varianti, positive 0%, mediana -0.058 R, vincenti 60%, op/giorno 21.36
  finale: 120 varianti, positive 0%, mediana -0.034 R, vincenti 68%, op/giorno 20.58
```
## Costi x1 / x2 / x3
```
XAUUSD 96 0.57 0.25 0.0 costi x 1 scoperta +0.038R $+813 dd22.1R | conferma +0.040R $+488 dd20.7R | finale +0.038R $+923 dd21.8R
XAUUSD 96 0.57 0.25 0.0 costi x 2 scoperta +0.026R $+570 dd28.3R | conferma +0.018R $+212 dd26.4R | finale +0.018R $+380 dd27.6R
XAUUSD 96 0.57 0.25 0.0 costi x 3 scoperta +0.013R $+274 dd37.2R | conferma +0.002R $+21 dd28.4R | finale +0.008R $+107 dd30.1R
XAUUSD 96 1.2 0.5 1.0 costi x 1 scoperta +0.031R $+740 dd13.8R | conferma +0.030R $+446 dd16.4R | finale +0.083R $+2856 dd11.2R
XAUUSD 96 1.2 0.5 1.0 costi x 2 scoperta +0.026R $+632 dd15.8R | conferma +0.023R $+346 dd16.7R | finale +0.074R $+2591 dd11.5R
XAUUSD 96 1.2 0.5 1.0 costi x 3 scoperta +0.020R $+487 dd17.5R | conferma +0.018R $+274 dd17.1R | finale +0.067R $+2329 dd11.8R
XAUUSD 96 0.57 0.1 0.5 costi x 1 scoperta +0.024R $+789 dd23.6R | conferma -0.006R $-105 dd45.5R | finale -0.012R $-821 dd49.5R
XAUUSD 96 0.57 0.1 0.5 costi x 2 scoperta +0.010R $+344 dd38.8R | conferma -0.024R $-449 dd58.6R | finale -0.026R $-1486 dd73.9R
XAUUSD 96 0.57 0.1 0.5 costi x 3 scoperta -0.002R $-73 dd50.1R | conferma -0.034R $-647 dd76.9R | finale -0.038R $-2001 dd103.2R
BTCUSD 96 0.8 0.5 0.0 costi x 1 scoperta +0.060R $+14 dd116.1R | conferma +0.055R $+215 dd60.1R | finale +0.047R $+409 dd44.2R
BTCUSD 96 0.8 0.5 0.0 costi x 2 scoperta +0.009R $-318 dd175.4R | conferma +0.034R $+140 dd55.3R | finale +0.003R $-115 dd64.7R
BTCUSD 96 0.8 0.5 0.0 costi x 3 scoperta -0.028R $-546 dd214.6R | conferma -0.005R $+11 dd76.3R | finale -0.029R $-517 dd101.4R
BTCUSD 96 1.2 0.5 0.0 costi x 1 scoperta +0.071R $+137 dd68.5R | conferma +0.042R $+189 dd36.3R | finale +0.047R $+539 dd21.4R
BTCUSD 96 1.2 0.5 0.0 costi x 2 scoperta +0.044R $-56 dd86.2R | conferma +0.024R $+106 dd40.9R | finale +0.022R $+190 dd37.0R
BTCUSD 96 1.2 0.5 0.0 costi x 3 scoperta +0.012R $-250 dd99.0R | conferma +0.003R $+22 dd44.1R | finale -0.008R $-221 dd50.8R
BTCUSD 16 0.57 0.1 0.5 costi x 1 scoperta -0.057R $-3280 dd2446.9R | conferma -0.045R $-1153 dd753.4R | finale -0.023R $-2252 dd500.5R
BTCUSD 16 0.57 0.1 0.5 costi x 2 scoperta -0.111R $-5919 dd4694.6R | conferma -0.098R $-2505 dd1573.9R | finale -0.077R $-7464 dd1637.5R
BTCUSD 16 0.57 0.1 0.5 costi x 3 scoperta -0.166R $-8512 dd6891.3R | conferma -0.152R $-3858 dd2380.0R | finale -0.130R $-12271 dd2708.0R
```
