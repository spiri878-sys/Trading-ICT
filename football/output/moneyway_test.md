# Metodo MONEYWAY sullo storico (solo movimento quote)

```
Prova del "METODO MONEYWAY_FB" (PDF dell'utente) sullo storico: SOLO la parte delle QUOTE.

Le percentuali di soldi Betfair (picco 70%, flusso 50k / 1 mln) NON esistono nello storico gratuito: qui si prova
il movimento di quota, che per il metodo e' la condizione principale. Quote: Bet365 e Pinnacle di football-data
(prima quota = raccolta 1-2 giorni prima, come "il giorno prima"; chiusura = calcio d'inizio). "Favorita" = la
squadra con la quota piu' bassa all'inizio (dove di solito va il grosso dei soldi).

Configurazioni (come nel PDF):
  C1 RIALZO  la quota della favorita SALE di almeno il 7% (e resta su alla chiusura)
             apertura >= 1,70 -> DOPPIA CHANCE contro la favorita (X + sfavorita)
             apertura <  1,70 -> SEGNA LA SFAVORITA (almeno 1 gol)
  C2 DROP3   favorita da 1,50 in su che SCENDE di poco (tra 1% e 3%) -> SEGNA LA SFAVORITA
  C3 FERMA   favorita con quota ferma (variazione < 1%) -> VITTORIA della favorita (solo campionati principali)
  C4 DROP50  la quota della SFAVORITA si dimezza (-50% o piu') -> GOL (entrambe segnano)
Confronto onesto: stessa giocata sulle partite SENZA segnale ma con quote di chiusura simili (base), e per 1X2/DC
anche il rendimento alla quota Bet365 di chiusura (DC stimata dalle quote 1X2 Bet365).

Uso: python football/scripts/moneyway_test.py -> output/moneyway_test.md
```

## Quote B365 (partite con apertura e chiusura: 55073)

| Configurazione | Partite | Vinte | Vinte SENZA segnale (stesse quote) | Rendimento Bet365 chiusura | Stagioni + |
|---|---|---|---|---|---|
| C1 rialzo >= 7%, apertura >= 1,70 -> DC contro favorita | 7791 | 61.9% | 60.0% | -2.3% (7791) | 1/8 |
| C1 rialzo >= 7%, apertura < 1,70 -> segna sfavorita | 1437 | 59.9% | 61.4% | - | - |
| C1 rialzo >= 10%, apertura >= 1,70 -> DC contro favorita | 4980 | 62.8% | 61.1% | -3.1% (4980) | 0/8 |
| C1 rialzo >= 10%, apertura < 1,70 -> segna sfavorita | 741 | 61.1% | 62.4% | - | - |
| C2 favorita >= 1,50 scende 1-3% -> segna sfavorita | 5516 | 66.3% | 65.4% | - | - |
| C2 solo campionati principali | 1666 | 68.0% | 65.1% | - | - |
| C3 favorita ferma (campionati principali) -> vittoria favorita | 2987 | 57.6% | 58.2% | -5.3% (2987) | 2/8 |
| C4 sfavorita dimezzata -> GOL | 13 | 38.5% | 49.8% | - | - |
| C4 (piu' largo) sfavorita -30% -> GOL | 353 | 47.6% | 51.6% | - | - |

## Quote PIN (partite con apertura e chiusura: 97911)

| Configurazione | Partite | Vinte | Vinte SENZA segnale (stesse quote) | Rendimento Bet365 chiusura | Stagioni + |
|---|---|---|---|---|---|
| C1 rialzo >= 7%, apertura >= 1,70 -> DC contro favorita | 13961 | 61.4% | 59.6% | -2.3% (7215) | 3/7 |
| C1 rialzo >= 7%, apertura < 1,70 -> segna sfavorita | 2243 | 59.8% | 60.6% | - | - |
| C1 rialzo >= 10%, apertura >= 1,70 -> DC contro favorita | 8454 | 62.8% | 60.5% | -2.1% (4536) | 2/7 |
| C1 rialzo >= 10%, apertura < 1,70 -> segna sfavorita | 1094 | 60.2% | 61.4% | - | - |
| C2 favorita >= 1,50 scende 1-3% -> segna sfavorita | 10550 | 65.2% | 64.9% | - | - |
| C2 solo campionati principali | 3208 | 65.4% | 64.2% | - | - |
| C3 favorita ferma (campionati principali) -> vittoria favorita | 5238 | 59.6% | 59.3% | -4.7% (2348) | 2/7 |
| C4 sfavorita dimezzata -> GOL | 9 | 66.7% | 49.6% | - | - |
| C4 (piu' largo) sfavorita -30% -> GOL | 400 | 47.8% | 50.5% | - | - |

