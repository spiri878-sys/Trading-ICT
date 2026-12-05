# CECCHINO sulle partite vecchie (fuori campione)

```
CECCHINO sulle partite VECCHIE (stagioni 2022-23 -> 2026-27): quale singola avrebbe preso e se e' uscita.

Stessa regola di scripts/cecchino.py (una giocata per partita, mercati ammessi, soglie SUPER 82% / CECCHINO 72% /
VALORE 57%, quota minima 1,25-2,20), con le probabilita' FUORI CAMPIONE del walk-forward (models di ogni stagione
addestrati solo sulle stagioni prima, calibrazione anno per anno: data/cache/m4/<stat>.pkl).
Limite onesto: l'elenco dei mercati ammessi e' deciso dal cancello guardando anche 2022-26.
Non esistono quote storiche Bet365 per questi mercati: il guadagno e' calcolato ALLA QUOTA MINIMA (se Bet365 paga di
piu', si guadagna di piu'; se paga meno, la giocata non si fa).

Uso: python football/scripts/cecchino_storico.py -> output/cecchino_storico.md + output/cecchino_storico.csv.gz
```

Partite con una singola scelta: 32775 (dal 15/07/2022 al 03/12/2026).

## Per livello

| Livello | Giocate | Vinte | Prob. media prevista | Quota minima media | Utile alla quota minima |
|---|---|---|---|---|---|
| SUPER CECCHINO | 29197 | 83.5% | 83.3% | 1.26 | +1519 u (+5.2% a giocata) |
| CECCHINO | 3578 | 80.4% | 81.0% | 1.30 | +149 u (+4.2% a giocata) |

## Per stagione (tutti i livelli)

| Stagione | Giocate | Vinte | Prevista | Utile alla quota minima |
|---|---|---|---|---|
| 2022-23 | 7558 | 83.4% | 83.0% | +421 u |
| 2023-24 | 7558 | 82.8% | 83.0% | +362 u |
| 2024-25 | 7117 | 82.8% | 83.2% | +318 u |
| 2025-26 | 7646 | 83.7% | 83.1% | +437 u |
| 2026-27 | 2896 | 82.9% | 83.3% | +129 u |

## Per mercato

| Mercato | Giocate | Vinte | Prevista |
|---|---|---|---|
| angoli | 11742 | 83.6% | 83.2% |
| cartellini | 3806 | 82.2% | 82.6% |
| falli | 3346 | 83.1% | 83.2% |
| tiri | 4316 | 82.2% | 83.2% |
| tiri in porta | 5353 | 82.7% | 83.1% |
| gialli | 4212 | 84.4% | 82.9% |

## Per campionato (almeno 100 giocate)

| Campionato | Giocate | Vinte | Prevista |
|---|---|---|---|
| E1 | 2422 | 83.0% | 83.2% |
| E3 | 2415 | 84.3% | 83.2% |
| E2 | 2408 | 82.3% | 83.2% |
| EC | 2071 | 81.7% | 81.6% |
| SP2 | 2021 | 82.9% | 83.2% |
| SP1 | 1661 | 82.6% | 83.2% |
| I2 | 1660 | 81.7% | 83.2% |
| E0 | 1650 | 84.3% | 83.2% |
| I1 | 1650 | 82.4% | 83.3% |
| F2 | 1486 | 83.4% | 83.3% |
| T1 | 1429 | 82.4% | 83.2% |
| F1 | 1405 | 84.2% | 83.3% |
| B1 | 1355 | 82.7% | 83.2% |
| N1 | 1350 | 83.7% | 83.1% |
| D2 | 1341 | 81.5% | 83.1% |
| P1 | 1331 | 82.7% | 83.1% |
| D1 | 1323 | 85.6% | 83.2% |
| SC0 | 979 | 84.8% | 83.2% |
| SC2 | 783 | 84.0% | 83.2% |
| SC3 | 783 | 84.7% | 83.2% |
| SC1 | 777 | 84.6% | 83.1% |
| G1 | 475 | 84.2% | 83.2% |

## Ultime 40 singole (esempi reali)

| Data | Partita | Livello | Giocata | Prob. | Quota min. | Esito |
|---|---|---|---|---|---|---|
| 01/12/2026 | E3 Oldham - Bristol Rvs | SUPER CECCHINO | angoli Oldham: Under 7.5 | 84% | 1.25 | VINTA |
| 01/12/2026 | E3 Northampton - Fleetwood Town | SUPER CECCHINO | angoli Northampton: Under 7.5 | 84% | 1.25 | VINTA |
| 01/12/2026 | E3 Barnet - Rotherham | SUPER CECCHINO | cartellini totale: Under 6.5 | 84% | 1.25 | VINTA |
| 01/12/2026 | E3 Newport County - Walsall | SUPER CECCHINO | tiri in porta totale: Under 11.5 | 82% | 1.27 | VINTA |
| 01/12/2026 | E3 Grimsby - Colchester | SUPER CECCHINO | tiri in porta totale: Over 6.5 | 84% | 1.25 | VINTA |
| 01/12/2026 | E3 Gillingham - Swindon | SUPER CECCHINO | tiri totale: Over 20.5 | 84% | 1.25 | persa |
| 01/12/2026 | E3 Crawley Town - Port Vale | SUPER CECCHINO | tiri in porta totale: Under 11.5 | 84% | 1.25 | VINTA |
| 01/12/2026 | E3 Chesterfield - Exeter | SUPER CECCHINO | angoli totale: Under 12.5 | 83% | 1.27 | VINTA |
| 01/12/2026 | E3 Cheltenham - Rochdale | SUPER CECCHINO | gialli totale: Under 5.5 | 84% | 1.25 | VINTA |
| 01/12/2026 | E3 Accrington - Crewe | SUPER CECCHINO | angoli Crewe: Under 6.5 | 84% | 1.25 | VINTA |
| 01/12/2026 | E2 Bradford - Milton Keynes Dons | SUPER CECCHINO | angoli Bradford: Over 3.5 | 83% | 1.26 | VINTA |
| 01/12/2026 | E2 Plymouth - Bromley | SUPER CECCHINO | angoli totale: Over 7.5 | 83% | 1.26 | VINTA |
| 01/12/2026 | E2 Reading - Doncaster | SUPER CECCHINO | cartellini totale: Under 5.5 | 84% | 1.25 | VINTA |
| 01/12/2026 | E0 Coventry - Ipswich | SUPER CECCHINO | angoli Coventry: Over 2.5 | 84% | 1.25 | VINTA |
| 01/12/2026 | E2 Blackpool - Luton | SUPER CECCHINO | falli totale: Under 26.5 | 83% | 1.26 | VINTA |
| 01/12/2026 | E2 Burton - Wigan | SUPER CECCHINO | angoli Wigan: Over 2.5 | 84% | 1.25 | persa |
| 01/12/2026 | E2 Cambridge - Leicester | SUPER CECCHINO | gialli totale: Under 5.5 | 84% | 1.25 | VINTA |
| 01/12/2026 | E2 Barnsley - Wycombe | SUPER CECCHINO | gialli totale: Under 5.5 | 84% | 1.25 | VINTA |
| 01/12/2026 | E2 Leyton Orient - Peterboro | SUPER CECCHINO | gialli totale: Under 5.5 | 84% | 1.25 | persa |
| 01/12/2026 | E2 Mansfield - Stockport | SUPER CECCHINO | tiri totale: Over 20.5 | 82% | 1.28 | persa |
| 01/12/2026 | E2 Notts County - AFC Wimbledon | SUPER CECCHINO | cartellini totale: Under 6.5 | 84% | 1.25 | VINTA |
| 01/12/2026 | E2 Oxford - Sheffield Weds | SUPER CECCHINO | tiri in porta totale: Over 6.5 | 82% | 1.28 | persa |
| 01/12/2026 | E2 Huddersfield - Stevenage | SUPER CECCHINO | gialli totale: Under 5.5 | 84% | 1.25 | VINTA |
| 02/12/2026 | SC0 Falkirk - Motherwell | SUPER CECCHINO | angoli Falkirk: Over 2.5 | 84% | 1.25 | VINTA |
| 02/12/2026 | SP1 Barcelona - Ath Madrid | SUPER CECCHINO | angoli Barcelona: Over 3.5 | 83% | 1.26 | VINTA |
| 02/12/2026 | SC0 St Johnstone - St Mirren | CECCHINO | tiri in porta totale: Over 5.5 | 82% | 1.28 | VINTA |
| 02/12/2026 | SC0 Rangers - Dundee United | CECCHINO | tiri in porta totale: Over 8.5 | 82% | 1.28 | persa |
| 02/12/2026 | SC0 Kilmarnock - Hibernian | SUPER CECCHINO | angoli Hibernian: Over 2.5 | 83% | 1.27 | VINTA |
| 02/12/2026 | SC0 Hearts - Aberdeen | SUPER CECCHINO | angoli Aberdeen: Under 5.5 | 84% | 1.25 | VINTA |
| 02/12/2026 | SC0 Dundee - Celtic | SUPER CECCHINO | angoli totale: Over 7.5 | 83% | 1.26 | VINTA |
| 02/12/2026 | E0 Brentford - Arsenal | SUPER CECCHINO | tiri in porta totale: Under 11.5 | 82% | 1.27 | VINTA |
| 02/12/2026 | E0 Man City - Leeds | SUPER CECCHINO | angoli Man City: Over 3.5 | 83% | 1.26 | VINTA |
| 02/12/2026 | E0 Liverpool - Sunderland | SUPER CECCHINO | gialli totale: Under 5.5 | 84% | 1.25 | VINTA |
| 02/12/2026 | E0 Hull - Nott'm Forest | SUPER CECCHINO | gialli totale: Under 5.5 | 83% | 1.27 | VINTA |
| 02/12/2026 | E0 Chelsea - Crystal Palace | SUPER CECCHINO | tiri totale: Over 20.5 | 84% | 1.25 | VINTA |
| 02/12/2026 | E0 Bournemouth - Brighton | SUPER CECCHINO | tiri totale: Over 20.5 | 84% | 1.25 | VINTA |
| 02/12/2026 | E0 Aston Villa - Everton | SUPER CECCHINO | cartellini totale: Under 6.5 | 84% | 1.25 | persa |
| 02/12/2026 | SP1 Sociedad - Real Madrid | SUPER CECCHINO | tiri in porta totale: Over 7.5 | 84% | 1.25 | VINTA |
| 02/12/2026 | E0 Newcastle - Man United | SUPER CECCHINO | falli totale: Under 28.5 | 84% | 1.25 | VINTA |
| 03/12/2026 | E0 Tottenham - Fulham | SUPER CECCHINO | angoli Tottenham: Over 3.5 | 83% | 1.26 | VINTA |
