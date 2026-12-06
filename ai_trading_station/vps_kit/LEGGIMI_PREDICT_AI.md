# XAUUSD PREDICT AI - come partire (5 minuti)

Funziona con **qualsiasi broker** (Vantage, Axi, ...) e **qualsiasi conto** (demo o reale): lo metti sul grafico
dell'oro e lavora su quel conto. Lotto e modalità li decidi tu.

## 1. Le chiavi delle AI gratuite (una volta sola)
- **Groq**: vai su console.groq.com, entra con Google, menu "API Keys" > "Create API Key", copia la chiave.
- **Gemini**: vai su aistudio.google.com, "Get API key" > "Create API key", copia la chiave (Gemini guarda anche la foto del grafico).
- Facoltative (riserve se le altre finiscono le richieste del giorno): openrouter.ai (Keys) e cloud.cerebras.ai (API Keys).
- Al primo avvio si apre **CHIAVI.txt** nel Blocco note: incolla le chiavi dopo il segno `=`, salva e chiudi.
  Le chiavi restano solo sul tuo PC e non vengono mai stampate.

## 2. Avvio
1. Apri MetaTrader 5 e fai il login al conto (prima la **DEMO**).
2. Doppio clic su **AVVIA_PREDICT_AI.bat**. La prima volta installa Python (se manca) e i pacchetti: qualche minuto.
3. Il programma copia e compila da solo l'EA. In MT5: Navigatore > Expert Advisors > tasto destro > **Aggiorna**.
4. Trascina **XAUUSD_PREDICT_AI** sul grafico dell'oro (XAUUSD, GOLD, XAUUSD.r... qualsiasi timeframe).
   Impostazioni: **Lotto** (lo scegli tu), **Modalità** OSSERVAZIONE (trade virtuali) o TRADING (ordini veri).
5. Lascia aperta la finestra nera: è il cervello. Se si ferma, riparte da sola dopo 30 secondi.

## 3. Modalità TRADING (quando decidi tu)
- In MT5 attiva il pulsante **Algo Trading** (verde) in alto: senza, il cervello non può mandare ordini.
- Strumenti > Opzioni > Expert Advisors: spunta "Consenti trading algoritmico".
- Lo stop loss parte sempre insieme all'ordine ed è sul server del broker: anche se il PC si spegne, lo stop resta.

## 4. Il PC acceso H24
- Impostazioni Windows > Sistema > Alimentazione: **Sospensione = Mai** (con la corrente).
- Windows Update: imposta le "ore di attività" per evitare riavvii improvvisi.
- Per avviarlo da solo all'accensione: tasto Windows + R, scrivi `shell:startup`, invio, e mettici un
  collegamento ad AVVIA_PREDICT_AI.bat (e uno a MetaTrader 5).

## 5. Il pannello
- Robot animato: **blu** = pensa/attende, **verde** = BUY, **rosso** = SELL.
- Vuoi un'altra immagine? Metti una foto chiamata **ROBOT.png** (o ROBOT.jpg) accanto al .bat e riavvia: la ritaglia e la anima da solo.
- Bottone **STOP entrate**: niente nuove entrate (il trade aperto continua a essere gestito). **RIPRENDI** per ripartire.
- Sul grafico: linee di entrata, stop, obiettivo e frecce delle decisioni (per rivedere la giornata).
- Diario, lezioni, decisioni: cartella `MQL5\Files\PREDICT_AI` del terminale (File > Apri cartella dati).

## 6. Se qualcosa non va
- "AI NON collegata": la finestra nera è chiusa o bloccata, rilancia il .bat.
- "nessuna chiave AI": controlla CHIAVI.txt.
- Errore di compilazione: apri XAUUSD_PREDICT_AI.mq5 in MetaEditor, premi F7 e mandami la foto degli errori.
