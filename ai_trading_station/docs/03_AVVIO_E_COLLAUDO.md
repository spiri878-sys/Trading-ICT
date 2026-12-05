# Installazione e collaudo dei moduli consegnati

## Test automatici (Python 3.11+)
```bash
cd ai_trading_station
pip install numpy pandas pytest
python -m pytest tests -q              # 133 test
python tools/mql5_static_check.py      # controllo statico MQL5 (non sostituisce la compilazione)
```
I casi di prova si rigenerano con gli script in `tests/xai_vectors/make_*.py`: i risultati attesi sono scritti a
mano, non calcolati dal codice che verificano.

## Autotest in MetaTrader 5 (da fare sul tuo PC/VPS)
1. MT5 → *File → Apri cartella dati* → cartella `MQL5`.
2. Copia:
   - `ai_trading_station/mql5/Include/XAI/` → `MQL5/Include/XAI/`
   - `ai_trading_station/mql5/Scripts/XAI_SelfTest.mq5` → `MQL5/Scripts/`
   - tutto `ai_trading_station/tests/xai_vectors/` (con la cartella `decisions`) → `MQL5/Files/XAI/tests/`
3. Apri `XAI_SelfTest.mq5` in MetaEditor → **Compila** (F7): devono risultare 0 errori.
4. Trascina lo script su un grafico. Nella scheda *Esperti*: `XAI_SelfTest 0.3.0: N PASS, 0 FAIL`.
   Dettaglio in `MQL5/Files/XAI/tests/selftest_result.txt`.

Mandami il risultato (o gli errori di compilazione così come sono). Solo con 0 FAIL i moduli passano a ✅.

## Cosa non fa ancora
Non apre ordini: Executor, Brain, Position Guardian e dashboard sono i prossimi moduli (piano in `01`).
