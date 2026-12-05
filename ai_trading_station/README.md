# AI TRADING STATION – XAUUSD

Sistema di trading autonomo per **solo XAUUSD** su MetaTrader 5: Brain quantitativo su 7 timeframe, Global Market
Intelligence, News Intelligence, Strategy Engine con 18 famiglie e ciclo di vita, laboratorio di ricerca, AI solo
come parere, Risk Manager ed Executor indipendenti in MT5, dashboard con robot 3D.

**Stato (05/12/2026): software completo per la DEMO, NON pronto per il conto reale.** Nessuna strategia ha ancora
superato i criteri di validazione: in demo il sistema osserva e registra finché non ne promuovi una (vedi
`docs/04_RAPPORTO_FINALE.md`).

| Documento | Contenuto |
|---|---|
| `docs/04_RAPPORTO_FINALE.md` | **com'è e come va**: moduli, test, risultati, errori aperti, checklist DEMO → REALE |
| `docs/01_ANALISI_E_ARCHITETTURA.md` | decisioni sulle specifiche (C1-C20), architettura, fasi |
| `docs/02_MATRICE_VERIFICA.md` | requisito → prova → stato; criteri di promozione |
| `docs/03_AVVIO_E_COLLAUDO.md` | installazione, avvio, collaudo MT5 e demo |
| `docs/05_VERIFICA_PRICE_ACTION_MEMORIA.md` | price action in tempo reale e memoria storica: verifica prima/dopo |
| `docs/07_STRATEGIA_TREND_E_FILTRO_D1.md` | **cosa funziona sui dati veri**: trend following H4 + solo a favore del trend giornaliero |
| `docs/08_ENTRATE_INTRADAY_E_DEMO.md` | **stato attuale**: 3 entrate intraday col trend, prove, difetti corretti, AVVIA_DEMO.bat |
| `research/RISULTATI_LAB.md` | risultati del laboratorio su dati reali (generato) |
| `research/MEMORIA.md` | casi archiviati nella memoria storica (generato da `scripts/build_memory.py`) |

| Modulo | Python | MT5 | Test |
|---|---|---|---|
| M1 Protocollo decisioni | `python/xai/protocol.py` | `Include/XAI/Common.mqh` | `test_xai_protocol.py` + vettori |
| M2 Risk Manager, solo XAUUSD | `risk.py` | `RiskManager.mqh` | `test_xai_risk.py` + vettori |
| M3 Qualità dati | `quality.py` | `DataQuality.mqh` | `test_xai_quality.py` + vettori |
| M4 Correlazioni intermarket | `intermarket.py`, `datafeed.py` | – | `test_xai_intermarket.py` |
| M5 Executor, Guardian, Reconciler, esecuzione | `guardian.py`, `reconcile.py`, `execution.py` | `Experts/XAI_Executor.mq5`, `PositionGuardian.mqh`, `Reconciler.mqh`, `ExecStats.mqh` | `test_xai_executor.py` + vettori |
| Comandi firmati Control Room | `commands.py` | `Commands.mqh` | `test_xai_commands.py` + vettori |
| M6 Analisi tecnica, 7 TF | `ta.py`, `mtf.py` | – | `test_xai_ta.py` |
| M7 Strategy Engine (18 famiglie) | `strategies.py` | – | `test_xai_strategies.py` |
| M8 Laboratorio di ricerca | `lab.py`, `scripts/research_run.py` | – | `test_xai_lab.py` |
| M9 News, FOMC/NFP/CPI, anti-injection | `news.py` | `NewsGate.mqh` (filtro calendario) | `test_xai_news.py` + vettori |
| M10 AI, secondo parere, costi | `ai.py` | – | `test_xai_ai.py` |
| M11 Servizio locale + dashboard | `service.py`, `scripts/xai_service.py` | – | `test_xai_service.py`, `dashboard/src/sign.test.ts` |
| M12 Brain | `brain.py` | – | `test_xai_brain.py` |
| Price action in tempo reale, sessioni, storico | `live.py`, `sessions.py`, `history.py`, `context.py` | – | `test_xai_history.py`, `test_xai_memory.py` |
| Memoria storica + casi simili | `memory.py`, `analogs.py`, `scripts/build_memory.py` | – | `test_xai_memory.py`, `test_xai_brain.py` |
| Autotest MT5 | | `Scripts/XAI_SelfTest.mq5` | vettori in `tests/xai_vectors/` |
