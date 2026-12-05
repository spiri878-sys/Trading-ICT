# 08 - Entrate intraday nel bot + avvio demo in un doppio clic (05/12/2026)

## Cosa entra nel bot
Dalle prove di resistenza in dollari (lotto 0,01, `research/STRESS_TEST.md`, 39 strategie) le entrate M15 migliori:
NY_ORB, ASIA_BREAK, PULLBACK_EMA20, solo a favore del trend D1 E H4. Insieme: circa 1 operazione al giorno,
+1.828 $ dal 2020 (2020-22 +134 $, 2023-26 +1.693 $), 2012-19 -433 $; reggono costi doppi e ingresso in ritardo;
probabilita' di un anno in perdita 17% (Monte Carlo). Verdetto onesto: DEBOLE (non positive prima del 2020).
Le regole sono in UN solo file, `python/xai/intraday.py`, usato sia dal laboratorio sia dal Brain.

## Prove fatte
- Laboratorio rifatto con il modulo unico: risultati identici al centesimo (-433 / +134 / +1.693 $).
- `tests/test_xai_intraday.py`: il calcolo dal vivo (solo le ultime 700 barre, come in MT5) = il laboratorio.
- `scripts/replay_check.py`: Brain completo su giorni veri 2026 (export M1 Vantage, ora server NY_CLOSE): 789 casi
  (tutte le 489 entrate del 2026 + 300 momenti senza segnale), 788 uguali, 1 bloccato dal controllo qualita' (picco
  anomalo M5: voluto).
- Gestione INTRADAY_3R nell'Executor (Python + MQL5 + 5 casi condivisi): stop e obiettivo fissi, niente pareggio,
  parziale o stop mobile, chiusura dopo 48 barre M15. La regola notizie dell'utente resta.
- 387 test Python ok, controllo statico MQL5 ok. MQL5 NON ancora compilato (lo fa AVVIA_DEMO.bat sul PC).

## Tre difetti trovati dal rigioco e corretti (avrebbero tenuto il bot sempre fermo dal vivo)
1. Barre D1/H4 di MT5 in ora server: in UTC, al cambio dell'ora legale, l'intervallo diventa 23/25 ore -> "TIME_ORDER"
   -> dati INVALID. Ora il controllo qualita' lavora in ora server (`ServerClock.server_secs_index`).
2. Pausa giornaliera dell'oro (Vantage ~23:58-01:00 server) contata come barre mancanti (~4% > 2%) -> DEGRADED
   sempre. Ora un buco a cavallo della mezzanotte server e' la pausa giornaliera (`daily_break_midnight`).
3. Il lunedi' l'ultima D1 e' quella di venerdi' -> "LAST_BAR_OLD" tutto il giorno; idem M30 dopo la pausa. Ora l'eta'
   dell'ultima barra conta solo il tempo a mercato aperto (`market_age`, esclusi weekend e pausa giornaliera).
Gemello MQL5 (`DataQuality.mqh`) aggiornato, 6 casi nuovi in `quality_cases.csv` (eseguiti anche da XAI_SelfTest).

## Avvio demo
`vps_kit/dist/AVVIA_DEMO_XAI.zip` -> `AVVIA_DEMO.bat` (istruzioni in `vps_kit/LEGGIMI_DEMO.md`): controlla conto DEMO
(su reale si ferma), copia con backup e compila, prepara `XAI_DEMO.set` (lotto 0,01, InpDemoStrategies = le 3
entrate, InpAllowRealAccount=false) e `config/service.json`, aspetta l'Executor sul grafico, avvia Brain + dashboard.
Provato su MT5 simulato (compilazione esclusa).
