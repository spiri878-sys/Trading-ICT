//+------------------------------------------------------------------+
//| XAI - Reconciler (M5b). Twin of python/xai/reconcile.py, tested    |
//| on tests/xai_vectors/reconcile_cases.csv. The broker is the truth; |
//| nothing is ever re-sent after a restart.                           |
//+------------------------------------------------------------------+
#ifndef XAI_RECONCILER_MQH
#define XAI_RECONCILER_MQH

#include "PositionGuardian.mqh"

struct XaiBrokerPos
  {
   bool              present;
   ulong             ticket;
   int               side;
   double            volume;
   double            entry;
   double            sl;
   double            tp;
   string            comment;
  };

struct XaiPosState
  {
   bool              present;
   ulong             ticket;
   string            decision_id;
   double            initial_sl;
   double            sl;
   double            tp;
   double            volume;
   bool              partial_done;
   bool              be_done;
   bool              unknown_risk;
  };

string XaiMakeComment(const string decision_id, const double initial_sl, const int digits)
  {
   return "X|" + decision_id + "|" + DoubleToString(initial_sl, digits);
  }

bool XaiParseComment(const string c, string &id, double &sl)
  {
   string parts[];
   if(StringSplit(c, '|', parts) != 3 || parts[0] != "X" || parts[1] == "") return false;
   string v = parts[2];
   for(int i = 0; i < StringLen(v); i++)
     {
      ushort ch = StringGetCharacter(v, i);
      if(!((ch >= '0' && ch <= '9') || ch == '.' || ch == '-')) return false;
     }
   if(StringLen(v) == 0) return false;
   id = parts[1]; sl = StringToDouble(v);
   return true;
  }

void XaiAddEvent(string &ev, const string e) { ev += (ev == "" ? "" : ",") + e; }

//--- returns protect_only; acts/new state/events filled
bool XaiReconcileOne(const XaiBrokerPos &b, const XaiPosState &st, const string sl_policy,
                     XaiAction &acts[], XaiPosState &nw, string &ev)
  {
   ArrayResize(acts, 0);
   ev = "";
   nw = st;
   if(!b.present && !st.present) { nw.present = false; return false; }
   if(!b.present) { XaiAddEvent(ev, "CLOSED_WHILE_AWAY"); nw.present = false; return false; }
   if(!st.present)
     {
      string id; double isl;
      if(XaiParseComment(b.comment, id, isl))
        {
         nw.present = true; nw.ticket = b.ticket; nw.decision_id = id; nw.initial_sl = isl; nw.sl = b.sl;
         nw.tp = b.tp; nw.volume = b.volume; nw.partial_done = false; nw.be_done = false; nw.unknown_risk = false;
         XaiAddEvent(ev, "STATE_REBUILT_FROM_COMMENT");
         if(b.sl <= 0) { XaiPushAction(acts, "MODIFY_SL", isl, "STOP_MISSING_RESTORED"); nw.sl = isl; }
         return false;
        }
      if(b.sl <= 0)
        {
         XaiAddEvent(ev, "UNPROTECTED_UNKNOWN_POSITION");
         XaiPushAction(acts, "CLOSE", 0, "NO_STOP_NO_STATE");
         nw.present = false;
         return true;
        }
      XaiAddEvent(ev, "STATE_UNKNOWN_PROTECT_ONLY");
      nw.present = true; nw.ticket = b.ticket; nw.decision_id = "?"; nw.initial_sl = b.sl; nw.sl = b.sl;
      nw.tp = b.tp; nw.volume = b.volume; nw.partial_done = false; nw.be_done = false; nw.unknown_risk = true;
      return true;
     }
   bool protect = st.unknown_risk;
   int s = b.side;
   if(b.volume > st.volume + 1e-9) { XaiAddEvent(ev, "VOLUME_INCREASED_EXTERNALLY"); protect = true; nw.volume = b.volume; }
   else if(b.volume < st.volume - 1e-9) { XaiAddEvent(ev, "MANUAL_PARTIAL_CLOSE"); nw.volume = b.volume; nw.partial_done = true; }
   if(MathAbs(b.tp - st.tp) > 1e-9) { XaiAddEvent(ev, "MANUAL_TP_CHANGE"); nw.tp = b.tp; }
   if(b.sl <= 0)
     {
      XaiAddEvent(ev, "STOP_REMOVED");
      XaiPushAction(acts, "MODIFY_SL", st.sl, "STOP_RESTORED");
     }
   else if(MathAbs(b.sl - st.sl) > 1e-9)
     {
      if((b.sl - st.sl) * s > 0) { XaiAddEvent(ev, "MANUAL_SL_TIGHTER"); nw.sl = b.sl; }
      else if(sl_policy == "ACCEPT") { XaiAddEvent(ev, "MANUAL_SL_WIDER_ACCEPTED"); nw.sl = b.sl; }
      else { XaiAddEvent(ev, "MANUAL_SL_WIDER_RESTORED"); XaiPushAction(acts, "MODIFY_SL", st.sl, "STOP_RESTORED"); }
     }
   return protect;
  }

#endif
//+------------------------------------------------------------------+
