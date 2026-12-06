"""Free AI chain for XAUUSD PREDICT AI: several free providers in line, never a single point of failure.

All providers speak the OpenAI-compatible chat API, so one client serves them all:
  groq, mistral, cerebras, sambanova, nvidia, gemini (also reads chart images), github, openrouter, pollinations
  (NO key: last resort, ~1 reply / 45 s, prompt shortened to its size limit), local ollama (optional).
Keys come from environment variables or from a local file the user keeps on the PC (never in the repository, never
logged). Each provider/model has a daily counter; on 429 it cools down, on 401/403 it is disabled, on 404 the model
is dropped; the next one is used. Models are DISCOVERED from each provider's /models list by preference, so a
renamed or retired model does not stop the bot.
"""
from __future__ import annotations

import base64
import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Provider:
    name: str
    base: str
    env: str | None
    prefs: list
    daily: int                      # soft daily cap per model (kept under the free limit)
    vision: bool = False
    key: str | None = None
    models: list = field(default_factory=list)
    disabled: str = ""
    extra: dict = field(default_factory=dict)   # extra request fields (e.g. shorter "thinking"), dropped if refused
    max_out: int = 4096                         # Groq counts prompt + max_tokens against its per-minute limit
    fixed: list = field(default_factory=list)   # models to use when the service does not list them
    keyless: bool = False                       # works without any key (anonymous, smaller limits)
    max_chars: int = 0                          # prompt size limit of the service (0 = none): dossier is shortened


DEFAULTS = [
    Provider("groq", "https://api.groq.com/openai/v1", "GROQ_API_KEY",
             [r"gpt-oss-120b", r"llama-3\.3-70b", r"llama-4-maverick", r"qwen3?[.\d]*-.*\d+b$", r"kimi", r"llama-4-scout",
              r"gpt-oss-20b$"], 900, max_out=2500,
             extra={"reasoning_effort": "low", "response_format": {"type": "json_object"}}),
    Provider("mistral", "https://api.mistral.ai/v1", "MISTRAL_API_KEY",
             [r"mistral-large-latest", r"mistral-medium-latest", r"magistral-medium-latest", r"mistral-small-latest"], 900,
             extra={"response_format": {"type": "json_object"}}),
    Provider("cerebras", "https://api.cerebras.ai/v1", "CEREBRAS_API_KEY",
             [r"gpt-oss-120b", r"glm", r"qwen.*", r"llama-3\.3-70b", r"llama"], 900),
    Provider("sambanova", "https://api.sambanova.ai/v1", "SAMBANOVA_API_KEY",
             [r"gpt-oss-120b", r"glm-5", r"gemma-4-31b", r"minimax", r"deepseek", r"llama-3\.3-70b"], 400),
    Provider("nvidia", "https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY",
             [r"kimi-k\d", r"mistral-large", r"nemotron-3-ultra", r"glm-5", r"nemotron-3\.5-super", r"deepseek",
              r"llama-3\.3-70b", r"gpt-oss-120b"], 400),
    Provider("gemini", "https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY",
             [r"gemini-[\d.]+-flash$", r"gemini-flash-latest", r"gemini-[\d.]+-flash(?!.*(tts|image|live|audio))",
              r"gemini-[\d.]+-flash-lite"], 200, vision=True, extra={"reasoning_effort": "low"}),
    Provider("github", "https://models.github.ai/inference", "GITHUB_MODELS_TOKEN",
             [r"gpt-4\.1$", r"gpt-4\.1-mini", r"gpt-4o"], 40, vision=True,
             fixed=["openai/gpt-4.1", "openai/gpt-4.1-mini"]),
    Provider("openrouter", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY",
             [r"nemotron-3-ultra.*:free$", r"deepseek.*:free$", r"qwen3.*:free$", r"llama-3\.3-70b.*:free$",
              r"gpt-oss-120b.*:free$", r"nemotron-3\.5-super.*:free$", r"gemma-4-31b.*:free$", r"glm.*:free$",
              r"kimi.*:free$"], 45),
    # no key at all: last resort when every other AI is blocked (anonymous: max ~16,000 characters, slower)
    Provider("pollinations", "https://text.pollinations.ai/openai", None, [r"^openai-fast$", r"^openai$"], 300,
             keyless=True, max_chars=15500, fixed=["openai-fast", "openai"]),
    Provider("ollama", "http://127.0.0.1:11434/v1", None, [r".*"], 100000),
]
EXCLUDE = re.compile(r"(embed|whisper|tts|guard|vision-only|audio|image-gen|imagen|veo|aqa|moderation|distil)", re.I)


def load_keys(path: Path | None) -> dict:
    """Lines NAME=value in a local file (the user's PC). Comments with #. Values never printed."""
    out = {}
    if path and Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if v.strip():
                out[k.strip().upper()] = v.strip().strip('"')
    return out


def extract_json(text: str) -> dict | None:
    """First balanced {...} object in the text (models sometimes wrap JSON in prose or code fences)."""
    if not text:
        return None
    t = re.sub(r"```(json)?", "", text)
    start = t.find("{")
    while start >= 0:
        depth, ins, esc = 0, False, False
        for i in range(start, len(t)):
            ch = t[i]
            if ins:
                esc = (ch == "\\") and not esc
                if ch == '"' and not esc:
                    ins = False
                continue
            if ch == '"':
                ins = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(t[start:i + 1])
                    except json.JSONDecodeError:
                        break
        start = t.find("{", start + 1)
    return None


DROP_ORDER = ["statistiche_orario", "casi_simili", "notizie", "sessioni_oggi", "racconto", "lezioni",
              "statistiche_eventi", "mie_statistiche_per_condizione", "memoria_di_mercato", "altri_mercati", "piano",
              "manuale", "cot", "calendario"]


def _size(*parts: str) -> int:
    """Characters as the service counts them: escaped JSON text (a quote counts double)."""
    return sum(len(json.dumps(x, ensure_ascii=False)) - 2 for x in parts)


def shrink(system: str, user: str, limit: int) -> tuple[str, str]:
    """Fit system + user under `limit` characters for services with a small prompt limit: drop the least
    important dossier blocks first (the dossier is the JSON after "FASCICOLO:"), then cut the end."""
    if _size(system, user) <= limit:
        return system, user
    head, sep, tail = user.partition("FASCICOLO:\n")
    if sep:
        try:
            d = json.loads(tail)
            for k in DROP_ORDER + [k for k in list(d) if k not in ("ora_utc", "sessione", "conto", "timeframe")]:
                if _size(system, head + sep + tail) <= limit:
                    break
                if k in d:
                    d.pop(k)
                    tail = json.dumps(d, ensure_ascii=False, separators=(",", ":"), default=str)
        except (json.JSONDecodeError, TypeError):
            pass
        user = head + sep + tail
    while _size(system, user) > limit and user:
        over = _size(system, user) - limit + 40
        user = user[:max(0, len(user) - max(over // 2, 50))]
    if user != head + sep + tail and not user.endswith("]"):
        user += "\n[...accorciato]"
    return system, user


class Chain:
    def __init__(self, keys: dict, state_dir: Path, providers: list | None = None, http=None, timeout_s: float = 60.0,
                 use_ollama: bool = False):
        import copy
        self.providers = [copy.deepcopy(p) for p in (providers or DEFAULTS)]
        for p in self.providers:
            p.key = keys.get(p.env) if p.env else None
        if not use_ollama:
            self.providers = [p for p in self.providers if p.name != "ollama"]
        self.providers = [p for p in self.providers if p.key or p.keyless or p.name == "ollama"]
        self.state_file = Path(state_dir) / "ai_contatori.json"
        self.http = http or self._http
        self.timeout = timeout_s
        self.cool = {}                       # (prov, model) -> unix until
        self.no_extra = set()                # (prov, model) that refused the extra fields
        self.counts = self._load_counts()
        self.last_used = ""
        self.log = []
        self.sleep = time.sleep
        self.last_call = {}                  # keyless provider -> time of its last request (anonymous spacing)

    # -------------------------------------------------------------- state
    @staticmethod
    def _day() -> str:
        return time.strftime("%Y-%m-%d", time.gmtime())

    def _load_counts(self) -> dict:
        try:
            d = json.loads(self.state_file.read_text())
            return d if d.get("_day") == self._day() else {"_day": self._day()}
        except Exception:  # noqa: BLE001
            return {"_day": self._day()}

    def _bump(self, prov: str, model: str):
        if self.counts.get("_day") != self._day():
            self.counts = {"_day": self._day()}
        k = f"{prov}|{model}"
        self.counts[k] = self.counts.get(k, 0) + 1
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            self.state_file.write_text(json.dumps(self.counts))
        except OSError:
            pass

    # -------------------------------------------------------------- http
    def _http(self, method: str, url: str, key: str | None, body: dict | None):
        data = json.dumps(body).encode() if body is not None else None
        h = {"Content-Type": "application/json", "User-Agent": "predict-ai/1.0"}
        if key:
            h["Authorization"] = f"Bearer {key}"
        req = urllib.request.Request(url, data=data, headers=h, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return r.status, json.loads(r.read().decode("utf-8", errors="ignore")), {}
        except urllib.error.HTTPError as e:
            try:
                txt = e.read().decode("utf-8", errors="ignore")[:400]
            except Exception:  # noqa: BLE001
                txt = ""
            return e.code, {"error": txt}, dict(e.headers or {})
        except Exception as e:  # noqa: BLE001 - network: treated as temporary failure
            return 0, {"error": type(e).__name__}, {}

    # -------------------------------------------------------------- models
    def discover(self):
        for p in self.providers:
            if p.models or p.disabled:
                continue
            st, js, _ = self.http("GET", f"{p.base}/models", p.key, None)
            if st in (401, 403):
                p.disabled = f"chiave rifiutata ({st})"
                continue
            ids = []
            if st == 200:
                for m in js.get("data", js.get("models", [])) or []:
                    mid = str(m.get("id") or m.get("name") or "").replace("models/", "")
                    if mid and not EXCLUDE.search(mid):
                        ids.append(mid)
            chosen = []
            for pat in p.prefs:
                rx = re.compile(pat, re.I)
                hits = sorted([i for i in ids if rx.search(i) and i not in chosen], reverse=True)
                chosen += hits[:3]
            p.models = chosen[:6] or list(p.fixed)
            self.log.append(f"{p.name}: {len(p.models)} modelli")

    def status(self) -> list[dict]:
        out = []
        for p in self.providers:
            used = sum(v for k, v in self.counts.items() if k.startswith(p.name + "|"))
            cap = p.daily * max(1, len(p.models))
            out.append({"ai": p.name, "modelli": len(p.models), "usate_oggi": used, "limite_stimato": cap,
                        "stato": p.disabled or ("ok" if p.models else "nessun modello")})
        return out

    def budget_left(self) -> float:
        tot = used = 0
        for p in self.providers:
            if p.disabled or not p.models or p.name == "ollama" or p.keyless:
                continue
            for m in p.models:
                tot += p.daily
                used += self.counts.get(f"{p.name}|{m}", 0)
        return 1.0 if tot == 0 and any(p.name == "ollama" or p.keyless for p in self.providers) else (
            max(0.0, 1 - used / tot) if tot else 0.0)

    # -------------------------------------------------------------- ask
    def _post(self, p: Provider, deadline: float, body: dict):
        """One request. Services without a key allow ~1 reply every 45 s per PC and say "retry after N s" when
        busy: here the bot waits that time (if the question's deadline allows) instead of dropping the AI."""
        if not p.keyless:
            return self.http("POST", f"{p.base}/chat/completions", p.key, body)
        st, js, hd = 0, {}, {}
        for _ in range(3):
            gap = self.last_call.get(p.name, 0) + 46 - time.time()
            if gap > 0:
                if time.time() + gap > deadline - 20:
                    return 429, {"error": "attesa troppo lunga"}, {"retry-after": str(int(gap) + 1)}
                self.sleep(gap)
            st, js, hd = self.http("POST", f"{p.base}/chat/completions", p.key, body)
            self.last_call[p.name] = time.time()
            if st not in (402, 429, 503):
                return st, js, hd
            ra = str(hd.get("retry-after") or hd.get("Retry-After") or "")
            wait = float(ra) if ra.replace(".", "").isdigit() else 30.0
            if wait > 60 or time.time() + wait > deadline - 20:
                return 429, js, {"retry-after": str(int(wait) + 1)}
            self.last_call[p.name] = time.time() + wait - 46       # next try exactly when the service said
        return 429, js, {"retry-after": "60"}

    def ask(self, system: str, user: str, image_png: bytes | None = None, avoid: str = "", max_tokens: int = 1800,
            want_json: bool = True, temperature: float = 0.3, prefer_vision: bool = True) -> dict:
        """Returns {"ok", "json"/"text", "ai", "model"}. Tries providers in order (avoid = provider to skip first,
        used for the devil's advocate / consistency check so that a different AI answers)."""
        self.discover()
        # reasoning models spend part of max_tokens "thinking": too little room = answer cut in half (not JSON)
        max_tokens = max(int(max_tokens), 4096)
        order = sorted(self.providers, key=lambda p: (p.name == avoid, 0))
        if image_png is not None and prefer_vision:
            order = sorted(order, key=lambda p: (not p.vision, p.name == avoid))
        now = time.time()
        deadline = now + 150                       # never stay stuck on slow/overloaded AIs: at most ~2.5 minutes
        tried = set()
        for p in order:
            if p.disabled:
                continue
            slow_here = 0
            for m in p.models:
                if time.time() > deadline:
                    self.log.append("tempo massimo per questa domanda superato")
                    return {"ok": False, "errore": "AI troppo lente in questo momento"}
                if slow_here >= 2 and len(order) > 1 and any(q.name not in tried and not q.disabled for q in order
                                                              if q is not p):
                    break                              # 2 slow/overloaded models here: try the next AI first
                k = (p.name, m)
                if self.cool.get(k, 0) > now or self.counts.get(f"{p.name}|{m}", 0) >= p.daily:
                    continue
                sys_p, user_p = shrink(system, user, p.max_chars) if p.max_chars else (system, user)
                content = user_p
                if image_png is not None and p.vision:
                    content = [{"type": "text", "text": user_p}, {"type": "image_url", "image_url": {
                        "url": "data:image/png;base64," + base64.b64encode(image_png).decode()}}]
                body = {"model": m, "messages": [{"role": "system", "content": sys_p},
                                                 {"role": "user", "content": content}],
                        "temperature": temperature, "max_tokens": min(max_tokens, p.max_out)}
                use_extra = p.extra and k not in self.no_extra
                st, js, hd = self._post(p, deadline, {**body, **p.extra} if use_extra else body)
                if st == 400 and use_extra:                         # model refuses the extra field: retry plain, remember
                    self.no_extra.add(k)
                    st, js, hd = self._post(p, deadline, body)
                if st == 200:
                    self._bump(p.name, m)
                    try:
                        msg = js["choices"][0]["message"]
                        text = msg.get("content") or ""
                        if isinstance(text, list):
                            text = " ".join(str(x.get("text", "")) for x in text if isinstance(x, dict))
                    except (KeyError, IndexError, TypeError):
                        text = ""
                    j = extract_json(text) if want_json else None
                    if want_json and j is None:
                        self.log.append(f"{p.name}/{m}: risposta non JSON")
                        self.cool[k] = now + 300
                        continue
                    self.last_used = f"{p.name}/{m}"
                    return {"ok": True, "json": j, "text": text, "ai": p.name, "model": m}
                if st in (401, 403):
                    p.disabled = f"chiave rifiutata ({st})"
                    break
                if st == 402 and not p.keyless:                    # key ok but no (free) plan active on the account
                    p.disabled = "piano non attivo sul sito (attiva il piano gratuito)"
                    break
                if st == 404:
                    p.models = [x for x in p.models if x != m]
                    continue
                if st != 200:
                    self.log.append(f"{p.name}/{m}: HTTP {st}")
                if st == 429:
                    ra = hd.get("retry-after") or hd.get("Retry-After")
                    e = str(js).lower()                             # per-day limit (long pause) or per-minute (short)
                    daily = any(x in e for x in ("perday", "per day", "(tpd)", "(rpd)", "daily"))
                    wait = 3600 * 3 if daily else (float(ra) if ra and str(ra).replace(".", "").isdigit() else 60)
                    self.cool[k] = now + wait
                    slow_here += 1
                    continue
                # timeout: this model is too slow now (10 min pause); overloaded 503 / other errors: 5 min; network: 1 min
                err = str(js).lower()
                self.cool[k] = now + (600 if "timeout" in err else 60 if st == 0 else 300)
                slow_here += 1
                self.log.append(f"{p.name}/{m}: errore {st}, in pausa")
            tried.add(p.name)
        return {"ok": False, "errore": "nessuna AI disponibile in questo momento"}
