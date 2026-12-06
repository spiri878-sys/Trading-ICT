//+------------------------------------------------------------------+
//| XAUUSD PREDICT AI - pannello sul grafico                         |
//| Funziona con qualsiasi broker, conto demo o reale.               |
//| Questo EA NON invia ordini: scrive le impostazioni, il calendario |
//| economico e la foto del grafico per il trader AI (Python) e      |
//| mostra le sue decisioni. Gli ordini li manda il trader AI con    |
//| il pacchetto ufficiale MetaTrader5, solo in modalita' TRADING.   |
//+------------------------------------------------------------------+
#property copyright "XAUUSD PREDICT AI"
#property version   "1.00"
#property description "Pannello del trader AI H24 sull'oro. Nessun ordine da questo EA."

enum ENUM_PAI_MODE { PAI_OSSERVAZIONE = 0, PAI_TRADING = 1 };

input double        InpLotto          = 0.01;              // Lotto (lo decidi tu)
input ENUM_PAI_MODE InpModalita       = PAI_OSSERVAZIONE;  // OSSERVAZIONE = trade virtuali, TRADING = ordini veri
input int           InpAnniCalendario = 6;                 // Anni di storico eventi USD per le statistiche
input int           InpLarghezza      = 520;               // Larghezza del pannello (pixel)
input bool          InpAvvioAutomatico = true;             // Avvia (e riavvia) da solo il cervello AI sul PC

#import "shell32.dll"
int ShellExecuteW(int hwnd, string operation, string file, string parameters, string directory, int show);
#import

#define PAI_DIR    "PREDICT_AI"
#define PAI_PFX    "PAI_"

bool     g_pause = false;
datetime g_last_m15 = 0;
datetime g_last_cal = 0;
string   g_last_dec_time = "";
int      g_lines = 0;
int      g_frame = 0;
int      g_ticks = 0;
string   g_robot = "blu";
datetime g_last_launch = 0;
string   g_launch_msg = "";

//+------------------------------------------------------------------+
string ModeText() { return (InpModalita == PAI_TRADING) ? "TRADING" : "OSSERVAZIONE"; }

void WriteSettings()
{
   int h = FileOpen(PAI_DIR + "\\impostazioni.txt", FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_SHARE_READ);
   if(h == INVALID_HANDLE) { Print("PREDICT AI: impossibile scrivere impostazioni.txt, errore ", GetLastError()); return; }
   FileWriteString(h, "simbolo=" + _Symbol + "\r\n");
   FileWriteString(h, "lotto=" + DoubleToString(InpLotto, 2) + "\r\n");
   FileWriteString(h, "modalita=" + ModeText() + "\r\n");
   FileWriteString(h, "pausa=" + (g_pause ? "1" : "0") + "\r\n");
   FileWriteString(h, "conto=" + IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN)) + "\r\n");
   FileWriteString(h, "aggiornato=" + IntegerToString((long)TimeCurrent()) + "\r\n");
   FileClose(h);
}

string Num(const bool has, const double v) { return has ? DoubleToString(v, 4) : ""; }

void ExportCalendarRange(const int h, const datetime from, const datetime to, const string country, const bool only_high)
{
   MqlCalendarValue values[];
   int n = 0;
   if(country == "") n = CalendarValueHistory(values, from, to);
   else              n = CalendarValueHistory(values, from, to, country);
   for(int i = 0; i < n; i++)
   {
      MqlCalendarEvent ev;
      if(!CalendarEventById(values[i].event_id, ev)) continue;
      if(only_high && ev.importance != CALENDAR_IMPORTANCE_HIGH) continue;
      if(ev.importance == CALENDAR_IMPORTANCE_NONE) continue;
      MqlCalendarCountry c;
      if(!CalendarCountryById(ev.country_id, c)) continue;
      string name = ev.name;
      StringReplace(name, ";", ",");
      string line = IntegerToString((long)values[i].time) + ";" + c.currency + ";" + name + ";" +
                    IntegerToString((int)ev.importance) + ";" +
                    Num(values[i].HasActualValue(), values[i].GetActualValue()) + ";" +
                    Num(values[i].HasForecastValue(), values[i].GetForecastValue()) + ";" +
                    Num(values[i].HasPreviousValue(), values[i].GetPreviousValue()) + "\r\n";
      FileWriteString(h, line);
   }
}

void ExportCalendar()
{
   int h = FileOpen(PAI_DIR + "\\calendario.tmp", FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE) return;
   FileWriteString(h, "time_server;currency;name;importance;actual;forecast;previous\r\n");
   datetime now = TimeTradeServer();
   ExportCalendarRange(h, now - 2 * 86400, now + 8 * 86400, "", false);                       // tutte le valute
   ExportCalendarRange(h, now - InpAnniCalendario * 365 * 86400, now - 2 * 86400, "US", true); // storico USD rosso
   FileClose(h);
   FileDelete(PAI_DIR + "\\calendario.csv");
   if(!FileMove(PAI_DIR + "\\calendario.tmp", 0, PAI_DIR + "\\calendario.csv", FILE_REWRITE))
      Print("PREDICT AI: calendario non salvato, errore ", GetLastError());
   g_last_cal = TimeCurrent();
}

//+------------------------------------------------------------------+
//| pannello                                                          |
//+------------------------------------------------------------------+
void Rect(const string name, const int x, const int y, const int w, const int hgt, const color bg, const color border)
{
   if(ObjectFind(0, name) < 0) ObjectCreate(0, name, OBJ_RECTANGLE_LABEL, 0, 0, 0);
   ObjectSetInteger(0, name, OBJPROP_XDISTANCE, x);
   ObjectSetInteger(0, name, OBJPROP_YDISTANCE, y);
   ObjectSetInteger(0, name, OBJPROP_XSIZE, w);
   ObjectSetInteger(0, name, OBJPROP_YSIZE, hgt);
   ObjectSetInteger(0, name, OBJPROP_BGCOLOR, bg);
   ObjectSetInteger(0, name, OBJPROP_BORDER_TYPE, BORDER_FLAT);
   ObjectSetInteger(0, name, OBJPROP_COLOR, border);
   ObjectSetInteger(0, name, OBJPROP_CORNER, CORNER_LEFT_UPPER);
   ObjectSetInteger(0, name, OBJPROP_SELECTABLE, false);
   ObjectSetInteger(0, name, OBJPROP_BACK, false);
}

void Label(const string name, const int x, const int y, const string text, const color clr, const int size, const string font = "Segoe UI")
{
   if(ObjectFind(0, name) < 0) ObjectCreate(0, name, OBJ_LABEL, 0, 0, 0);
   ObjectSetInteger(0, name, OBJPROP_XDISTANCE, x);
   ObjectSetInteger(0, name, OBJPROP_YDISTANCE, y);
   ObjectSetInteger(0, name, OBJPROP_CORNER, CORNER_LEFT_UPPER);
   ObjectSetInteger(0, name, OBJPROP_COLOR, clr);
   ObjectSetInteger(0, name, OBJPROP_FONTSIZE, size);
   ObjectSetString(0, name, OBJPROP_FONT, font);
   ObjectSetString(0, name, OBJPROP_TEXT, text);
   ObjectSetInteger(0, name, OBJPROP_SELECTABLE, false);
}

void Button(const string name, const int x, const int y, const int w, const string text, const color bg)
{
   if(ObjectFind(0, name) < 0) ObjectCreate(0, name, OBJ_BUTTON, 0, 0, 0);
   ObjectSetInteger(0, name, OBJPROP_XDISTANCE, x);
   ObjectSetInteger(0, name, OBJPROP_YDISTANCE, y);
   ObjectSetInteger(0, name, OBJPROP_XSIZE, w);
   ObjectSetInteger(0, name, OBJPROP_YSIZE, 26);
   ObjectSetInteger(0, name, OBJPROP_CORNER, CORNER_LEFT_UPPER);
   ObjectSetInteger(0, name, OBJPROP_BGCOLOR, bg);
   ObjectSetInteger(0, name, OBJPROP_COLOR, clrWhite);
   ObjectSetInteger(0, name, OBJPROP_FONTSIZE, 10);
   ObjectSetString(0, name, OBJPROP_TEXT, text);
   ObjectSetInteger(0, name, OBJPROP_STATE, false);
}

int Wrapped(const string base, const int x, int y, const string text, const color clr, const int maxch,
            const int size = 9, const int maxlines = 6)
{
   string t = text;
   int k = 0;
   while(StringLen(t) > 0 && k < maxlines)
   {
      string part = t;
      if(StringLen(t) > maxch)
      {
         int cut = maxch;
         for(int i = maxch; i > maxch / 2; i--) if(StringGetCharacter(t, i) == ' ') { cut = i; break; }
         part = StringSubstr(t, 0, cut);
         t = StringSubstr(t, cut + 1);
      }
      else t = "";
      Label(base + IntegerToString(k), x, y, part, clr, size);
      y += size + 7;
      k++;
   }
   for(int j = k; j < 10; j++) ObjectDelete(0, base + IntegerToString(j));
   return y;
}

string Get(string &keys[], string &vals[], const string key)
{
   for(int i = 0; i < ArraySize(keys); i++) if(keys[i] == key) return vals[i];
   return "";
}

bool ReadStatus(string &keys[], string &vals[])
{
   ArrayResize(keys, 0);
   ArrayResize(vals, 0);
   int h = FileOpen(PAI_DIR + "\\stato.txt", FILE_READ | FILE_TXT | FILE_ANSI | FILE_SHARE_READ | FILE_SHARE_WRITE);
   if(h == INVALID_HANDLE) return false;
   while(!FileIsEnding(h))
   {
      string line = FileReadString(h);
      int p = StringFind(line, "=");
      if(p <= 0) continue;
      int n = ArraySize(keys);
      ArrayResize(keys, n + 1);
      ArrayResize(vals, n + 1);
      keys[n] = StringSubstr(line, 0, p);
      vals[n] = StringSubstr(line, p + 1);
   }
   FileClose(h);
   return ArraySize(keys) > 0;
}

void HLine(const string name, const double price, const color clr, const string text)
{
   if(price <= 0) { ObjectDelete(0, name); return; }
   if(ObjectFind(0, name) < 0) ObjectCreate(0, name, OBJ_HLINE, 0, 0, price);
   ObjectSetDouble(0, name, OBJPROP_PRICE, price);
   ObjectSetInteger(0, name, OBJPROP_COLOR, clr);
   ObjectSetInteger(0, name, OBJPROP_STYLE, STYLE_DASH);
   ObjectSetString(0, name, OBJPROP_TEXT, text);
   ObjectSetInteger(0, name, OBJPROP_SELECTABLE, false);
}

// robot animato (3D, 12 fotogrammi): blu = pensa/attende, verde = BUY, rosso = SELL. Immagini in MQL5\\Images.
void Robot(const int x, const int y)
{
   string n = PAI_PFX + "robot";
   if(ObjectFind(0, n) < 0)
   {
      ObjectCreate(0, n, OBJ_BITMAP_LABEL, 0, 0, 0);
      ObjectSetInteger(0, n, OBJPROP_CORNER, CORNER_LEFT_UPPER);
      ObjectSetInteger(0, n, OBJPROP_SELECTABLE, false);
      ObjectSetInteger(0, n, OBJPROP_HIDDEN, true);
      ObjectSetInteger(0, n, OBJPROP_ZORDER, 10);
   }
   ObjectSetInteger(0, n, OBJPROP_XDISTANCE, x);
   ObjectSetInteger(0, n, OBJPROP_YDISTANCE, y);
   string f = StringFormat("\\Images\\pai_%s_%02d.bmp", g_robot, g_frame);
   if(!ObjectSetString(0, n, OBJPROP_BMPFILE, 0, f)) ObjectDelete(0, n);   // immagini mancanti: niente robot
}

// RADAR: 7 timeframe, altri mercati, calendario di tutte le valute, notizie, previsione sul dato, piano, conto, COT
void DrawRadar(string &k[], string &v[], const int x0, const int y0)
{
   int W = 330, mx = 52;
   color bg = C'8,20,48', neon = C'30,136,255', txt = C'220,232,255', dim = C'140,160,200';
   Rect(PAI_PFX + "rbg", x0, y0, W, 400, bg, neon);
   Label(PAI_PFX + "rt", x0 + 10, y0 + 6, "RADAR DELL'ORO", neon, 11, "Segoe UI Black");
   int y = y0 + 30;
   // 7 timeframe: caselle colorate (verde su, rosso giu, grigio neutro)
   string tfs[];
   int n = StringSplit(Get(k, v, "radar_tf"), ' ', tfs);
   for(int i = 0; i < 7; i++)
   {
      string cell = (i < n) ? tfs[i] : "";
      int c = StringFind(cell, ":");
      string tf = c > 0 ? StringSubstr(cell, 0, c) : "-";
      string d = c > 0 ? StringSubstr(cell, c + 1) : "";
      color cc = C'60,70,95';
      if(d == "SU") cc = C'20,140,70';
      else if(d == "GIU") cc = C'170,40,40';
      Rect(PAI_PFX + "rtf" + IntegerToString(i), x0 + 10 + i * 44, y, 40, 34, cc, cc);
      Label(PAI_PFX + "rtfa" + IntegerToString(i), x0 + 16 + i * 44, y + 2, tf, clrWhite, 8);
      Label(PAI_PFX + "rtfb" + IntegerToString(i), x0 + 16 + i * 44, y + 17, d == "" ? "?" : d, clrWhite, 8, "Segoe UI Black");
   }
   y += 42;
   Label(PAI_PFX + "rh1", x0 + 10, y, "PREVISIONE SUL PROSSIMO DATO", clrGold, 8); y += 15;
   y = Wrapped(PAI_PFX + "rsc", x0 + 10, y, Get(k, v, "radar_scenario"), txt, mx, 8, 4) + 3;
   Label(PAI_PFX + "rh2", x0 + 10, y, "CALENDARIO (tutte le valute)", neon, 8); y += 15;
   y = Wrapped(PAI_PFX + "rca", x0 + 10, y, Get(k, v, "radar_calendario"), txt, mx, 8, 5) + 3;
   Label(PAI_PFX + "rh3", x0 + 10, y, "NOTIZIE", neon, 8); y += 15;
   y = Wrapped(PAI_PFX + "rnw", x0 + 10, y, Get(k, v, "radar_notizie"), dim, mx, 8, 5) + 3;
   Label(PAI_PFX + "rh4", x0 + 10, y, "ALTRI MERCATI", neon, 8); y += 15;
   y = Wrapped(PAI_PFX + "rmk", x0 + 10, y, Get(k, v, "radar_mercati"), txt, mx, 8, 4) + 3;
   Label(PAI_PFX + "rh5", x0 + 10, y, "PIANO DELLA SESSIONE", neon, 8); y += 15;
   y = Wrapped(PAI_PFX + "rpl", x0 + 10, y, Get(k, v, "radar_piano"), dim, mx, 8, 4) + 3;
   Label(PAI_PFX + "rh6", x0 + 10, y, "GRANDI SPECULATORI (COT)", neon, 8); y += 15;
   y = Wrapped(PAI_PFX + "rct", x0 + 10, y, Get(k, v, "radar_cot"), dim, mx, 8, 2) + 3;
   Label(PAI_PFX + "rh10", x0 + 10, y, "MEMORIA E AUTO-APPRENDIMENTO", neon, 8); y += 15;
   y = Wrapped(PAI_PFX + "rme", x0 + 10, y, Get(k, v, "radar_memoria"), txt, mx, 8, 4) + 3;
   Label(PAI_PFX + "rh8", x0 + 10, y, "ULTIME DECISIONI", neon, 8); y += 15;
   y = Wrapped(PAI_PFX + "rdc", x0 + 10, y, Get(k, v, "radar_decisioni"), txt, mx, 8, 4) + 3;
   Label(PAI_PFX + "rh9", x0 + 10, y, "RISULTATI", neon, 8); y += 15;
   y = Wrapped(PAI_PFX + "rrs", x0 + 10, y, Get(k, v, "radar_risultati"), txt, mx, 8, 4) + 3;
   Label(PAI_PFX + "rh7", x0 + 10, y, "CONTO", neon, 8); y += 15;
   y = Wrapped(PAI_PFX + "rco", x0 + 10, y, Get(k, v, "radar_conto"), txt, mx, 8, 2) + 4;
   ObjectSetInteger(0, PAI_PFX + "rbg", OBJPROP_YSIZE, y - y0);

   // dati rossi in arrivo: linea verticale gialla sul grafico, con il nome dell'evento
   for(int i = 0; i < 5; i++) ObjectDelete(0, PAI_PFX + "evl" + IntegerToString(i));
   string evs[];
   int m = StringSplit(Get(k, v, "linee_eventi"), ';', evs);
   for(int i = 0; i < m && i < 5; i++)
   {
      int c = StringFind(evs[i], ",");
      if(c <= 0) continue;
      datetime t = (datetime)StringToInteger(StringSubstr(evs[i], 0, c));
      string nm = PAI_PFX + "evl" + IntegerToString(i);
      if(ObjectCreate(0, nm, OBJ_VLINE, 0, t, 0))
      {
         ObjectSetInteger(0, nm, OBJPROP_COLOR, clrGold);
         ObjectSetInteger(0, nm, OBJPROP_STYLE, STYLE_DOT);
         ObjectSetInteger(0, nm, OBJPROP_SELECTABLE, false);
         ObjectSetString(0, nm, OBJPROP_TEXT, StringSubstr(evs[i], c + 1));
         ObjectSetString(0, nm, OBJPROP_TOOLTIP, StringSubstr(evs[i], c + 1));
      }
   }
}

// zone che l'AI sta guardando: massimo/minimo di ieri (linee), range Asia, FVG e order block (rettangoli)
void DrawZones(string &k[], string &v[])
{
   for(int i = 0; i < 10; i++) { ObjectDelete(0, PAI_PFX + "zn" + IntegerToString(i)); ObjectDelete(0, PAI_PFX + "zt" + IntegerToString(i)); }
   string zs[];
   int n = StringSplit(Get(k, v, "zone"), ';', zs);
   datetime t1 = TimeCurrent() - 12 * 3600, t2 = TimeCurrent() + 6 * 3600;
   for(int i = 0; i < n && i < 10; i++)
   {
      string f[];
      if(StringSplit(zs[i], ',', f) < 4) continue;
      double lo = StringToDouble(f[1]), hi = StringToDouble(f[2]);
      if(lo <= 0 || hi <= 0) continue;
      string nm = PAI_PFX + "zn" + IntegerToString(i), tn = PAI_PFX + "zt" + IntegerToString(i);
      string kind = f[3];
      color c = C'90,110,150';
      if(kind == "FVG_SU") c = C'20,90,60'; else if(kind == "FVG_GIU") c = C'100,30,40';
      else if(kind == "OB_SU") c = C'20,70,110'; else if(kind == "OB_GIU") c = C'110,60,20'; else if(kind == "RANGE") c = C'60,50,100';
      if(kind == "LIV")
      {
         ObjectCreate(0, nm, OBJ_TREND, 0, t1, lo, t2, lo);
         ObjectSetInteger(0, nm, OBJPROP_COLOR, C'200,170,60');
         ObjectSetInteger(0, nm, OBJPROP_STYLE, STYLE_DOT);
         ObjectSetInteger(0, nm, OBJPROP_RAY_RIGHT, false);
      }
      else
      {
         ObjectCreate(0, nm, OBJ_RECTANGLE, 0, t1, lo, t2, hi);
         ObjectSetInteger(0, nm, OBJPROP_COLOR, c);
         ObjectSetInteger(0, nm, OBJPROP_FILL, true);
         ObjectSetInteger(0, nm, OBJPROP_BACK, true);
      }
      ObjectSetInteger(0, nm, OBJPROP_SELECTABLE, false);
      ObjectSetString(0, nm, OBJPROP_TOOLTIP, f[0]);
      ObjectCreate(0, tn, OBJ_TEXT, 0, t2, hi);
      ObjectSetString(0, tn, OBJPROP_TEXT, f[0]);
      ObjectSetInteger(0, tn, OBJPROP_COLOR, C'200,210,235');
      ObjectSetInteger(0, tn, OBJPROP_FONTSIZE, 8);
      ObjectSetInteger(0, tn, OBJPROP_ANCHOR, ANCHOR_RIGHT_LOWER);
      ObjectSetInteger(0, tn, OBJPROP_SELECTABLE, false);
   }
}

void DrawPanel()
{
   string k[], v[];
   bool ok = ReadStatus(k, v);
   int W = InpLarghezza, x0 = 10, y0 = 25;
   int mx = (W - 30) / 7;
   color bg = C'8,20,48', neon = C'30,136,255', txt = C'220,232,255', dim = C'140,160,200';
   Rect(PAI_PFX + "bg", x0, y0, W, 600, bg, neon);
   Robot(x0 + W + 342, y0);
   Label(PAI_PFX + "title", x0 + 14, y0 + 8, "XAUUSD PREDICT AI", neon, 16, "Segoe UI Black");
   Label(PAI_PFX + "sub", x0 + 14, y0 + 36, _Symbol + "  |  " + ModeText() + "  |  lotto " + DoubleToString(InpLotto, 2) +
         "  |  " + (AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_REAL ? "CONTO REALE" : "CONTO DEMO"), dim, 9);
   Button(PAI_PFX + "stop", x0 + W - 130, y0 + 10, 115, g_pause ? "RIPRENDI" : "STOP entrate", g_pause ? C'30,120,60' : C'170,30,30');
   int y = y0 + 60;
   if(!ok)
   {
      Label(PAI_PFX + "wait", x0 + 14, y, g_launch_msg != "" ? g_launch_msg : "In attesa del trader AI...", clrOrange, 9);
      return;
   }
   ObjectDelete(0, PAI_PFX + "wait");
   long upd = StringToInteger(Get(k, v, "aggiornato"));
   bool alive = MathAbs((long)TimeGMT() - upd) < 900;
   Label(PAI_PFX + "alive", x0 + 14, y, alive ? "AI collegata" : (g_launch_msg != "" ? g_launch_msg : "AI NON collegata da piu' di 15 minuti"), alive ? clrLime : clrRed, 9);
   if(!alive && g_launch_msg != "") y += 16;
   Label(PAI_PFX + "mkt", x0 + 200, y, "mercato " + Get(k, v, "mercato") + "   budget AI " + Get(k, v, "budget_ai"), dim, 9);
   y += 18;
   Label(PAI_PFX + "ses", x0 + 14, y, "Sessione " + Get(k, v, "sessione") + "   spread " + Get(k, v, "spread") +
         "   prossimo dato rosso: " + Get(k, v, "prossimo_evento"), clrGold, 8);
   y += 20;
   string dec = Get(k, v, "decisione");
   color dc = clrGold;
   g_robot = "blu";
   if(dec == "BUY") { dc = clrLime; g_robot = "verde"; }
   else if(dec == "SELL") { dc = C'255,80,80'; g_robot = "rosso"; }
   Label(PAI_PFX + "dec", x0 + 14, y, dec == "" ? "-" : dec, dc, 26, "Segoe UI Black");
   Label(PAI_PFX + "fid", x0 + 170, y + 6, "fiducia " + Get(k, v, "fiducia") + "/10", txt, 11);
   Label(PAI_PFX + "fid2", x0 + 170, y + 26, "SL " + Get(k, v, "stop") + "   TP " + Get(k, v, "obiettivo"), dim, 9);
   y += 52;
   Label(PAI_PFX + "anl", x0 + 14, y, "Analisti: " + Get(k, v, "analisti"), txt, 8); y += 18;
   Label(PAI_PFX + "h1", x0 + 14, y, "PERCHE'", neon, 9); y += 16;
   y = Wrapped(PAI_PFX + "mot", x0 + 14, y, Get(k, v, "motivo"), txt, mx) + 4;
   Label(PAI_PFX + "h2", x0 + 14, y, "AVVOCATO DEL DIAVOLO", neon, 9); y += 16;
   y = Wrapped(PAI_PFX + "obj", x0 + 14, y, Get(k, v, "obiezioni"), dim, mx) + 4;
   Label(PAI_PFX + "h3", x0 + 14, y, "COSA STA SUCCEDENDO ALL'ORO", neon, 9); y += 16;
   y = Wrapped(PAI_PFX + "rac", x0 + 14, y, Get(k, v, "racconto"), txt, mx) + 4;
   Label(PAI_PFX + "ev", x0 + 14, y, "Prossimo evento: " + Get(k, v, "prossimo_evento"), clrGold, 9); y += 18;
   Label(PAI_PFX + "pos", x0 + 14, y, "Posizione: " + Get(k, v, "posizione"), txt, 9); y += 16;
   Label(PAI_PFX + "idea", x0 + 14, y, "In attesa: " + Get(k, v, "idea_in_attesa") + "   Gestione: " + Get(k, v, "gestione"), dim, 8); y += 18;
   Label(PAI_PFX + "h4", x0 + 14, y, "PAGELLINO", neon, 9); y += 16;
   y = Wrapped(PAI_PFX + "pag", x0 + 14, y, Get(k, v, "pagellino"), txt, mx);
   Label(PAI_PFX + "h5", x0 + 14, y, "ULTIMA LEZIONE", neon, 9); y += 16;
   y = Wrapped(PAI_PFX + "lez", x0 + 14, y, Get(k, v, "lezione"), dim, mx);
   Label(PAI_PFX + "ai", x0 + 14, y, "AI: " + Get(k, v, "ai"), dim, 8); y += 16;
   y = Wrapped(PAI_PFX + "log", x0 + 14, y, Get(k, v, "log"), dim, mx);
   string err = Get(k, v, "errori") + " " + Get(k, v, "messaggio");
   Label(PAI_PFX + "err", x0 + 14, y, StringLen(err) > 1 ? err : " ", clrOrange, 8); y += 18;
   ObjectSetInteger(0, PAI_PFX + "bg", OBJPROP_YSIZE, y - y0 + 6);
   DrawRadar(k, v, x0 + W + 6, y0);
   DrawZones(k, v);

   HLine(PAI_PFX + "sl", StringToDouble(Get(k, v, "pos_stop")), C'255,80,80', "PREDICT AI stop");
   HLine(PAI_PFX + "tp", StringToDouble(Get(k, v, "pos_obiettivo")), clrLime, "PREDICT AI obiettivo");
   HLine(PAI_PFX + "en", StringToDouble(Get(k, v, "pos_entrata")), clrSilver, "PREDICT AI entrata");

   // freccia sul grafico per ogni nuova decisione BUY/SELL (per rivedere la giornata)
   string dt = Get(k, v, "decisione_server");
   if(dt != "" && dt != g_last_dec_time && (dec == "BUY" || dec == "SELL"))
   {
      g_last_dec_time = dt;
      string an = PAI_PFX + "arr_" + dt;
      datetime t = (datetime)StringToInteger(dt);
      double pr = StringToDouble(Get(k, v, "prezzo_decisione"));
      if(pr > 0 && ObjectCreate(0, an, OBJ_ARROW, 0, t, pr))
      {
         ObjectSetInteger(0, an, OBJPROP_ARROWCODE, dec == "BUY" ? 233 : 234);
         ObjectSetInteger(0, an, OBJPROP_COLOR, dc);
         ObjectSetInteger(0, an, OBJPROP_WIDTH, 2);
         ObjectSetString(0, an, OBJPROP_TOOLTIP, dec + " fiducia " + Get(k, v, "fiducia") + ": " + Get(k, v, "motivo"));
      }
   }
   ChartRedraw(0);
}

void Screenshot()
{
   datetime t = iTime(_Symbol, PERIOD_M15, 0);
   if(t == g_last_m15) return;
   g_last_m15 = t;
   ChartSetInteger(0, CHART_SHOW_OBJECT_DESCR, false);
   if(!ChartScreenShot(0, PAI_DIR + "\\grafico.png", 1280, 720, ALIGN_RIGHT))
      Print("PREDICT AI: foto del grafico non salvata, errore ", GetLastError());
}

// avvio automatico: se il cervello AI non scrive da 90 secondi, lancia AVVIA_PREDICT_AI.bat (copiato dal primo avvio
// in MQL5\\Files\\PREDICT_AI_APP). Un solo cervello alla volta: se e' gia' acceso, la copia nuova si chiude da sola.
bool BrainAlive()
{
   string k[], v[];
   if(!ReadStatus(k, v)) return false;
   return MathAbs((long)TimeGMT() - StringToInteger(Get(k, v, "aggiornato"))) < 900;
}

void AutoStart()
{
   if(!InpAvvioAutomatico || BrainAlive()) { g_launch_msg = ""; return; }
   if(TimeLocal() - g_last_launch < 180) return;
   string dir = TerminalInfoString(TERMINAL_DATA_PATH) + "\\MQL5\\Files\\PREDICT_AI_APP";
   if(!FileIsExist("PREDICT_AI_APP\\AVVIA_PREDICT_AI.bat"))
   {
      g_launch_msg = "Prima volta: fai doppio clic su AVVIA_PREDICT_AI.bat (poi parte da solo)";
      return;
   }
   if(!MQLInfoInteger(MQL_DLLS_ALLOWED))
   {
      g_launch_msg = "Per l'avvio automatico: proprieta' EA > Dipendenze > spunta 'Consenti importazione DLL'";
      return;
   }
   g_last_launch = TimeLocal();
   int r = ShellExecuteW(0, "open", dir + "\\AVVIA_PREDICT_AI.bat", "", dir, 7);
   g_launch_msg = (r > 32) ? "Avvio del cervello AI in corso (finestra ridotta a icona)..." : "Avvio automatico non riuscito (codice " + IntegerToString(r) + ")";
   Print("PREDICT AI: ", g_launch_msg);
}

//+------------------------------------------------------------------+
int OnInit()
{
   if(InpLotto <= 0) { Print("PREDICT AI: lotto non valido"); return INIT_PARAMETERS_INCORRECT; }
   FolderCreate(PAI_DIR);
   WriteSettings();
   ExportCalendar();
   EventSetMillisecondTimer(150);   // animazione del robot; il lavoro vero ogni 5 secondi
   AutoStart();
   DrawPanel();
   Print("PREDICT AI: pannello pronto su ", _Symbol, " modalita ", ModeText(), " lotto ", DoubleToString(InpLotto, 2));
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   ObjectsDeleteAll(0, PAI_PFX + "bg");
   string keep = PAI_PFX + "arr_";
   for(int i = ObjectsTotal(0) - 1; i >= 0; i--)
   {
      string n = ObjectName(0, i);
      if(StringFind(n, PAI_PFX) == 0 && StringFind(n, keep) != 0) ObjectDelete(0, n);
   }
   ChartRedraw(0);
}

void OnTimer()
{
   g_frame = (g_frame + 1) % 12;
   Robot(10 + InpLarghezza + 342, 25);
   ChartRedraw(0);
   if(++g_ticks % 33 != 0) return;
   WriteSettings();
   AutoStart();
   if(TimeCurrent() - g_last_cal > 1800) ExportCalendar();
   Screenshot();
   DrawPanel();
}

void OnTick() { }

void OnChartEvent(const int id, const long &lparam, const double &dparam, const string &sparam)
{
   if(id == CHARTEVENT_OBJECT_CLICK && sparam == PAI_PFX + "stop")
   {
      g_pause = !g_pause;
      WriteSettings();
      DrawPanel();
      Print("PREDICT AI: ", g_pause ? "STOP nuove entrate" : "ripresa");
   }
}
//+------------------------------------------------------------------+
