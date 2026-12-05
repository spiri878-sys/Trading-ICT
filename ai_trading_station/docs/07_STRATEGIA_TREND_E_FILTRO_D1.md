# 07 - Cosa funziona sui dati veri: trend following H4 + filtro trend giornaliero

Data: 05/12/2026. Dati: storico oro 2008-01 -> 2026-10 (fonte A fino al 01/2026, poi l'export M1 Vantage MT5
dell'utente, orologio NY_CLOSE verificato). Costi Vantage per lato: spread 0,12 / 2 + slittamento 0,05, commissione
0,07 a giro. Risultati in R (multipli del rischio iniziale). Due periodi separati: 2008-2017 e 2018-2026.

## 1. Risultati onesti
| Prova | 2008-2017 | 2018-2026 | Giudizio |
|---|---|---|---|
| Segnali "da trader" grezzi (H1, tutte le famiglie) | circa -0,07 R | circa -0,07 R | nessun vantaggio |
| Stessi segnali CONTRO il trend giornaliero | -0,10/-0,12 R | idem | da evitare |
| Qualsiasi famiglia su M15 | negativo | negativo | scartato |
| VOL_EXPANSION + REVERSAL, motore completo, solo col trend D1 | +0,055 R (321 trade, +17,6 R) | +0,062 R (296 trade, +18,4 R) | positivo ma debole (Monte Carlo: 22-25% di probabilita' di perdita) |
| 6 famiglie col trend D1 | -0,006 R | +0,089 R | NON robusto (perde nel primo periodo) |
| **Trend following H4 (rottura canale N barre, stop k ATR, stop mobile k ATR)** | **positivo 12/12 combinazioni** | **positivo 12/12** | **robusto** |

Trend following H4, N=55, k=3 (quello scelto, non il migliore della griglia): 2008-17 +0,097 R su 308 trade (+29,9 R);
2018-26 +0,14 R su 265 trade (+37,1 R), anni positivi 78%, drawdown massimo 5,2 R. Con take profit a 10 ATR (il
protocollo vuole sempre un TP): +0,092 / +0,117 R, quasi uguale. Dettaglio: `research/trend_following.json`,
`research/portafoglio_H1_vantage_trend2.json`, `..._trend6.json`, script `scripts/trend_follow.py`,
`scripts/portfolio_test.py --d1-filter`.

## 2. Cosa e' cambiato nel codice
- `strategies.py`: famiglia `TREND_FOLLOW_H4` (gestione `TREND_H4`), `d1_direction()` (rialzo = chiusura D1 sopra
  EMA200 e rendimento 20 giorni > 0; ribasso il contrario; altrimenti nessun trend), filtro `d1_dir` in `evaluate()`.
- `brain.py`: setup H1 solo nella direzione del trend D1 (`d1_trend_filter`, attivo); il trend following H4 viene
  valutato una sola volta per barra H4 nuova e solo se chiusa da meno di 15 minuti (niente ingressi vecchi dopo un
  riavvio).
- Executor MT5 (`XAI_Executor.mq5`): profilo di gestione TREND_H4 per la strategia `InpTrendSetup`: niente pareggio,
  niente parziale, niente chiusura a tempo, stop mobile `InpTrendTrailAtr` (3) x ATR(14) H4 da subito, lo stop non si
  allarga mai; la regola notizie scelta dall'utente resta. Gemello Python `guardian.trend_profile`, 7 casi nuovi in
  `guardian_cases.csv` (eseguiti anche da `XAI_SelfTest.mq5`).
- `config/service.example.json`: setup H1, filtro D1, strategie TREND_FOLLOW_H4, VOL_EXPANSION, REVERSAL in DEMO.
  L'Executor apre solo se l'utente le scrive in `InpDemoStrategies` (conto demo). Nulla per il conto reale.
- Test: 370 Python ok. MQL5 controllato staticamente, NON compilato (va fatto sul PC dell'utente).

## 3. Cosa aspettarsi
- Circa 1-2 operazioni a settimana in tutto, NON tutti i giorni. Molte piccole perdite, pochi guadagni grandi
  (percentuale vincente circa 40%).
- Media storica circa +4/+6 R l'anno. Passato, non garanzia.

## 4. Decisione dell'utente (NON cambiata dal sistema)
Con lotto 0,01 e stop 3 x ATR H4 (mediana 2026 circa 38 $) il rischio e' circa 110 $ a operazione. Con
`InpMaxRiskPerTradePct` = 0,5% servono almeno circa 22.000 $ di conto, altrimenti il Risk Manager rifiuta l'ordine
(RISK_TOO_HIGH). Il lotto e le protezioni restano quelli dell'utente: decide lui se alzare il limite, usare un conto
piu' grande o restare cosi'.
