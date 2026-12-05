//+------------------------------------------------------------------+
//| XAI - independent news gate inside the Executor (MT5 calendar).    |
//| Works without Python: blocks NEW entries from `before` minutes     |
//| before to `after` minutes after every HIGH-importance event of the |
//| watched currencies, and gives the Guardian the PRE_EVENT phase.    |
//| Also exports the next 48 h of events to XAI\calendar.json for the  |
//| Brain. MT5 calendar times are TRADE SERVER times; exported with    |
//| their UTC equivalent. The calendar is not available in the tester. |
//+------------------------------------------------------------------+
#ifndef XAI_NEWSGATE_MQH
#define XAI_NEWSGATE_MQH

#include "Common.mqh"

struct XaiNewsState
  {
   bool              available;     // calendar answered at the last refresh
   datetime          refreshed;
   string            phase;         // NONE | PREPARATION | PRE_EVENT | SHOCK | STABILIZING
   string            event;         // name of the event driving the phase
   datetime          event_time;    // server time
  };

//--- phase of `now` (server) relative to an event at `t` (server); minutes configurable
string XaiNewsPhaseAt(const datetime now, const datetime t, const int prep_min, const int before_min, const int after_min,
                      const int stabil_min)
  {
   long d = (long)now - (long)t;              // seconds after the event (negative = before)
   if(d < -(long)prep_min * 60) return "NONE";
   if(d < -(long)before_min * 60) return "PREPARATION";
   if(d < 0) return "PRE_EVENT";
   if(d < (long)after_min * 60) return "SHOCK";
   if(d < (long)stabil_min * 60) return "STABILIZING";
   return "NONE";
  }

int XaiPhaseRank(const string p)
  {
   if(p == "SHOCK") return 4;
   if(p == "PRE_EVENT") return 3;
   if(p == "STABILIZING") return 2;
   if(p == "PREPARATION") return 1;
   return 0;
  }

//--- refresh from the MT5 calendar; currencies as "USD" or "USD,EUR"
void XaiNewsRefresh(XaiNewsState &st, const string currencies, const int prep_min, const int before_min,
                    const int after_min, const int stabil_min, const bool export_file)
  {
   datetime now = TimeTradeServer();
   st.refreshed = now; st.phase = "NONE"; st.event = ""; st.event_time = 0; st.available = false;
   string cur[];
   int nc = StringSplit(currencies, ',', cur);
   string out = "[";
   int nout = 0;
   long off = (long)TimeTradeServer() - (long)TimeGMT();
   for(int c = 0; c < nc; c++)
     {
      MqlCalendarValue v[];
      ResetLastError();
      int n = CalendarValueHistory(v, now - 6 * 3600, now + 48 * 3600, NULL, cur[c]);
      if(n < 0) continue;
      st.available = true;
      for(int i = 0; i < n; i++)
        {
         MqlCalendarEvent ev;
         if(!CalendarEventById(v[i].event_id, ev)) continue;
         if(ev.importance != CALENDAR_IMPORTANCE_HIGH) continue;
         string ph = XaiNewsPhaseAt(now, v[i].time, prep_min, before_min, after_min, stabil_min);
         if(XaiPhaseRank(ph) > XaiPhaseRank(st.phase)) { st.phase = ph; st.event = ev.name; st.event_time = v[i].time; }
         if(export_file)
           {
            out += (nout ? "," : "") + StringFormat("{\"utc\":%I64d,\"server\":%I64d,\"currency\":%s,\"name\":%s,\"importance\":\"HIGH\","
                                                     "\"actual\":%s,\"forecast\":%s,\"previous\":%s,\"revised_previous\":%s}",
                                                     (long)v[i].time - off, (long)v[i].time, XaiJsonEscape(cur[c]), XaiJsonEscape(ev.name),
                                                     v[i].HasActualValue() ? DoubleToString(v[i].GetActualValue(), 4) : "null",
                                                     v[i].HasForecastValue() ? DoubleToString(v[i].GetForecastValue(), 4) : "null",
                                                     v[i].HasPreviousValue() ? DoubleToString(v[i].GetPreviousValue(), 4) : "null",
                                                     v[i].HasRevisedValue() ? DoubleToString(v[i].GetRevisedValue(), 4) : "null");
            nout++;
           }
        }
     }
   if(export_file)
     {
      out += "]";
      string body = StringFormat("{\"source\":\"MT5 calendar\",\"available\":%s,\"generated_utc\":%I64d,\"events\":%s}",
                                 st.available ? "true" : "false", (long)TimeGMT(), out);
      XaiWriteAtomic(XAI_DIR + "calendar.json", true, body);
     }
  }

#endif
//+------------------------------------------------------------------+
