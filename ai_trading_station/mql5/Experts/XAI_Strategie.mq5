//+------------------------------------------------------------------+
//| XAI_Strategie.mq5 - AI Trading Station XAUUSD                     |
//| Robot AUTONOMO con le strategie validate da research/MEGA_SEARCH  |
//| Pacchetto H1 (6 entrate) + pacchetto M15 (12 entrate).            |
//| Si puo' provare nel Tester di Strategia di MT5.                   |
//|                                                                   |
//| Regole d'ingresso: copia fedele di scripts/mega_search.py         |
//| (barre CHIUSE, ingresso all'apertura della barra dopo).           |
//| Stop strutturale (min/max ultime 6 barre +/- 0,1 ATR, 0,5-3 ATR), |
//| obiettivo 1/2/3 R secondo la regola, chiusura dopo 8 ore.         |
//| Massimo 2 posizioni per pacchetto, 1 ingresso per barra.          |
//| PROTEZIONI: solo conto DEMO (salvo InpAllowRealAccount), lotto    |
//| fisso scelto dall'utente (mai cambiato), niente martingala/griglia/|
//| mediazione, filtro spread, stop giornaliero sulla perdita.        |
//+------------------------------------------------------------------+
#property copyright "AI Trading Station XAUUSD"
#property version   "1.00"
#property description "Strategie validate oro: pacchetto H1 + pacchetto M15. Backtest nel Tester MT5. Solo demo."

#include <Trade\Trade.mqh>

input group "Operativita'"
input double InpLot              = 0.01;   // Lotto fisso (non viene mai cambiato dal robot)
input bool   InpUseH1            = true;   // Pacchetto H1 (base solida, ~0,7 operazioni/giorno)
input bool   InpUseM15           = true;   // Pacchetto M15 (~2,9 operazioni/giorno, piu' fragile)
input int    InpMaxPosPerPackage = 2;      // Massimo posizioni aperte per pacchetto
input double InpMaxSpreadUSD     = 0.60;   // Non entra se lo spread supera questo valore (in $ di prezzo)
input double InpMaxDailyLossPct  = 3.0;    // Stop nuovi ingressi se l'equity del giorno scende di questa %
input bool   InpAllowRealAccount = false;  // false = funziona SOLO su conto demo
input bool   InpH1UscitaLunga    = false;  // H1: obiettivo 4R e chiusura dopo 72 barre H1 (prova del 05/12, da confermare nel Tester)
input group "Orologio del server"
input int    InpServerMinusNY    = 7;      // ore server - ore New York (Vantage: 7)
input group "Varie"
input long   InpMagic            = 26120600;  // H1 = magic+1, M15 = magic+2
input bool   InpLogTrades        = true;      // scrive Common\Files\XAI_strategie_ingressi.csv

//--- rules
enum RuleId { R_MACD_CROSS, R_INSIDE_BREAK, R_ICHI_TK, R_ASIA_BREAK, R_MACD_ZERO, R_KUMO_BREAK,
              R_CAMA_H4, R_BB_SQUEEZE, R_HEIKIN, R_THREE_BAR, R_PIVOT_R1, R_CCI_100, R_NR7_BREAK,
              R_LW_VOLBREAK, R_PSAR, R_PWH_BREAK, R_SILVER_BULLET };
enum FilterId { F_KZ_D1, F_D1_H4, F_KZ };

struct Member { int rule; int filter; double tp; };

Member PK_H1[6];
Member PK_M15[12];

CTrade   g_trade;
datetime g_lastH1 = 0, g_lastM15 = 0;
int      g_day = -1;
double   g_dayEq = 0;
bool     g_halt = false;

#define NB 700
MqlRates RT[];
double O[], H[], L[], C[], A[];
datetime TT[];
int N = 0;

//+------------------------------------------------------------------+
string RuleName(int r)
  {
   switch(r)
     {
      case R_MACD_CROSS:   return "MACD_CROSS";
      case R_INSIDE_BREAK: return "INSIDE_BREAK";
      case R_ICHI_TK:      return "ICHI_TK";
      case R_ASIA_BREAK:   return "ASIA_BREAK";
      case R_MACD_ZERO:    return "MACD_ZERO";
      case R_KUMO_BREAK:   return "KUMO_BREAK";
      case R_CAMA_H4:      return "CAMA_H4";
      case R_BB_SQUEEZE:   return "BB_SQUEEZE";
      case R_HEIKIN:       return "HEIKIN";
      case R_THREE_BAR:    return "THREE_BAR";
      case R_PIVOT_R1:     return "PIVOT_R1";
      case R_CCI_100:      return "CCI_100";
      case R_NR7_BREAK:    return "NR7_BREAK";
      case R_LW_VOLBREAK:  return "LW_VOLBREAK";
      case R_PSAR:         return "PSAR";
      case R_PWH_BREAK:    return "PWH_BREAK";
      case R_SILVER_BULLET:return "SILVER_BULLET";
     }
   return "?";
  }

void SetM(Member &m, int r, int f, double tp) { m.rule = r; m.filter = f; m.tp = tp; }

//+------------------------------------------------------------------+
//| Time: server -> New York -> UTC -> London                         |
//+------------------------------------------------------------------+
int Dow(int y, int mo, int d)
  {
   MqlDateTime s; ZeroMemory(s);
   s.year = y; s.mon = mo; s.day = d;
   datetime t = StructToTime(s);
   TimeToStruct(t, s);
   return s.day_of_week;
  }
datetime Mk(int y, int mo, int d, int hh)
  {
   MqlDateTime s; ZeroMemory(s);
   s.year = y; s.mon = mo; s.day = d; s.hour = hh;
   return StructToTime(s);
  }
// US DST in New York local time: 2nd Sunday of March 02:00 -> 1st Sunday of November 02:00
bool UsDst(datetime ny)
  {
   MqlDateTime s; TimeToStruct(ny, s);
   int y = s.year;
   int mar = 1 + (7 - Dow(y, 3, 1)) % 7 + 7;
   int nov = 1 + (7 - Dow(y, 11, 1)) % 7;
   return ny >= Mk(y, 3, mar, 2) && ny < Mk(y, 11, nov, 2);
  }
// UK DST in UTC: last Sunday of March 01:00 -> last Sunday of October 01:00
bool UkDst(datetime utc)
  {
   MqlDateTime s; TimeToStruct(utc, s);
   int y = s.year;
   int mar = 31 - Dow(y, 3, 31);
   int oct = 31 - Dow(y, 10, 31);
   return utc >= Mk(y, 3, mar, 1) && utc < Mk(y, 10, oct, 1);
  }
datetime ToNY(datetime server)  { return server - InpServerMinusNY * 3600; }
datetime ToUTC(datetime server) { datetime ny = ToNY(server); return ny + (UsDst(ny) ? 4 : 5) * 3600; }
datetime ToLon(datetime server) { datetime u = ToUTC(server); return u + (UkDst(u) ? 3600 : 0); }
double   HourF(datetime t)      { MqlDateTime s; TimeToStruct(t, s); return s.hour + s.min / 60.0; }
int      DayKey(datetime t)     { MqlDateTime s; TimeToStruct(t, s); return s.year * 10000 + s.mon * 100 + s.day; }

//+------------------------------------------------------------------+
//| Indicators on the loaded window (oldest = 0, last closed = N-1)   |
//+------------------------------------------------------------------+
void Ema(const double &src[], int n, double &out[])
  {
   int m = ArraySize(src);
   ArrayResize(out, m);
   if(m == 0) return;
   double al = 2.0 / (n + 1.0);
   out[0] = src[0];
   for(int i = 1; i < m; i++) out[i] = al * src[i] + (1 - al) * out[i - 1];
  }
void AtrWilder(double &out[], int n = 14)
  {
   ArrayResize(out, N);
   for(int i = 0; i < N; i++)
     {
      double tr = H[i] - L[i];
      if(i > 0) tr = MathMax(tr, MathMax(MathAbs(H[i] - C[i - 1]), MathAbs(L[i] - C[i - 1])));
      out[i] = (i == 0) ? tr : out[i - 1] + (tr - out[i - 1]) / n;
     }
  }
double MaxH(int a, int b) { double m = -DBL_MAX; for(int k = a; k <= b; k++) m = MathMax(m, H[k]); return m; }
double MinL(int a, int b) { double m = DBL_MAX;  for(int k = a; k <= b; k++) m = MathMin(m, L[k]); return m; }
double Rng(int k) { return H[k] - L[k]; }

double Tenkan(int j) { return (MaxH(j - 8, j) + MinL(j - 8, j)) / 2; }
double Kijun(int j)  { return (MaxH(j - 25, j) + MinL(j - 25, j)) / 2; }
double Span52(int j) { return (MaxH(j - 51, j) + MinL(j - 51, j)) / 2; }
double CloudTop(int j) { double sa = (Tenkan(j - 26) + Kijun(j - 26)) / 2, sb = Span52(j - 26); return MathMax(sa, sb); }
double CloudBot(int j) { double sa = (Tenkan(j - 26) + Kijun(j - 26)) / 2, sb = Span52(j - 26); return MathMin(sa, sb); }

double Cci(int j)
  {
   double tp[20], m = 0;
   for(int k = 0; k < 20; k++) { int q = j - 19 + k; tp[k] = (H[q] + L[q] + C[q]) / 3; m += tp[k]; }
   m /= 20;
   double md = 0;
   for(int k = 0; k < 20; k++) md += MathAbs(tp[k] - m);
   md /= 20;
   if(md <= 0) return 0;
   return (tp[19] - m) / (0.015 * md);
  }
double Mean20(int j) { double s = 0; for(int k = j - 19; k <= j; k++) s += C[k]; return s / 20; }
double Std20(int j, bool sample)
  {
   double m = Mean20(j), s = 0;
   for(int k = j - 19; k <= j; k++) s += (C[k] - m) * (C[k] - m);
   return MathSqrt(s / (sample ? 19.0 : 20.0));
  }
double Bbw(int j) { double m = Mean20(j); return m > 0 ? 4.0 * Std20(j, false) / m : 0; }
bool SqueezeFlag(int j)
  {
   double w[120];
   for(int k = 0; k < 120; k++) w[k] = Bbw(j - 119 + k);
   double cur = w[119];
   ArraySort(w);
   double pos = 0.1 * 119, q = w[(int)pos] + (pos - (int)pos) * (w[(int)pos + 1] - w[(int)pos]);
   return cur <= q;
  }

//+------------------------------------------------------------------+
//| Higher time frame context                                         |
//+------------------------------------------------------------------+
// D1 trend for a bar: completed server days BEFORE the bar's day: close vs EMA200 and 20-day momentum
datetime g_d1Key = 0; int g_d1Val = 0;
int D1Trend(datetime barTime)
  {
   int s = iBarShift(_Symbol, PERIOD_D1, barTime, false);
   if(s < 0) return 0;
   datetime key = iTime(_Symbol, PERIOD_D1, s);
   if(key == g_d1Key) return g_d1Val;
   double cl[];
   int got = CopyClose(_Symbol, PERIOD_D1, s + 1, 1500, cl);   // oldest first
   int v = 0;
   if(got >= 221)
     {
      double e[]; Ema(cl, 200, e);
      double last = cl[got - 1], mom = last / cl[got - 21] - 1.0;
      if(last > e[got - 1] && mom > 0) v = 1;
      else if(last < e[got - 1] && mom < 0) v = -1;
     }
   g_d1Key = key; g_d1Val = v;
   return v;
  }

// H4 trend from H1 bars grouped in UTC 4-hour buckets; only buckets completed by closeTime
long g_h4Key = -1; int g_h4Val = 0;
int H4Trend(datetime closeTime)
  {
   datetime cu = ToUTC(closeTime);
   long lastDone = (long)cu / 14400 - 1;                 // last complete UTC bucket index
   if(lastDone == g_h4Key) return g_h4Val;
   int s = iBarShift(_Symbol, PERIOD_H1, closeTime - 1, false);
   if(s < 0) return 0;
   if(iTime(_Symbol, PERIOD_H1, s) + 3600 > closeTime) s++;
   MqlRates r[];
   int got = CopyRates(_Symbol, PERIOD_H1, s, 1600, r);  // oldest first
   if(got < 300) return 0;
   double cl[]; ArrayResize(cl, 0);
   long cur = -1; int n = 0;
   for(int i = 0; i < got; i++)
     {
      long b = (long)ToUTC(r[i].time) / 14400;
      if(b > lastDone) break;
      if(b != cur) { n++; ArrayResize(cl, n); cur = b; }
      cl[n - 1] = r[i].close;
     }
   int v = 0;
   if(n >= 60)
     {
      double e[]; Ema(cl, 50, e);
      double sg = (cl[n - 1] > e[n - 1]) ? 1 : (cl[n - 1] < e[n - 1] ? -1 : 0);
      double d5 = e[n - 1] - e[n - 6];
      double ss = (d5 > 0) ? 1 : (d5 < 0 ? -1 : 0);
      v = (sg != 0 && ss == sg) ? (int)sg : 0;
     }
   g_h4Key = lastDone; g_h4Val = v;
   return v;
  }

// previous server-day levels for the day of time t
bool DayLevels(datetime t, double &P, double &R1, double &S1, double &H4, double &L4, double &rng, double &dopen)
  {
   int s = iBarShift(_Symbol, PERIOD_D1, t, false);
   if(s < 0) return false;
   double ph = iHigh(_Symbol, PERIOD_D1, s + 1), pl = iLow(_Symbol, PERIOD_D1, s + 1), pc = iClose(_Symbol, PERIOD_D1, s + 1);
   if(ph <= 0 || pl <= 0) return false;
   P = (ph + pl + pc) / 3; R1 = 2 * P - pl; S1 = 2 * P - ph;
   rng = ph - pl; H4 = pc + rng * 1.1 / 2; L4 = pc - rng * 1.1 / 2;
   dopen = iOpen(_Symbol, PERIOD_D1, s);
   return true;
  }
bool WeekLevels(datetime t, double &pwh, double &pwl)
  {
   int s = iBarShift(_Symbol, PERIOD_W1, t, false);
   if(s < 0) return false;
   pwh = iHigh(_Symbol, PERIOD_W1, s + 1); pwl = iLow(_Symbol, PERIOD_W1, s + 1);
   return pwh > 0;
  }
// Asian range (London hour < 7) of the London day of bar j, only for bars at/after 07:00 London
bool AsiaRange(int j, double &ah, double &al)
  {
   datetime lj = ToLon(TT[j]);
   if(HourF(lj) < 7) return false;
   int dk = DayKey(lj);
   ah = -DBL_MAX; al = DBL_MAX; bool any = false;
   for(int k = j; k >= 0; k--)
     {
      datetime lk = ToLon(TT[k]);
      if(DayKey(lk) != dk) break;
      if(HourF(lk) < 7) { ah = MathMax(ah, H[k]); al = MathMin(al, L[k]); any = true; }
     }
   return any;
  }

//+------------------------------------------------------------------+
//| Load window of CLOSED bars                                        |
//+------------------------------------------------------------------+
bool Load(ENUM_TIMEFRAMES tf)
  {
   N = CopyRates(_Symbol, tf, 1, NB, RT);
   if(N < 400) return false;
   ArrayResize(O, N); ArrayResize(H, N); ArrayResize(L, N); ArrayResize(C, N); ArrayResize(TT, N);
   for(int i = 0; i < N; i++) { O[i] = RT[i].open; H[i] = RT[i].high; L[i] = RT[i].low; C[i] = RT[i].close; TT[i] = RT[i].time; }
   AtrWilder(A);
   return true;
  }

bool CrossUp(double a1, double b1, double a0, double b0) { return a1 > b1 && a0 <= b0; }   // 1 = now, 0 = previous
bool CrossDn(double a1, double b1, double a0, double b0) { return a1 < b1 && a0 >= b0; }

//+------------------------------------------------------------------+
//| Signals at the last closed bar i = N-1. dir +1/-1/0, raw stop     |
//+------------------------------------------------------------------+
double g_macd[], g_sig[], g_hao[], g_hac[], g_psar[];
int    g_fvgDir = 0; double g_fvgStop = 0;

void PrepPathIndicators(bool m15)
  {
   double e12[], e26[];
   Ema(C, 12, e12); Ema(C, 26, e26);
   ArrayResize(g_macd, N);
   for(int i = 0; i < N; i++) g_macd[i] = e12[i] - e26[i];
   Ema(g_macd, 9, g_sig);
   if(!m15) return;
   // Heikin Ashi
   ArrayResize(g_hao, N); ArrayResize(g_hac, N);
   for(int i = 0; i < N; i++)
     {
      g_hac[i] = (O[i] + H[i] + L[i] + C[i]) / 4;
      g_hao[i] = (i == 0) ? O[0] : (g_hao[i - 1] + g_hac[i - 1]) / 2;
     }
   // Parabolic SAR (0.02 / 0.2) direction
   ArrayResize(g_psar, N);
   bool up = true; double sar = L[0], ep = H[0], af = 0.02;
   g_psar[0] = 0;
   for(int i = 1; i < N; i++)
     {
      sar = sar + af * (ep - sar);
      if(up)
        {
         sar = MathMin(sar, MathMin(L[i - 1], (i > 1) ? L[i - 2] : L[i - 1]));
         if(L[i] < sar) { up = false; sar = ep; ep = L[i]; af = 0.02; }
         else if(H[i] > ep) { ep = H[i]; af = MathMin(af + 0.02, 0.2); }
        }
      else
        {
         sar = MathMax(sar, MathMax(H[i - 1], (i > 1) ? H[i - 2] : H[i - 1]));
         if(H[i] > sar) { up = true; sar = ep; ep = H[i]; af = 0.02; }
         else if(L[i] < ep) { ep = L[i]; af = MathMin(af + 0.02, 0.2); }
        }
      g_psar[i] = up ? 1 : -1;
     }
   // FVG retest state machine (zones live 24 bars), result for the last bar
   double bt = 0, bb = 0, st = 0, sb = 0; int bi = -1000000, si = -1000000;
   g_fvgDir = 0; g_fvgStop = 0;
   for(int i = 4; i < N; i++)
     {
      double ai = A[i];
      if(!(ai > 0)) continue;
      int d = 0; double sp = 0;
      bool bull = C[i] > O[i], bear = C[i] < O[i];
      if(i - bi <= 24 && i > bi && L[i] <= bt && C[i] > bb && bull) { d = 1; sp = C[i] - (bb - 0.1 * ai); bi = -1000000; }
      else if(i - si <= 24 && i > si && H[i] >= sb && C[i] < st && bear) { d = -1; sp = (st + 0.1 * ai) - C[i]; si = -1000000; }
      if(L[i] > H[i - 2] && L[i] - H[i - 2] >= 0.3 * ai) { bt = L[i]; bb = H[i - 2]; bi = i; }
      if(H[i] < L[i - 2] && L[i - 2] - H[i] >= 0.3 * ai) { st = L[i - 2]; sb = H[i]; si = i; }
      if(i == N - 1) { g_fvgDir = d; g_fvgStop = sp; }
     }
  }

int Signal(int rule, double &rawStop)
  {
   int i = N - 1;
   double a = A[i];
   bool bull = C[i] > O[i], bear = C[i] < O[i];
   int d = 0;
   switch(rule)
     {
      case R_MACD_CROSS:
         if(CrossUp(g_macd[i], g_sig[i], g_macd[i - 1], g_sig[i - 1]) && g_macd[i] < 0) d = 1;
         else if(CrossDn(g_macd[i], g_sig[i], g_macd[i - 1], g_sig[i - 1]) && g_macd[i] > 0) d = -1;
         break;
      case R_MACD_ZERO:
         if(CrossUp(g_macd[i], 0, g_macd[i - 1], 0)) d = 1;
         else if(CrossDn(g_macd[i], 0, g_macd[i - 1], 0)) d = -1;
         break;
      case R_INSIDE_BREAK:
        {
         bool ins = H[i - 1] < H[i - 2] && L[i - 1] > L[i - 2];
         if(ins && C[i] > H[i - 2]) d = 1; else if(ins && C[i] < L[i - 2]) d = -1;
         break;
        }
      case R_ICHI_TK:
         if(CrossUp(Tenkan(i), Kijun(i), Tenkan(i - 1), Kijun(i - 1)) && C[i] > CloudTop(i)) d = 1;
         else if(CrossDn(Tenkan(i), Kijun(i), Tenkan(i - 1), Kijun(i - 1)) && C[i] < CloudBot(i)) d = -1;
         break;
      case R_KUMO_BREAK:
         if(CrossUp(C[i], CloudTop(i), C[i - 1], CloudTop(i - 1))) d = 1;
         else if(CrossDn(C[i], CloudBot(i), C[i - 1], CloudBot(i - 1))) d = -1;
         break;
      case R_ASIA_BREAK:
        {
         double ah = 0, al = 0, lh = HourF(ToLon(TT[i]));
         if(lh >= 7 && lh < 10 && AsiaRange(i, ah, al))
           {
            if(C[i] > ah && C[i - 1] <= ah) d = 1;
            else if(C[i] < al && C[i - 1] >= al) d = -1;
           }
         break;
        }
      case R_CAMA_H4:
      case R_PIVOT_R1:
      case R_LW_VOLBREAK:
        {
         double P1, R11, S11, H41, L41, rg1, do1, P0, R10, S10, H40, L40, rg0, do0;
         if(!DayLevels(TT[i], P1, R11, S11, H41, L41, rg1, do1) || !DayLevels(TT[i - 1], P0, R10, S10, H40, L40, rg0, do0)) break;
         if(rule == R_CAMA_H4)
           { if(CrossUp(C[i], H41, C[i - 1], H40)) d = 1; else if(CrossDn(C[i], L41, C[i - 1], L40)) d = -1; }
         else if(rule == R_PIVOT_R1)
           { if(CrossUp(C[i], R11, C[i - 1], R10)) d = 1; else if(CrossDn(C[i], S11, C[i - 1], S10)) d = -1; }
         else
           {
            if(CrossUp(C[i], do1 + 0.5 * rg1, C[i - 1], do0 + 0.5 * rg0)) d = 1;
            else if(CrossDn(C[i], do1 - 0.5 * rg1, C[i - 1], do0 - 0.5 * rg0)) d = -1;
           }
         break;
        }
      case R_PWH_BREAK:
        {
         double w1h, w1l, w0h, w0l;
         if(!WeekLevels(TT[i], w1h, w1l) || !WeekLevels(TT[i - 1], w0h, w0l)) break;
         if(CrossUp(C[i], w1h, C[i - 1], w0h)) d = 1; else if(CrossDn(C[i], w1l, C[i - 1], w0l)) d = -1;
         break;
        }
      case R_BB_SQUEEZE:
        {
         bool sq = false;
         for(int k = i - 4; k <= i && !sq; k++) sq = SqueezeFlag(k);
         double m = Mean20(i), sd = Std20(i, true);
         if(sq && C[i] > m + 2 * sd) d = 1; else if(sq && C[i] < m - 2 * sd) d = -1;
         break;
        }
      case R_HEIKIN:
        {
         bool hb1 = g_hac[i] > g_hao[i], hb0 = g_hac[i - 1] > g_hao[i - 1];
         if(hb1 && !hb0 && MathAbs(MathMin(g_hao[i], g_hac[i]) - L[i]) < 0.1 * a) d = 1;
         else if(!hb1 && hb0 && MathAbs(H[i] - MathMax(g_hao[i], g_hac[i])) < 0.1 * a) d = -1;
         break;
        }
      case R_THREE_BAR:
        {
         bool small = MathMax(Rng(i - 1), Rng(i - 2)) < 0.6 * Rng(i - 3);
         bool bigU = Rng(i - 3) > 1.5 * A[i - 3] && C[i - 3] > O[i - 3];
         bool bigD = Rng(i - 3) > 1.5 * A[i - 3] && C[i - 3] < O[i - 3];
         if(bigU && small && C[i] > H[i - 3]) d = 1; else if(bigD && small && C[i] < L[i - 3]) d = -1;
         break;
        }
      case R_CCI_100:
        {
         double c1 = Cci(i), c0 = Cci(i - 1);
         if(c1 > 100 && c0 <= 100) d = 1; else if(c1 < -100 && c0 >= -100) d = -1;
         break;
        }
      case R_NR7_BREAK:
        {
         bool nr7 = true;
         for(int k = i - 7; k <= i - 2; k++) if(Rng(i - 1) > Rng(k)) { nr7 = false; break; }
         if(nr7 && C[i] > H[i - 1]) d = 1; else if(nr7 && C[i] < L[i - 1]) d = -1;
         break;
        }
      case R_PSAR:
         if(g_psar[i] == 1 && g_psar[i - 1] == -1) d = 1; else if(g_psar[i] == -1 && g_psar[i - 1] == 1) d = -1;
         break;
      case R_SILVER_BULLET:
        {
         double nh = HourF(ToNY(TT[i]));
         bool win = (nh >= 3 && nh < 4) || (nh >= 10 && nh < 11) || (nh >= 14 && nh < 15);
         if(win && g_fvgDir != 0) { rawStop = g_fvgStop; return g_fvgDir; }
         return 0;
        }
     }
   if(d == 1) rawStop = C[i] - (MinL(i - 5, i) - 0.1 * a);
   else if(d == -1) rawStop = (MaxH(i - 5, i) + 0.1 * a) - C[i];
   return d;
  }

//+------------------------------------------------------------------+
int CountPos(long magic)
  {
   int n = 0;
   for(int k = PositionsTotal() - 1; k >= 0; k--)
     {
      ulong tk = PositionGetTicket(k);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == magic) n++;
     }
   return n;
  }

void TimeExits()
  {
   for(int k = PositionsTotal() - 1; k >= 0; k--)
     {
      ulong tk = PositionGetTicket(k);
      if(tk == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      long mg = PositionGetInteger(POSITION_MAGIC);
      if(mg != InpMagic + 1 && mg != InpMagic + 2) continue;
      datetime op = (datetime)PositionGetInteger(POSITION_TIME);
      if(mg == InpMagic + 1 && InpH1UscitaLunga)             // long exit: 72 H1 bars, as in the research
        {
         if(iBarShift(_Symbol, PERIOD_H1, op, false) >= 72)
           {
            g_trade.SetExpertMagicNumber(mg);
            g_trade.PositionClose(tk);
           }
         continue;
        }
      if(TimeCurrent() >= op + 8 * 3600)                     // both packages close after 8 hours
        {
         g_trade.SetExpertMagicNumber(mg);
         g_trade.PositionClose(tk);
        }
     }
  }

double LotOk()
  {
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP), mn = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double v = MathRound(InpLot / step) * step;
   if(v < mn) v = mn;                                       // never below the broker minimum
   return NormalizeDouble(v, 2);
  }

void Log(string pk, string rule, int d, double e, double sl, double tp, double rawStop)
  {
   if(!InpLogTrades) return;
   int fh = FileOpen("XAI_strategie_ingressi.csv", FILE_READ | FILE_WRITE | FILE_CSV | FILE_ANSI | FILE_COMMON, ';');
   if(fh == INVALID_HANDLE) return;
   if(FileSize(fh) == 0) FileWrite(fh, "time_server", "pacchetto", "regola", "direzione", "entrata", "stop", "obiettivo", "stop_dist");
   FileSeek(fh, 0, SEEK_END);
   FileWrite(fh, TimeToString(TimeCurrent(), TIME_DATE | TIME_MINUTES), pk, rule, d, DoubleToString(e, _Digits),
             DoubleToString(sl, _Digits), DoubleToString(tp, _Digits), DoubleToString(rawStop, 2));
   FileClose(fh);
  }

void Evaluate(ENUM_TIMEFRAMES tf)
  {
   bool m15 = (tf == PERIOD_M15);
   long magic = InpMagic + (m15 ? 2 : 1);
   if(g_halt) return;
   if(CountPos(magic) >= InpMaxPosPerPackage) return;
   if(!Load(tf)) return;
   PrepPathIndicators(m15);
   int i = N - 1;
   double a = A[i];
   if(!(a > 0)) return;
   datetime closeT = TT[i] + PeriodSeconds(tf);
   double nyh = HourF(ToNY(TT[i]));
   bool kz = (nyh >= 2 && nyh < 5) || (nyh >= 7 && nyh < 11);
   int d1 = D1Trend(TT[i]);
   int h4 = H4Trend(closeT);
   int cnt = m15 ? 12 : 6;
   for(int q = 0; q < cnt; q++)
     {
      Member mb;
      if(m15) mb = PK_M15[q]; else mb = PK_H1[q];
      double raw = 0;
      int d = Signal(mb.rule, raw);
      if(d == 0) continue;
      if(mb.filter == F_KZ_D1 && !(kz && d == d1)) continue;
      if(mb.filter == F_D1_H4 && !(d == d1 && d == h4)) continue;
      if(mb.filter == F_KZ && !kz) continue;
      double sd = MathMin(MathMax(raw, 0.5 * a), 3.0 * a);
      if(!(sd > 0)) continue;
      // one entry per bar per package: the first valid rule in priority order
      MqlTick tick;
      if(!SymbolInfoTick(_Symbol, tick)) return;
      if(tick.ask - tick.bid > InpMaxSpreadUSD) return;
      double e = (d == 1) ? tick.ask : tick.bid;
      double sl = NormalizeDouble(e - d * sd, _Digits), tp = NormalizeDouble(e + d * ((!m15 && InpH1UscitaLunga) ? 4.0 : mb.tp) * sd, _Digits);
      string cm = StringFormat("XAI|%s|%s", m15 ? "M15" : "H1", RuleName(mb.rule));
      g_trade.SetExpertMagicNumber(magic);
      bool ok = (d == 1) ? g_trade.Buy(LotOk(), _Symbol, 0, sl, tp, cm) : g_trade.Sell(LotOk(), _Symbol, 0, sl, tp, cm);
      if(ok) Log(m15 ? "M15" : "H1", RuleName(mb.rule), d, e, sl, tp, sd);
      return;
     }
  }

//+------------------------------------------------------------------+
int OnInit()
  {
   bool tester = (bool)MQLInfoInteger(MQL_TESTER);
   if(!tester && !InpAllowRealAccount && AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_REAL)
     {
      Alert("XAI_Strategie: conto REALE e InpAllowRealAccount=false -> il robot non parte.");
      return INIT_FAILED;
     }
   SetM(PK_H1[0], R_MACD_CROSS, F_KZ_D1, 1.0);
   SetM(PK_H1[1], R_INSIDE_BREAK, F_KZ_D1, 3.0);
   SetM(PK_H1[2], R_ICHI_TK, F_D1_H4, 3.0);
   SetM(PK_H1[3], R_ASIA_BREAK, F_D1_H4, 3.0);
   SetM(PK_H1[4], R_MACD_ZERO, F_KZ_D1, 3.0);
   SetM(PK_H1[5], R_KUMO_BREAK, F_D1_H4, 2.0);
   SetM(PK_M15[0], R_CAMA_H4, F_D1_H4, 3.0);
   SetM(PK_M15[1], R_BB_SQUEEZE, F_KZ_D1, 3.0);
   SetM(PK_M15[2], R_HEIKIN, F_KZ_D1, 2.0);
   SetM(PK_M15[3], R_THREE_BAR, F_KZ_D1, 3.0);
   SetM(PK_M15[4], R_ASIA_BREAK, F_D1_H4, 3.0);
   SetM(PK_M15[5], R_PIVOT_R1, F_KZ, 3.0);
   SetM(PK_M15[6], R_CCI_100, F_KZ_D1, 3.0);
   SetM(PK_M15[7], R_NR7_BREAK, F_KZ_D1, 2.0);
   SetM(PK_M15[8], R_LW_VOLBREAK, F_KZ_D1, 3.0);
   SetM(PK_M15[9], R_PSAR, F_KZ_D1, 3.0);
   SetM(PK_M15[10], R_PWH_BREAK, F_KZ, 1.0);
   SetM(PK_M15[11], R_SILVER_BULLET, F_KZ_D1, 3.0);
   g_trade.SetDeviationInPoints(30);
   Print("XAI_Strategie pronto: lotto ", DoubleToString(LotOk(), 2), " H1=", InpUseH1, " M15=", InpUseM15, " uscita lunga H1=", InpH1UscitaLunga);
   return INIT_SUCCEEDED;
  }

void OnTick()
  {
   MqlDateTime s; TimeToStruct(TimeCurrent(), s);
   int dk = s.year * 10000 + s.mon * 100 + s.day;
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(dk != g_day) { g_day = dk; g_dayEq = eq; g_halt = false; }
   if(!g_halt && g_dayEq > 0 && eq <= g_dayEq * (1 - InpMaxDailyLossPct / 100.0))
     {
      g_halt = true;
      Print("XAI_Strategie: perdita giornaliera ", DoubleToString(InpMaxDailyLossPct, 1), "% raggiunta, niente nuovi ingressi oggi");
     }
   TimeExits();
   datetime th = iTime(_Symbol, PERIOD_H1, 0), tm = iTime(_Symbol, PERIOD_M15, 0);
   if(InpUseH1 && th != g_lastH1 && th > 0)  { g_lastH1 = th;  Evaluate(PERIOD_H1); }
   if(InpUseM15 && tm != g_lastM15 && tm > 0) { g_lastM15 = tm; Evaluate(PERIOD_M15); }
  }
//+------------------------------------------------------------------+
