//+------------------------------------------------------------------+
//| XAI V3 - Risk Manager and Executor preflight (module M2).          |
//| Twin of python/xai/risk.py, tested on tests/xai_vectors/           |
//| risk_cases.csv by Scripts/XAI_SelfTest.mq5.                        |
//|                                                                    |
//| - FIXED_LOT (default): the user's lot is NEVER changed; invalid,   |
//|   above cap, too risky or not covered by margin -> REJECTED.       |
//| - one system position at a time; no martingale/grid/averaging.     |
//| - day/week reset at 00:00 SERVER time (week: Monday 00:00 server). |
//| - max drawdown from equity peak trips the kill switch; manual      |
//|   re-arm only (confirmation word "RIARMA").                        |
//+------------------------------------------------------------------+
#ifndef XAI_RISKMANAGER_MQH
#define XAI_RISKMANAGER_MQH

#define XAI_DAY 86400
#define XAI_EPS 1e-9

enum ENUM_XAI_LOT_MODE
  {
   XAI_FIXED_LOT    = 0, // FIXED_LOT: lotto scelto dall'utente (predefinito)
   XAI_RISK_PERCENT = 1  // RISK_PERCENT: lotto dal rischio % (solo se scelto)
  };

struct XaiRiskConfig
  {
   ENUM_XAI_LOT_MODE lot_mode;
   double            fixed_lot;
   double            risk_percent;
   double            max_lot_cap;
   double            max_risk_per_trade_pct;
   double            daily_loss_pct;
   double            weekly_loss_pct;
   double            max_drawdown_pct;
   int               max_consec_losses;
   int               max_trades_per_day;
   bool              block_foreign_positions;
   double            min_rr;
   double            max_spread_points;
   double            spread_dyn_mult;
   int               max_tick_age_sec;
   int               cooldown_after_win_min;
   int               cooldown_after_loss_min;
   double            min_margin_level_pct;
   bool              allow_real_account;
   string            symbol_alias;   // broker name of gold if not XAUUSD+suffix (e.g. "GOLD")
  };

struct XaiRiskState
  {
   long              day_key;
   long              week_key;
   double            day_start_equity;
   double            week_start_equity;
   double            peak_equity;
   int               consec_losses;
   int               trades_today;
   long              paused_until;
   long              last_close_time;
   bool              last_close_loss;
   bool              kill_switch;
   string            kill_reason;
  };

struct XaiSnapshot
  {
   long              server_time;
   long              tick_time;
   bool              is_real_account;
   bool              trade_allowed;
   double            equity;
   double            balance;
   double            margin_used;
   double            free_margin;
   double            bid;
   double            ask;
   double            point;
   double            spread_median_points;
   int               stops_level_points;
   double            vol_min;
   double            vol_max;
   double            vol_step;
   double            loss_per_lot;
   double            margin_per_lot;
   int               system_positions;
   int               foreign_positions;
  };

struct XaiRequest
  {
   string            symbol; // the ONLY tradable instrument is XAUUSD (broker suffix allowed)
   int               side;   // +1 BUY, -1 SELL
   double            sl;
   double            tp;
  };

struct XaiRiskResult
  {
   string            code;
   string            detail;
   double            lot;
   double            risk_money;
   double            risk_pct;
   double            rr;
   double            margin;
  };

void XaiRiskDefaults(XaiRiskConfig &c)
  {
   c.lot_mode = XAI_FIXED_LOT; c.fixed_lot = 0.01; c.risk_percent = 0.25; c.max_lot_cap = 0.10;
   c.max_risk_per_trade_pct = 0.5; c.daily_loss_pct = 1.0; c.weekly_loss_pct = 3.0; c.max_drawdown_pct = 5.0;
   c.max_consec_losses = 3; c.max_trades_per_day = 5; c.block_foreign_positions = true; c.min_rr = 1.5;
   c.max_spread_points = 50; c.spread_dyn_mult = 3.0; c.max_tick_age_sec = 10; c.cooldown_after_win_min = 0;
   c.cooldown_after_loss_min = 15; c.min_margin_level_pct = 300; c.allow_real_account = false; c.symbol_alias = "";
  }

void XaiRiskStateReset(XaiRiskState &s)
  {
   s.day_key = -1; s.week_key = -1; s.day_start_equity = 0; s.week_start_equity = 0; s.peak_equity = 0;
   s.consec_losses = 0; s.trades_today = 0; s.paused_until = 0; s.last_close_time = 0; s.last_close_loss = false;
   s.kill_switch = false; s.kill_reason = "";
  }

long   XaiWeekKey(const long t) { long d = t / XAI_DAY; return d - (d + 3) % 7; }
bool   XaiIsStep(const double x, const double step) { double k = x / step; return MathAbs(k - MathRound(k)) < 1e-6; }
double XaiFloorStep(const double x, const double step) { return NormalizeDouble(MathFloor(x / step + 1e-9) * step, 8); }

void XaiRollPeriods(XaiRiskState &s, const long server_time, const double equity)
  {
   long d = server_time / XAI_DAY;
   if(s.day_key != d) { s.day_key = d; s.day_start_equity = equity; s.trades_today = 0; }
   long w = XaiWeekKey(server_time);
   if(s.week_key != w) { s.week_key = w; s.week_start_equity = equity; }
   if(equity > s.peak_equity) s.peak_equity = equity;
  }

void XaiOnBalanceOperation(XaiRiskState &s, const double amount)
  {
   s.day_start_equity += amount;
   s.week_start_equity += amount;
   s.peak_equity = MathMax(0.0, s.peak_equity + amount);
  }

void XaiOnTradeOpened(XaiRiskState &s) { s.trades_today++; }

void XaiOnTradeClosed(XaiRiskState &s, const double net, const long server_time, const XaiRiskConfig &c)
  {
   s.last_close_time = server_time;
   s.last_close_loss = (net < 0);
   if(net < 0)
     {
      s.consec_losses++;
      if(c.max_consec_losses > 0 && s.consec_losses >= c.max_consec_losses)
        {
         s.paused_until = (server_time / XAI_DAY + 1) * XAI_DAY;
         s.consec_losses = 0;
        }
     }
   else if(net > 0)
      s.consec_losses = 0;
  }

void XaiTripKill(XaiRiskState &s, const string reason) { s.kill_switch = true; s.kill_reason = reason; }

bool XaiRearm(XaiRiskState &s, const string confirm)
  {
   if(confirm != "RIARMA") return false;
   s.kill_switch = false; s.kill_reason = "";
   return true;
  }

void XaiRes(XaiRiskResult &r, const string code, const string detail = "")
  {
   r.code = code; r.detail = detail;
  }

//--- only gold vs USD is tradable: XAUUSD, XAUUSDm, XAUUSD.r, #XAUUSD ... (or the configured alias)
bool XaiIsTradableSymbol(const string sym, const string alias)
  {
   if(alias != "" && sym == alias) return true;
   string u = sym;
   StringToUpper(u);
   string core = "";
   for(int i = 0; i < StringLen(u); i++)
     {
      ushort ch = StringGetCharacter(u, i);
      if((ch >= 'A' && ch <= 'Z') || (ch >= '0' && ch <= '9')) core += ShortToString(ch);
     }
   return StringFind(core, "XAUUSD") == 0 && StringLen(core) - 6 <= 3;
  }

//--- returns the FIRST failing check (order is part of the specification) or OK with the lot
void XaiPreflight(const XaiRiskConfig &c, const XaiRiskState &st, const XaiSnapshot &s, const XaiRequest &q, XaiRiskResult &r)
  {
   r.code = ""; r.detail = ""; r.lot = 0; r.risk_money = 0; r.risk_pct = 0; r.rr = 0; r.margin = 0;
   if(!XaiIsTradableSymbol(q.symbol, c.symbol_alias)) { XaiRes(r, "SYMBOL_NOT_ALLOWED", q.symbol + ": only XAUUSD can be traded"); return; }
   if(st.kill_switch) { XaiRes(r, "KILL_SWITCH", st.kill_reason); return; }
   if(s.is_real_account && !c.allow_real_account) { XaiRes(r, "REAL_ACCOUNT_NOT_ALLOWED"); return; }
   if(!s.trade_allowed) { XaiRes(r, "TRADING_DISABLED"); return; }
   if(s.server_time - s.tick_time > c.max_tick_age_sec)
     { XaiRes(r, "STALE_TICK", StringFormat("tick age %I64ds", s.server_time - s.tick_time)); return; }
   if(c.max_drawdown_pct > 0 && st.peak_equity > 0 && s.equity <= st.peak_equity * (1 - c.max_drawdown_pct / 100) + XAI_EPS)
     { XaiRes(r, "MAX_DRAWDOWN", StringFormat("equity %.2f peak %.2f", s.equity, st.peak_equity)); return; }
   if(c.daily_loss_pct > 0 && s.equity - st.day_start_equity <= -st.day_start_equity * c.daily_loss_pct / 100 + XAI_EPS)
     { XaiRes(r, "DAILY_LOSS_LIMIT"); return; }
   if(c.weekly_loss_pct > 0 && s.equity - st.week_start_equity <= -st.week_start_equity * c.weekly_loss_pct / 100 + XAI_EPS)
     { XaiRes(r, "WEEKLY_LOSS_LIMIT"); return; }
   if(s.server_time < st.paused_until) { XaiRes(r, "PAUSED_CONSEC_LOSSES"); return; }
   if(c.max_trades_per_day > 0 && st.trades_today >= c.max_trades_per_day) { XaiRes(r, "MAX_TRADES_DAY"); return; }
   if(s.system_positions > 0) { XaiRes(r, "POSITION_OPEN"); return; }
   if(c.block_foreign_positions && s.foreign_positions > 0) { XaiRes(r, "FOREIGN_POSITION"); return; }
   if(st.last_close_time > 0)
     {
      int cd = st.last_close_loss ? c.cooldown_after_loss_min : c.cooldown_after_win_min;
      if(s.server_time < st.last_close_time + cd * 60) { XaiRes(r, "COOLDOWN"); return; }
     }
   double spread_pts = (s.ask - s.bid) / s.point;
   if(spread_pts > c.max_spread_points + XAI_EPS ||
      (c.spread_dyn_mult > 0 && s.spread_median_points > 0 && spread_pts > s.spread_median_points * c.spread_dyn_mult + XAI_EPS))
     { XaiRes(r, "SPREAD_TOO_WIDE", StringFormat("spread %.1f pts", spread_pts)); return; }
   double entry = (q.side > 0) ? s.ask : s.bid;
   double exit_ref = (q.side > 0) ? s.bid : s.ask;
   if((q.side != 1 && q.side != -1) || q.sl <= 0 || (entry - q.sl) * q.side <= 0 ||
      MathAbs(exit_ref - q.sl) < s.stops_level_points * s.point - XAI_EPS)
     { XaiRes(r, "INVALID_STOP"); return; }
   if(q.tp <= 0 || (q.tp - entry) * q.side <= 0 || MathAbs(q.tp - exit_ref) < s.stops_level_points * s.point - XAI_EPS)
     { XaiRes(r, "INVALID_TP"); return; }
   r.rr = MathAbs(q.tp - entry) / MathAbs(entry - q.sl);
   if(r.rr < c.min_rr - XAI_EPS) { XaiRes(r, "RR_TOO_LOW", StringFormat("rr %.2f", r.rr)); return; }
   if(s.loss_per_lot <= 0) { XaiRes(r, "RISK_UNCOMPUTABLE"); return; }
   double lot;
   if(c.lot_mode == XAI_FIXED_LOT)
     {
      lot = c.fixed_lot;
      r.lot = lot;
      if(lot < s.vol_min - XAI_EPS || lot > s.vol_max + XAI_EPS || !XaiIsStep(lot, s.vol_step))
        { XaiRes(r, "LOT_INVALID", StringFormat("lot %.3f min %.2f max %.2f step %.2f", lot, s.vol_min, s.vol_max, s.vol_step)); return; }
      if(c.max_lot_cap > 0 && lot > c.max_lot_cap + XAI_EPS)
        { XaiRes(r, "LOT_ABOVE_CAP", StringFormat("lot %.2f > cap %.2f", lot, c.max_lot_cap)); return; }
     }
   else
     {
      double allowed = s.equity * c.risk_percent / 100;
      lot = XaiFloorStep(allowed / s.loss_per_lot, s.vol_step);
      double top = (c.max_lot_cap > 0) ? MathMin(s.vol_max, c.max_lot_cap) : s.vol_max;
      lot = MathMin(lot, XaiFloorStep(top, s.vol_step));
      if(lot < s.vol_min - XAI_EPS)
        { XaiRes(r, "LOT_BELOW_MIN", StringFormat("min lot %.2f risks %.2f > %.2f", s.vol_min, s.vol_min * s.loss_per_lot, allowed)); return; }
     }
   r.lot = lot;
   r.risk_money = lot * s.loss_per_lot;
   r.risk_pct = (s.equity > 0) ? r.risk_money / s.equity * 100 : 1e9;
   if(c.max_risk_per_trade_pct > 0 && r.risk_pct > c.max_risk_per_trade_pct + XAI_EPS)
     { XaiRes(r, "RISK_TOO_HIGH", StringFormat("risk %.3f%% > %.2f%%", r.risk_pct, c.max_risk_per_trade_pct)); return; }
   if(c.daily_loss_pct > 0)
     {
      double remaining = s.equity - st.day_start_equity * (1 - c.daily_loss_pct / 100);
      if(r.risk_money > remaining + XAI_EPS)
        { XaiRes(r, "RISK_EXCEEDS_REMAINING", StringFormat("risk %.2f > remaining %.2f", r.risk_money, remaining)); return; }
     }
   r.margin = lot * s.margin_per_lot;
   if(r.margin > s.free_margin + XAI_EPS)
     { XaiRes(r, "MARGIN_INSUFFICIENT", StringFormat("margin %.2f > free %.2f", r.margin, s.free_margin)); return; }
   if(c.min_margin_level_pct > 0 && s.equity / (s.margin_used + r.margin) * 100 < c.min_margin_level_pct - XAI_EPS)
     { XaiRes(r, "MARGIN_LEVEL_LOW"); return; }
   XaiRes(r, "OK");
   return;
  }

//+------------------------------------------------------------------+
//| Live wrapper: fills the snapshot from the terminal. Kept separate |
//| from XaiPreflight so that the pure logic stays testable.          |
//+------------------------------------------------------------------+
int XaiCountPositions(const string sym, const long magic, int &foreign)
  {
   int mine = 0;
   foreign = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong t = PositionGetTicket(i);
      if(t == 0 || PositionGetString(POSITION_SYMBOL) != sym) continue;
      if(PositionGetInteger(POSITION_MAGIC) == magic) mine++; else foreign++;
     }
   for(int i = OrdersTotal() - 1; i >= 0; i--)
     {
      ulong t = OrderGetTicket(i);
      if(t == 0 || OrderGetString(ORDER_SYMBOL) != sym) continue;
      if(OrderGetInteger(ORDER_MAGIC) == magic) mine++;
     }
   return mine;
  }

//--- money lost per 1.0 lot if the stop is hit, incl. round-turn commission and slippage estimate
double XaiLossPerLot(const string sym, const int side, const double entry, const double sl, const double slip_price,
                     const double comm_per_lot_side)
  {
   double profit = 0;
   ENUM_ORDER_TYPE t = (side > 0) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   if(!OrderCalcProfit(t, sym, 1.0, entry, sl - side * slip_price, profit)) return -1;
   return MathAbs(profit) + 2.0 * comm_per_lot_side;
  }

bool XaiFillSnapshot(XaiSnapshot &s, const string sym, const long magic, const int side, const double sl,
                     const double spread_median_points, const double slip_price, const double comm_per_lot_side)
  {
   MqlTick tk;
   if(!SymbolInfoTick(sym, tk)) return false;
   s.server_time = (long)TimeTradeServer();
   s.tick_time = (long)tk.time;
   s.is_real_account = (AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_REAL);
   s.trade_allowed = TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) && MQLInfoInteger(MQL_TRADE_ALLOWED) &&
                     AccountInfoInteger(ACCOUNT_TRADE_ALLOWED) && AccountInfoInteger(ACCOUNT_TRADE_EXPERT) &&
                     SymbolInfoInteger(sym, SYMBOL_TRADE_MODE) == SYMBOL_TRADE_MODE_FULL;
   s.equity = AccountInfoDouble(ACCOUNT_EQUITY);
   s.balance = AccountInfoDouble(ACCOUNT_BALANCE);
   s.margin_used = AccountInfoDouble(ACCOUNT_MARGIN);
   s.free_margin = AccountInfoDouble(ACCOUNT_MARGIN_FREE);
   s.bid = tk.bid; s.ask = tk.ask;
   s.point = SymbolInfoDouble(sym, SYMBOL_POINT);
   s.spread_median_points = spread_median_points;
   s.stops_level_points = (int)SymbolInfoInteger(sym, SYMBOL_TRADE_STOPS_LEVEL);
   s.vol_min = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
   s.vol_max = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);
   s.vol_step = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
   double entry = (side > 0) ? tk.ask : tk.bid;
   s.loss_per_lot = XaiLossPerLot(sym, side, entry, sl, slip_price, comm_per_lot_side);
   double m = 0;
   s.margin_per_lot = OrderCalcMargin(side > 0 ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, sym, 1.0, entry, m) ? m : 1e12;
   int foreign = 0;
   s.system_positions = XaiCountPositions(sym, magic, foreign);
   s.foreign_positions = foreign;
   return true;
  }

#endif
//+------------------------------------------------------------------+
