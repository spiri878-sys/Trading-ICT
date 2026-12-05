# Installazione, avvio e collaudo

Tutto gira su un **VPS Windows** con MetaTrader 5 (consigliato vicino al server del broker). Python e la dashboard
girano sullo stesso VPS; la dashboard si apre solo su `127.0.0.1` (da fuori: tunnel SSH o desktop remoto).

## 1. Test automatici (qualsiasi PC, Python 3.11+, Node 20+)
```bash
cd ai_trading_station
pip install numpy pandas pyarrow pytest anthropic
python -m pytest tests -q               # 298 test
python tools/mql5_static_check.py       # controllo statico MQL5 (non sostituisce la compilazione)
cd dashboard && npm install && npm test && npm run build
```

## 2. MetaTrader 5: copia, compilazione, autotest
1. MT5 → *File → Apri cartella dati* → `MQL5`. Copia:
   - `mql5/Include/XAI/` → `MQL5/Include/XAI/`
   - `mql5/Experts/XAI_Executor.mq5` → `MQL5/Experts/`
   - `mql5/Scripts/XAI_SelfTest.mq5` → `MQL5/Scripts/`
   - tutto `tests/xai_vectors/` (con `decisions/` e `commands/`) → `MQL5/Files/XAI/tests/`
2. MetaEditor: compila `XAI_SelfTest.mq5` e `XAI_Executor.mq5` (F7) → **0 errori**.
3. Script `XAI_SelfTest` su un grafico → scheda *Esperti*: `XAI_SelfTest 0.4.0: N PASS, 0 FAIL`
   (dettaglio in `MQL5/Files/XAI/tests/selftest_result.txt`). Mandami il risultato o gli errori così come sono.

## 3. Executor su conto DEMO
Grafico XAUUSD (qualsiasi timeframe) → trascina `XAI_Executor`. Input principali:
- `InpFixedLot` (lotto tuo, mai cambiato dal sistema), `InpMaxLotCap` (tetto, anche per la dashboard);
- `InpDemoStrategies` = nomi delle famiglie ammesse in demo (es. `FAILED_BREAKOUT`), `InpApprovedStrategies` vuoto;
- `InpCommandSecret` = una frase segreta lunga (serve alla dashboard per firmare i comandi; vuoto = comandi spenti);
- `InpAllowRealAccount = false` (resta così fino alla fine della demo);
- notizie: `InpNewsCurrencies=USD`, 15 min prima / 5 dopo; `InpSymbolAlias` se l'oro si chiama `GOLD`.
Consenti il trading algoritmico. L'EA scrive `exec_state.json` e `calendar.json` in
`%APPDATA%\MetaQuotes\Terminal\Common\Files\XAI\`.

## 4. Servizio Python (Brain + dashboard)
```bat
pip install numpy pandas MetaTrader5 anthropic
copy config\service.example.json config\service.json      (metti il tuo files_dir; strategie e stadi)
set XAI_TOKEN=<almeno 24 caratteri casuali>
set ANTHROPIC_API_KEY=<chiave>        (solo se "ai.enabled": true; in alternativa "ant auth login")
cd dashboard && npm install && npm run build && cd ..
python scripts\xai_service.py config\service.json
```
Apri `http://127.0.0.1:8765`, inserisci il token. Per i comandi inserisci il segreto `InpCommandSecret` (resta solo
nella pagina). Nella config una strategia fa ingressi in demo solo con `"stage": "DEMO"` **e** se è nella lista
`InpDemoStrategies` dell'Executor: doppio consenso voluto.

## 5. Laboratorio sui dati del broker (consigliato prima della demo)
```bat
python scripts\research_run.py --mt5 XAUUSD --bars 60000          (aggiungi --dxy USDX se il broker ha il DXY)
```
Riscrive `research/RISULTATI_LAB.md` su M15 e H1 del tuo broker. Solo le famiglie con "Esito DEMO" vanno messe in
`InpDemoStrategies` / `"stage": "DEMO"`.

## 6. Prove di collaudo in demo (da fare e annotare)
1. Riavvio del VPS con posizione aperta → nessun ordine doppio, stop al suo posto (`XAI_events.csv`).
2. Python spento con posizione aperta → il Guardian MT5 continua (BE/parziale/trailing), nessun nuovo ingresso.
3. Rete staccata 2 minuti → robot DISCONNECTED, nessun ordine.
4. Stop spostato a mano più lontano → ripristinato (`InpManualSlPolicy=RESTORE`).
5. Kill switch dalla dashboard → nessun ingresso; riarmo solo scrivendo RIARMA.
6. Evento USD ad alto impatto → nessun ingresso 15 min prima / 5 dopo (`last_veto = NEWS_WINDOW`).
7. AI spenta o senza budget → solo strategie `quant_only`, le altre WAIT.
