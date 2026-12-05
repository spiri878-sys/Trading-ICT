# Le idee di ICT RAPTOR AI provate sul nostro pacchetto H1 (oro)

Data: 05/12/2026. Script: `scripts/h1_raptor_idee.py`. Dati: `research/h1_raptor_idee.json`. SOLO RICERCA, nulla in automatico.

**Pacchetto H1 di partenza** (scelto sugli anni 2012-22):
- 6 regole sempre a favore del trend;
- stop strutturale, obiettivo da 1 a 3 volte il rischio secondo la regola;
- chiusura dopo 8 ore, massimo 2 posizioni aperte.

**Regola per adottare un'idea, fissata prima delle prove:**
- media per operazione migliore sia nella conferma (2020-22) sia nella prova finale (2023-26);
- con costi normali e doppi;
- almeno 0,4 operazioni al giorno.

"Media R" è il guadagno medio per operazione, in unità di rischio; "x2" indica la prova con costi doppi.

| Variante | Scoperta 2012-19 | Conferma 2020-22 | Finale 2023-26 | x2 conferma | x2 finale | Operazioni/giorno |
|---|---|---|---|---|---|---|
| Pacchetto attuale | +0,121 | +0,081 | +0,068 | +0,061 | +0,036 | 0,72 |
| Parziali Raptor (20% a +0,7R e pareggio, 20% a +2R), 8 ore | +0,107 | +0,059 | +0,068 | +0,041 | +0,033 | 0,72 |
| Gestione Raptor completa (parziali, resto a 4R, fino a 3 giorni) | +0,135 | +0,152 | +0,277 | +0,144 | +0,244 | 0,57 |
| **Solo 4R e fino a 3 giorni, senza parziali** | **+0,159** | **+0,267** | **+0,415** | **+0,239** | **+0,373** | 0,50 |
| Obiettivo della regola ma fino a 3 giorni | +0,144 | +0,181 | +0,311 | +0,169 | +0,269 | 0,55 |
| Cervello + soglia viva (30%), dal 2016 | (2016-19) +0,003 | +0,123 | +0,074 | +0,096 | +0,037 | 0,52 |
| Cervello + soglia viva (50%), dal 2016 | (2016-19) -0,011 | +0,150 | +0,123 | +0,121 | +0,087 | 0,38 |
| Salta i segnali "fuori scala" | +0,125 | +0,081 | +0,060 | +0,061 | +0,026 | 0,66 |

Il cervello si può provare solo dal 2016, perché prima non ha abbastanza storia per imparare; per confronto, il pacchetto attuale nel 2016-19 fa circa +0,027.

**Verifica che non sia un valore fortunato.** Con tenuta da 8 a 120 ore e obiettivo da 2R a 6R, a costi doppi: da 16 ore in su migliorano sempre tutti e tre i periodi. È un andamento regolare, non un picco isolato.

**Anno per anno, a 0,01 lotti, con i costi veri:**

| | Pacchetto attuale | 4R fino a 3 giorni |
|---|---|---|
| Anni positivi | 12/16 | 14/16 |
| Totale 2011-2026 | +265R (+1.623 $) | +463R (+3.950 $) |
| Discesa massima | 29R | 42R |
| Totale senza il 2025 | +238R | +320R |

## Esito

- **Parziali Raptor: NO.** Peggiorano sempre un po' il risultato (in media).
- **Gestione Raptor completa: passa la regola**, ma solo perché tiene aperto più a lungo. Togliendo i parziali va ancora meglio.
- **Cervello + soglia viva: NO.** Va meglio nel 2020-26 ma peggio nel 2016-19. Con il 50% scende a 0,38 operazioni al giorno, sotto il minimo.
- **Monitor fuori scala: NO come filtro.** I segnali fuori scala vanno addirittura un po' meglio (+0,076 contro +0,055). Resta utile solo come avviso.
- **Giornale dei perché: utile come trasparenza.** Ogni segnale scartato viene annotato con i suoi motivi. I più frequenti:
  - distanza dal massimo di ieri;
  - stop troppo largo;
  - candela troppo grande;
  - ADX (forza del trend).
- **Scoperta vera: lasciare correre.** Obiettivo 4R e chiusura dopo 72 barre H1, invece di 8 ore. Funziona perché le regole entrano a favore del trend, e il trend sull'oro tende a durare più di 8 ore.

**Attenzione:**
- questa uscita è emersa dalle prove di controllo dopo aver visto anche gli anni finali, quindi va confermata altrove;
- le discese sono più profonde (42R contro 29R);
- tenendo aperto la notte si paga lo swap, che nelle prove è già incluso.

**Prossimo passo:** nel robot `XAI_Strategie.mq5` c'è la nuova opzione `InpH1UscitaLunga`, spenta di serie. Va fatto un confronto nel Tester MT5 tra la versione spenta e quella accesa. Non va in demo senza la tua approvazione.
