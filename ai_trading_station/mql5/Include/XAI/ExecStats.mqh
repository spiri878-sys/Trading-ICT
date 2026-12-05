//+------------------------------------------------------------------+
//| XAI - execution intelligence (M5c). Twin of python/xai/execution.py|
//+------------------------------------------------------------------+
#ifndef XAI_EXECSTATS_MQH
#define XAI_EXECSTATS_MQH

string XaiRetClass(const uint rc)
  {
   if(rc == 10008 || rc == 10009) return "DONE";
   if(rc == 10010) return "PARTIAL";
   if(rc == 10004 || rc == 10020 || rc == 10021) return "TRANSIENT";
   if(rc == 10012 || rc == 10031 || rc == 0) return "UNCERTAIN";
   return "REJECT";
  }

string XaiNextStep(const uint rc, const int attempts, const int max_retries, const bool position_with_id_exists)
  {
   if(position_with_id_exists) return "DONE";
   string k = XaiRetClass(rc);
   if(k == "DONE" || k == "PARTIAL") return k;
   if(k == "UNCERTAIN") return "CHECK_POSITIONS";
   if(k == "TRANSIENT" && attempts < max_retries) return "RETRY";
   return "STOP";
  }

string XaiSession(const int utc_hour)
  {
   if(utc_hour < 7) return "ASIA";
   if(utc_hour < 12) return "LONDON";
   if(utc_hour < 16) return "LONDON_NY_OVERLAP";
   if(utc_hour < 21) return "NEW_YORK";
   return "LATE";
  }

//--- rolling window of the last orders; anomaly -> block new entries
class CXaiExecStats
  {
private:
   string            m_kind[];
   double            m_slip[];
   double            m_lat[];
   int               m_window;
   double            m_max_reject, m_max_slip, m_max_lat;
   double            Median(double &a[]) { int n = ArraySize(a); if(n == 0) return 0; ArraySort(a); return (n % 2) ? a[n / 2] : (a[n / 2 - 1] + a[n / 2]) / 2; }
public:
                     CXaiExecStats() { m_window = 20; m_max_reject = 0.3; m_max_slip = 30; m_max_lat = 1500; }
   void              Record(const uint rc, const double slip_pts, const double lat_ms)
     {
      int n = ArraySize(m_kind);
      if(n >= 500) { ArrayRemove(m_kind, 0, 1); ArrayRemove(m_slip, 0, 1); ArrayRemove(m_lat, 0, 1); n--; }
      ArrayResize(m_kind, n + 1); ArrayResize(m_slip, n + 1); ArrayResize(m_lat, n + 1);
      m_kind[n] = XaiRetClass(rc); m_slip[n] = slip_pts; m_lat[n] = lat_ms;
     }
   string            Anomaly()
     {
      int n = ArraySize(m_kind);
      int from = MathMax(0, n - m_window);
      if(n - from < 5) return "";
      int rej = 0;
      double s[], l[];
      for(int i = from; i < n; i++)
        {
         if(m_kind[i] == "REJECT" || m_kind[i] == "UNCERTAIN") rej++;
         else if(m_kind[i] == "DONE" || m_kind[i] == "PARTIAL")
           {
            int k = ArraySize(s); ArrayResize(s, k + 1); ArrayResize(l, k + 1); s[k] = m_slip[i]; l[k] = m_lat[i];
           }
        }
      if((double)rej / (n - from) > m_max_reject) return "BROKER_REJECTIONS";
      if(ArraySize(s) > 0 && Median(s) > m_max_slip) return "BROKER_SLIPPAGE";
      if(ArraySize(l) > 0 && Median(l) > m_max_lat) return "BROKER_LATENCY";
      return "";
     }
  };

#endif
//+------------------------------------------------------------------+
