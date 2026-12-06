# XAUUSD PREDICT AI - come partire (5 minuti)

Funziona con **qualsiasi broker** (Vantage, Axi, ...) e **qualsiasi conto** (demo o reale): lo metti sul grafico
dell'oro e lavora su quel conto. Lotto e modalità li decidi tu.

## 1. Le chiavi delle AI gratuite (una volta sola, 10 minuti)
Sono gratis, senza carta di credito. **Non mandarle a nessuno (nemmeno in chat)**: vanno solo nel file CHIAVI.txt sul tuo PC.

**Groq (la principale, velocissima)**
1. Apri console.groq.com e premi "Sign in" > "Continue with Google".
2. Nel menu a sinistra: **API Keys** > **Create API Key**, nome "predict", conferma.
3. Copia la chiave (inizia con `gsk_`): si vede una volta sola.

**Gemini (Google: guarda anche la foto del grafico)**
1. Apri aistudio.google.com ed entra con Google; accetta le condizioni.
2. Premi **Get API key** > **Create API key** (se chiede un progetto, "Create API key in new project").
3. Copia la chiave (inizia con `AIza`).

**AI di riserva SENZA chiave (già inclusa, non devi fare niente)**: se tutte le AI con chiave sono bloccate, il bot usa
da solo **Pollinations**, gratis e senza registrazione. È più lenta (circa una risposta ogni 45 secondi) e riceve un
fascicolo accorciato, ma il bot non resta mai senza cervello. Le chiavi qui sotto sono FACOLTATIVE: se non riesci a
crearle, va bene lo stesso.

**Scorte in più (facoltative, gratis: se Gemini o Groq si bloccano il bot passa a queste)**
- **SambaNova**: cloud.sambanova.ai > accedi (Google va bene) > **API Keys** > **Create API Key** > copia.
- **NVIDIA**: build.nvidia.com > **Login** (crea l'account con la tua email) > in alto **Get API Key** (o apri un modello e
  premi "Get API Key") > **Generate Key** > copia la chiave che inizia con `nvapi-`.
- **OpenRouter**: openrouter.ai > Sign in con Google > il tuo profilo in alto a destra > **Keys** > **Create Key** > copia
  (inizia con `sk-or-`). Usa solo i modelli gratuiti: non serve ricaricare credito.
- **Cerebras**: cloud.cerebras.ai > accedi con Google > alla schermata dei crediti scegli **Limited Credits** (gratis,
  senza carta) > Continue > **API Keys** > **Generate API Key** (inizia con `csk-`).
- **GitHub Models** (se hai un account GitHub): github.com > Settings > Developer settings > Personal access tokens >
  Fine-grained tokens > Generate new token > in Permissions aggiungi **Models: Read** > Generate > copia
  (inizia con `github_pat_`) e mettilo in `GITHUB_MODELS_TOKEN`.
- **Mistral**: la chiave c'è già; per usarla attiva il piano gratuito **Experiment** su console.mistral.ai (Billing,
  verifica col telefono).

**Dove metterle**: al primo doppio clic su AVVIA_PREDICT_AI.bat si apre **CHIAVI.txt** nel Blocco note. Incolla ogni
chiave dopo il suo `=` (niente spazi, niente virgolette), per esempio `GROQ_API_KEY=gsk_...`. Salva (Ctrl+S), chiudi e
rilancia il .bat. Nella finestra nera vedrai "Chiavi AI trovate: gemini, groq ..." e per ognuna "attiva".
Se una chiave è sbagliata, la finestra lo dice e il bot passa alle altre. Bastano Groq + Gemini, ma le AI gratuite a volte sono
intasate: con anche Cerebras e Mistral il bot non resta mai senza AI e risponde in pochi secondi.

## 2. Avvio
1. Apri MetaTrader 5 e fai il login al conto (prima la **DEMO**).
2. Doppio clic su **AVVIA_PREDICT_AI.bat**. La prima volta installa Python (se manca) e i pacchetti: qualche minuto.
3. Il programma copia e compila da solo l'EA. In MT5: Navigatore > Expert Advisors > tasto destro > **Aggiorna**.
4. Trascina **XAUUSD_PREDICT_AI** sul grafico dell'oro (XAUUSD, GOLD, XAUUSD.r... qualsiasi timeframe).
   Impostazioni: **Lotto** (lo scegli tu), **Modalità** OSSERVAZIONE (trade virtuali) o TRADING (ordini veri).
5. Lascia aperta la finestra nera: è il cervello. Se si ferma, riparte da sola dopo 30 secondi.
6. **Dalla seconda volta in poi non serve più il .bat**: il primo avvio copia tutto dentro MetaTrader, e quando l'EA è
   sul grafico avvia (e riavvia) il cervello da solo. Serve solo una spunta: proprietà dell'EA > scheda **Dipendenze** >
   **Consenti importazione DLL**. Il cervello parte in una finestra ridotta a icona; ne gira sempre uno solo.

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
- **RADAR DELL'ORO** (sotto il robot): i 7 timeframe colorati (verde su, rosso giù), la previsione sul prossimo dato
  (prima/dopo/fuori), il calendario di tutte le valute, le notizie, gli altri mercati, il piano della sessione, il COT e il conto.
- **Analisti**: i voti dei 4 analisti (tecnico, istituzionale, macro, statistico) e la fase del mercato.
- **MEMORIA E AUTO-APPRENDIMENTO**: le condizioni in cui vince e perde di più, cosa fa l'oro in certe situazioni (Londra che rompe l'Asia, sweep, New York volatile) e la versione del manuale.
- Linee gialle verticali sul grafico: i dati rossi in arrivo.
- Bottone **STOP entrate**: niente nuove entrate (il trade aperto continua a essere gestito). **RIPRENDI** per ripartire.
- Sul grafico: linee di entrata, stop, obiettivo e frecce delle decisioni (per rivedere la giornata).
- Diario, lezioni, decisioni: cartella `MQL5\Files\PREDICT_AI` del terminale (File > Apri cartella dati).

## 6. Se qualcosa non va
- "AI NON collegata": la finestra nera è chiusa o bloccata, rilancia il .bat.
- "nessuna chiave AI": controlla CHIAVI.txt.
- Errore di compilazione: apri XAUUSD_PREDICT_AI.mq5 in MetaEditor, premi F7 e mandami la foto degli errori.


## Cosa fa da solo, H24
- Ogni 15 minuti (chiusura candela M15), in tutte le sessioni (Asia, Londra, New York), decide BUY / SELL / ATTENDI.
  Si sveglia anche prima e dopo i dati rossi e quando il prezzo rompe il massimo o il minimo di ieri.
- Entra a mercato se la fiducia finale è almeno 6 su 10 (il secondo parere contrario toglie 2 punti).
- Lo stop c'è sempre; si sposta (pareggio o trailing) solo dopo che il trade ha guadagnato almeno 1R.
- Se si ferma per un errore riparte da solo; se MetaTrader si scollega si ricollega; se le AI con chiave sono bloccate
  usa quella senza chiave.
- Nel fine settimana il mercato è chiuso: il pannello scrive "mercato CHIUSO" e il bot aspetta l'apertura.
