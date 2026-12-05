//+------------------------------------------------------------------+
//| XAI_Executor.mq5 - AI TRADING STATION XAUUSD                       |
//| The ONLY component allowed to send, modify and close orders, and   |
//| only on XAUUSD. It receives proposals from the Brain (decision     |
//| file), validates them (protocol + Risk Manager + data quality),    |
//| executes, verifies the fill, and manages the position with the     |
//| deterministic Position Guardian. Works with AI/news/dashboard off. |
//| No martingale, grid, averaging or hedging: one position at a time. |
//|                                                                    |
//| Files (Terminal\Common\Files\XAI\):                                 |
//|   decision.json  <- Brain proposal          result.json  -> result  |
//|   cmd_*.json     <- signed dashboard cmds   exec_state.json -> state|
//|   guard_hints.json <- Brain (swing, invalidation, news phase)        |
//|   XAI_trades.csv, XAI_rejected.csv, XAI_events.csv -> audit         |
//+------------------------------------------------------------------+
#property copyright "AI Trading Station XAUUSD"
#property version   "0.5"

#include <Trade\Trade.mqh>
#include <XAI\Common.mqh>
#include <XAI\RiskManager.mqh>
#include <XAI\DataQuality.mqh>
#include <XAI\PositionGuardian.mqh>
#include <XAI\Reconciler.mqh>
#include <XAI\ExecStats.mqh>
#include <XAI\Commands.mqh>
#include <XAI\NewsGate.mqh>

input group "=== Trading ==="
input bool              InpEnableTrading      = true;          // EnableTrading (false = solo gestione posizioni)
input int               InpMaxTradesPerDay    = 5;             // MaxTradesPerDay
input int               InpCooldownWinMin     = 0;             // Cooldown dopo profitto (min)
input int               InpCooldownLossMin    = 15;            // Cooldown dopo perdita (min)
input long              InpMagic              = 26120501;      // Magic number del sistema
input string            InpSymbolAlias        = "";            // Nome dell'oro se il broker non usa XAUUSD (es. GOLD)
input string            InpApprovedStrategies = "";            // Strategie APPROVATE per il conto reale (lista, vuota = nessuna)
input string            InpDemoStrategies     = "";            // Strategie ammesse SOLO su conto demo (lista)

input group "=== Lotto (deciso dall'utente) ==="
input ENUM_XAI_LOT_MODE InpLotMode            = XAI_FIXED_LOT; // LotMode
input double            InpFixedLot           = 0.01;          // FixedLot (mai modificato dal sistema)
input double            InpRiskPercent        = 0.25;          // RiskPercent (solo con RISK_PERCENT)
input double            InpMaxLotCap          = 0.10;          // MaxLotCap (mai superato, nemmeno dalla dashboard)

input group "=== Rischio ==="
input double            InpMaxRiskPerTradePct = 0.50;          // Rischio massimo per trade % (controllo, non ridimensiona)
input double            InpDailyLossPct       = 1.0;           // DailyLossLimit % (azzeramento 00:00 ora server)
input double            InpWeeklyLossPct      = 3.0;           // WeeklyLossLimit % (azzeramento lunedi' 00:00 server)
input double            InpMaxDrawdownPct     = 5.0;           // MaxDrawdown % dal picco -> kill switch
input int               InpMaxConsecLosses    = 3;             // Perdite consecutive -> pausa fino al giorno dopo
input double            InpMinMarginLevelPct  = 300;           // Livello di margine minimo dopo l'ordine %
input bool              InpBlockForeign       = true;          // Posizioni manuali/altri EA bloccano nuovi ingressi
input bool              InpAllowRealAccount   = false;         // Consenti conto REALE (solo dopo la demo)

input group "=== Esecuzione ==="
input double            InpMaxSpreadPoints    = 50;            // MaxSpread (punti)
input double            InpSpreadDynMult      = 3.0;           // Spread > mediana x questo -> no ingresso
input int               InpDeviationPoints    = 30;            // MaxSlippage richiesto al broker (punti)
input int               InpMaxRetries         = 2;             // Ritentativi solo per requote/prezzo cambiato
input int               InpMaxEntryDistPoints = 50;            // Distanza massima prezzo attuale / livello proposto
input int               InpDecisionTtlSec     = 180;           // Validita' massima di una decisione (s)
input double            InpMinRR              = 1.5;           // R:R minimo al prezzo eseguibile
input double            InpCommissionLotSide  = 3.5;           // Commissione per lotto per lato (stima)
input double            InpSlipEstimatePrice  = 0.05;          // Slippage stimato sullo stop (prezzo)
input int               InpMaxTickAgeSec      = 10;            // Tick piu' vecchio di cosi' = dati stantii

input group "=== Position Guardian ==="
input double            InpBeAtR              = 1.0;           // Break-even a +R
input double            InpBeOffsetPrice      = 0.30;          // Offset BE (copre costi), prezzo
input double            InpPartialAtR         = 1.5;           // Chiusura parziale a +R
input double            InpPartialFrac        = 0.5;           // Frazione chiusa
input double            InpTrailStartR        = 2.0;           // Trailing da +R
input double            InpTrailAtrMult       = 1.2;           // Trailing = ATR(14) M15 x
input int               InpTimeStopBars       = 48;            // Time stop (barre M15, 0 = off)
input string            InpNewsPolicy         = "BE_BEFORE";   // Notizie con posizione: HOLD / BE_BEFORE / CLOSE_BEFORE
input string            InpManualSlPolicy     = "RESTORE";     // Stop allargato a mano: RESTORE / ACCEPT
input string            InpTrendSetup         = "TREND_FOLLOW_H4"; // Strategia gestita col profilo TREND_H4
input double            InpTrendTrailAtr      = 3.0;           // TREND_H4: stop mobile = ATR(14) H4 x (niente BE/parziale/time stop)
input string            InpIntradaySetups     = "NY_ORB,ASIA_BREAK,PULLBACK_EMA20"; // Strategie gestite col profilo INTRADAY_3R
input int               InpIntradayHoldBars   = 48;            // INTRADAY_3R: chiusura dopo N barre M15 (stop e obiettivo fissi)
input group "=== Notizie (calendario MT5, indipendente dal Brain) ==="
input string            InpNewsCurrencies     = "USD";         // Valute osservate (eventi ad alto impatto)
input int               InpNewsBeforeMin      = 15;            // Nessun ingresso da X minuti prima
input int               InpNewsAfterMin       = 5;             // ... a X minuti dopo (fase SHOCK)
input int               InpNewsStabilMin      = 15;            // Fine fase STABILIZING (min dopo l'evento)
input bool              InpNewsBlockStabil    = false;         // Blocca ingressi anche in STABILIZING
input bool              InpNewsRequireCal     = false;         // Calendario non disponibile = nessun ingresso

input group "=== Dashboard / file ==="
input string            InpCommandSecret      = "";            // Segreto locale dei comandi (vuoto = comandi disattivati)
input bool              InpShowPanel          = true;          // Pannello di stato sul grafico

CTrade          g_trade;
CXaiExecStats   g_xs;
XaiRiskConfig   g_rc;
XaiRiskState    g_rs;
XaiGuardConfig  g_gc;
XaiPosState     g_ps;
string          g_sym;
int             g_atr = INVALID_HANDLE;
int             g_atr_h4 = INVALID_HANDLE;
int             g_pos_profile = 0;     // open position profile: 0 STANDARD, 1 TREND_H4, 2 INTRADAY_3R
string          g_executed[];          // decision ids already processed (persisted, last 100)
string          g_cmd_seen[];          // command ids already processed (persisted, last 100)
string          g_intent_id = "", g_intent_status = "";
bool            g_protect_only = false, g_paused = false, g_stopped = false;
double          g_ov_fixed_lot = 0;    // dashboard override of the fixed lot (0 = none)
int             g_ov_lot_mode = -1, g_ov_max_trades = 0;
double          g_ov_daily = 0, g_ov_weekly = 0, g_ov_dd = 0, g_ov_trade = 0;
string          g_disabled = "";       // strategies disabled from the dashboard
bool            g_news_on = true;
XaiNewsState    g_news;
double          g_spreads[];
datetime        g_last_quote_change = 0;
double          g_last_bid = 0;
string          g_last_veto = "", g_status = "STARTUP";
long            g_last_reconcile = 0;

string F(const string n) { return XAI_DIR + n; }

//+------------------------------------------------------------------+
void LogCsv(const string file, const string header, const string line)
  {
   int h = FileOpen(F(file), FILE_READ | FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON | FILE_SHARE_READ);
   if(h == INVALID_HANDLE) return;
   if(FileSize(h) == 0) FileWriteString(h, header + "\r\n");
   FileSeek(h, 0, SEEK_END);
   FileWriteString(h, TimeToString(TimeGMT(), TIME_DATE | TIME_SECONDS) + ";" +
                   TimeToString(TimeTradeServer(), TIME_DATE | TIME_SECONDS) + ";" + XAI_VERSION + ";" +
                   IntegerToString(InpMagic) + ";" + line + "\r\n");
   FileClose(h);
  }
void Event(const string what) { LogCsv("XAI_events.csv", "utc;server;version;magic;event", what); Print("XAI: ", what); }
void Notify(const string what) { Event(what); SendNotification("XAI " + what); }

bool InList(const string list, const string item)
  {
   string parts[];
   int n = StringSplit(list, ',', parts);
   for(int i = 0; i < n; i++) { string p = parts[i]; StringTrimLeft(p); StringTrimRight(p); if(p == item && p != "") return true; }
   return false;
  }
void PushLimited(string &a[], const string v) { int n = ArraySize(a); if(n >= 100) { ArrayRemove(a, 0, 1); n--; } ArrayResize(a, n + 1); a[n] = v; }
string JoinArr(const string &a[]) { string o = ""; for(int i = 0; i < ArraySize(a); i++) o += (i ? "," : "") + a[i]; return o; }

//+------------------------------------------------------------------+
//| Effective configuration = MT5 inputs + allowed dashboard changes  |
//+------------------------------------------------------------------+
void BuildConfig()
  {
   XaiRiskDefaults(g_rc);
   g_rc.lot_mode = (g_ov_lot_mode >= 0) ? (ENUM_XAI_LOT_MODE)g_ov_lot_mode : InpLotMode;
   g_rc.fixed_lot = (g_ov_fixed_lot > 0) ? g_ov_fixed_lot : InpFixedLot;
   g_rc.risk_percent = InpRiskPercent;
   g_rc.max_lot_cap = InpMaxLotCap;
   g_rc.max_risk_per_trade_pct = (g_ov_trade > 0) ? MathMin(g_ov_trade, InpMaxRiskPerTradePct) : InpMaxRiskPerTradePct;
   g_rc.daily_loss_pct = (g_ov_daily > 0) ? MathMin(g_ov_daily, InpDailyLossPct) : InpDailyLossPct;
   g_rc.weekly_loss_pct = (g_ov_weekly > 0) ? MathMin(g_ov_weekly, InpWeeklyLossPct) : InpWeeklyLossPct;
   g_rc.max_drawdown_pct = (g_ov_dd > 0) ? MathMin(g_ov_dd, InpMaxDrawdownPct) : InpMaxDrawdownPct;
   g_rc.max_consec_losses = InpMaxConsecLosses;
   g_rc.max_trades_per_day = (g_ov_max_trades > 0) ? g_ov_max_trades : InpMaxTradesPerDay;
   g_rc.block_foreign_positions = InpBlockForeign;
   g_rc.min_rr = InpMinRR;
   g_rc.max_spread_points = InpMaxSpreadPoints;
   g_rc.spread_dyn_mult = InpSpreadDynMult;
   g_rc.max_tick_age_sec = InpMaxTickAgeSec;
   g_rc.cooldown_after_win_min = InpCooldownWinMin;
   g_rc.cooldown_after_loss_min = InpCooldownLossMin;
   g_rc.min_margin_level_pct = InpMinMarginLevelPct;
   g_rc.allow_real_account = InpAllowRealAccount;
   g_rc.symbol_alias = InpSymbolAlias;
   XaiGuardDefaults(g_gc);
   g_gc.be_at_r = InpBeAtR; g_gc.be_offset_price = InpBeOffsetPrice; g_gc.partial_at_r = InpPartialAtR;
   g_gc.partial_frac = InpPartialFrac; g_gc.trail_start_r = InpTrailStartR; g_gc.trail_atr_mult = InpTrailAtrMult;
   g_gc.time_stop_bars = InpTimeStopBars; g_gc.news_policy = InpNewsPolicy;
  }

//+------------------------------------------------------------------+
//| Persistent state (flat JSON, atomic write)                         |
//+------------------------------------------------------------------+
string Kv(const string k, const string v) { return XaiJsonEscape(k) + ":" + XaiJsonEscape(v); }
string Kn(const string k, const double v, const int d = 2) { return XaiJsonEscape(k) + ":" + DoubleToString(v, d); }
string Ki(const string k, const long v) { return XaiJsonEscape(k) + ":" + IntegerToString(v); }

void SaveState()
  {
   string s = "{" + Kv("schema", "xai.exec_state") + "," + Ki("version", 1) + "," + Kv("ea_version", XAI_VERSION) + "," +
              Ki("heartbeat_utc", (long)TimeGMT()) + "," + Ki("server_time", (long)TimeTradeServer()) + "," +
              Kv("status", g_status) + "," + Kv("last_veto", g_last_veto) + "," +
              Ki("day_key", g_rs.day_key) + "," + Ki("week_key", g_rs.week_key) + "," +
              Kn("day_start_equity", g_rs.day_start_equity) + "," + Kn("week_start_equity", g_rs.week_start_equity) + "," +
              Kn("peak_equity", g_rs.peak_equity) + "," + Ki("consec_losses", g_rs.consec_losses) + "," +
              Ki("trades_today", g_rs.trades_today) + "," + Ki("paused_until", g_rs.paused_until) + "," +
              Ki("last_close_time", g_rs.last_close_time) + "," + Ki("last_close_loss", g_rs.last_close_loss) + "," +
              Ki("kill_switch", g_rs.kill_switch) + "," + Kv("kill_reason", g_rs.kill_reason) + "," +
              Ki("pos_present", g_ps.present) + "," + Ki("pos_ticket", (long)g_ps.ticket) + "," +
              Kv("pos_decision_id", g_ps.decision_id) + "," + Kn("pos_initial_sl", g_ps.initial_sl) + "," +
              Kn("pos_sl", g_ps.sl) + "," + Kn("pos_tp", g_ps.tp) + "," + Kn("pos_volume", g_ps.volume) + "," +
              Ki("pos_partial_done", g_ps.partial_done) + "," + Ki("pos_be_done", g_ps.be_done) + "," +
              Ki("pos_unknown_risk", g_ps.unknown_risk) + "," + Ki("pos_profile", g_pos_profile) + "," +
              Kv("intent_id", g_intent_id) + "," + Kv("intent_status", g_intent_status) + "," +
              Kv("executed", JoinArr(g_executed)) + "," + Kv("cmd_seen", JoinArr(g_cmd_seen)) + "," +
              Ki("protect_only", g_protect_only) + "," + Ki("paused", g_paused) + "," + Ki("stopped", g_stopped) + "," +
              Kn("ov_fixed_lot", g_ov_fixed_lot) + "," + Ki("ov_lot_mode", g_ov_lot_mode) + "," +
              Ki("ov_max_trades", g_ov_max_trades) + "," + Kn("ov_daily", g_ov_daily) + "," + Kn("ov_weekly", g_ov_weekly) + "," +
              Kn("ov_dd", g_ov_dd) + "," + Kn("ov_trade", g_ov_trade) + "," + Kv("disabled", g_disabled) + "," +
              Ki("news_on", g_news_on) + "," + Ki("enable_trading", InpEnableTrading) + "," +
              Ki("terminal_trade_allowed", TerminalInfoInteger(TERMINAL_TRADE_ALLOWED)) + "," +
              Ki("ea_trade_allowed", MQLInfoInteger(MQL_TRADE_ALLOWED)) + "," +
              Kn("eff_fixed_lot", g_rc.fixed_lot) + "," + Kv("eff_lot_mode", g_rc.lot_mode == XAI_FIXED_LOT ? "FIXED_LOT" : "RISK_PERCENT") + "," +
              Kn("max_lot_cap", g_rc.max_lot_cap) + "," + Kn("daily_loss_pct", g_rc.daily_loss_pct) + "," +
              Kn("weekly_loss_pct", g_rc.weekly_loss_pct) + "," + Kn("max_drawdown_pct", g_rc.max_drawdown_pct) + "," +
              Kn("max_risk_per_trade_pct", g_rc.max_risk_per_trade_pct) + "," + Ki("max_trades_per_day", g_rc.max_trades_per_day) + "," +
              Kn("equity", AccountInfoDouble(ACCOUNT_EQUITY)) + "," + Kn("balance", AccountInfoDouble(ACCOUNT_BALANCE)) + "," +
              Ki("is_real", AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_REAL) + "," +
              Kv("exec_anomaly", g_xs.Anomaly()) + "}";
   XaiWriteAtomic(F("exec_state.json"), true, s);
  }

double JN(const XaiJson &j, const string k, const double def) { int i = XaiJsonFind(j, k); return i < 0 ? def : StringToDouble(j.vals[i]); }
string JS(const XaiJson &j, const string k) { int i = XaiJsonFind(j, k); return i < 0 ? "" : j.vals[i]; }

bool LoadState()
  {
   string t;
   XaiJson j;
   if(!XaiReadFile(F("exec_state.json"), true, t) || XaiJsonParse(t, j) != "OK" || JS(j, "schema") != "xai.exec_state")
      return false;
   g_rs.day_key = (long)JN(j, "day_key", -1); g_rs.week_key = (long)JN(j, "week_key", -1);
   g_rs.day_start_equity = JN(j, "day_start_equity", 0); g_rs.week_start_equity = JN(j, "week_start_equity", 0);
   g_rs.peak_equity = JN(j, "peak_equity", 0); g_rs.consec_losses = (int)JN(j, "consec_losses", 0);
   g_rs.trades_today = (int)JN(j, "trades_today", 0); g_rs.paused_until = (long)JN(j, "paused_until", 0);
   g_rs.last_close_time = (long)JN(j, "last_close_time", 0); g_rs.last_close_loss = JN(j, "last_close_loss", 0) != 0;
   g_rs.kill_switch = JN(j, "kill_switch", 0) != 0; g_rs.kill_reason = JS(j, "kill_reason");
   g_ps.present = JN(j, "pos_present", 0) != 0; g_ps.ticket = (ulong)JN(j, "pos_ticket", 0);
   g_ps.decision_id = JS(j, "pos_decision_id"); g_ps.initial_sl = JN(j, "pos_initial_sl", 0);
   g_ps.sl = JN(j, "pos_sl", 0); g_ps.tp = JN(j, "pos_tp", 0); g_ps.volume = JN(j, "pos_volume", 0);
   g_ps.partial_done = JN(j, "pos_partial_done", 0) != 0; g_ps.be_done = JN(j, "pos_be_done", 0) != 0;
   g_ps.unknown_risk = JN(j, "pos_unknown_risk", 0) != 0;
   g_pos_profile = g_ps.present ? (int)JN(j, "pos_profile", JN(j, "pos_trend", 0)) : 0;
   g_intent_id = JS(j, "intent_id"); g_intent_status = JS(j, "intent_status");
   string ex = JS(j, "executed"), cs = JS(j, "cmd_seen");
   if(ex != "") StringSplit(ex, ',', g_executed);
   if(cs != "") StringSplit(cs, ',', g_cmd_seen);
   g_paused = JN(j, "paused", 0) != 0; g_stopped = JN(j, "stopped", 0) != 0;
   g_ov_fixed_lot = JN(j, "ov_fixed_lot", 0); g_ov_lot_mode = (int)JN(j, "ov_lot_mode", -1);
   g_ov_max_trades = (int)JN(j, "ov_max_trades", 0); g_ov_daily = JN(j, "ov_daily", 0); g_ov_weekly = JN(j, "ov_weekly", 0);
   g_ov_dd = JN(j, "ov_dd", 0); g_ov_trade = JN(j, "ov_trade", 0); g_disabled = JS(j, "disabled");
   g_news_on = JN(j, "news_on", 1) != 0;
   // a fixed lot set from the dashboard must still respect the current MT5 cap
   if(g_ov_fixed_lot > InpMaxLotCap + 1e-9) g_ov_fixed_lot = 0;
   return true;
  }

//+------------------------------------------------------------------+
//| Broker view                                                         |
//+------------------------------------------------------------------+
int MyPositions(ulong &tickets[])
  {
   ArrayResize(tickets, 0);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong t = PositionGetTicket(i);
      if(t == 0 || PositionGetString(POSITION_SYMBOL) != g_sym || PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      int n = ArraySize(tickets); ArrayResize(tickets, n + 1); tickets[n] = t;
     }
   ArraySort(tickets);
   return ArraySize(tickets);
  }

bool PositionWithDecision(const string id, ulong &ticket)
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong t = PositionGetTicket(i);
      if(t == 0 || PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      string did; double isl;
      if(XaiParseComment(PositionGetString(POSITION_COMMENT), did, isl) && did == id) { ticket = t; return true; }
     }
   return false;
  }

bool HistoryHasDecision(const string id)
  {
   if(!HistorySelect(TimeCurrent() - 14 * 86400, TimeCurrent() + 86400)) return false;
   for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
     {
      ulong d = HistoryDealGetTicket(i);
      if(HistoryDealGetInteger(d, DEAL_MAGIC) != InpMagic) continue;
      string did; double isl;
      if(XaiParseComment(HistoryDealGetString(d, DEAL_COMMENT), did, isl) && did == id) return true;
     }
   return false;
  }

void ApplyActions(const XaiAction &a[], const ulong ticket, const double tp)
  {
   for(int i = 0; i < ArraySize(a); i++)
     {
      if(a[i].type == "MODIFY_SL")
        {
         if(g_trade.PositionModify(ticket, NormalizeDouble(a[i].value, _Digits), tp))
           { g_ps.sl = NormalizeDouble(a[i].value, _Digits); if(a[i].reason == "BREAK_EVEN") g_ps.be_done = true; Event("SL " + a[i].reason + " " + DoubleToString(g_ps.sl, _Digits)); }
         else Notify(StringFormat("SL modify failed %s rc=%u", a[i].reason, g_trade.ResultRetcode()));
        }
      else if(a[i].type == "PARTIAL")
        {
         if(g_trade.PositionClosePartial(ticket, a[i].value)) { g_ps.partial_done = true; g_ps.volume -= a[i].value; Event("PARTIAL " + DoubleToString(a[i].value, 2)); }
         else Event(StringFormat("partial failed rc=%u", g_trade.ResultRetcode()));
        }
      else if(a[i].type == "CLOSE")
        {
         if(g_trade.PositionClose(ticket)) Notify("CLOSE " + a[i].reason);
         else Notify(StringFormat("CLOSE FAILED %s rc=%u", a[i].reason, g_trade.ResultRetcode()));
        }
      else Event("NOTE " + a[i].reason);
     }
  }

//--- reconcile broker <-> state. Never resends anything.
void Reconcile()
  {
   g_last_reconcile = (long)TimeGMT();
   ulong t[];
   int n = MyPositions(t);
   for(int i = 1; i < n; i++)          // two positions of ours: impossible by design -> close the newest ones
     {
      Notify("DUPLICATE_POSITION closing " + IntegerToString((long)t[i]));
      g_trade.PositionClose(t[i]);
     }
   XaiBrokerPos b;
   b.present = (n > 0);
   if(b.present && PositionSelectByTicket(t[0]))
     {
      b.ticket = t[0]; b.side = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
      b.volume = PositionGetDouble(POSITION_VOLUME); b.entry = PositionGetDouble(POSITION_PRICE_OPEN);
      b.sl = PositionGetDouble(POSITION_SL); b.tp = PositionGetDouble(POSITION_TP); b.comment = PositionGetString(POSITION_COMMENT);
     }
   XaiPosState st = g_ps;
   if(st.present && b.present && st.ticket != b.ticket) st.present = false;
   XaiAction acts[];
   XaiPosState nw;
   string ev;
   bool protect = XaiReconcileOne(b, st, InpManualSlPolicy, acts, nw, ev);
   if(ev != "") Event("RECONCILE " + ev);
   if(StringFind(ev, "VOLUME_INCREASED_EXTERNALLY") >= 0 || StringFind(ev, "UNPROTECTED") >= 0 || StringFind(ev, "UNKNOWN") >= 0) Notify(ev);
   g_ps = nw;
   if(!g_ps.present) g_pos_profile = 0;
   g_protect_only = protect;
   if(b.present) ApplyActions(acts, b.ticket, b.tp);
   SaveState();
  }

//--- intent written before an order and never confirmed: resolve it, never resend
void ResolveIntent()
  {
   if(g_intent_status != "SENT" || g_intent_id == "") return;
   ulong tk;
   string res = PositionWithDecision(g_intent_id, tk) ? "FILLED_OPEN" : HistoryHasDecision(g_intent_id) ? "FILLED_CLOSED" : "NOT_FILLED";
   Event("INTENT " + g_intent_id + " " + res);
   PushLimited(g_executed, g_intent_id);
   g_intent_status = res;
   SaveState();
  }

//+------------------------------------------------------------------+
//| Market helpers                                                      |
//+------------------------------------------------------------------+
double SpreadMedian()
  {
   int n = ArraySize(g_spreads);
   if(n < 30) return 0;
   double c[]; ArrayCopy(c, g_spreads); ArraySort(c);
   return c[n / 2];
  }

void SampleQuote()
  {
   MqlTick tk;
   if(!SymbolInfoTick(g_sym, tk)) return;
   if(tk.bid != g_last_bid) { g_last_bid = tk.bid; g_last_quote_change = tk.time; }
   int n = ArraySize(g_spreads);
   if(n >= 600) { ArrayRemove(g_spreads, 0, 1); n--; }
   ArrayResize(g_spreads, n + 1);
   g_spreads[n] = (tk.ask - tk.bid) / _Point;
  }

bool MarketOpen()
  {
   MqlDateTime d; TimeToStruct(TimeTradeServer(), d);
   datetime from, to;
   datetime now_in_day = (datetime)(d.hour * 3600 + d.min * 60 + d.sec);
   for(uint k = 0; SymbolInfoSessionTrade(g_sym, (ENUM_DAY_OF_WEEK)d.day_of_week, k, from, to); k++)
      if(now_in_day >= from && now_in_day < to) return true;
   return false;
  }

//+------------------------------------------------------------------+
//| Decision execution                                                  |
//+------------------------------------------------------------------+
void WriteResult(const string id, const string code, const ulong ticket, const double fill, const double slip, const double lat, const double rr, const double lot)
  {
   string s = "{" + Kv("schema", "xai.result") + "," + Ki("version", 1) + "," + Kv("decision_id", id) + "," + Kv("code", code) + "," +
              Ki("ticket", (long)ticket) + "," + Kn("fill", fill, _Digits) + "," + Kn("slippage_pts", slip, 1) + "," +
              Kn("latency_ms", lat, 0) + "," + Kn("rr", rr, 2) + "," + Kn("lot", lot, 2) + "," + Ki("utc", (long)TimeGMT()) + "}";
   XaiWriteAtomic(F("result.json"), true, s);
  }

void Reject(const XaiDecision &d, const string code, const string detail)
  {
   g_last_veto = code + (detail != "" ? " (" + detail + ")" : "");
   PushLimited(g_executed, d.decision_id);
   LogCsv("XAI_rejected.csv", "utc;server;version;magic;decision_id;setup;direction;score;code;detail",
          d.decision_id + ";" + d.setup + ";" + d.direction + ";" + IntegerToString(d.score) + ";" + code + ";" + detail);
   WriteResult(d.decision_id, code, 0, 0, 0, 0, 0, 0);
   SaveState();
  }

bool StrategyAllowed(const string setup, string &why)
  {
   if(InList(g_disabled, setup)) { why = "disabled from dashboard"; return false; }
   if(InList(InpApprovedStrategies, setup)) return true;
   bool demo = AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_REAL;
   if(demo && InList(InpDemoStrategies, setup)) return true;
   why = demo ? "not in approved/demo lists" : "not approved for real account";
   return false;
  }

void HandleDecision()
  {
   string text;
   if(!XaiReadFile(F("decision.json"), true, text)) return;
   XaiDecision d;
   string code = XaiDecisionParse(text, d);
   if(code != "OK") { if(code != "FILE_PARTIAL") { g_last_veto = "decision " + code; } return; }
   for(int i = 0; i < ArraySize(g_executed); i++) if(g_executed[i] == d.decision_id) return;   // already handled
   MqlTick tk;
   if(!SymbolInfoTick(g_sym, tk)) return;
   XaiDecisionCtx c;
   c.now_utc = (long)TimeGMT(); c.symbol = g_sym; c.market_price = (d.direction == "SELL") ? tk.bid : tk.ask;
   c.max_entry_dist = InpMaxEntryDistPoints * _Point; c.max_ttl_sec = InpDecisionTtlSec;
   code = XaiDecisionValidate(d, c, g_executed);
   if(code != "OK") { Reject(d, code, ""); return; }
   if(g_stopped || g_paused || !InpEnableTrading) { Reject(d, g_stopped ? "EA_STOPPED" : g_paused ? "EA_PAUSED" : "TRADING_DISABLED_INPUT", ""); return; }
   if(g_protect_only) { Reject(d, "PROTECT_ONLY", "state inconsistent: manual check needed"); return; }
   string why;
   if(!StrategyAllowed(d.setup, why)) { Reject(d, "STRATEGY_NOT_APPROVED", d.setup + ": " + why); return; }
   if(g_news_on)
     {
      if(!g_news.available && InpNewsRequireCal) { Reject(d, "NEWS_CALENDAR_UNAVAILABLE", ""); return; }
      if(g_news.phase == "PRE_EVENT" || g_news.phase == "SHOCK" || (InpNewsBlockStabil && g_news.phase == "STABILIZING"))
        { Reject(d, "NEWS_WINDOW", g_news.phase + " " + g_news.event); return; }
     }
   string anomaly = g_xs.Anomaly();
   if(anomaly != "") { Reject(d, "EXECUTION_ANOMALY", anomaly); return; }
   XaiQualityConfig qc; XaiQualityDefaults(qc);
   string qr[];
   int q = XaiCheckQuote(tk.bid, tk.ask, (long)tk.time, (long)g_last_quote_change, (long)TimeTradeServer(), _Point, SpreadMedian(), MarketOpen(), qc, qr);
   if(q != XAI_Q_VALID) { Reject(d, "QUOTE_" + XaiQualityName(q), XaiJoin(qr)); return; }

   int side = (d.direction == "BUY") ? 1 : -1;
   XaiSnapshot s;
   if(!XaiFillSnapshot(s, g_sym, InpMagic, side, d.sl, SpreadMedian(), InpSlipEstimatePrice, InpCommissionLotSide)) { Reject(d, "SNAPSHOT_FAILED", ""); return; }
   XaiRollPeriods(g_rs, s.server_time, s.equity);
   XaiRequest rq; rq.symbol = g_sym; rq.side = side; rq.sl = NormalizeDouble(d.sl, _Digits); rq.tp = NormalizeDouble(d.tp, _Digits);
   XaiRiskResult r;
   XaiPreflight(g_rc, g_rs, s, rq, r);
   if(r.code == "MAX_DRAWDOWN") { XaiTripKill(g_rs, "MAX_DRAWDOWN"); Notify("KILL SWITCH: max drawdown"); }
   if(r.code != "OK") { Reject(d, r.code, r.detail); return; }

   //--- journal the intent BEFORE sending: after a crash it is resolved, never resent
   g_intent_id = d.decision_id; g_intent_status = "SENT";
   PushLimited(g_executed, d.decision_id);
   SaveState();
   string comment = XaiMakeComment(d.decision_id, rq.sl, _Digits);
   if(StringLen(comment) > 31) { g_intent_status = "NOT_SENT"; Reject(d, "DECISION_ID_TOO_LONG", comment); return; }
   ulong ticket = 0;
   uint rc = 0;
   double req_px = 0, lat = 0;
   for(int attempt = 1; attempt <= InpMaxRetries + 1; attempt++)
     {
      SymbolInfoTick(g_sym, tk);
      req_px = (side > 0) ? tk.ask : tk.bid;
      ulong t0 = GetMicrosecondCount();
      if(side > 0) g_trade.Buy(r.lot, g_sym, 0, rq.sl, rq.tp, comment);
      else g_trade.Sell(r.lot, g_sym, 0, rq.sl, rq.tp, comment);
      lat = (GetMicrosecondCount() - t0) / 1000.0;
      rc = g_trade.ResultRetcode();
      bool exists = PositionWithDecision(d.decision_id, ticket);
      string step = XaiNextStep(rc, attempt, InpMaxRetries + 1, exists);
      if(step == "CHECK_POSITIONS") { Sleep(500); step = PositionWithDecision(d.decision_id, ticket) ? "DONE" : "STOP"; }
      if(step == "DONE" || step == "PARTIAL") break;
      g_xs.Record(rc, 0, lat);
      if(step != "RETRY") break;
     }
   if(ticket == 0 && !PositionWithDecision(d.decision_id, ticket))
     {
      g_intent_status = "NOT_FILLED";
      Reject(d, StringFormat("ORDER_FAILED_%u", rc), g_trade.ResultRetcodeDescription());
      return;
     }
   //--- verify the real fill
   PositionSelectByTicket(ticket);
   double fill = PositionGetDouble(POSITION_PRICE_OPEN);
   double vol = PositionGetDouble(POSITION_VOLUME);
   double psl = PositionGetDouble(POSITION_SL), ptp = PositionGetDouble(POSITION_TP);
   double slip = (fill - req_px) * side / _Point;
   g_xs.Record(rc, slip, lat);
   g_intent_status = "FILLED";
   XaiOnTradeOpened(g_rs);
   g_ps.present = true; g_ps.ticket = ticket; g_ps.decision_id = d.decision_id; g_ps.initial_sl = rq.sl; g_ps.sl = psl;
   g_ps.tp = ptp; g_ps.volume = vol; g_ps.partial_done = false; g_ps.be_done = false; g_ps.unknown_risk = false;
   g_pos_profile = (d.setup == InpTrendSetup) ? 1 : (InList(InpIntradaySetups, d.setup) ? 2 : 0);
   double risk = (fill - rq.sl) * side, rr = risk > 0 ? (rq.tp - fill) * side / risk : 0;
   LogCsv("XAI_trades.csv", "utc;server;version;magic;event;decision_id;setup;side;lot;request;fill;sl;tp;slippage_pts;latency_ms;rr;retcode",
          StringFormat("OPEN;%s;%s;%d;%.2f;%.2f;%.2f;%.2f;%.2f;%.1f;%.0f;%.2f;%u", d.decision_id, d.setup, side, vol, req_px, fill, rq.sl, rq.tp, slip, lat, rr, rc));
   WriteResult(d.decision_id, "FILLED", ticket, fill, slip, lat, rr, vol);
   //--- protective stop must exist; R:R must still be acceptable at the real price
   if(psl <= 0)
     {
      if(!g_trade.PositionModify(ticket, rq.sl, rq.tp)) { Notify("STOP NOT ACCEPTED: closing"); g_trade.PositionClose(ticket); }
      else g_ps.sl = rq.sl;
     }
   if(risk <= 0) { Notify("FILL BEYOND STOP: closing"); g_trade.PositionClose(ticket); }
   else if(rr < InpMinRR - 0.1) { Notify(StringFormat("RR AFTER FILL %.2f < %.2f: closing", rr, InpMinRR)); g_trade.PositionClose(ticket); }
   g_last_veto = "";
   SaveState();
  }

//+------------------------------------------------------------------+
//| Position Guardian                                                   |
//+------------------------------------------------------------------+
void Guard()
  {
   if(!g_ps.present || !PositionSelectByTicket(g_ps.ticket)) return;
   MqlTick tk;
   if(!SymbolInfoTick(g_sym, tk)) return;
   XaiGuardPos p;
   p.side = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
   p.entry = PositionGetDouble(POSITION_PRICE_OPEN); p.sl = PositionGetDouble(POSITION_SL); p.tp = PositionGetDouble(POSITION_TP);
   p.volume = PositionGetDouble(POSITION_VOLUME); p.initial_sl = g_ps.unknown_risk ? p.sl : g_ps.initial_sl;
   p.bars_open = iBarShift(g_sym, PERIOD_M15, (datetime)PositionGetInteger(POSITION_TIME));
   p.partial_done = g_ps.partial_done; p.be_done = g_ps.be_done;
   XaiGuardMarket m;
   m.bid = tk.bid; m.ask = tk.ask; m.point = _Point;
   double atr[1];
   m.atr = (CopyBuffer(g_atr, 0, 1, 1, atr) == 1) ? atr[0] : 0;
   m.stops_level_points = (int)SymbolInfoInteger(g_sym, SYMBOL_TRADE_STOPS_LEVEL);
   m.freeze_level_points = (int)SymbolInfoInteger(g_sym, SYMBOL_TRADE_FREEZE_LEVEL);
   m.vol_min = SymbolInfoDouble(g_sym, SYMBOL_VOLUME_MIN); m.vol_step = SymbolInfoDouble(g_sym, SYMBOL_VOLUME_STEP);
   m.swing = 0; m.invalidated = false;
   m.news_phase = (g_news_on && g_news.phase != "PREPARATION") ? g_news.phase : "NONE";    // local calendar, always available
   //--- hints from the Brain, only if fresh (they never widen anything: the Guardian decides)
   string t; XaiJson j;
   if(XaiReadFile(F("guard_hints.json"), true, t) && XaiJsonParse(t, j) == "OK" && (long)TimeGMT() - (long)JN(j, "utc", 0) <= 120)
     {
      m.swing = JN(j, p.side > 0 ? "swing_long" : "swing_short", 0);
      m.invalidated = JN(j, p.side > 0 ? "invalid_long" : "invalid_short", 0) != 0;
      string hp = g_news_on ? JS(j, "news_phase") : "NONE";
      if(XaiPhaseRank(hp) > XaiPhaseRank(m.news_phase)) m.news_phase = hp;            // the stricter phase wins
     }
   if(g_ps.unknown_risk) { XaiGuardConfig keep = g_gc; keep.be_at_r = 1e9; keep.partial_at_r = 1e9; keep.trail_start_r = 1e9; keep.time_stop_bars = 0;
                           XaiAction a0[]; XaiGuardManage(keep, p, m, a0); ApplyActions(a0, g_ps.ticket, p.tp); return; }
   XaiAction a[];
   if(g_pos_profile == 2)
     {
      //--- INTRADAY_3R: as in the research - fixed stop/target, closed after InpIntradayHoldBars M15 bars
      XaiGuardConfig ic; XaiGuardIntradayProfile(g_gc, InpIntradayHoldBars, ic);
      m.swing = 0; m.invalidated = false;
      XaiGuardManage(ic, p, m, a);
     }
   else if(g_pos_profile == 1)
     {
      //--- TREND_H4: stop trails at k x ATR H4; M15 structure hints are not used for this position
      XaiGuardConfig tc; XaiGuardTrendProfile(g_gc, InpTrendTrailAtr, tc);
      double a4[1];
      m.atr = (CopyBuffer(g_atr_h4, 0, 1, 1, a4) == 1) ? a4[0] : 0;
      m.swing = 0; m.invalidated = false;
      p.bars_open = iBarShift(g_sym, PERIOD_H4, (datetime)PositionGetInteger(POSITION_TIME));
      XaiGuardManage(tc, p, m, a);
     }
   else XaiGuardManage(g_gc, p, m, a);
   if(ArraySize(a) > 0) { ApplyActions(a, g_ps.ticket, p.tp); SaveState(); }
  }

//+------------------------------------------------------------------+
//| Dashboard commands                                                  |
//+------------------------------------------------------------------+
void ApplyCommand(const XaiJson &j)
  {
   string a = JS(j, "action");
   if(a == "PAUSE") g_paused = true;
   else if(a == "RESUME") { g_paused = false; g_stopped = false; }
   else if(a == "STOP") g_stopped = true;
   else if(a == "KILL_SWITCH") XaiTripKill(g_rs, "MANUAL");
   else if(a == "REARM") XaiRearm(g_rs, "RIARMA");
   else if(a == "SET_FIXED_LOT") g_ov_fixed_lot = JN(j, "p_lot", 0);
   else if(a == "SET_LOT_MODE") g_ov_lot_mode = (JS(j, "p_mode") == "RISK_PERCENT") ? XAI_RISK_PERCENT : XAI_FIXED_LOT;
   else if(a == "SET_MAX_TRADES_DAY") g_ov_max_trades = (int)JN(j, "p_value", 0);
   else if(a == "DISABLE_STRATEGY") { if(!InList(g_disabled, JS(j, "p_name"))) g_disabled += (g_disabled == "" ? "" : ",") + JS(j, "p_name"); }
   else if(a == "ENABLE_STRATEGY")
     {
      string parts[], out = ""; int n = StringSplit(g_disabled, ',', parts);
      for(int i = 0; i < n; i++) if(parts[i] != JS(j, "p_name") && parts[i] != "") out += (out == "" ? "" : ",") + parts[i];
      g_disabled = out;
     }
   else if(a == "SET_NEWS_FILTER") g_news_on = JN(j, "p_on", 1) != 0;
   else if(a == "TIGHTEN_RISK")
     {
      if(XaiJsonFind(j, "p_daily_loss_pct") >= 0) g_ov_daily = JN(j, "p_daily_loss_pct", 0);
      if(XaiJsonFind(j, "p_weekly_loss_pct") >= 0) g_ov_weekly = JN(j, "p_weekly_loss_pct", 0);
      if(XaiJsonFind(j, "p_max_drawdown_pct") >= 0) g_ov_dd = JN(j, "p_max_drawdown_pct", 0);
      if(XaiJsonFind(j, "p_max_risk_per_trade_pct") >= 0) g_ov_trade = JN(j, "p_max_risk_per_trade_pct", 0);
     }
   BuildConfig();
  }

void ProcessCommands()
  {
   if(InpCommandSecret == "") return;
   string name;
   long h = FileFindFirst(F("cmd_*.json"), name, FILE_COMMON);
   if(h == INVALID_HANDLE) return;
   string files[];
   do { int n = ArraySize(files); ArrayResize(files, n + 1); files[n] = name; } while(FileFindNext(h, name));
   FileFindClose(h);
   for(int i = 0; i < ArraySize(files); i++)
     {
      string wire;
      if(!XaiReadFile(F(files[i]), true, wire)) continue;
      XaiCmdContext c;
      c.now = (long)TimeGMT();
      c.vol_min = SymbolInfoDouble(g_sym, SYMBOL_VOLUME_MIN); c.vol_max = SymbolInfoDouble(g_sym, SYMBOL_VOLUME_MAX);
      c.vol_step = SymbolInfoDouble(g_sym, SYMBOL_VOLUME_STEP); c.max_lot_cap = InpMaxLotCap; c.fixed_lot = g_rc.fixed_lot;
      c.daily_loss_pct = g_rc.daily_loss_pct; c.weekly_loss_pct = g_rc.weekly_loss_pct;
      c.max_drawdown_pct = g_rc.max_drawdown_pct; c.max_risk_per_trade_pct = g_rc.max_risk_per_trade_pct;
      string names[]; int n = StringSplit(InpApprovedStrategies, ',', names);
      ArrayResize(c.strat_names, n); ArrayResize(c.strat_status, n);
      for(int k = 0; k < n; k++) { c.strat_names[k] = names[k]; StringTrimLeft(c.strat_names[k]); StringTrimRight(c.strat_names[k]); c.strat_status[k] = "APPROVED"; }
      XaiJson j;
      string code = XaiCmdValidate(wire, InpCommandSecret, c, g_cmd_seen, j);
      if(code == "OK") { PushLimited(g_cmd_seen, JS(j, "command_id")); ApplyCommand(j); }
      Event("COMMAND " + files[i] + " " + JS(j, "action") + " -> " + code);
      FileDelete(F(files[i]), FILE_COMMON);
     }
   SaveState();
  }

//+------------------------------------------------------------------+
void UpdateStatus()
  {
   if(g_rs.kill_switch) g_status = "KILL_SWITCH";
   else if(g_protect_only) g_status = "PROTECT_ONLY";
   else if(g_stopped) g_status = "STOPPED";
   else if(g_paused) g_status = "PAUSED";
   else if(g_ps.present) g_status = "IN_TRADE";
   else if(g_xs.Anomaly() != "") g_status = "DEGRADED";
   else g_status = "OBSERVING";
   if(!InpShowPanel) return;
   Comment(StringFormat("AI TRADING STATION XAUUSD - Executor %s\nStato: %s   Conto: %s\nLotto: %s %.2f (tetto %.2f)   Trade oggi: %d/%d\n"
                        "Limiti: giorno %.2f%%  settimana %.2f%%  DD %.2f%%   Perdite di fila: %d\nUltimo veto: %s\nKill switch: %s",
                        XAI_VERSION, g_status, AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_REAL ? "REALE" : "DEMO",
                        g_rc.lot_mode == XAI_FIXED_LOT ? "FISSO" : "RISCHIO%", g_rc.fixed_lot, g_rc.max_lot_cap, g_rs.trades_today,
                        g_rc.max_trades_per_day, g_rc.daily_loss_pct, g_rc.weekly_loss_pct, g_rc.max_drawdown_pct, g_rs.consec_losses,
                        g_last_veto == "" ? "-" : g_last_veto, g_rs.kill_switch ? "ATTIVO (" + g_rs.kill_reason + ")" : "no"));
  }

int OnInit()
  {
   g_sym = _Symbol;
   if(!XaiIsTradableSymbol(g_sym, InpSymbolAlias))
     { Alert("XAI Executor: questo EA opera SOLO su XAUUSD. Simbolo del grafico: ", g_sym); return INIT_PARAMETERS_INCORRECT; }
   if(InpFixedLot > InpMaxLotCap + 1e-9) { Alert("XAI Executor: FixedLot supera MaxLotCap"); return INIT_PARAMETERS_INCORRECT; }
   XaiRiskStateReset(g_rs);
   g_ps.present = false; g_ps.ticket = 0; g_ps.decision_id = ""; g_ps.unknown_risk = false;
   g_ps.partial_done = false; g_ps.be_done = false; g_ps.initial_sl = 0; g_ps.sl = 0; g_ps.tp = 0; g_ps.volume = 0;
   FolderCreate("XAI", FILE_COMMON);
   bool loaded = LoadState();
   BuildConfig();
   g_trade.SetExpertMagicNumber(InpMagic);
   g_trade.SetDeviationInPoints(InpDeviationPoints);
   g_trade.SetTypeFillingBySymbol(g_sym);
   g_trade.SetAsyncMode(false);
   g_atr = iATR(g_sym, PERIOD_M15, 14);
   g_atr_h4 = iATR(g_sym, PERIOD_H4, 14);
   Event(StringFormat("START %s state=%s account=%s", XAI_VERSION, loaded ? "loaded" : "new",
                      AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_REAL ? "REAL" : "DEMO"));
   if(AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
      Event("NETTING account: manual trades on XAUUSD merge with the system position (detected as external volume)");
   XaiRollPeriods(g_rs, (long)TimeTradeServer(), AccountInfoDouble(ACCOUNT_EQUITY));
   ResolveIntent();
   Reconcile();
   EventSetTimer(1);
   UpdateStatus();
   return INIT_SUCCEEDED;
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   SaveState();
   if(g_atr != INVALID_HANDLE) IndicatorRelease(g_atr);
   if(g_atr_h4 != INVALID_HANDLE) IndicatorRelease(g_atr_h4);
   Comment("");
  }

void OnTick()
  {
   SampleQuote();
   Guard();
  }

void OnTimer()
  {
   XaiRollPeriods(g_rs, (long)TimeTradeServer(), AccountInfoDouble(ACCOUNT_EQUITY));
   if(InpMaxDrawdownPct > 0 && !g_rs.kill_switch && AccountInfoDouble(ACCOUNT_EQUITY) <= g_rs.peak_equity * (1 - g_rc.max_drawdown_pct / 100))
     { XaiTripKill(g_rs, "MAX_DRAWDOWN"); Notify("KILL SWITCH: max drawdown"); }
   ProcessCommands();
   if(TimeTradeServer() - g_news.refreshed >= 60)
     {
      static bool first = true;
      bool was = g_news.available;
      XaiNewsRefresh(g_news, InpNewsCurrencies, 60, InpNewsBeforeMin, InpNewsAfterMin, InpNewsStabilMin, true);
      if(first || was != g_news.available) Event(g_news.available ? "NEWS calendar available" : "NEWS calendar UNAVAILABLE");
      first = false;
     }
   if((long)TimeGMT() - g_last_reconcile >= 10) Reconcile();
   Guard();
   if(!g_ps.present) HandleDecision();
   UpdateStatus();
   SaveState();
  }

//--- closed trades update the Risk Manager; deposits/withdrawals move the references
void OnTradeTransaction(const MqlTradeTransaction &tr, const MqlTradeRequest &rq, const MqlTradeResult &rs)
  {
   if(tr.type != TRADE_TRANSACTION_DEAL_ADD || !HistoryDealSelect(tr.deal)) return;
   long type = HistoryDealGetInteger(tr.deal, DEAL_TYPE);
   if(type == DEAL_TYPE_BALANCE) { XaiOnBalanceOperation(g_rs, HistoryDealGetDouble(tr.deal, DEAL_PROFIT)); SaveState(); return; }
   if(HistoryDealGetInteger(tr.deal, DEAL_MAGIC) != InpMagic || HistoryDealGetString(tr.deal, DEAL_SYMBOL) != g_sym) return;
   if(HistoryDealGetInteger(tr.deal, DEAL_ENTRY) != DEAL_ENTRY_OUT && HistoryDealGetInteger(tr.deal, DEAL_ENTRY) != DEAL_ENTRY_OUT_BY) return;
   double net = HistoryDealGetDouble(tr.deal, DEAL_PROFIT) + HistoryDealGetDouble(tr.deal, DEAL_SWAP) + HistoryDealGetDouble(tr.deal, DEAL_COMMISSION);
   ulong pos_id = HistoryDealGetInteger(tr.deal, DEAL_POSITION_ID);
   bool still_open = PositionSelectByTicket(pos_id);
   LogCsv("XAI_trades.csv", "utc;server;version;magic;event;decision_id;setup;side;lot;request;fill;sl;tp;slippage_pts;latency_ms;rr;retcode",
          StringFormat("%s;%s;;;%.2f;;%.2f;;;;;%.2f;", still_open ? "PARTIAL_CLOSE" : "CLOSE", g_ps.decision_id,
                       HistoryDealGetDouble(tr.deal, DEAL_VOLUME), HistoryDealGetDouble(tr.deal, DEAL_PRICE), net));
   if(!still_open)
     {
      XaiOnTradeClosed(g_rs, net, (long)TimeTradeServer(), g_rc);
      if(g_rs.paused_until > (long)TimeTradeServer()) Notify("Pausa dopo perdite consecutive fino al giorno dopo");
      g_ps.present = false;
      Event(StringFormat("CLOSED %s net %.2f", g_ps.decision_id, net));
     }
   SaveState();
  }
//+------------------------------------------------------------------+
