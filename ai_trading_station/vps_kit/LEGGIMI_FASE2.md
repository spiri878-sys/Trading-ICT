# Kit FASE 2 – verifica tecnica (PC o VPS Windows, Vantage MT5, conto DEMO)

## Strada veloce: solo i dati (2-5 minuti, nessun passo a mano)
MetaTrader 5 Vantage aperto, poi doppio clic su **`ESPORTA_DATI.bat`**. Legge lo storico XAUUSD del broker
(M15, H1, H4, D1), controlla l'ora del server e la qualità dei dati, e crea in `risultati\` il file
`FASE2_RISULTATI_<data>.zip` da mandarmi. Non compila, non avvia l'Executor, non invia ordini.

## Strada completa (verifica di tutto il sistema)

Il kit **non invia ordini**, non tocca posizioni, lotto o protezioni, non accende l'Algo Trading.
Le prove con l'Executor partono solo se il programma verifica da sé: conto DEMO, pulsante Algo Trading spento,
Executor con `InpEnableTrading=false`. Altrimenti quelle prove risultano NOT TESTED.

## Prima di iniziare
1. MetaTrader 5 di Vantage **aperto** ed entrato nel **conto DEMO**.
2. Pulsante **Algo Trading** nella barra in alto **spento**.
3. Meglio a **mercato aperto** (lunedì–venerdì, non tra le 23:00 e l'01:00 italiane): con il mercato chiuso
   alcuni controlli sui tick risultano WARNING e vanno ripetuti.
4. (Consigliato) Strumenti → Opzioni → Grafici → *Max barre nel grafico* = **Illimitato**, poi riavvia MT5:
   serve per leggere più anni di storico.

## Avvio
Doppio clic su **`ESEGUI_FASE2.bat`** (in questa cartella). La prima volta prepara Python (se manca lo installa
con il tuo consenso) e scarica i pacchetti necessari: qualche minuto.

Durante l'esecuzione (20–40 minuti in tutto) il kit ti chiede **4 azioni** su MT5, una alla volta, e si accorge da
solo quando le hai fatte (tasto **S** per saltare un passo: risulterà NOT TESTED):
1. trascinare lo script **XAI_SelfTest** su un grafico (autotest);
2. trascinare **XAI_Executor** su un grafico XAUUSD M15 con **InpEnableTrading = false** e *Consenti trading
   algoritmico* **disattivato**;
3. togliere l'Executor dal grafico (prova di interruzione: il kit aspetta ~35 s);
4. rimetterlo con gli stessi input.
Alla fine il kit legge lo storico (alcuni minuti, non serve la tua presenza).

Opzioni (da una finestra `cmd` in questa cartella): `ESEGUI_FASE2.bat --terminal "C:\...\terminal64.exe"`
se hai più terminali; `--symbol NOME` se l'oro non si chiama XAUUSD.

## Cosa restituire
Nella cartella `risultati\` trovi:
- `FASE2_RISULTATI_<data>.zip` ← **questo è il file da mandarmi** (contiene tutto quanto sotto);
- `FASE2_<data>\FASE2_REPORT_VANTAGE_MT5.pdf` – il rapporto;
- `FASE2_<data>\logs\` – compilazione, autotest, console del kit, log MT5 filtrati, orologio di Windows;
- `FASE2_<data>\dati\` – storico XAUUSD del broker (M15, H1, H4, D1) per la Fase 3;
- `FASE2_<data>\backup\` – copie dei file MQL5 che erano già nel terminale prima della copia.

Nel rapporto il numero di conto e il nome del titolare sono mascherati; password e chiavi non vengono mai lette.
