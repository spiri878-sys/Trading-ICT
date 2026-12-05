# XAI_Strategie: backtest nel Tester di MetaTrader 5 (e poi demo)

Robot AUTONOMO: tutto dentro MT5, niente Python. Lotto fisso 0,01, solo conto demo, nessuna martingala/griglia.
Entrate: pacchetto H1 (6 regole) + pacchetto M15 (12 regole) di research/MEGA_SEARCH.md, sempre col trend,
stop strutturale, obiettivo 1-3 volte il rischio, chiusura dopo 8 ore, massimo 2 posizioni per pacchetto.

## 1. Installare (una volta)
1. MetaTrader 5 > menu File > Apri cartella dati > MQL5 > Experts: copia qui XAI_Strategie.mq5
2. Navigatore (Ctrl+N) > Expert Advisors > tasto destro > Aggiorna
3. Doppio clic su XAI_Strategie con tasto destro > Modifica: si apre MetaEditor > tasto Compila (F7).
   In basso deve dire "0 errors". Se ci sono errori: foto della finestra in basso e mandamela.

## 2. Backtest (Visualizza > Tester di strategia, oppure Ctrl+R)
- Expert: XAI_Strategie       - Simbolo: XAUUSD (quello del tuo broker)
- Timeframe: M15              - Periodo: dal 2023.01.01 a oggi (poi, se vuoi, anche 2020-2022)
- Modello: "Ogni tick basato su tick reali" (o "OHLC 1 minuto" se e' lento)
- Deposito: 10000 USD, leva 1:100 (o la tua)
- Premi Avvia. Con "Visualizzazione" spuntata vedi il grafico con le entrate in diretta.
Alla fine: scheda "Backtest" (risultato) e "Grafico". Fai foto/salva il rapporto (tasto destro > Salva come report).

Il file degli ingressi e' in: File > Apri cartella dati > (cartella su) > Common > Files > XAI_strategie_ingressi.csv
Mandamelo: lo confronto con la ricerca (scripts/confronta_backtest_mt5.py) per verificare che il robot faccia
esattamente le stesse entrate provate.
Nota: nel Tester il filtro notizie non esiste (non ci sono notizie storiche).

## 3. Demo dal vivo
Grafico XAUUSD (qualsiasi timeframe) > trascina XAI_Strategie > scheda Comuni: "Consenti trading algoritmico" >
pulsante Algo Trading verde. Su conto reale NON parte (InpAllowRealAccount=false).

## Impostazioni (scheda Input)
InpLot 0,01 | InpUseH1 / InpUseM15 accendi-spegni i pacchetti | InpMaxPosPerPackage 2 | InpMaxSpreadUSD 0,60 |
InpMaxDailyLossPct 3 | InpServerMinusNY 7 (Vantage) | InpLogTrades true
InpH1UscitaLunga (falso di serie): se VERO, il pacchetto H1 punta a 4 volte il rischio e chiude dopo 72 barre H1
invece di 8 ore. Nella ricerca (research/H1_RAPTOR_IDEE.md) rende di piu' in tutti i periodi, ma con discese piu'
profonde: va confermato qui.

## 4. Prova "uscita lunga" (05/12)
Fai DUE backtest uguali (solo pacchetto H1: InpUseM15 = falso, dal 2020.01.01 a oggi):
1. InpH1UscitaLunga = falso   2. InpH1UscitaLunga = vero
Mandami le due schede "Backtest" (foto o report salvato) e i due file XAI_strategie_ingressi.csv (rinomina il primo
prima di fare il secondo, altrimenti si sommano).
