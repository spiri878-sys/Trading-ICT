//+------------------------------------------------------------------+
//| XAI - Position Guardian (M5a). Twin of python/xai/guardian.py,    |
//| tested on tests/xai_vectors/guardian_cases.csv.                    |
//| The stop is NEVER widened. Works without AI/news/network.          |
//+------------------------------------------------------------------+
#ifndef XAI_POSITIONGUARDIAN_MQH
#define XAI_POSITIONGUARDIAN_MQH

struct XaiGuardConfig
  {
   double            be_at_r;
   double            be_offset_price;
   double            partial_at_r;
   double            partial_frac;
   double            trail_start_r;
   double            trail_atr_mult;
   double            swing_buffer_price;
   int               min_sl_step_points;
   int               time_stop_bars;
   double            time_stop_min_r;
   string            news_policy;     // HOLD | BE_BEFORE | CLOSE_BEFORE
  };

void XaiGuardDefaults(XaiGuardConfig &c)
  {
   c.be_at_r = 1.0; c.be_offset_price = 0.30; c.partial_at_r = 1.5; c.partial_frac = 0.5; c.trail_start_r = 2.0;
   c.trail_atr_mult = 1.2; c.swing_buffer_price = 0.20; c.min_sl_step_points = 10; c.time_stop_bars = 48;
   c.time_stop_min_r = 0.5; c.news_policy = "BE_BEFORE";
  }

//--- TREND_H4 management: no BE, no partial, no time stop, trailing k x ATR(14) H4 from the start.
//--- The caller passes the ATR H4 in m.atr and no swing/invalidation hints. Twin of guardian.trend_profile.
void XaiGuardTrendProfile(const XaiGuardConfig &base, const double trail_atr_mult, XaiGuardConfig &c)
  {
   c = base;
   c.be_at_r = 1e9; c.partial_at_r = 1e9; c.trail_start_r = 0.0; c.trail_atr_mult = trail_atr_mult; c.time_stop_bars = 0;
  }

//--- INTRADAY_3R management: fixed stop and target, no BE/partial/trailing, always closed after hold_bars M15 bars.
//--- The caller passes no swing/invalidation hints. Twin of guardian.intraday_profile.
void XaiGuardIntradayProfile(const XaiGuardConfig &base, const int hold_bars, XaiGuardConfig &c)
  {
   c = base;
   c.be_at_r = 1e9; c.partial_at_r = 1e9; c.trail_start_r = 1e9; c.time_stop_bars = hold_bars; c.time_stop_min_r = 1e9;
  }

struct XaiGuardPos
  {
   int               side;
   double            entry;
   double            sl;
   double            tp;
   double            volume;
   double            initial_sl;
   int               bars_open;
   bool              partial_done;
   bool              be_done;
  };

struct XaiGuardMarket
  {
   double            bid;
   double            ask;
   double            point;
   double            atr;
   int               stops_level_points;
   int               freeze_level_points;
   double            vol_min;
   double            vol_step;
   double            swing;
   bool              invalidated;
   string            news_phase;      // NONE | PRE_EVENT | SHOCK | STABILIZING
  };

struct XaiAction
  {
   string            type;            // MODIFY_SL | PARTIAL | CLOSE | NOTE
   double            value;           // new SL or partial volume
   string            reason;
  };

void XaiPushAction(XaiAction &a[], const string type, const double value, const string reason)
  {
   int n = ArraySize(a);
   ArrayResize(a, n + 1);
   a[n].type = type; a[n].value = value; a[n].reason = reason;
  }

//--- same text format as the Python tests: "PARTIAL:0.05,MODIFY_SL:2650.30,CLOSE:TIME_STOP"
string XaiActionsText(const XaiAction &a[])
  {
   string o = "";
   for(int i = 0; i < ArraySize(a); i++)
     {
      string x;
      if(a[i].type == "MODIFY_SL") x = "MODIFY_SL:" + DoubleToString(a[i].value, 2);
      else if(a[i].type == "PARTIAL") x = "PARTIAL:" + DoubleToString(a[i].value, 2);
      else x = a[i].type + ":" + a[i].reason;
      o += (i > 0 ? "," : "") + x;
     }
   return o;
  }

void XaiGuardManage(const XaiGuardConfig &c, const XaiGuardPos &p, const XaiGuardMarket &m, XaiAction &acts[])
  {
   ArrayResize(acts, 0);
   int s = p.side;
   double px = (s > 0) ? m.bid : m.ask;
   double r0 = MathAbs(p.entry - p.initial_sl);
   if(r0 <= 0) { XaiPushAction(acts, "CLOSE", 0, "NO_INITIAL_RISK"); return; }
   double stop_min = m.stops_level_points * m.point;
   if(p.sl <= 0)
     {
      if((px - p.initial_sl) * s > stop_min - 1e-9) XaiPushAction(acts, "MODIFY_SL", p.initial_sl, "STOP_MISSING_RESTORED");
      else XaiPushAction(acts, "CLOSE", 0, "STOP_MISSING_CANNOT_RESTORE");
      return;
     }
   if((px - p.sl) * s <= 0) { XaiPushAction(acts, "CLOSE", 0, "STOP_NOT_EXECUTED"); return; }
   double pr = (px - p.entry) * s / r0;
   if(m.invalidated) { XaiPushAction(acts, "CLOSE", 0, "INVALIDATED"); return; }
   if(c.time_stop_bars > 0 && p.bars_open >= c.time_stop_bars && pr < c.time_stop_min_r)
     { XaiPushAction(acts, "CLOSE", 0, "TIME_STOP"); return; }
   if(m.news_phase == "PRE_EVENT" && c.news_policy == "CLOSE_BEFORE")
     { XaiPushAction(acts, "CLOSE", 0, "NEWS_CLOSE_BEFORE"); return; }

   if(!p.partial_done && pr >= c.partial_at_r - 1e-9)
     {
      double part = NormalizeDouble(MathFloor(p.volume * c.partial_frac / m.vol_step + 1e-9) * m.vol_step, 8);
      if(part >= m.vol_min - 1e-9 && p.volume - part >= m.vol_min - 1e-9) XaiPushAction(acts, "PARTIAL", part, "PARTIAL_AT_R");
      else XaiPushAction(acts, "NOTE", 0, "PARTIAL_SKIPPED_MIN_VOLUME");
     }

   double lv[3]; string why[3]; int k = 0;
   double be_level = p.entry + s * c.be_offset_price;
   if(pr >= c.be_at_r - 1e-9) { lv[k] = be_level; why[k] = "BREAK_EVEN"; k++; }
   else if(m.news_phase == "PRE_EVENT" && c.news_policy == "BE_BEFORE" && (px - be_level) * s > stop_min)
     { lv[k] = be_level; why[k] = "NEWS_BREAK_EVEN"; k++; }
   if(pr >= c.trail_start_r - 1e-9 && m.atr > 0)
     {
      lv[k] = px - s * c.trail_atr_mult * m.atr; why[k] = "TRAIL_ATR"; k++;
      if(m.swing > 0 && (px - m.swing) * s > 0) { lv[k] = m.swing - s * c.swing_buffer_price; why[k] = "TRAIL_SWING"; k++; }
     }
   int best = -1;
   for(int i = 0; i < k; i++)
     {
      if((px - lv[i]) * s < stop_min - 1e-9) continue;
      if(best < 0 || (lv[i] - lv[best]) * s > 0) best = i;
     }
   if(best < 0) return;
   double nsl = NormalizeDouble(lv[best], 8);
   bool improves = (nsl - p.sl) * s >= c.min_sl_step_points * m.point - 1e-9;
   bool frozen = MathAbs(px - p.sl) <= m.freeze_level_points * m.point + 1e-9 ||
                 (p.tp > 0 && MathAbs(p.tp - px) <= m.freeze_level_points * m.point + 1e-9);
   if(improves && frozen) XaiPushAction(acts, "NOTE", 0, "FREEZE_LEVEL");
   else if(improves && (nsl - p.sl) * s > 0) XaiPushAction(acts, "MODIFY_SL", nsl, why[best]);
  }

#endif
//+------------------------------------------------------------------+
