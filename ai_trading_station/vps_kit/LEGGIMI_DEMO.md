# AVVIO DEMO - robot XAUUSD in un doppio clic

1. Apri **MetaTrader 5 Vantage** e fai login sul **conto DEMO**.
2. Estrai lo ZIP dove vuoi, apri `XAI_DEMO\ai_trading_station\vps_kit` e fai **doppio clic su `AVVIA_DEMO.bat`**.
3. Il programma da solo: controlla che il conto sia demo, copia e compila il robot, prepara le impostazioni.
4. Quando te lo chiede, in MetaTrader 5 (una volta sola):
   - apri un grafico XAUUSD;
   - Navigatore (Ctrl+N) > Expert Advisors > trascina **XAI_Executor** sul grafico;
   - scheda *Comuni*: spunta *Consenti trading algoritmico*;
   - scheda *Input*: *Carica* > **XAI_DEMO.set** > OK;
   - pulsante **Algo Trading** verde.
5. Si apre la dashboard nel browser (token scritto nella finestra). Lascia aperte la finestra nera e MetaTrader.

Le volte successive: apri MT5 (il robot resta sul grafico) e fai doppio clic su `AVVIA_DEMO.bat`.

Cosa fa il robot: entrate intraday M15 (rottura prima mezz'ora di New York, rottura range asiatico, pullback sulla
EMA20) SOLO a favore del trend giornaliero e H4; stop oltre la struttura, obiettivo 3 R, chiusura dopo 12 ore;
lotto 0,01; tutte le protezioni dell'Executor attive (perdita giornaliera 1%, settimanale 3%, blocco al 5% dal picco,
pausa dopo 3 perdite, niente ingressi vicino alle notizie forti). Su conto reale NON apre.

Per fermare: chiudi la finestra nera (niente nuovi ingressi) e togli XAI_Executor dal grafico.
