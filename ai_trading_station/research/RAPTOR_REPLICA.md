# ICT RAPTOR AI PRIME: analisi di tutto il materiale pubblico + replica provata sull'oro

Data: 05/12/2026. Script: `scripts/raptor_replica.py`. Risultati completi: `research/raptor_replica.json`.

## 1. Cosa ho guardato (senza login, senza registrazioni)

| Fonte | Come | Quanto |
|---|---|---|
| YouTube, 43 video lunghi + 34 short | copertine + i 3 fotogrammi che YouTube salva da DENTRO ogni video (a 1/4, 1/2, 3/4) | 77 video, 308 immagini |
| Short con schede tecniche | copertina verticale a piena risoluzione (1080x1920) | 12 schede lette parola per parola |
| Sito autotraderforexclub.raptorecosystem.com / autotraderforexclubea.com | tutti i file pubblici: 10 video, foto delle operazioni, certificati, immagini | 53 file |
| Instagram @autotraderforexclub_ea | pagina pubblica "incorporabile" del profilo | 22 post su 45 (gli altri e i reel si vedono solo da loggati) |

Non visto: l'audio e il resto dei video YouTube (YouTube da qui chiede il login), i 23 post Instagram più vecchi e i reel.

## 2. Come funziona il loro bot (dalle loro schede, "la cascata dei modelli")

1. **5 celle ICT**: PPK, OTEOF, PO3, UNIOF, LS. Sono i punti di ingresso. Non spiegano cosa siano PPK, OTEOF e UNIOF.
2. **~49.000 segnali storici**: oro ed EUR dal 2005, NAS dal 2018, ognuno con il suo esito vero.
3. **92 ingressi**: struttura, volatilità, sessione, spread, stop, probabilità della cella. Sono "solo rapporti, mai prezzi".
4. **Il modello VEDE-25**: gradient boosting (cioè LightGBM o simile), 1500 alberi, 127 foglie. Allenato fino al 31/12/2025, poi congelato. È la stessa tecnica del nostro "cervello".
5. **Soglia viva**: prende solo il 20% migliore degli ultimi 1000 punteggi. In pratica ne prendono il 10%: 1783 giudicati, 179 presi.
6. **Gestione in barre M1**:
   - 20% chiuso a +0,7R e stop a pareggio;
   - 20% chiuso a +2R;
   - il 60% resta aperto fino a 4R.
7. **Rischio che respira**: 1,92% per operazione. Pieno fino a -5% dal massimo, poi scende fino a ×0,25 a -23,75%.
8. **Costi**: spread e swap letti dal broker. Un monitor segnala gli ingressi "mai visti".

Altri dettagli dal menu (fotogrammi dei video "Spiegazione menù") e da Instagram:
- tester MT5 Vantage, grafico M5, dati 2005-maggio 2025;
- modalità LIVE / PROP CHALLENGE / PROP FUNDED / FLIP;
- "quanto spingere": aggressivo, equilibrato, prudente;
- filtro notizie ±30 minuti;
- opzione "modello che si allena da solo";
- "BE + parziale libera il posto": apre una posizione nuova solo quando quella aperta è già a pareggio;
- "secondo cervello macro";
- avvisi Telegram.

Per costruzione è lo stesso tipo di sistema che abbiamo noi: regole ICT, poi un modello LightGBM che sceglie, poi la gestione. Non è un'altra categoria. Nessuna rete neurale: le schede dicono gradient boosting. ONNX è solo il formato del file del modello.

## 3. I loro risultati, letti con attenzione

- **2026, fuori campione (schede)**:
  - oro +101%, NAS +11%, EUR +18%;
  - oro: 172 operazioni a 1,92% di rischio, profit factor circa 1,65, discesa massima 23% al 95° percentile;
  - è nel **tester**, non su un conto reale verificato.
- **Video "dal 2005"**: curve perfette, per esempio EURUSD con 1.000 → 36 milioni, 90,7% di operazioni vinte, profit factor 3,92, discesa massima 1%.
  - Il modello però è allenato proprio su 2005-2025.
  - Quindi quei backtest guardano gli stessi dati che il modello ha imparato a memoria: **non valgono come prova**.
  - 1500 alberi da 127 foglie imparano a memoria molto bene.
- **Video su periodi brevi e recenti** (prop, flip): spesso le curve sono piatte o scendono.
- **Mancano**:
  - un conto reale verificato (Myfxbook o simile);
  - le prove anno per anno fuori campione: l'unico anno "mai visto" è il 2026.

## 4. La replica, provata come loro e poi più severa

- **Cosa ho replicato**: le 5 celle con le definizioni ICT standard, la stessa gestione 20/20/60 a 0,7R/2R/4R, la soglia viva dell'80% sugli ultimi 1000 punteggi e il rischio che respira.
- **Costi**: i nostri, cioè 0,29 $ a giro più il loro swap.
- **Ingressi del modello**: 50, tutti rapporti.
- **Dati**: oro M15 del broker 2010-2026; parziali e pareggio decisi sulla chiusura M15.
- **Prova "come loro"**: modello allenato fino al 31/12/2025 e congelato, provato su gennaio-ottobre 2026.
- **Prova più severa**: la stessa cosa ripetuta per ogni anno dal 2018 al 2025, sempre allenando solo sugli anni prima.

Segnali grezzi delle 5 celle 2010-2026: 81.668, tutti negativi da soli (media da -0,04 a -0,10 R).

Cervello "PRUDENTE" (300 alberi, 7 foglie), una posizione alla volta:

| Anno (mai visto) | Presi | Al giorno | Media R | PF | Conto a 1,92% | Discesa max | Tutti i segnali | A caso |
|---|---|---|---|---|---|---|---|---|
| 2018 | 409 | 1,6 | +0,035 | 1,07 | +19,5% | 27% | -0,081 | -0,078 |
| 2019 | 417 | 1,6 | -0,079 | 0,86 | -31,9% | 34% | -0,119 | -0,118 |
| 2020 | 431 | 1,7 | -0,102 | 0,82 | -28,1% | 37% | -0,096 | -0,091 |
| 2021 | 364 | 1,4 | -0,011 | 0,98 | -6,1% | 28% | -0,107 | -0,104 |
| 2022 | 398 | 1,5 | -0,025 | 0,95 | -24,4% | 26% | -0,060 | -0,058 |
| 2023 | 349 | 1,4 | -0,010 | 0,98 | -22,3% | 26% | -0,087 | -0,087 |
| 2024 | 324 | 1,3 | +0,028 | 1,06 | -2,2% | 24% | -0,070 | -0,071 |
| 2025 | 391 | 1,5 | +0,031 | 1,06 | -16,6% | 24% | -0,085 | -0,084 |
| **2026 (come loro)** | 308 | 1,5 | **+0,161** | **1,33** | **+76,1%** | 20% | -0,051 | -0,046 |

Il cervello "LORO" (1500 alberi, 127 foglie) fa peggio: nel 2026 dà -0,023 R, con profit factor 0,96.

## 5. Conclusione onesta

- **Sì, ci si arriva.** Con il loro stesso metodo, sul 2026 la replica fa +76%, con profit factor 1,33, circa 1,5 operazioni al giorno e discesa massima del 20%. Siamo nella stessa zona dei loro numeri: +101%, profit factor circa 1,65.
- **Ma il 2026 è un anno speciale.** Ripetendo la stessa identica prova sugli 8 anni prima, nessuno regge: quasi tutti finiscono negativi a rischio 1,92%. Il 2026 dell'oro (da 4.400 a 5.600 e ritorno, movimenti enormi) premia questo tipo di gestione con obiettivo a 4R.
- **Il "cervello" funziona davvero come selettore.** Ogni anno le operazioni scelte fanno da +0,05 a +0,10 R meglio che prenderle a caso. Però parte da segnali che perdono circa 0,08 R l'uno, quindi quasi sempre non basta.
- **Il loro rischio** (1,92% con la discesa massima che dicono loro, 23%) significa perdite del 25-35% del conto negli anni storti. La nostra regola resta 0,01 lotti e solo demo.
- **Cosa prendiamo nel nostro progetto**, perché è provato utile:
  - soglia viva, cioè il quantile degli ultimi punteggi;
  - "giornale dei perché" (ogni segnale scartato scrive i motivi);
  - monitor "fuori scala";
  - gestione a parziali come opzione da provare.

  Niente va in automatico senza approvazione.
