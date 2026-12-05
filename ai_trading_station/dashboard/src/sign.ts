// Commands signed IN THE BROWSER with the user's secret (HMAC-SHA256, WebCrypto). The secret never leaves this
// page and is never stored: the local service and the AI cannot sign. Same wire format as python/xai/commands.py.

export type Params = Record<string, string | number>;

function sortedJson(obj: Record<string, unknown>): string {
  // identical to json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=True)
  const keys = Object.keys(obj).sort();
  const parts = keys.map((k) => JSON.stringify(k) + ":" + asciiJson(obj[k]));
  return "{" + parts.join(",") + "}";
}

function asciiJson(v: unknown): string {
  return JSON.stringify(v).replace(/[\u007f-￿]/g, (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));
}

export async function hmacHex(secret: string, msg: string): Promise<string> {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = new Uint8Array(await crypto.subtle.sign("HMAC", key, enc.encode(msg)));
  return Array.from(sig, (b) => b.toString(16).padStart(2, "0")).join("");
}

export function newId(): string {
  const b = crypto.getRandomValues(new Uint8Array(8));
  return "c" + Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
}

export async function makeCommand(action: string, params: Params, secret: string, opts: { confirm?: boolean; now?: number; id?: string; ttl?: number } = {}): Promise<string> {
  const now = opts.now ?? Math.floor(Date.now() / 1000);
  const body: Record<string, unknown> = {
    schema: "xai.command", version: 1, command_id: opts.id ?? newId(), issued_at: now,
    expires_at: now + (opts.ttl ?? 30), source: "dashboard_user", action, confirm: opts.confirm ? 1 : 0,
  };
  for (const [k, v] of Object.entries(params)) body["p_" + k] = v;
  const payload = sortedJson(body);
  return JSON.stringify({ hmac: await hmacHex(secret, payload), payload });
}
