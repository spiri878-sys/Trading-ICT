//+------------------------------------------------------------------+
//| XAI_SelfTest.mq5 - runs in MT5 the SAME test vectors used by the  |
//| Python reference (pytest). A module is declared working only when |
//| both pass.                                                         |
//|                                                                    |
//| Setup: copy the repository folder tests/xai_vectors/ to            |
//|   <Data folder>/MQL5/Files/XAI/tests/                              |
//| (so that MQL5/Files/XAI/tests/risk_cases.csv exists), then drag    |
//| this script on any chart. Result: Experts log + file               |
//|   MQL5/Files/XAI/tests/selftest_result.txt                         |
//+------------------------------------------------------------------+
#property script_show_inputs
#property version "3.0"

#include <XAI\Common.mqh>
#include <XAI\RiskManager.mqh>
#include <XAI\DataQuality.mqh>
#include <XAI\PositionGuardian.mqh>
#include <XAI\Reconciler.mqh>
#include <XAI\ExecStats.mqh>
#include <XAI\Commands.mqh>
#include <XAI\NewsGate.mqh>

input string InpDir = "XAI\\tests\\"; // Cartella dei vettori (dentro MQL5/Files)

int    g_pass = 0, g_fail = 0;
string g_report = "";

void Check(const string name, const bool ok, const string detail = "")
  {
   if(ok) g_pass++; else g_fail++;
   string line = StringFormat("%s  %s  %s", ok ? "PASS" : "FAIL", name, detail);
   g_report += line + "\r\n";
   if(!ok) Print(line);
  }

//--- CSV with header, ';' separated
struct CsvTable
  {
   string            head[];
   string            cells[];   // row-major
   int               cols;
   int               rows;
  };

bool CsvLoad(const string file, CsvTable &t)
  {
   int h = FileOpen(file, FILE_READ | FILE_CSV | FILE_ANSI | FILE_SHARE_READ, ';');
   if(h == INVALID_HANDLE) { PrintFormat("cannot open %s (err %d)", file, GetLastError()); return false; }
   ArrayResize(t.head, 0); ArrayResize(t.cells, 0); t.cols = 0; t.rows = 0;
   while(!FileIsEnding(h))
     {
      string s = FileReadString(h);
      int n = ArraySize(t.head);
      ArrayResize(t.head, n + 1); t.head[n] = s;
      if(FileIsLineEnding(h)) break;
     }
   t.cols = ArraySize(t.head);
   while(!FileIsEnding(h))
     {
      string row[];
      ArrayResize(row, 0);
      while(true)
        {
         string s = FileReadString(h);
         int n = ArraySize(row);
         ArrayResize(row, n + 1); row[n] = s;
         if(FileIsLineEnding(h) || FileIsEnding(h)) break;
        }
      if(ArraySize(row) != t.cols) continue;
      int base = ArraySize(t.cells);
      ArrayResize(t.cells, base + t.cols);
      for(int k = 0; k < t.cols; k++) t.cells[base + k] = row[k];
      t.rows++;
     }
   FileClose(h);
   return t.rows > 0;
  }

string Cell(const CsvTable &t, const int r, const string col)
  {
   for(int k = 0; k < t.cols; k++)
      if(t.head[k] == col) return t.cells[r * t.cols + k];
   PrintFormat("missing column %s", col);
   return "";
  }
double CD(const CsvTable &t, const int r, const string col) { return StringToDouble(Cell(t, r, col)); }
long   CL(const CsvTable &t, const int r, const string col) { return (long)MathRound(StringToDouble(Cell(t, r, col))); }
bool   CB(const CsvTable &t, const int r, const string col) { return Cell(t, r, col) == "1"; }

//+------------------------------------------------------------------+
void TestHashVector()
  {
   string text;
   if(!XaiReadFile(InpDir + "hash_vector.txt", false, text)) { Check("hash_vector_file", false, "missing"); return; }
   string lines[];
   int n = StringSplit(text, '\n', lines);
   if(n < 2) { Check("hash_vector_file", false, "bad format"); return; }
   string canon = lines[0], expect = lines[1];
   StringTrimRight(canon); StringTrimRight(expect);
   Check("sha256_of_canonical", XaiSha256(canon) == expect, XaiSha256(canon));
   string g;
   XaiDecision d;
   if(XaiReadFile(InpDir + "decisions\\good.json", false, g))
     {
      string code = XaiDecisionParse(g, d);
      Check("parse_good_json", code == "OK", code);
      Check("canonical_rebuilt_identical", XaiCanonical(d) == canon, XaiCanonical(d));
     }
   else Check("parse_good_json", false, "missing decisions/good.json");
  }

void TestDecisionCases()
  {
   CsvTable t;
   if(!CsvLoad(InpDir + "decision_cases.csv", t)) { Check("decision_cases.csv", false, "cannot load"); return; }
   for(int r = 0; r < t.rows; r++)
     {
      XaiDecisionCtx c;
      c.now_utc = CL(t, r, "now_utc");
      c.symbol = Cell(t, r, "symbol");
      c.market_price = CD(t, r, "market_price");
      c.max_entry_dist = CD(t, r, "max_entry_dist");
      c.max_ttl_sec = CL(t, r, "max_ttl");
      string seen[];
      string ids = Cell(t, r, "seen_ids");
      if(StringLen(ids) > 0) StringSplit(ids, ',', seen);
      XaiDecision d;
      string code = XaiReadDecision(InpDir + "decisions\\" + Cell(t, r, "file"), false, c, seen, d);
      string exp = Cell(t, r, "expected");
      Check("decision:" + Cell(t, r, "name"), code == exp, "got " + code + " expected " + exp);
     }
  }

void TestRiskCases()
  {
   CsvTable t;
   if(!CsvLoad(InpDir + "risk_cases.csv", t)) { Check("risk_cases.csv", false, "cannot load"); return; }
   for(int r = 0; r < t.rows; r++)
     {
      XaiRiskConfig c;
      c.lot_mode = (Cell(t, r, "lot_mode") == "RISK_PERCENT") ? XAI_RISK_PERCENT : XAI_FIXED_LOT;
      c.fixed_lot = CD(t, r, "fixed_lot"); c.risk_percent = CD(t, r, "risk_percent");
      c.max_lot_cap = CD(t, r, "max_lot_cap"); c.max_risk_per_trade_pct = CD(t, r, "max_risk_per_trade_pct");
      c.daily_loss_pct = CD(t, r, "daily_loss_pct"); c.weekly_loss_pct = CD(t, r, "weekly_loss_pct");
      c.max_drawdown_pct = CD(t, r, "max_drawdown_pct"); c.max_consec_losses = (int)CL(t, r, "max_consec_losses");
      c.max_trades_per_day = (int)CL(t, r, "max_trades_per_day"); c.block_foreign_positions = CB(t, r, "block_foreign_positions");
      c.min_rr = CD(t, r, "min_rr"); c.max_spread_points = CD(t, r, "max_spread_points");
      c.spread_dyn_mult = CD(t, r, "spread_dyn_mult"); c.max_tick_age_sec = (int)CL(t, r, "max_tick_age_sec");
      c.cooldown_after_win_min = (int)CL(t, r, "cooldown_after_win_min");
      c.cooldown_after_loss_min = (int)CL(t, r, "cooldown_after_loss_min");
      c.min_margin_level_pct = CD(t, r, "min_margin_level_pct"); c.allow_real_account = CB(t, r, "allow_real_account");
      c.symbol_alias = Cell(t, r, "symbol_alias");
      XaiRiskState st;
      XaiRiskStateReset(st);
      st.day_key = CL(t, r, "day_key"); st.week_key = CL(t, r, "week_key");
      st.day_start_equity = CD(t, r, "day_start_equity"); st.week_start_equity = CD(t, r, "week_start_equity");
      st.peak_equity = CD(t, r, "peak_equity"); st.consec_losses = (int)CL(t, r, "consec_losses");
      st.trades_today = (int)CL(t, r, "trades_today"); st.paused_until = CL(t, r, "paused_until");
      st.last_close_time = CL(t, r, "last_close_time"); st.last_close_loss = CB(t, r, "last_close_loss");
      st.kill_switch = CB(t, r, "kill_switch");
      XaiSnapshot s;
      s.server_time = CL(t, r, "server_time"); s.tick_time = CL(t, r, "tick_time");
      s.is_real_account = CB(t, r, "is_real_account"); s.trade_allowed = CB(t, r, "trade_allowed");
      s.equity = CD(t, r, "equity"); s.balance = CD(t, r, "balance"); s.margin_used = CD(t, r, "margin_used");
      s.free_margin = CD(t, r, "free_margin"); s.bid = CD(t, r, "bid"); s.ask = CD(t, r, "ask");
      s.point = CD(t, r, "point"); s.spread_median_points = CD(t, r, "spread_median_points");
      s.stops_level_points = (int)CL(t, r, "stops_level_points"); s.vol_min = CD(t, r, "vol_min");
      s.vol_max = CD(t, r, "vol_max"); s.vol_step = CD(t, r, "vol_step"); s.loss_per_lot = CD(t, r, "loss_per_lot");
      s.margin_per_lot = CD(t, r, "margin_per_lot"); s.system_positions = (int)CL(t, r, "system_positions");
      s.foreign_positions = (int)CL(t, r, "foreign_positions");
      XaiRequest q;
      q.symbol = Cell(t, r, "symbol"); q.side = (int)CL(t, r, "side"); q.sl = CD(t, r, "sl"); q.tp = CD(t, r, "tp");
      XaiRiskResult res;
      XaiPreflight(c, st, s, q, res);
      string exp = Cell(t, r, "expected");
      bool ok = (res.code == exp);
      if(ok && exp == "OK") ok = MathAbs(res.lot - CD(t, r, "exp_lot")) < 1e-9;
      if(ok && c.lot_mode == XAI_FIXED_LOT) ok = (res.lot == 0 || MathAbs(res.lot - c.fixed_lot) < 1e-12);
      Check("risk:" + Cell(t, r, "name"), ok, StringFormat("got %s lot %.2f expected %s %s", res.code, res.lot, exp, res.detail));
     }
  }

//--- the same scenario tests as tests/test_xai_risk.py
void TestRiskState()
  {
   XaiRiskConfig c; XaiRiskDefaults(c);
   XaiRiskState st; XaiRiskStateReset(st);
   MqlDateTime m; m.year = 2026; m.mon = 12; m.day = 2; m.hour = 23; m.min = 59; m.sec = 0;
   long t_wed = (long)StructToTime(m);
   XaiRollPeriods(st, t_wed, 9900); st.trades_today = 5;
   XaiRollPeriods(st, t_wed + 30, 9800);
   Check("state:same_day_no_reset", st.day_start_equity == 9900 && st.trades_today == 5);
   XaiRollPeriods(st, t_wed + 60, 9800);
   Check("state:server_midnight_reset", st.day_start_equity == 9800 && st.trades_today == 0 && st.week_start_equity == 9900);
   m.day = 7; m.hour = 0; m.min = 0;
   long t_mon = (long)StructToTime(m);
   XaiRollPeriods(st, t_mon, 9700);
   Check("state:monday_week_reset", st.week_start_equity == 9700 && XaiWeekKey(t_mon) == t_mon / XAI_DAY);

   XaiRiskState d; XaiRiskStateReset(d);
   XaiRollPeriods(d, 1796205600, 10000);
   XaiOnBalanceOperation(d, 5000);
   Check("state:deposit_not_profit", d.day_start_equity == 15000 && d.peak_equity == 15000);

   XaiRiskState l; XaiRiskStateReset(l);
   long t = 1796205600;
   for(int i = 0; i < 3; i++) XaiOnTradeClosed(l, -10, t, c);
   Check("state:three_losses_pause", l.paused_until == (t / XAI_DAY + 1) * XAI_DAY && l.consec_losses == 0);
   XaiRiskState w; XaiRiskStateReset(w);
   XaiOnTradeClosed(w, -10, 1, c); XaiOnTradeClosed(w, -10, 2, c); XaiOnTradeClosed(w, 5, 3, c); XaiOnTradeClosed(w, -10, 4, c);
   Check("state:win_resets_streak", w.consec_losses == 1 && w.paused_until == 0);

   XaiRiskState k; XaiRiskStateReset(k);
   XaiTripKill(k, "MAX_DRAWDOWN");
   Check("state:kill_needs_word", !XaiRearm(k, "ok") && k.kill_switch);
   Check("state:kill_rearm", XaiRearm(k, "RIARMA") && !k.kill_switch);
  }

void TestQualityCases()
  {
   CsvTable t;
   if(!CsvLoad(InpDir + "quality_cases.csv", t)) { Check("quality_cases.csv", false, "cannot load"); return; }
   XaiQualityConfig c;
   XaiQualityDefaults(c);
   for(int r = 0; r < t.rows; r++)
     {
      string items[];
      int n = StringSplit(Cell(t, r, "bars"), '|', items);
      MqlRates b[];
      ArrayResize(b, n);
      for(int i = 0; i < n; i++)
        {
         string f[];
         StringSplit(items[i], ':', f);
         b[i].time = (datetime)StringToInteger(f[0]);
         b[i].open = StringToDouble(f[1]); b[i].high = StringToDouble(f[2]);
         b[i].low = StringToDouble(f[3]); b[i].close = StringToDouble(f[4]);
        }
      string rs[];
      int st = XaiCheckBars(b, (int)CL(t, r, "tf_sec"), CL(t, r, "now"), CB(t, r, "market_open"), c, rs);
      string got = XaiQualityName(st) + "/" + XaiJoin(rs);
      string exp = Cell(t, r, "expected") + "/" + Cell(t, r, "reasons");
      Check("quality:" + Cell(t, r, "name"), got == exp, "got " + got + " expected " + exp);
     }
   XaiQualityConfig q; XaiQualityDefaults(q);
   string rq[];
   Check("quote:valid", XaiCheckQuote(2650.0, 2650.2, 100, 95, 101, 0.01, 20, true, q, rq) == XAI_Q_VALID);
   Check("quote:crossed", XaiCheckQuote(2650.0, 2649.9, 100, 95, 101, 0.01, 20, true, q, rq) == XAI_Q_INVALID && XaiJoin(rq) == "CROSSED_QUOTE");
   Check("quote:stale", XaiCheckQuote(2650.0, 2650.2, 80, 80, 101, 0.01, 20, true, q, rq) == XAI_Q_STALE && XaiJoin(rq) == "STALE_TICK");
   Check("quote:frozen", XaiCheckQuote(2650.0, 2650.2, 100, -50, 101, 0.01, 20, true, q, rq) == XAI_Q_STALE && XaiJoin(rq) == "FROZEN_QUOTE");
   Check("quote:spread", XaiCheckQuote(2650.0, 2651.0, 100, 95, 101, 0.01, 20, true, q, rq) == XAI_Q_DEGRADED && XaiJoin(rq) == "SPREAD_ANOMALY");
   Check("quote:market_closed", XaiCheckQuote(2650.0, 2650.2, 0, 0, 10000, 0.01, 20, false, q, rq) == XAI_Q_VALID);
  }

void TestGuardianCases()
  {
   CsvTable t;
   if(!CsvLoad(InpDir + "guardian_cases.csv", t)) { Check("guardian_cases.csv", false, "cannot load"); return; }
   for(int r = 0; r < t.rows; r++)
     {
      XaiGuardConfig c; XaiGuardDefaults(c); c.news_policy = Cell(t, r, "news_policy");
      if(Cell(t, r, "profile") == "TREND_H4") { XaiGuardConfig b = c; XaiGuardTrendProfile(b, 3.0, c); }
      if(Cell(t, r, "profile") == "INTRADAY_3R") { XaiGuardConfig b = c; XaiGuardIntradayProfile(b, 48, c); }
      XaiGuardPos p;
      p.side = (int)CL(t, r, "side"); p.entry = CD(t, r, "entry"); p.sl = CD(t, r, "sl"); p.tp = CD(t, r, "tp");
      p.volume = CD(t, r, "volume"); p.initial_sl = CD(t, r, "initial_sl"); p.bars_open = (int)CL(t, r, "bars_open");
      p.partial_done = CB(t, r, "partial_done"); p.be_done = CB(t, r, "be_done");
      XaiGuardMarket m;
      m.bid = CD(t, r, "bid"); m.ask = CD(t, r, "ask"); m.point = CD(t, r, "point"); m.atr = CD(t, r, "atr");
      m.stops_level_points = (int)CL(t, r, "stops_level_points"); m.freeze_level_points = (int)CL(t, r, "freeze_level_points");
      m.vol_min = CD(t, r, "vol_min"); m.vol_step = CD(t, r, "vol_step"); m.swing = CD(t, r, "swing");
      m.invalidated = CB(t, r, "invalidated"); m.news_phase = Cell(t, r, "news_phase");
      XaiAction a[];
      XaiGuardManage(c, p, m, a);
      string got = XaiActionsText(a), exp = Cell(t, r, "expected");
      Check("guardian:" + Cell(t, r, "name"), got == exp, "got '" + got + "' expected '" + exp + "'");
     }
  }

void TestReconcileCases()
  {
   CsvTable t;
   if(!CsvLoad(InpDir + "reconcile_cases.csv", t)) { Check("reconcile_cases.csv", false, "cannot load"); return; }
   for(int r = 0; r < t.rows; r++)
     {
      XaiBrokerPos b;
      b.present = CB(t, r, "b_present"); b.ticket = 1; b.side = (int)CL(t, r, "b_side"); b.volume = CD(t, r, "b_volume");
      b.entry = CD(t, r, "b_entry"); b.sl = CD(t, r, "b_sl"); b.tp = CD(t, r, "b_tp"); b.comment = Cell(t, r, "b_comment");
      XaiPosState s;
      s.present = CB(t, r, "s_present"); s.ticket = 1; s.decision_id = "D1A2B3"; s.initial_sl = CD(t, r, "s_initial_sl");
      s.sl = CD(t, r, "s_sl"); s.tp = CD(t, r, "s_tp"); s.volume = CD(t, r, "s_volume");
      s.partial_done = false; s.be_done = false; s.unknown_risk = false;
      XaiAction a[]; XaiPosState nw; string ev;
      bool protect = XaiReconcileOne(b, s, Cell(t, r, "policy"), a, nw, ev);
      string got = XaiActionsText(a) + "|" + (protect ? "1" : "0") + "|" + ev, exp = Cell(t, r, "expected");
      Check("reconcile:" + Cell(t, r, "name"), got == exp, "got '" + got + "' expected '" + exp + "'");
     }
  }

void TestCommandCases()
  {
   CsvTable t;
   if(!CsvLoad(InpDir + "command_cases.csv", t)) { Check("command_cases.csv", false, "cannot load"); return; }
   XaiCmdContext c;
   c.now = 1796205600; c.vol_min = 0.01; c.vol_max = 100; c.vol_step = 0.01; c.max_lot_cap = 0.10; c.fixed_lot = 0.02;
   c.daily_loss_pct = 1.0; c.weekly_loss_pct = 3.0; c.max_drawdown_pct = 5.0; c.max_risk_per_trade_pct = 0.5;
   ArrayResize(c.strat_names, 2); ArrayResize(c.strat_status, 2);
   c.strat_names[0] = "BREAKOUT"; c.strat_status[0] = "APPROVED"; c.strat_names[1] = "FVG"; c.strat_status[1] = "SHADOW";
   for(int r = 0; r < t.rows; r++)
     {
      string wire;
      if(!XaiReadFile(InpDir + "commands\\" + Cell(t, r, "file"), false, wire)) { Check("command:" + Cell(t, r, "name"), false, "missing file"); continue; }
      string seen[];
      if(Cell(t, r, "seen_ids") != "") StringSplit(Cell(t, r, "seen_ids"), ',', seen);
      XaiJson j;
      string got = XaiCmdValidate(wire, "local-user-secret", c, seen, j), exp = Cell(t, r, "expected");
      Check("command:" + Cell(t, r, "name"), got == exp, "got " + got + " expected " + exp);
     }
   // RFC 4231 test case 2 for HMAC-SHA256
   Check("hmac:rfc4231_case2", XaiHmacSha256("Jefe", "what do ya want for nothing?") ==
         "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843");
   Check("exec:retry_policy", XaiNextStep(10004, 1, 3, false) == "RETRY" && XaiNextStep(10012, 1, 3, false) == "CHECK_POSITIONS" &&
         XaiNextStep(10012, 1, 3, true) == "DONE" && XaiNextStep(10006, 1, 3, false) == "STOP" && XaiNextStep(10004, 3, 3, false) == "STOP");
  }

void TestNewsPhaseCases()
  {
   CsvTable t;
   if(!CsvLoad(InpDir + "news_phase_cases.csv", t)) { Check("news_phase_cases.csv", false, "cannot load"); return; }
   for(int r = 0; r < t.rows; r++)
     {
      // MT5 twin covers the gate phases only (READABLE/FOLLOW_THROUGH are Python context phases -> NONE here)
      string got = XaiNewsPhaseAt((datetime)CL(t, r, "now"), (datetime)CL(t, r, "event"), 60, 15, 5, 15);
      Check("news:" + Cell(t, r, "name"), got == Cell(t, r, "expected"), "got " + got);
     }
  }

void TestAtomicWrite()
  {
   string f = InpDir + "atomic_test.json";
   bool w = XaiWriteAtomic(f, false, "{\"a\":1}");
   string back;
   bool r = XaiReadFile(f, false, back);
   Check("atomic:write_read", w && r && back == "{\"a\":1}", back);
   Check("atomic:no_tmp_left", !FileIsExist(f + ".tmp"));
   FileDelete(f);
  }

void OnStart()
  {
   TestHashVector();
   TestDecisionCases();
   TestRiskCases();
   TestRiskState();
   TestQualityCases();
   TestGuardianCases();
   TestReconcileCases();
   TestCommandCases();
   TestNewsPhaseCases();
   TestAtomicWrite();
   string summary = StringFormat("XAI_SelfTest %s: %d PASS, %d FAIL", XAI_VERSION, g_pass, g_fail);
   Print(summary);
   g_report = summary + "\r\n" + g_report;
   XaiWriteAtomic(InpDir + "selftest_result.txt", false, g_report);
   if(g_fail > 0) Alert(summary);
  }
//+------------------------------------------------------------------+
