# ICT RAPTOR AI PRIME sull'oro: verifica seria (9 anni mai visti, 6 varianti)

Data: 05/12/2026. Script: `scripts/raptor_verifica.py`. Dati completi: `research/raptor_verifica.json`.

## Cosa sappiamo del bot (dalle loro schede, dal menu e dai post)

- **Ingressi:** 5 tipi di segnale ICT (PPK, OTEOF, PO3, UNIOF, LS), circa 9 al giorno sull'oro, su grafico M5.
- **Il "cervello":** un modello che dà un voto a ogni segnale.
  - È un gradient boosting da 1500 alberi, cioè lo stesso tipo di modello che usiamo noi.
  - Guarda 92 misure del contesto del segnale.
  - È allenato fino al 31/12/2025 e poi congelato.
- **Soglia viva:** entra solo con i voti migliori, il 20% più alto degli ultimi 1000 voti.
- **Gestione:**
  - chiude il 20% a +0,7R e porta lo stop a pareggio;
  - chiude un altro 20% a +2R;
  - lascia correre il 60% fino a 4R.
- **Rischio:** 1,92% del conto per operazione.
  - Resta pieno finché il conto non scende più del 5% dal massimo.
  - Oltre, cala fino a ×0,25 quando la discesa arriva al 23,75%.
- **Opzioni del menu:**
  - "BE + parziale libera il posto": una nuova posizione solo quando quella aperta è già a pareggio;
  - "modello che si allena da solo";
  - filtro notizie, spento di serie;
  - modalità live, prop e flip.
- **Le loro prove:**
  - Anni 2005-2025 nel tester: sono gli stessi anni su cui il modello ha imparato, quindi non dimostrano niente (per esempio EURUSD con il 90,7% di operazioni vinte).
  - 2026 nel tester: oro +101%, circa 172 operazioni a settembre. È l'unico anno che il modello non aveva visto.

## La prova

- **Cosa ho fatto:** ho ricostruito il bot, cioè le 5 celle, la gestione, la soglia viva e il rischio.
- **Come:** l'ho provato come fanno loro col 2026, ma su **9 anni** (2018-2026). Ogni anno il modello impara solo dagli anni prima.
- **Le varianti:** sono quelle del loro menu, più una con costi doppi.
- **Dati:** oro M15 del broker. I parziali sono decisi sulla chiusura M15. Con lo stop e il parziale nella stessa barra, conta prima lo stop.

**Come leggere le colonne:**
- "Media R" è il guadagno medio per operazione, in unità di rischio.
- "Conto" è il risultato a 1,92% di rischio per operazione.
- "Caso" indica quanto spesso, scegliendo a caso lo stesso numero di segnali, si fa altrettanto.

### Variante BASE (la più fedele)

| Anno | Operazioni | Media R | Conto a 1,92% | Caso fa meglio |
|---|---|---|---|---|
| 2018 | 409 | +0,035 | +19,5% | 4% |
| 2019 | 418 | -0,072 | -31,2% | 23% |
| 2020 | 424 | -0,111 | -31,3% | 59% |
| 2021 | 355 | -0,015 | -7,3% | 8% |
| 2022 | 397 | -0,034 | -25,6% | 35% |
| 2023 | 350 | -0,013 | -22,4% | 13% |
| 2024 | 321 | +0,038 | +5,0% | 7% |
| 2025 | 389 | +0,030 | -16,6% | 12% |
| **2026** | 313 | **+0,132** | **+45,7%** | 1% |

Nel 2025 la media è positiva ma il conto chiude in perdita: con l'interesse composto anche una media leggermente positiva può finire sotto.

Il 2026 è fatto quasi tutto in due mesi: giugno vale +18 R e settembre +19 R, mentre gli altri otto mesi sommati sono circa zero.

### Tutte le varianti, totale 2018-2026

| Variante | Anni positivi 2018-25 | Media R 2018-25 | 2026 | Conto 2018-2026 a 1,92% | Discesa massima | Conto a 0,5% |
|---|---|---|---|---|---|---|
| BASE | 3 su 8 | -0,020 | +0,132 | -5% | 60% | -6% |
| POSTO (libera il posto) | 3 su 8 | -0,029 | +0,134 | -33% | 72% | -13% |
| SOGLIA 90% | 3 su 8 | -0,003 | +0,101 | -10% | 40% | -8% |
| AUTO (si allena da solo) | 4 su 8 | -0,003 | +0,033 | +4% | 50% | -5% |
| MEDIO (cervello più grande) | 6 su 8 | -0,014 | +0,099 | -49% | 78% | -38% |
| COSTI ×2 | 3 su 8 | -0,033 | +0,121 | -43% | 55% | -22% |

Il cervello "come il loro", da 1500 alberi e 127 foglie, provato nella replica precedente, fa peggio: nel 2026 dà -0,023 R.

## Verdetto

1. **Nel 2026 i loro numeri sono credibili.** La replica fedele, come la provano loro, guadagna dal +46% al +77% nel 2026: siamo nella zona del loro +101%. Quindi non è un falso nel senso che "il simulatore mente".
2. **Ma è un anno solo, e fortunato.** Rifacendo la stessa identica prova sugli 8 anni prima, il sistema è circa a zero o in perdita in tutte le varianti. Da 2018 a 2026 nessuna variante guadagna in modo serio.
3. **Il rischio è pesante.** Con il loro rischio dell'1,92% il conto passa per discese massime del 40-78%. Chi l'avesse comprato nel 2019, nel 2020 o nel 2022 avrebbe perso circa il 25-30% in un anno.
4. **Il "cervello" funziona solo in parte.** In quasi tutti gli anni sceglie meglio del caso, ma parte da segnali ICT che da soli perdono circa 0,08 R l'uno, e non basta.
5. **Le loro prove "dal 2005" sono marketing.** Sono fatte sui dati da cui il modello ha imparato. Manca un conto reale verificato.

**In sintesi:** il prodotto non è fuffa tecnica, perché il metodo è vero e serio. Ma come prova che funziona nel tempo è soprattutto marketing: mostrano l'anno buono. Sull'oro non dimostra un vantaggio stabile.

**Limiti della prova:**
- Non conosciamo le loro definizioni esatte di PPK, OTEOF e UNIOF, né le loro 92 misure.
- Uso barre M15, non M1.

Se le loro celle fossero diverse il risultato potrebbe cambiare. Ma la loro stessa prova sul 2026, l'unica fuori campione che mostrano, è dello stesso tipo e non dice niente sugli altri anni.
