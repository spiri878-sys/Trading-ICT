# Avvio e collaudo dei moduli consegnati (M1 protocollo, M2 rischio)

## In questo container (già fatto)
```bash
python -m pytest tests/test_xai_protocol.py tests/test_xai_risk.py -q   # 72 test
python tools/mql5_static_check.py                                       # controllo statico (non è un compilatore)
```
I vettori si rigenerano con `python tests/xai_vectors/make_risk_cases.py` e `make_decision_cases.py`: i risultati
attesi sono scritti a mano nei due file, non calcolati dal codice che li verifica.

## Sul tuo PC / VPS con MT5 (serve a te, 5 minuti)
1. In MT5: *File → Apri cartella dati*. Entra in `MQL5`.
2. Copia dal repository:
   - `mql5/Include/XAI/` → `MQL5/Include/XAI/`
   - `mql5/Scripts/XAI_SelfTest.mq5` → `MQL5/Scripts/`
   - `tests/xai_vectors/` (tutto il contenuto, con la cartella `decisions`) → `MQL5/Files/XAI/tests/`
3. Apri `XAI_SelfTest.mq5` in MetaEditor e premi **Compila** (F7). Devono risultare **0 errori**. Mandami eventuali
   errori o avvisi così come sono.
4. Trascina lo script su un grafico qualsiasi. Nella scheda *Esperti* compare
   `XAI_SelfTest 3.0.0-m2: N PASS, 0 FAIL`. Il dettaglio è in `MQL5/Files/XAI/tests/selftest_result.txt`:
   mandamelo.

Solo quando lo script dà **0 FAIL** i moduli M1 e M2 passano da 🟨 a ✅ nella matrice.

## Cosa NON fanno ancora
M1 e M2 sono le fondamenta (protocollo sicuro e Risk Manager). Non aprono ordini da soli: l'Executor completo, il
Brain e la dashboard arrivano nei moduli successivi (piano in `01_ANALISI_E_ARCHITETTURA.md`, sezione 6).
