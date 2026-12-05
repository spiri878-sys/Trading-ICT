# Mercati: verifica 2022-2026 (mai vista in addestramento)

Modello scelto sugli anni 2019-2021. Calibrazione dell'anno Y stimata solo sugli anni prima di Y. 'media' = frequenza dell'evento nello stesso campionato nei 3 anni prima. Stagioni = quota di stagioni con Brier migliore della media. Fascia 70% = quando dice >= 70%: previsto / uscito.

- **angoli**: modello LightGBM, dispersione casa 1.40 / ospite 1.38
- **gol**: modello LightGBM + mercato, dispersione casa 0.94 / ospite 0.96, rho -0.04
- **gol 1° tempo**: modello LightGBM, dispersione casa 0.98 / ospite 0.98, rho +0.01
- **gol 2° tempo**: modello LightGBM, dispersione casa 0.94 / ospite 0.96, rho +0.01
- **falli**: modello LightGBM, dispersione casa 1.04 / ospite 1.06
- **gialli**: modello LightGBM, dispersione casa 0.88 / ospite 0.86
- **cartellini**: modello LightGBM, dispersione casa 1.08 / ospite 1.08
- **tiri**: modello LightGBM, dispersione casa 1.50 / ospite 1.48
- **tiri in porta**: modello LightGBM, dispersione casa 1.14 / ospite 1.14

Backtest soldi 1X2 + O/U 2.5 (regole fisse): massima: +3.9% su 1218, Pinnacle: -2.5% su 107, Bet365: -1.2% su 163. Bookmaker dell'utente: Bet365.

| mercato | log-loss vs media | calibrazione (errore) | stagioni | fascia 70% | soldi | esito |
|---|---|---|---|---|---|---|
| angoli: 1X2 A | 0.6115 vs 0.6583 (+7.1%) | 0.006 | 100% | 78% / 79% (312) | non provato | AMMESSO |
| angoli: 1X2 D | 0.3167 vs 0.3183 (+0.5%) | 0.001 | 100% | - | non provato | AMMESSO |
| angoli: 1X2 H | 0.6430 vs 0.6915 (+7.0%) | 0.006 | 100% | 78% / 77% (2093) | non provato | AMMESSO |
| angoli: handicap asiatico A | 0.5867 vs 0.6325 (+7.3%) | 0.004 | 100% | 78% / 77% (9554) | non provato | AMMESSO |
| angoli: handicap asiatico H | 0.5867 vs 0.6325 (+7.3%) | 0.004 | 100% | 80% / 81% (16228) | non provato | AMMESSO |
| angoli: doppia chance DA | 0.6430 vs 0.6915 (+7.0%) | 0.006 | 100% | 78% / 78% (788) | non provato | AMMESSO |
| angoli: doppia chance HA | 0.3167 vs 0.3183 (+0.5%) | 0.001 | 100% | - | non provato | AMMESSO |
| angoli: doppia chance HD | 0.6115 vs 0.6583 (+7.1%) | 0.006 | 100% | 78% / 78% (4310) | non provato | AMMESSO |
| angoli: draw no bet A | 0.6115 vs 0.6583 (+7.1%) | 0.006 | 100% | 78% / 79% (312) | non provato | AMMESSO |
| angoli: draw no bet H | 0.6430 vs 0.6915 (+7.0%) | 0.006 | 100% | 78% / 77% (2093) | non provato | AMMESSO |
| angoli: handicap europeo A | 0.5772 vs 0.6221 (+7.2%) | 0.004 | 100% | 77% / 77% (3641) | non provato | AMMESSO |
| angoli: handicap europeo D | 0.2913 vs 0.2934 (+0.7%) | 0.001 | 100% | - | non provato | AMMESSO |
| angoli: handicap europeo H | 0.6007 vs 0.6477 (+7.3%) | 0.005 | 100% | 79% / 79% (10506) | non provato | AMMESSO |
| angoli: pari/dispari ospite even | 0.6932 vs 0.6935 (+0.0%) | 0.005 | 80% | - | non provato | NON AMMESSO |
| angoli: pari/dispari ospite odd | 0.6932 vs 0.6935 (+0.0%) | 0.005 | 80% | - | non provato | NON AMMESSO |
| angoli: pari/dispari casa even | 0.6933 vs 0.6935 (+0.0%) | 0.009 | 60% | - | non provato | NON AMMESSO |
| angoli: pari/dispari casa odd | 0.6933 vs 0.6935 (+0.0%) | 0.009 | 60% | - | non provato | NON AMMESSO |
| angoli: pari/dispari even | 0.6933 vs 0.6934 (+0.0%) | 0.005 | 80% | - | non provato | NON AMMESSO |
| angoli: pari/dispari odd | 0.6933 vs 0.6934 (+0.0%) | 0.003 | 80% | - | non provato | NON AMMESSO |
| angoli: Over/Under ospite over | 0.5075 vs 0.5345 (+5.0%) | 0.001 | 100% | 84% / 84% (12315) | non provato | AMMESSO |
| angoli: Over/Under ospite under | 0.5075 vs 0.5345 (+5.0%) | 0.001 | 100% | 84% / 84% (12561) | non provato | AMMESSO |
| angoli: Over/Under casa over | 0.5342 vs 0.5641 (+5.3%) | 0.005 | 100% | 82% / 82% (9225) | non provato | AMMESSO |
| angoli: Over/Under casa under | 0.5342 vs 0.5641 (+5.3%) | 0.005 | 100% | 83% / 82% (16416) | non provato | AMMESSO |
| angoli: Over/Under totale over | 0.5627 vs 0.5685 (+1.0%) | 0.004 | 100% | 80% / 80% (13568) | non provato | AMMESSO |
| angoli: Over/Under totale under | 0.5627 vs 0.5685 (+1.0%) | 0.004 | 100% | 81% / 81% (15989) | non provato | AMMESSO |
| angoli: multi (fasce) | 0.4658 vs 0.4682 (+0.5%) | 0.001 | 100% | - | non provato | AMMESSO |
| cartellini: 1X2 A | 0.6750 vs 0.6895 (+2.1%) | 0.010 | 100% | - | non provato | AMMESSO |
| cartellini: 1X2 D | 0.5212 vs 0.5228 (+0.3%) | 0.002 | 100% | - | non provato | AMMESSO |
| cartellini: 1X2 H | 0.6214 vs 0.6358 (+2.3%) | 0.008 | 100% | - | non provato | AMMESSO |
| cartellini: handicap asiatico A | 0.4875 vs 0.4988 (+2.3%) | 0.006 | 100% | 86% / 86% (7368) | non provato | AMMESSO |
| cartellini: handicap asiatico H | 0.4875 vs 0.4988 (+2.3%) | 0.006 | 100% | 83% / 82% (10861) | non provato | AMMESSO |
| cartellini: doppia chance DA | 0.6214 vs 0.6358 (+2.3%) | 0.008 | 100% | 75% / 76% (4861) | non provato | AMMESSO |
| cartellini: doppia chance HA | 0.5212 vs 0.5228 (+0.3%) | 0.002 | 100% | 78% / 78% (1185) | non provato | AMMESSO |
| cartellini: doppia chance HD | 0.6750 vs 0.6895 (+2.1%) | 0.010 | 100% | 73% / 72% (1338) | non provato | AMMESSO |
| cartellini: draw no bet A | 0.6750 vs 0.6895 (+2.1%) | 0.010 | 100% | - | non provato | AMMESSO |
| cartellini: draw no bet H | 0.6214 vs 0.6358 (+2.3%) | 0.008 | 100% | - | non provato | AMMESSO |
| cartellini: handicap europeo A | 0.4982 vs 0.5094 (+2.2%) | 0.006 | 100% | 81% / 82% (7043) | non provato | AMMESSO |
| cartellini: handicap europeo D | 0.4081 vs 0.4108 (+0.7%) | 0.001 | 100% | - | non provato | AMMESSO |
| cartellini: handicap europeo H | 0.4840 vs 0.4953 (+2.3%) | 0.007 | 100% | 77% / 76% (11099) | non provato | AMMESSO |
| cartellini: pari/dispari ospite even | 0.6930 vs 0.6936 (+0.1%) | 0.005 | 100% | - | non provato | NON AMMESSO |
| cartellini: pari/dispari ospite odd | 0.6930 vs 0.6936 (+0.1%) | 0.004 | 100% | - | non provato | NON AMMESSO |
| cartellini: pari/dispari casa even | 0.6926 vs 0.6935 (+0.1%) | 0.006 | 80% | - | non provato | NON AMMESSO |
| cartellini: pari/dispari casa odd | 0.6926 vs 0.6935 (+0.1%) | 0.006 | 80% | - | non provato | NON AMMESSO |
| cartellini: pari/dispari even | 0.6931 vs 0.6937 (+0.1%) | 0.004 | 80% | - | non provato | NON AMMESSO |
| cartellini: pari/dispari odd | 0.6931 vs 0.6937 (+0.1%) | 0.002 | 80% | - | non provato | NON AMMESSO |
| cartellini: Over/Under ospite over | 0.4775 vs 0.4910 (+2.7%) | 0.003 | 100% | 86% / 86% (6316) | non provato | AMMESSO |
| cartellini: Over/Under ospite under | 0.4775 vs 0.4910 (+2.7%) | 0.003 | 100% | 85% / 85% (6878) | non provato | AMMESSO |
| cartellini: Over/Under casa over | 0.4624 vs 0.4769 (+3.0%) | 0.005 | 100% | 85% / 85% (3997) | non provato | AMMESSO |
| cartellini: Over/Under casa under | 0.4624 vs 0.4769 (+3.0%) | 0.005 | 100% | 86% / 87% (11049) | non provato | AMMESSO |
| cartellini: Over/Under totale over | 0.4914 vs 0.5077 (+3.2%) | 0.002 | 100% | 85% / 85% (9027) | non provato | AMMESSO |
| cartellini: Over/Under totale under | 0.4914 vs 0.5077 (+3.2%) | 0.002 | 100% | 84% / 85% (13439) | non provato | AMMESSO |
| falli: 1X2 A | 0.6553 vs 0.6927 (+5.4%) | 0.010 | 100% | 75% / 77% (730) | non provato | AMMESSO |
| falli: 1X2 D | 0.2808 vs 0.2816 (+0.3%) | 0.001 | 80% | - | non provato | AMMESSO |
| falli: 1X2 H | 0.6459 vs 0.6829 (+5.4%) | 0.009 | 100% | 75% / 75% (384) | non provato | AMMESSO |
| falli: handicap asiatico A | 0.6195 vs 0.6557 (+5.5%) | 0.010 | 100% | 78% / 79% (12582) | non provato | AMMESSO |
| falli: handicap asiatico H | 0.6195 vs 0.6557 (+5.5%) | 0.010 | 100% | 77% / 76% (8983) | non provato | AMMESSO |
| falli: doppia chance DA | 0.6459 vs 0.6829 (+5.4%) | 0.009 | 100% | 76% / 77% (2849) | non provato | AMMESSO |
| falli: doppia chance HA | 0.2808 vs 0.2816 (+0.3%) | 0.001 | 80% | - | non provato | AMMESSO |
| falli: doppia chance HD | 0.6553 vs 0.6927 (+5.4%) | 0.010 | 100% | 75% / 74% (2142) | non provato | AMMESSO |
| falli: draw no bet A | 0.6553 vs 0.6927 (+5.4%) | 0.010 | 100% | 75% / 77% (730) | non provato | AMMESSO |
| falli: draw no bet H | 0.6459 vs 0.6829 (+5.4%) | 0.009 | 100% | 75% / 75% (384) | non provato | AMMESSO |
| falli: handicap europeo A | 0.6261 vs 0.6625 (+5.5%) | 0.011 | 100% | 77% / 78% (7021) | non provato | AMMESSO |
| falli: handicap europeo D | 0.2656 vs 0.2672 (+0.6%) | 0.001 | 100% | - | non provato | AMMESSO |
| falli: handicap europeo H | 0.6164 vs 0.6526 (+5.5%) | 0.010 | 100% | 76% / 76% (4846) | non provato | AMMESSO |
| falli: pari/dispari ospite even | 0.6931 vs 0.6939 (+0.1%) | 0.002 | 100% | - | non provato | NON AMMESSO |
| falli: pari/dispari ospite odd | 0.6932 vs 0.6939 (+0.1%) | 0.003 | 100% | - | non provato | NON AMMESSO |
| falli: pari/dispari casa even | 0.6932 vs 0.6936 (+0.1%) | 0.007 | 60% | - | non provato | NON AMMESSO |
| falli: pari/dispari casa odd | 0.6932 vs 0.6936 (+0.1%) | 0.007 | 80% | - | non provato | NON AMMESSO |
| falli: pari/dispari even | 0.6932 vs 0.6937 (+0.1%) | 0.001 | 100% | - | non provato | NON AMMESSO |
| falli: pari/dispari odd | 0.6932 vs 0.6937 (+0.1%) | 0.001 | 100% | - | non provato | NON AMMESSO |
| falli: Over/Under ospite over | 0.5431 vs 0.5842 (+7.0%) | 0.017 | 100% | 82% / 83% (14523) | non provato | NON AMMESSO |
| falli: Over/Under ospite under | 0.5431 vs 0.5842 (+7.0%) | 0.017 | 100% | 83% / 82% (12698) | non provato | NON AMMESSO |
| falli: Over/Under casa over | 0.5331 vs 0.5762 (+7.5%) | 0.004 | 100% | 81% / 82% (14689) | non provato | AMMESSO |
| falli: Over/Under casa under | 0.5331 vs 0.5762 (+7.5%) | 0.004 | 100% | 84% / 84% (14752) | non provato | AMMESSO |
| falli: Over/Under totale over | 0.5084 vs 0.5553 (+8.4%) | 0.014 | 100% | 84% / 85% (21251) | non provato | AMMESSO |
| falli: Over/Under totale under | 0.5084 vs 0.5553 (+8.4%) | 0.014 | 100% | 84% / 83% (19726) | non provato | AMMESSO |
| gol 2° tempo: 1X2 A | 0.5669 vs 0.5939 (+4.6%) | 0.002 | 100% | - | non provato | AMMESSO |
| gol 2° tempo: 1X2 D | 0.6428 vs 0.6460 (+0.5%) | 0.003 | 100% | - | non provato | AMMESSO |
| gol 2° tempo: 1X2 H | 0.6285 vs 0.6600 (+4.8%) | 0.003 | 100% | 73% / 69% (220) | non provato | AMMESSO |
| gol 2° tempo: Gol/NoGol no | 0.5731 vs 0.5754 (+0.4%) | 0.004 | 100% | 75% / 75% (13201) | non provato | AMMESSO |
| gol 2° tempo: Gol/NoGol yes | 0.5731 vs 0.5754 (+0.4%) | 0.004 | 100% | - | non provato | AMMESSO |
| gol 2° tempo: doppia chance DA | 0.6285 vs 0.6600 (+4.8%) | 0.003 | 100% | 77% / 77% (3866) | non provato | AMMESSO |
| gol 2° tempo: doppia chance HA | 0.6428 vs 0.6460 (+0.5%) | 0.003 | 100% | 73% / 72% (3862) | non provato | AMMESSO |
| gol 2° tempo: doppia chance HD | 0.5669 vs 0.5939 (+4.6%) | 0.002 | 100% | 78% / 78% (8482) | non provato | AMMESSO |
| gol 2° tempo: draw no bet A | 0.5669 vs 0.5939 (+4.6%) | 0.002 | 100% | - | non provato | AMMESSO |
| gol 2° tempo: draw no bet H | 0.6285 vs 0.6600 (+4.8%) | 0.003 | 100% | 73% / 69% (220) | non provato | AMMESSO |
| gol 2° tempo: numero esatto | 0.5264 vs 0.5286 (+0.4%) | 0.001 | 100% | - | non provato | AMMESSO |
| gol 2° tempo: pari/dispari even | 0.6921 vs 0.6925 (+0.1%) | 0.002 | 80% | - | non provato | NON AMMESSO |
| gol 2° tempo: pari/dispari odd | 0.6921 vs 0.6925 (+0.1%) | 0.002 | 80% | - | non provato | NON AMMESSO |
| gol 2° tempo: Over/Under ospite over | 0.4068 vs 0.4214 (+3.5%) | 0.003 | 100% | 74% / 73% (613) | non provato | AMMESSO |
| gol 2° tempo: Over/Under ospite under | 0.4068 vs 0.4214 (+3.5%) | 0.003 | 100% | 91% / 91% (2499) | non provato | AMMESSO |
| gol 2° tempo: Over/Under casa over | 0.4497 vs 0.4672 (+3.7%) | 0.003 | 100% | 75% / 75% (2236) | non provato | AMMESSO |
| gol 2° tempo: Over/Under casa under | 0.4497 vs 0.4672 (+3.7%) | 0.003 | 100% | 89% / 89% (3027) | non provato | AMMESSO |
| gol 2° tempo: Over/Under totale over | 0.4754 vs 0.4803 (+1.0%) | 0.003 | 100% | 79% / 79% (6903) | non provato | AMMESSO |
| gol 2° tempo: Over/Under totale under | 0.4754 vs 0.4803 (+1.0%) | 0.003 | 100% | 88% / 88% (4025) | non provato | AMMESSO |
| gol 1° tempo: 1X2 A | 0.5443 vs 0.5668 (+4.0%) | 0.005 | 100% | - | non provato | AMMESSO |
| gol 1° tempo: 1X2 D | 0.6706 vs 0.6749 (+0.6%) | 0.002 | 100% | - | non provato | AMMESSO |
| gol 1° tempo: 1X2 H | 0.6129 vs 0.6406 (+4.3%) | 0.005 | 100% | 71% / 84% (38) | non provato | AMMESSO |
| gol 1° tempo: Gol/NoGol no | 0.4907 vs 0.4930 (+0.5%) | 0.002 | 100% | 81% / 81% (2213) | non provato | AMMESSO |
| gol 1° tempo: Gol/NoGol yes | 0.4907 vs 0.4930 (+0.5%) | 0.002 | 100% | - | non provato | AMMESSO |
| gol 1° tempo: doppia chance DA | 0.6129 vs 0.6406 (+4.3%) | 0.005 | 100% | 77% / 76% (6667) | non provato | AMMESSO |
| gol 1° tempo: doppia chance HA | 0.6706 vs 0.6749 (+0.6%) | 0.002 | 100% | 73% / 73% (878) | non provato | AMMESSO |
| gol 1° tempo: doppia chance HD | 0.5443 vs 0.5668 (+4.0%) | 0.005 | 100% | 80% / 80% (4936) | non provato | AMMESSO |
| gol 1° tempo: draw no bet A | 0.5443 vs 0.5668 (+4.0%) | 0.005 | 100% | - | non provato | AMMESSO |
| gol 1° tempo: draw no bet H | 0.6129 vs 0.6406 (+4.3%) | 0.005 | 100% | 71% / 84% (38) | non provato | AMMESSO |
| gol 1° tempo: numero esatto | 0.5931 vs 0.5954 (+0.4%) | 0.001 | 100% | - | non provato | AMMESSO |
| gol 1° tempo: pari/dispari even | 0.6894 vs 0.6903 (+0.1%) | 0.001 | 100% | - | non provato | NON AMMESSO |
| gol 1° tempo: pari/dispari odd | 0.6894 vs 0.6903 (+0.1%) | 0.001 | 100% | - | non provato | NON AMMESSO |
| gol 1° tempo: Over/Under ospite over | 0.3582 vs 0.3692 (+3.0%) | 0.001 | 100% | 73% / 67% (216) | non provato | AMMESSO |
| gol 1° tempo: Over/Under ospite under | 0.3582 vs 0.3692 (+3.0%) | 0.001 | 100% | 93% / 93% (1844) | non provato | AMMESSO |
| gol 1° tempo: Over/Under casa over | 0.4003 vs 0.4170 (+4.0%) | 0.001 | 100% | 74% / 75% (756) | non provato | AMMESSO |
| gol 1° tempo: Over/Under casa under | 0.4003 vs 0.4170 (+4.0%) | 0.001 | 100% | 92% / 91% (2341) | non provato | AMMESSO |
| gol 1° tempo: Over/Under totale over | 0.5328 vs 0.5390 (+1.1%) | 0.002 | 100% | 75% / 75% (9700) | non provato | AMMESSO |
| gol 1° tempo: Over/Under totale under | 0.5328 vs 0.5390 (+1.1%) | 0.002 | 100% | 85% / 85% (6026) | non provato | AMMESSO |
| gol: 1X2 A | 0.5593 vs 0.6110 (+8.5%) | 0.003 | 100% | 77% / 76% (349) | in perdita al tuo bookmaker | NON AMMESSO |
| gol: 1X2 D | 0.5675 vs 0.5735 (+1.1%) | 0.003 | 100% | - | in perdita al tuo bookmaker | NON AMMESSO |
| gol: 1X2 H | 0.6278 vs 0.6858 (+8.5%) | 0.004 | 100% | 78% / 79% (1141) | in perdita al tuo bookmaker | NON AMMESSO |
| gol: handicap asiatico A | 0.5046 vs 0.5515 (+8.5%) | 0.001 | 100% | 82% / 83% (8061) | non provato | AMMESSO |
| gol: handicap asiatico H | 0.5046 vs 0.5515 (+8.5%) | 0.001 | 100% | 85% / 85% (11873) | non provato | AMMESSO |
| gol: Gol/NoGol no | 0.6837 vs 0.6887 (+0.7%) | 0.004 | 100% | - | non provato | AMMESSO |
| gol: Gol/NoGol yes | 0.6837 vs 0.6887 (+0.7%) | 0.004 | 100% | 71% / 67% (60) | non provato | AMMESSO |
| gol: porta inviolata ospite no | 0.5093 vs 0.5360 (+5.0%) | 0.002 | 100% | 81% / 81% (8302) | non provato | AMMESSO |
| gol: porta inviolata ospite yes | 0.5093 vs 0.5360 (+5.0%) | 0.002 | 100% | - | non provato | AMMESSO |
| gol: porta inviolata casa no | 0.5927 vs 0.6152 (+3.7%) | 0.003 | 100% | 78% / 78% (11053) | non provato | AMMESSO |
| gol: porta inviolata casa yes | 0.5927 vs 0.6152 (+3.7%) | 0.003 | 100% | - | non provato | AMMESSO |
| gol: risultato esatto | 0.2013 vs 0.2058 (+2.2%) | 0.000 | 100% | - | non provato | AMMESSO |
| gol: doppia chance DA | 0.6278 vs 0.6858 (+8.5%) | 0.004 | 100% | 78% / 79% (3055) | non provato | AMMESSO |
| gol: doppia chance HA | 0.5675 vs 0.5735 (+1.1%) | 0.003 | 100% | 75% / 75% (26591) | non provato | AMMESSO |
| gol: doppia chance HD | 0.5593 vs 0.6110 (+8.5%) | 0.002 | 100% | 80% / 80% (5784) | non provato | AMMESSO |
| gol: draw no bet A | 0.5593 vs 0.6110 (+8.5%) | 0.003 | 100% | 77% / 76% (349) | non provato | AMMESSO |
| gol: draw no bet H | 0.6278 vs 0.6858 (+8.5%) | 0.004 | 100% | 78% / 79% (1141) | non provato | AMMESSO |
| gol: handicap europeo A | 0.4864 vs 0.5316 (+8.5%) | 0.003 | 100% | 83% / 83% (7161) | non provato | AMMESSO |
| gol: handicap europeo D | 0.4408 vs 0.4513 (+2.3%) | 0.002 | 100% | - | non provato | AMMESSO |
| gol: handicap europeo H | 0.4401 vs 0.4827 (+8.8%) | 0.001 | 100% | 80% / 80% (6804) | non provato | AMMESSO |
| gol: numero esatto | 0.4143 vs 0.4170 (+0.6%) | 0.000 | 100% | - | non provato | AMMESSO |
| gol: ospite vince a zero yes | 0.4068 vs 0.4339 (+6.3%) | 0.002 | 100% | - | non provato | AMMESSO |
| gol: casa vince a zero yes | 0.5186 vs 0.5460 (+5.0%) | 0.002 | 100% | - | non provato | AMMESSO |
| gol: pari/dispari ospite even | 0.6864 vs 0.6885 (+0.3%) | 0.002 | 100% | 71% / 74% (62) | non provato | AMMESSO |
| gol: pari/dispari ospite odd | 0.6864 vs 0.6885 (+0.3%) | 0.002 | 100% | - | non provato | AMMESSO |
| gol: pari/dispari casa even | 0.6906 vs 0.6926 (+0.3%) | 0.006 | 100% | - | non provato | AMMESSO |
| gol: pari/dispari casa odd | 0.6906 vs 0.6926 (+0.3%) | 0.006 | 100% | - | non provato | AMMESSO |
| gol: pari/dispari even | 0.6932 vs 0.6936 (+0.1%) | 0.004 | 80% | - | non provato | NON AMMESSO |
| gol: pari/dispari odd | 0.6932 vs 0.6936 (+0.1%) | 0.004 | 80% | - | non provato | NON AMMESSO |
| gol: Over/Under ospite over | 0.5176 vs 0.5434 (+4.7%) | 0.002 | 100% | 77% / 78% (11834) | non provato | AMMESSO |
| gol: Over/Under ospite under | 0.5176 vs 0.5434 (+4.7%) | 0.002 | 100% | 85% / 84% (13932) | non provato | AMMESSO |
| gol: Over/Under casa over | 0.5370 vs 0.5708 (+5.9%) | 0.003 | 100% | 81% / 81% (9058) | non provato | AMMESSO |
| gol: Over/Under casa under | 0.5370 vs 0.5708 (+5.9%) | 0.003 | 100% | 83% / 83% (9810) | non provato | AMMESSO |
| gol: Over/Under totale over | 0.4458 vs 0.4550 (+2.0%) | 0.002 | 100% | 86% / 86% (14145) | in perdita al tuo bookmaker | NON AMMESSO |
| gol: Over/Under totale under | 0.4458 vs 0.4550 (+2.0%) | 0.002 | 100% | 87% / 87% (16135) | in perdita al tuo bookmaker | NON AMMESSO |
| gol: multi (fasce) | 0.6348 vs 0.6389 (+0.6%) | 0.001 | 100% | 76% / 76% (36270) | non provato | AMMESSO |
| gol: 1X2 + Gol/NoGol A | 0.4002 vs 0.4227 (+5.3%) | 0.001 | 100% | - | non provato | AMMESSO |
| gol: 1X2 + Gol/NoGol D | 0.3669 vs 0.3706 (+1.0%) | 0.000 | 100% | - | non provato | AMMESSO |
| gol: 1X2 + Gol/NoGol H | 0.5030 vs 0.5251 (+4.2%) | 0.002 | 100% | - | non provato | AMMESSO |
| gol: 1X2 + Over/Under over | 0.4083 vs 0.4328 (+5.6%) | 0.002 | 100% | 74% / 74% (164) | non provato | AMMESSO |
| gol: 1X2 + Over/Under under | 0.4266 vs 0.4376 (+2.5%) | 0.001 | 100% | - | non provato | AMMESSO |
| gol: segna l'ospite no | 0.5927 vs 0.6152 (+3.7%) | 0.003 | 100% | - | non provato | AMMESSO |
| gol: segna l'ospite yes | 0.5927 vs 0.6152 (+3.7%) | 0.003 | 100% | 78% / 78% (11053) | non provato | AMMESSO |
| gol: segna la casa no | 0.5093 vs 0.5360 (+5.0%) | 0.002 | 100% | - | non provato | AMMESSO |
| gol: segna la casa yes | 0.5093 vs 0.5360 (+5.0%) | 0.002 | 100% | 81% / 81% (8302) | non provato | AMMESSO |
| gol: Over/Under + Gol/NoGol over | 0.4934 vs 0.5011 (+1.5%) | 0.002 | 100% | - | non provato | AMMESSO |
| gol: Over/Under + Gol/NoGol under | 0.5045 vs 0.5102 (+1.1%) | 0.002 | 100% | - | non provato | AMMESSO |
| gol (due tempi): gol in entrambi i tempi no | 0.6739 vs 0.6819 (+1.2%) | 0.003 | 100% | - | non provato | AMMESSO |
| gol (due tempi): gol in entrambi i tempi yes | 0.6739 vs 0.6819 (+1.2%) | 0.003 | 100% | 72% / 73% (1359) | non provato | AMMESSO |
| gol (due tempi): Gol in entrambi i tempi no | 0.2087 vs 0.2106 (+0.9%) | 0.001 | 100% | - | non provato | AMMESSO |
| gol (due tempi): Gol in entrambi i tempi yes | 0.2087 vs 0.2106 (+0.9%) | 0.001 | 100% | - | non provato | AMMESSO |
| gol (due tempi): tempo con più gol | 0.6230 vs 0.6236 (+0.1%) | 0.002 | 100% | - | non provato | NON AMMESSO |
| gol (due tempi): parziale/finale | 0.3087 vs 0.3199 (+3.5%) | 0.001 | 100% | - | non provato | AMMESSO |
| gol (due tempi): squadra segna in entrambi i tempi A | 0.4886 vs 0.5106 (+4.3%) | 0.003 | 100% | - | non provato | AMMESSO |
| gol (due tempi): squadra segna in entrambi i tempi H | 0.5639 vs 0.5922 (+4.8%) | 0.003 | 100% | - | non provato | AMMESSO |
| gol (due tempi): vince entrambi i tempi A | 0.2464 vs 0.2672 (+7.8%) | 0.003 | 100% | - | non provato | AMMESSO |
| gol (due tempi): vince entrambi i tempi H | 0.3564 vs 0.3853 (+7.5%) | 0.003 | 100% | - | non provato | AMMESSO |
| gol (due tempi): vince almeno un tempo A | 0.6476 vs 0.6898 (+6.1%) | 0.004 | 100% | 79% / 78% (635) | non provato | AMMESSO |
| gol (due tempi): vince almeno un tempo H | 0.6320 vs 0.6806 (+7.1%) | 0.004 | 100% | 78% / 78% (3474) | non provato | AMMESSO |
| tiri: 1X2 A | 0.5655 vs 0.6528 (+13.4%) | 0.011 | 100% | 81% / 78% (660) | non provato | AMMESSO |
| tiri: 1X2 D | 0.1985 vs 0.2011 (+1.3%) | 0.001 | 100% | - | non provato | AMMESSO |
| tiri: 1X2 H | 0.5874 vs 0.6768 (+13.2%) | 0.012 | 100% | 81% / 81% (3032) | non provato | AMMESSO |
| tiri: handicap asiatico A | 0.5638 vs 0.6518 (+13.5%) | 0.010 | 100% | 81% / 79% (4789) | non provato | AMMESSO |
| tiri: handicap asiatico H | 0.5638 vs 0.6518 (+13.5%) | 0.010 | 100% | 83% / 83% (14020) | non provato | AMMESSO |
| tiri: doppia chance DA | 0.5874 vs 0.6768 (+13.2%) | 0.012 | 100% | 81% / 79% (871) | non provato | AMMESSO |
| tiri: doppia chance HA | 0.1985 vs 0.2011 (+1.3%) | 0.001 | 100% | - | non provato | AMMESSO |
| tiri: doppia chance HD | 0.5655 vs 0.6528 (+13.4%) | 0.011 | 100% | 82% / 82% (2574) | non provato | AMMESSO |
| tiri: draw no bet A | 0.5655 vs 0.6528 (+13.4%) | 0.011 | 100% | 81% / 78% (660) | non provato | AMMESSO |
| tiri: draw no bet H | 0.5874 vs 0.6768 (+13.2%) | 0.012 | 100% | 81% / 81% (3032) | non provato | AMMESSO |
| tiri: handicap europeo A | 0.5544 vs 0.6414 (+13.6%) | 0.009 | 100% | 81% / 79% (2108) | non provato | NON AMMESSO |
| tiri: handicap europeo D | 0.1942 vs 0.1970 (+1.4%) | 0.001 | 100% | - | non provato | AMMESSO |
| tiri: handicap europeo H | 0.5746 vs 0.6639 (+13.4%) | 0.010 | 100% | 82% / 82% (9219) | non provato | AMMESSO |
| tiri: pari/dispari ospite even | 0.6933 vs 0.6938 (+0.1%) | 0.002 | 80% | - | non provato | NON AMMESSO |
| tiri: pari/dispari ospite odd | 0.6933 vs 0.6938 (+0.1%) | 0.003 | 80% | - | non provato | NON AMMESSO |
| tiri: pari/dispari casa even | 0.6932 vs 0.6936 (+0.0%) | 0.006 | 60% | - | non provato | NON AMMESSO |
| tiri: pari/dispari casa odd | 0.6932 vs 0.6936 (+0.0%) | 0.006 | 60% | - | non provato | NON AMMESSO |
| tiri: pari/dispari even | 0.6932 vs 0.6937 (+0.1%) | 0.004 | 100% | - | non provato | NON AMMESSO |
| tiri: pari/dispari odd | 0.6932 vs 0.6937 (+0.1%) | 0.004 | 100% | - | non provato | NON AMMESSO |
| tiri: Over/Under ospite over | 0.4996 vs 0.5579 (+10.5%) | 0.006 | 100% | 86% / 85% (19419) | non provato | AMMESSO |
| tiri: Over/Under ospite under | 0.4996 vs 0.5579 (+10.5%) | 0.006 | 100% | 84% / 84% (16584) | non provato | AMMESSO |
| tiri: Over/Under casa over | 0.4976 vs 0.5623 (+11.5%) | 0.009 | 100% | 85% / 86% (14621) | non provato | AMMESSO |
| tiri: Over/Under casa under | 0.4976 vs 0.5623 (+11.5%) | 0.009 | 100% | 85% / 84% (16023) | non provato | AMMESSO |
| tiri: Over/Under totale over | 0.5083 vs 0.5393 (+5.7%) | 0.004 | 100% | 83% / 83% (19409) | non provato | AMMESSO |
| tiri: Over/Under totale under | 0.5083 vs 0.5393 (+5.7%) | 0.004 | 100% | 85% / 85% (24875) | non provato | AMMESSO |
| tiri in porta: 1X2 A | 0.5750 vs 0.6459 (+11.0%) | 0.009 | 100% | 78% / 78% (542) | non provato | AMMESSO |
| tiri in porta: 1X2 D | 0.3502 vs 0.3537 (+1.0%) | 0.003 | 100% | - | non provato | AMMESSO |
| tiri in porta: 1X2 H | 0.6156 vs 0.6908 (+10.9%) | 0.011 | 100% | 80% / 80% (2142) | non provato | AMMESSO |
| tiri in porta: handicap asiatico A | 0.5388 vs 0.6060 (+11.1%) | 0.008 | 100% | 81% / 80% (8794) | non provato | AMMESSO |
| tiri in porta: handicap asiatico H | 0.5388 vs 0.6060 (+11.1%) | 0.008 | 100% | 84% / 84% (14030) | non provato | AMMESSO |
| tiri in porta: doppia chance DA | 0.6156 vs 0.6908 (+10.9%) | 0.011 | 100% | 80% / 79% (1092) | non provato | AMMESSO |
| tiri in porta: doppia chance HA | 0.3502 vs 0.3537 (+1.0%) | 0.003 | 100% | - | non provato | AMMESSO |
| tiri in porta: doppia chance HD | 0.5750 vs 0.6459 (+11.0%) | 0.009 | 100% | 81% / 81% (3459) | non provato | AMMESSO |
| tiri in porta: draw no bet A | 0.5750 vs 0.6459 (+11.0%) | 0.009 | 100% | 78% / 78% (542) | non provato | AMMESSO |
| tiri in porta: draw no bet H | 0.6156 vs 0.6908 (+10.9%) | 0.011 | 100% | 80% / 80% (2142) | non provato | AMMESSO |
| tiri in porta: handicap europeo A | 0.5270 vs 0.5935 (+11.2%) | 0.008 | 100% | 79% / 78% (5087) | non provato | AMMESSO |
| tiri in porta: handicap europeo D | 0.3273 vs 0.3329 (+1.7%) | 0.000 | 100% | - | non provato | AMMESSO |
| tiri in porta: handicap europeo H | 0.5563 vs 0.6247 (+11.0%) | 0.008 | 100% | 82% / 82% (10158) | non provato | AMMESSO |
| tiri in porta: pari/dispari ospite even | 0.6933 vs 0.6934 (+0.0%) | 0.009 | 40% | - | non provato | NON AMMESSO |
| tiri in porta: pari/dispari ospite odd | 0.6933 vs 0.6934 (+0.0%) | 0.009 | 40% | - | non provato | NON AMMESSO |
| tiri in porta: pari/dispari casa even | 0.6933 vs 0.6934 (+0.0%) | 0.009 | 80% | - | non provato | NON AMMESSO |
| tiri in porta: pari/dispari casa odd | 0.6933 vs 0.6934 (+0.0%) | 0.009 | 80% | - | non provato | NON AMMESSO |
| tiri in porta: pari/dispari even | 0.6933 vs 0.6937 (+0.1%) | 0.005 | 100% | - | non provato | NON AMMESSO |
| tiri in porta: pari/dispari odd | 0.6933 vs 0.6937 (+0.1%) | 0.005 | 80% | - | non provato | NON AMMESSO |
| tiri in porta: Over/Under ospite over | 0.5012 vs 0.5401 (+7.2%) | 0.002 | 100% | 84% / 84% (8110) | non provato | AMMESSO |
| tiri in porta: Over/Under ospite under | 0.5012 vs 0.5401 (+7.2%) | 0.002 | 100% | 84% / 84% (12764) | non provato | AMMESSO |
| tiri in porta: Over/Under casa over | 0.5132 vs 0.5591 (+8.2%) | 0.008 | 100% | 82% / 83% (8871) | non provato | AMMESSO |
| tiri in porta: Over/Under casa under | 0.5132 vs 0.5591 (+8.2%) | 0.008 | 100% | 85% / 84% (8476) | non provato | AMMESSO |
| tiri in porta: Over/Under totale over | 0.5301 vs 0.5484 (+3.3%) | 0.006 | 100% | 81% / 81% (15854) | non provato | AMMESSO |
| tiri in porta: Over/Under totale under | 0.5301 vs 0.5484 (+3.3%) | 0.006 | 100% | 84% / 83% (14652) | non provato | AMMESSO |
| gialli: 1X2 A | 0.6741 vs 0.6872 (+1.9%) | 0.011 | 100% | - | non provato | AMMESSO |
| gialli: 1X2 D | 0.5423 vs 0.5436 (+0.2%) | 0.002 | 100% | - | non provato | AMMESSO |
| gialli: 1X2 H | 0.6176 vs 0.6309 (+2.1%) | 0.007 | 100% | - | non provato | AMMESSO |
| gialli: handicap asiatico A | 0.4601 vs 0.4703 (+2.2%) | 0.005 | 100% | 87% / 88% (6468) | non provato | AMMESSO |
| gialli: handicap asiatico H | 0.4601 vs 0.4703 (+2.2%) | 0.005 | 100% | 84% / 84% (8996) | non provato | AMMESSO |
| gialli: doppia chance DA | 0.6176 vs 0.6309 (+2.1%) | 0.007 | 100% | 75% / 76% (5357) | non provato | AMMESSO |
| gialli: doppia chance HA | 0.5423 vs 0.5436 (+0.2%) | 0.002 | 100% | 77% / 77% (5950) | non provato | AMMESSO |
| gialli: doppia chance HD | 0.6741 vs 0.6872 (+1.9%) | 0.011 | 100% | 73% / 73% (1543) | non provato | AMMESSO |
| gialli: draw no bet A | 0.6741 vs 0.6872 (+1.9%) | 0.011 | 100% | - | non provato | AMMESSO |
| gialli: draw no bet H | 0.6176 vs 0.6309 (+2.1%) | 0.007 | 100% | - | non provato | AMMESSO |
| gialli: handicap europeo A | 0.4696 vs 0.4801 (+2.2%) | 0.005 | 100% | 82% / 83% (6968) | non provato | AMMESSO |
| gialli: handicap europeo D | 0.4193 vs 0.4223 (+0.7%) | 0.001 | 100% | - | non provato | AMMESSO |
| gialli: handicap europeo H | 0.4576 vs 0.4677 (+2.2%) | 0.006 | 100% | 78% / 78% (9329) | non provato | AMMESSO |
| gialli: pari/dispari ospite even | 0.6930 vs 0.6936 (+0.1%) | 0.003 | 100% | - | non provato | NON AMMESSO |
| gialli: pari/dispari ospite odd | 0.6930 vs 0.6936 (+0.1%) | 0.003 | 100% | - | non provato | NON AMMESSO |
| gialli: pari/dispari casa even | 0.6926 vs 0.6935 (+0.1%) | 0.005 | 80% | - | non provato | NON AMMESSO |
| gialli: pari/dispari casa odd | 0.6926 vs 0.6935 (+0.1%) | 0.005 | 80% | - | non provato | NON AMMESSO |
| gialli: pari/dispari even | 0.6932 vs 0.6937 (+0.1%) | 0.004 | 80% | - | non provato | NON AMMESSO |
| gialli: pari/dispari odd | 0.6932 vs 0.6937 (+0.1%) | 0.004 | 80% | - | non provato | NON AMMESSO |
| gialli: Over/Under ospite over | 0.5053 vs 0.5200 (+2.8%) | 0.003 | 100% | 86% / 87% (4303) | non provato | AMMESSO |
| gialli: Over/Under ospite under | 0.5053 vs 0.5200 (+2.8%) | 0.003 | 100% | 83% / 83% (7011) | non provato | AMMESSO |
| gialli: Over/Under casa over | 0.4984 vs 0.5133 (+2.9%) | 0.005 | 100% | 85% / 85% (3113) | non provato | AMMESSO |
| gialli: Over/Under casa under | 0.4984 vs 0.5133 (+2.9%) | 0.005 | 100% | 84% / 84% (8423) | non provato | AMMESSO |
| gialli: Over/Under totale over | 0.5015 vs 0.5184 (+3.3%) | 0.002 | 100% | 85% / 84% (8974) | non provato | AMMESSO |
| gialli: Over/Under totale under | 0.5015 vs 0.5184 (+3.3%) | 0.002 | 100% | 84% / 84% (8990) | non provato | AMMESSO |
