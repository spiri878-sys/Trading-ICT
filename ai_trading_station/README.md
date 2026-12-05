# AI TRADING STATION – XAUUSD

Sistema di trading autonomo per **solo XAUUSD** su MetaTrader 5: AI Brain, 7 timeframe, Global Market Intelligence,
News Intelligence, Strategy Engine, Risk Manager ed Executor indipendenti, dashboard con robot 3D.

**Stato: in sviluppo, NON pronto per il conto reale.** Nessun modulo apre ancora ordini.

| Documento | Contenuto |
|---|---|
| `docs/01_ANALISI_E_ARCHITETTURA.md` | decisioni sulle specifiche, architettura, fasi, API necessarie |
| `docs/02_MATRICE_VERIFICA.md` | requisito → prova → stato; criteri demo/reale |
| `docs/03_AVVIO_E_COLLAUDO.md` | installazione, test, autotest MT5 |

| Modulo | Python (riferimento) | MT5 | Test |
|---|---|---|---|
| M1 Protocollo decisioni | `python/xai/protocol.py` | `mql5/Include/XAI/Common.mqh` | `tests/test_xai_protocol.py` |
| M2 Risk Manager, solo XAUUSD | `python/xai/risk.py` | `mql5/Include/XAI/RiskManager.mqh` | `tests/test_xai_risk.py` |
| M3 Qualità dati | `python/xai/quality.py` | `mql5/Include/XAI/DataQuality.mqh` | `tests/test_xai_quality.py` |
| M4 Correlazioni intermarket | `python/xai/intermarket.py` | (servizio locale) | `tests/test_xai_intermarket.py` |
| Comandi Control Room | `python/xai/commands.py` | (Executor, fase successiva) | `tests/test_xai_commands.py` |
| Autotest MT5 | | `mql5/Scripts/XAI_SelfTest.mq5` | vettori in `tests/xai_vectors/` |
