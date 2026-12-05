//+------------------------------------------------------------------+
//| XAI V3 - data quality (module M3). Twin of python/xai/quality.py, |
//| tested on tests/xai_vectors/quality_cases.csv (XAI_SelfTest.mq5). |
//| Status: 0 VALID < 1 DEGRADED < 2 STALE < 3 INVALID.               |
//| Missing data is never filled in or invented.                      |
//+------------------------------------------------------------------+
#ifndef XAI_DATAQUALITY_MQH
#define XAI_DATAQUALITY_MQH

#define XAI_Q_VALID    0
#define XAI_Q_DEGRADED 1
#define XAI_Q_STALE    2
#define XAI_Q_INVALID  3

string XaiQualityName(const int s)
  {
   if(s == XAI_Q_VALID) return "VALID";
   if(s == XAI_Q_DEGRADED) return "DEGRADED";
   if(s == XAI_Q_STALE) return "STALE";
   return "INVALID";
  }

struct XaiQualityConfig
  {
   int               min_bars;
   double            stale_bars;
   int               ignore_gap_sec;
   bool              daily_break_midnight;   // gap across server midnight = daily break, not missing bars
   int               daily_break_sec;        // pause after server midnight, excluded from the age of the last bar
   double            missing_degraded;
   double            missing_invalid;
   double            spike_k;
   int               spike_recent;
   int               frozen_bars;
   int               tick_max_age_sec;
   int               frozen_quote_sec;
   double            spread_mult;
   int               max_feed_lag_sec;
  };

void XaiQualityDefaults(XaiQualityConfig &c)
  {
   c.min_bars = 20; c.stale_bars = 2.0; c.ignore_gap_sec = 3 * 3600; c.daily_break_midnight = true; c.daily_break_sec = 3600; c.missing_degraded = 0.02;
   c.missing_invalid = 0.10; c.spike_k = 15.0; c.spike_recent = 3; c.frozen_bars = 5;
   c.tick_max_age_sec = 10; c.frozen_quote_sec = 120; c.spread_mult = 3.0; c.max_feed_lag_sec = 30;
  }

int XaiReasonSeverity(const string r)
  {
   if(r == "INSUFFICIENT_BARS" || r == "NONPOSITIVE_PRICE" || r == "OHLC_INCONSISTENT" || r == "TIME_ORDER" ||
      r == "MISSING_BARS_SEVERE" || r == "CROSSED_QUOTE") return XAI_Q_INVALID;
   if(r == "LAST_BAR_OLD" || r == "FROZEN_PRICE" || r == "STALE_TICK" || r == "FROZEN_QUOTE") return XAI_Q_STALE;
   return XAI_Q_DEGRADED;
  }

//--- reasons kept as a sorted, de-duplicated list (identical to the Python output)
void XaiAddReason(string &rs[], const string r)
  {
   int n = ArraySize(rs);
   for(int i = 0; i < n; i++) if(rs[i] == r) return;
   ArrayResize(rs, n + 1);
   int k = n;
   while(k > 0 && StringCompare(rs[k - 1], r) > 0) { rs[k] = rs[k - 1]; k--; }
   rs[k] = r;
  }

int XaiStatusOf(const string &rs[])
  {
   int s = XAI_Q_VALID;
   for(int i = 0; i < ArraySize(rs); i++) s = MathMax(s, XaiReasonSeverity(rs[i]));
   return s;
  }

string XaiJoin(const string &rs[])
  {
   string o = "";
   for(int i = 0; i < ArraySize(rs); i++) o += (i > 0 ? "," : "") + rs[i];
   return o;
  }

//--- bars: CLOSED bars, ascending by time (copy with CopyRates and drop the forming bar)
//--- seconds of OPEN market between last_close and now (server clock): weekends and the daily break do not count
long XaiMarketAge(const long last_close, const long now, const XaiQualityConfig &c)
  {
   long age = now - last_close;
   for(long day = last_close / 86400; day <= now / 86400; day++)
     {
      long a = day * 86400, b = (day + 1) * 86400;
      long wd = (day + 3) % 7;
      long pause_end = (wd >= 5) ? b : a + c.daily_break_sec;
      long ov = MathMin(now, pause_end) - MathMax(last_close, a);
      if(ov > 0) age -= ov;
     }
   return age;
  }

int XaiCheckBars(const MqlRates &b[], const int tf_sec, const long now, const bool market_open,
                 const XaiQualityConfig &c, string &rs[])
  {
   ArrayResize(rs, 0);
   int n = ArraySize(b);
   if(n < c.min_bars) { XaiAddReason(rs, "INSUFFICIENT_BARS"); return XAI_Q_INVALID; }
   for(int i = 0; i < n; i++)
     {
      if(MathMin(MathMin(b[i].open, b[i].high), MathMin(b[i].low, b[i].close)) <= 0) XaiAddReason(rs, "NONPOSITIVE_PRICE");
      else if(b[i].high < MathMax(b[i].open, b[i].close) || b[i].low > MathMin(b[i].open, b[i].close) || b[i].high < b[i].low)
         XaiAddReason(rs, "OHLC_INCONSISTENT");
     }
   long expected = 0, missing = 0;
   bool bad_time = false;
   for(int i = 1; i < n; i++)
     {
      long d = (long)b[i].time - (long)b[i - 1].time;
      if(d <= 0 || d % tf_sec != 0) { bad_time = true; continue; }
      if(d > tf_sec && c.daily_break_midnight && (long)b[i - 1].time / 86400 != (long)b[i].time / 86400) continue;
      if(d <= c.ignore_gap_sec) { expected += d / tf_sec; missing += d / tf_sec - 1; }
     }
   if(bad_time) { XaiAddReason(rs, "TIME_ORDER"); expected = 0; }
   if(expected > 0 && (double)missing / expected > c.missing_invalid) XaiAddReason(rs, "MISSING_BARS_SEVERE");
   else if(expected > 0 && (double)missing / expected > c.missing_degraded) XaiAddReason(rs, "MISSING_BARS");
   double ranges[];
   ArrayResize(ranges, n);
   for(int i = 0; i < n; i++) ranges[i] = b[i].high - b[i].low;
   ArraySort(ranges);
   double med = ranges[n / 2];
   if(med > 0)
      for(int i = MathMax(0, n - c.spike_recent); i < n; i++)
         if(b[i].high - b[i].low > c.spike_k * med) { XaiAddReason(rs, "SPIKE"); break; }
   if(market_open)
     {
      long last_close = (long)b[n - 1].time + tf_sec;
      if(XaiMarketAge(last_close, now, c) > c.stale_bars * tf_sec) XaiAddReason(rs, "LAST_BAR_OLD");
      if(n >= c.frozen_bars)
        {
         double v = b[n - c.frozen_bars].close;
         bool frozen = true;
         for(int i = n - c.frozen_bars; i < n; i++)
            if(b[i].open != v || b[i].high != v || b[i].low != v || b[i].close != v) { frozen = false; break; }
         if(frozen) XaiAddReason(rs, "FROZEN_PRICE");
        }
     }
   return XaiStatusOf(rs);
  }

int XaiCheckQuote(const double bid, const double ask, const long tick_time, const long last_change_time, const long now,
                  const double point, const double spread_median_points, const bool market_open,
                  const XaiQualityConfig &c, string &rs[])
  {
   ArrayResize(rs, 0);
   if(bid <= 0 || ask <= 0) { XaiAddReason(rs, "NONPOSITIVE_PRICE"); return XAI_Q_INVALID; }
   if(ask < bid) XaiAddReason(rs, "CROSSED_QUOTE");
   if(market_open)
     {
      if(now - tick_time > c.tick_max_age_sec) XaiAddReason(rs, "STALE_TICK");
      if(now - last_change_time > c.frozen_quote_sec) XaiAddReason(rs, "FROZEN_QUOTE");
     }
   if(spread_median_points > 0 && (ask - bid) / point > c.spread_mult * spread_median_points + 1e-9)
      XaiAddReason(rs, "SPREAD_ANOMALY");
   return XaiStatusOf(rs);
  }

//--- live helper: closed bars of one timeframe (the forming bar is excluded)
bool XaiClosedBars(const string sym, const ENUM_TIMEFRAMES tf, const int count, MqlRates &out[])
  {
   MqlRates r[];
   ArraySetAsSeries(r, false);
   int got = CopyRates(sym, tf, 1, count, r);   // shift 1 = skip the forming bar
   if(got <= 0) return false;
   ArrayResize(out, got);
   for(int i = 0; i < got; i++) out[i] = r[i];
   return true;
  }

#endif
//+------------------------------------------------------------------+
