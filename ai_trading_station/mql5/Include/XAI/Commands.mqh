//+------------------------------------------------------------------+
//| XAI - Control Room commands, validated by the Executor.            |
//| Twin of python/xai/commands.py, tested on                          |
//| tests/xai_vectors/command_cases.csv. HMAC-SHA256 over the exact    |
//| payload text; flat parameters "p_<name>". No order actions exist.  |
//+------------------------------------------------------------------+
#ifndef XAI_COMMANDS_MQH
#define XAI_COMMANDS_MQH

#include "Common.mqh"

bool XaiSha256Bytes(const uchar &data[], uchar &out[])
  {
   uchar key[];
   return CryptEncode(CRYPT_HASH_SHA256, data, key, out) == 32;
  }

string XaiHmacSha256(const string secret, const string msg)
  {
   uchar k[], m[];
   int nk = StringToCharArray(secret, k, 0, -1, CP_UTF8); ArrayResize(k, MathMax(nk - 1, 0));
   int nm = StringToCharArray(msg, m, 0, -1, CP_UTF8); ArrayResize(m, MathMax(nm - 1, 0));
   if(ArraySize(k) > 64) { uchar hk[]; XaiSha256Bytes(k, hk); ArrayCopy(k, hk); ArrayResize(k, 32); }
   int kl = ArraySize(k);
   ArrayResize(k, 64);
   for(int i = kl; i < 64; i++) k[i] = 0;
   uchar inner[], outer[];
   ArrayResize(inner, 64 + ArraySize(m));
   ArrayResize(outer, 64 + 32);
   for(int i = 0; i < 64; i++) { inner[i] = (uchar)(k[i] ^ 0x36); outer[i] = (uchar)(k[i] ^ 0x5c); }
   for(int i = 0; i < ArraySize(m); i++) inner[64 + i] = m[i];
   uchar ih[], oh[];
   if(!XaiSha256Bytes(inner, ih)) return "";
   for(int i = 0; i < 32; i++) outer[64 + i] = ih[i];
   if(!XaiSha256Bytes(outer, oh)) return "";
   string h = "";
   for(int i = 0; i < 32; i++) h += StringFormat("%02x", oh[i]);
   return h;
  }

struct XaiCmdContext
  {
   long              now;
   double            vol_min, vol_max, vol_step;
   double            max_lot_cap;     // MT5 input only
   double            fixed_lot;
   double            daily_loss_pct, weekly_loss_pct, max_drawdown_pct, max_risk_per_trade_pct;
   string            strat_names[];
   string            strat_status[];
  };

string XaiCmdVal(const XaiJson &j, const string k, int &kind)
  {
   int i = XaiJsonFind(j, k);
   if(i < 0) { kind = -1; return ""; }
   kind = j.kinds[i];
   return j.vals[i];
  }

bool XaiCmdNumber(const XaiJson &j, const string k, double &v)
  {
   int kind;
   string s = XaiCmdVal(j, k, kind);
   if(kind != 1) return false;
   v = StringToDouble(s);
   return true;
  }

//--- parse + verify the wire file text; payload JSON returned in j
string XaiCmdParse(const string wire, const string secret, XaiJson &j)
  {
   XaiJson w;
   if(XaiJsonParse(wire, w) != "OK") return "SCHEMA_INVALID";
   int k1, k2;
   string payload = XaiCmdVal(w, "payload", k1), sig = XaiCmdVal(w, "hmac", k2);
   if(k1 != 0 || k2 != 0) return "SCHEMA_INVALID";
   for(int i = 0; i < StringLen(payload); i++) if(StringGetCharacter(payload, i) > 0x7E) return "SCHEMA_INVALID";
   if(XaiHmacSha256(secret, payload) != sig) return "BAD_SIGNATURE";
   string pc = XaiJsonParse(payload, j);
   if(pc != "OK") return "SCHEMA_INVALID";
   int ks, kv;
   if(XaiCmdVal(j, "schema", ks) != "xai.command" || ks != 0) return "SCHEMA_INVALID";
   if(XaiCmdVal(j, "version", kv) != "1" || kv != 1) return "SCHEMA_INVALID";
   string need[] = {"command_id", "issued_at", "expires_at", "source", "action", "confirm"};
   for(int i = 0; i < 6; i++) if(XaiJsonFind(j, need[i]) < 0) return "SCHEMA_INVALID";
   return "OK";
  }

bool XaiCmdDangerous(const string a)
  {
   return a == "STOP" || a == "KILL_SWITCH" || a == "REARM" || a == "ENABLE_STRATEGY" || a == "SET_LOT_MODE";
  }

bool XaiCmdKnown(const string a)
  {
   string all[] = {"PAUSE", "RESUME", "STOP", "KILL_SWITCH", "REARM", "SET_FIXED_LOT", "SET_LOT_MODE",
                   "SET_MAX_TRADES_DAY", "ENABLE_STRATEGY", "DISABLE_STRATEGY", "SET_NEWS_FILTER", "SET_INTERMARKET",
                   "SET_AI", "TIGHTEN_RISK"};
   for(int i = 0; i < ArraySize(all); i++) if(all[i] == a) return true;
   return false;
  }

string XaiCmdValidate(const string wire, const string secret, const XaiCmdContext &c, const string &seen[], XaiJson &j)
  {
   string code = XaiCmdParse(wire, secret, j);
   if(code != "OK") return code;
   int kd;
   if(XaiCmdVal(j, "source", kd) != "dashboard_user") return "SOURCE_NOT_ALLOWED";
   string id = XaiCmdVal(j, "command_id", kd);
   for(int i = 0; i < ArraySize(seen); i++) if(seen[i] == id) return "DUPLICATE_ID";
   double issued, expires, confirm_v;
   if(!XaiCmdNumber(j, "issued_at", issued) || !XaiCmdNumber(j, "expires_at", expires) || !XaiCmdNumber(j, "confirm", confirm_v))
      return "SCHEMA_INVALID";
   if(issued > c.now + 5) return "CREATED_IN_FUTURE";
   if(c.now > expires) return "EXPIRED";
   if(expires - issued > 60) return "TTL_TOO_LONG";
   string a = XaiCmdVal(j, "action", kd);
   bool confirm = (confirm_v == 1);
   if(!XaiCmdKnown(a)) return "ACTION_NOT_ALLOWED";
   if(XaiCmdDangerous(a) && !confirm) return "CONFIRMATION_REQUIRED";
   if(a == "REARM" && XaiCmdVal(j, "p_word", kd) != "RIARMA") return "CONFIRMATION_REQUIRED";
   if(a == "SET_FIXED_LOT")
     {
      double lot;
      if(!XaiCmdNumber(j, "p_lot", lot)) return "PARAM_INVALID";
      double k = lot / c.vol_step;
      if(lot < c.vol_min - 1e-9 || lot > c.vol_max + 1e-9 || MathAbs(k - MathRound(k)) > 1e-6) return "LOT_INVALID";
      if(lot > c.max_lot_cap + 1e-9) return "LOT_ABOVE_CAP";
      if(lot > c.fixed_lot + 1e-9 && !confirm) return "CONFIRMATION_REQUIRED";
     }
   if(a == "SET_LOT_MODE")
     {
      string md = XaiCmdVal(j, "p_mode", kd);
      if(kd != 0 || (md != "FIXED_LOT" && md != "RISK_PERCENT")) return "PARAM_INVALID";
     }
   if(a == "SET_MAX_TRADES_DAY")
     {
      string raw = XaiCmdVal(j, "p_value", kd);
      if(kd != 1 || !XaiIsInt(raw) || StringToInteger(raw) < 1 || StringToInteger(raw) > 20) return "PARAM_INVALID";
     }
   if(a == "TIGHTEN_RISK")
     {
      int found = 0;
      for(int i = 0; i < ArraySize(j.keys); i++)
        {
         if(StringFind(j.keys[i], "p_") != 0) continue;
         found++;
         string key = StringSubstr(j.keys[i], 2);
         if(j.kinds[i] != 1) return "PARAM_INVALID";
         double v = StringToDouble(j.vals[i]), cur = 0;
         if(key == "daily_loss_pct") cur = c.daily_loss_pct;
         else if(key == "weekly_loss_pct") cur = c.weekly_loss_pct;
         else if(key == "max_drawdown_pct") cur = c.max_drawdown_pct;
         else if(key == "max_risk_per_trade_pct") cur = c.max_risk_per_trade_pct;
         else return "PARAM_INVALID";
         if(v <= 0) return "PARAM_INVALID";
         if(v > cur + 1e-12) return "LOOSENING_NOT_ALLOWED";
        }
      if(found == 0) return "PARAM_INVALID";
     }
   if(a == "ENABLE_STRATEGY" || a == "DISABLE_STRATEGY")
     {
      string nm = XaiCmdVal(j, "p_name", kd);
      if(kd != 0) return "PARAM_INVALID";
      if(a == "ENABLE_STRATEGY")
        {
         string st = "";
         for(int i = 0; i < ArraySize(c.strat_names); i++) if(c.strat_names[i] == nm) st = c.strat_status[i];
         if(st != "APPROVED") return "STRATEGY_NOT_APPROVED";
        }
     }
   if(a == "SET_NEWS_FILTER" || a == "SET_INTERMARKET" || a == "SET_AI")
     {
      string on = XaiCmdVal(j, "p_on", kd);
      if(kd != 1 || (on != "0" && on != "1")) return "PARAM_INVALID";
     }
   return "OK";
  }

#endif
//+------------------------------------------------------------------+
