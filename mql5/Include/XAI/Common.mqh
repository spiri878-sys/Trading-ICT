//+------------------------------------------------------------------+
//| XAI V3 - common constants, reason codes, flat JSON, SHA-256,      |
//| atomic files. Twin of python/xai/protocol.py (module M1).          |
//| Tested by Scripts/XAI_SelfTest.mq5 on tests/xai_vectors/.          |
//+------------------------------------------------------------------+
#ifndef XAI_COMMON_MQH
#define XAI_COMMON_MQH

#define XAI_VERSION        "3.0.0-m2"
#define XAI_SCHEMA         "xai.decision"
#define XAI_SCHEMA_VER     1
#define XAI_FUTURE_TOL     5
#define XAI_DEFAULT_TTL    180
#define XAI_DIR            "XAI\\"

//--- flat JSON object: keys, raw values and kinds (0 = string, 1 = number)
struct XaiJson
  {
   string            keys[];
   string            vals[];
   int               kinds[];
  };

int XaiJsonFind(const XaiJson &j, const string k)
  {
   for(int i = 0; i < ArraySize(j.keys); i++)
      if(j.keys[i] == k) return i;
   return -1;
  }

bool XaiIsWs(const ushort c) { return c == ' ' || c == '\t' || c == '\r' || c == '\n'; }

int XaiHex(const ushort c)
  {
   if(c >= '0' && c <= '9') return c - '0';
   if(c >= 'a' && c <= 'f') return c - 'a' + 10;
   if(c >= 'A' && c <= 'F') return c - 'A' + 10;
   return -1;
  }

//--- parse a JSON string starting at s[p] == '"'. Returns false on malformed input.
bool XaiJsonString(const string s, int &p, string &out)
  {
   int n = StringLen(s);
   out = "";
   p++;
   while(p < n)
     {
      ushort c = StringGetCharacter(s, p);
      if(c == '"') { p++; return true; }
      if(c == '\\')
        {
         if(p + 1 >= n) return false;
         ushort e = StringGetCharacter(s, p + 1);
         p += 2;
         if(e == '"' || e == '\\' || e == '/') out += ShortToString(e);
         else if(e == 'n') out += "\n";
         else if(e == 't') out += "\t";
         else if(e == 'r') out += "\r";
         else if(e == 'b') out += ShortToString(8);
         else if(e == 'f') out += ShortToString(12);
         else if(e == 'u')
           {
            if(p + 4 > n) return false;
            int v = 0;
            for(int k = 0; k < 4; k++)
              {
               int h = XaiHex(StringGetCharacter(s, p + k));
               if(h < 0) return false;
               v = v * 16 + h;
              }
            out += ShortToString((ushort)v);
            p += 4;
           }
         else return false;
         continue;
        }
      if(c < 0x20) return false;
      out += ShortToString(c);
      p++;
     }
   return false;
  }

//--- parse a flat JSON object. Returns "OK", "FILE_PARTIAL" (malformed/truncated) or "SCHEMA_INVALID" (nesting).
string XaiJsonParse(const string text, XaiJson &j)
  {
   ArrayResize(j.keys, 0); ArrayResize(j.vals, 0); ArrayResize(j.kinds, 0);
   string s = text;
   StringTrimLeft(s); StringTrimRight(s);
   int n = StringLen(s);
   if(n < 2 || StringGetCharacter(s, 0) != '{' || StringGetCharacter(s, n - 1) != '}') return "FILE_PARTIAL";
   int p = 1;
   bool first = true;
   while(true)
     {
      while(p < n && XaiIsWs(StringGetCharacter(s, p))) p++;
      if(p >= n) return "FILE_PARTIAL";
      ushort c = StringGetCharacter(s, p);
      if(c == '}') { return (p == n - 1) ? "OK" : "FILE_PARTIAL"; }
      if(!first)
        {
         if(c != ',') return "FILE_PARTIAL";
         p++;
         while(p < n && XaiIsWs(StringGetCharacter(s, p))) p++;
        }
      if(p >= n || StringGetCharacter(s, p) != '"') return "FILE_PARTIAL";
      string key;
      if(!XaiJsonString(s, p, key)) return "FILE_PARTIAL";
      while(p < n && XaiIsWs(StringGetCharacter(s, p))) p++;
      if(p >= n || StringGetCharacter(s, p) != ':') return "FILE_PARTIAL";
      p++;
      while(p < n && XaiIsWs(StringGetCharacter(s, p))) p++;
      if(p >= n) return "FILE_PARTIAL";
      c = StringGetCharacter(s, p);
      string val; int kind = 0;
      if(c == '"')
        {
         if(!XaiJsonString(s, p, val)) return "FILE_PARTIAL";
         kind = 0;
        }
      else if(c == '{' || c == '[') return "SCHEMA_INVALID";
      else
        {
         int q = p;
         while(q < n)
           {
            ushort d = StringGetCharacter(s, q);
            if(d == ',' || d == '}' || XaiIsWs(d)) break;
            q++;
           }
         val = StringSubstr(s, p, q - p);
         p = q;
         if(val == "true" || val == "false" || val == "null") kind = 2;
         else
           {
            for(int k = 0; k < StringLen(val); k++)
              {
               ushort d = StringGetCharacter(val, k);
               if(!((d >= '0' && d <= '9') || d == '-' || d == '+' || d == '.' || d == 'e' || d == 'E'))
                  return "FILE_PARTIAL";
              }
            if(StringLen(val) == 0) return "FILE_PARTIAL";
            kind = 1;
           }
        }
      int m = ArraySize(j.keys);
      ArrayResize(j.keys, m + 1); ArrayResize(j.vals, m + 1); ArrayResize(j.kinds, m + 1);
      j.keys[m] = key; j.vals[m] = val; j.kinds[m] = kind;
      first = false;
     }
   return "FILE_PARTIAL";
  }

//--- JSON writer helpers (ASCII output, same escaping rules as Python json.dumps(ensure_ascii=True))
string XaiJsonEscape(const string v)
  {
   string o = "\"";
   for(int i = 0; i < StringLen(v); i++)
     {
      ushort c = StringGetCharacter(v, i);
      if(c == '"') o += "\\\"";
      else if(c == '\\') o += "\\\\";
      else if(c == '\n') o += "\\n";
      else if(c == '\r') o += "\\r";
      else if(c == '\t') o += "\\t";
      else if(c < 0x20 || c > 0x7E) o += StringFormat("\\u%04x", c);
      else o += ShortToString(c);
     }
   return o + "\"";
  }

//--- SHA-256 hex (lowercase) of the UTF-8 bytes of s
string XaiSha256(const string s)
  {
   uchar src[], key[], dst[];
   int n = StringToCharArray(s, src, 0, -1, CP_UTF8);
   if(n > 0) ArrayResize(src, n - 1);               // drop the terminating zero
   if(CryptEncode(CRYPT_HASH_SHA256, src, key, dst) <= 0) return "";
   string h = "";
   for(int i = 0; i < ArraySize(dst); i++) h += StringFormat("%02x", dst[i]);
   return h;
  }

//--- whole-file read (binary, UTF-8). common = true -> Terminal\Common\Files
bool XaiReadFile(const string name, const bool common, string &text)
  {
   int flags = FILE_READ | FILE_BIN | FILE_SHARE_READ | FILE_SHARE_WRITE | (common ? FILE_COMMON : 0);
   int h = FileOpen(name, flags);
   if(h == INVALID_HANDLE) return false;
   uchar buf[];
   int n = (int)FileSize(h);
   if(n > 0) FileReadArray(h, buf, 0, n);
   FileClose(h);
   text = (n > 0) ? CharArrayToString(buf, 0, n, CP_UTF8) : "";
   return true;
  }

//--- atomic write: temporary file, flush, close, then rename over the destination
bool XaiWriteAtomic(const string name, const bool common, const string text)
  {
   string tmp = name + ".tmp";
   int cf = common ? FILE_COMMON : 0;
   int h = FileOpen(tmp, FILE_WRITE | FILE_BIN | cf);
   if(h == INVALID_HANDLE) return false;
   uchar buf[];
   int n = StringToCharArray(text, buf, 0, -1, CP_UTF8);
   if(n > 0) FileWriteArray(h, buf, 0, n - 1);
   FileFlush(h);
   FileClose(h);
   return FileMove(tmp, cf, name, cf | FILE_REWRITE);
  }

//+------------------------------------------------------------------+
//| Decision (module M1)                                               |
//+------------------------------------------------------------------+
struct XaiDecision
  {
   string            schema;
   long              version;
   string            decision_id;
   long              created_at;
   long              expires_at;
   string            symbol;
   string            direction;
   string            setup;
   int               digits;
   double            entry;
   double            sl;
   double            tp;
   long              score;
   string            quality;
   string            hash;
  };

string XaiCanonical(const XaiDecision &d)
  {
   return StringFormat("%s|%I64d|%s|%I64d|%I64d|%s|%s|%s|%d|%s|%s|%s|%I64d|%s",
                       d.schema, d.version, d.decision_id, d.created_at, d.expires_at, d.symbol, d.direction,
                       d.setup, d.digits, DoubleToString(d.entry, d.digits), DoubleToString(d.sl, d.digits),
                       DoubleToString(d.tp, d.digits), d.score, d.quality);
  }

bool XaiIsInt(const string v)
  {
   if(StringLen(v) == 0) return false;
   for(int i = 0; i < StringLen(v); i++)
     {
      ushort c = StringGetCharacter(v, i);
      if(!((c >= '0' && c <= '9') || (i == 0 && c == '-'))) return false;
     }
   return true;
  }

//--- structure + hash checks (twin of protocol.parse)
string XaiDecisionParse(const string text, XaiDecision &d)
  {
   XaiJson j;
   string code = XaiJsonParse(text, j);
   if(code != "OK") return code;
   string names[] = {"schema", "version", "decision_id", "created_at", "expires_at", "symbol", "direction",
                     "setup", "digits", "entry", "sl", "tp", "score", "quality", "hash"};
   int kinds[] = {0, 1, 0, 1, 1, 0, 0, 0, 1, 1, 1, 1, 1, 0, 0};
   string v[15];
   for(int i = 0; i < 15; i++)
     {
      int k = XaiJsonFind(j, names[i]);
      if(k < 0 || j.kinds[k] != kinds[i]) return "SCHEMA_INVALID";
      v[i] = j.vals[k];
      if(kinds[i] == 0 && (StringLen(v[i]) == 0 || StringFind(v[i], "|") >= 0)) return "SCHEMA_INVALID";
     }
   //--- integer fields must be integers
   int ints[] = {1, 3, 4, 8, 12};
   for(int i = 0; i < 5; i++)
      if(!XaiIsInt(v[ints[i]])) return "SCHEMA_INVALID";
   d.schema = v[0]; d.version = StringToInteger(v[1]); d.decision_id = v[2];
   d.created_at = StringToInteger(v[3]); d.expires_at = StringToInteger(v[4]); d.symbol = v[5];
   d.direction = v[6]; d.setup = v[7]; d.digits = (int)StringToInteger(v[8]);
   d.entry = StringToDouble(v[9]); d.sl = StringToDouble(v[10]); d.tp = StringToDouble(v[11]);
   d.score = StringToInteger(v[12]); d.quality = v[13]; d.hash = v[14];
   if(d.schema != XAI_SCHEMA || d.version != XAI_SCHEMA_VER) return "SCHEMA_INVALID";
   if(d.digits < 0 || d.digits > 8) return "SCHEMA_INVALID";
   if(XaiSha256(XaiCanonical(d)) != d.hash) return "HASH_MISMATCH";
   return "OK";
  }

struct XaiDecisionCtx
  {
   long              now_utc;
   string            symbol;
   double            market_price;   // ask for BUY, bid for SELL
   double            max_entry_dist; // price units
   long              max_ttl_sec;
  };

bool XaiSeen(const string &ids[], const string id)
  {
   for(int i = 0; i < ArraySize(ids); i++)
      if(ids[i] == id) return true;
   return false;
  }

//--- Executor-side checks (twin of protocol.validate). Order is part of the specification.
string XaiDecisionValidate(const XaiDecision &d, const XaiDecisionCtx &c, const string &seen[])
  {
   if(XaiSeen(seen, d.decision_id)) return "DUPLICATE_ID";
   if(d.created_at > c.now_utc + XAI_FUTURE_TOL) return "CREATED_IN_FUTURE";
   if(c.now_utc > d.expires_at) return "EXPIRED";
   if(d.expires_at - d.created_at > c.max_ttl_sec || d.expires_at <= d.created_at) return "TTL_TOO_LONG";
   if(d.symbol != c.symbol) return "SYMBOL_MISMATCH";
   if(d.direction != "BUY" && d.direction != "SELL") return "DIRECTION_INVALID";
   if(d.quality != "VALID") return "DATA_QUALITY_BAD";
   if(MathAbs(c.market_price - d.entry) > c.max_entry_dist + 1e-9) return "PRICE_TOO_FAR";
   return "OK";
  }

string XaiReadDecision(const string name, const bool common, const XaiDecisionCtx &c, const string &seen[], XaiDecision &d)
  {
   string text;
   if(!XaiReadFile(name, common, text)) return "FILE_MISSING";
   string code = XaiDecisionParse(text, d);
   if(code != "OK") return code;
   return XaiDecisionValidate(d, c, seen);
  }

#endif
//+------------------------------------------------------------------+
