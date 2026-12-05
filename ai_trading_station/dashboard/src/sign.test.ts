import { describe, expect, it } from "vitest";
import { hmacHex, makeCommand } from "./sign";

describe("command signing", () => {
  it("RFC 4231 test case 2", async () => {
    expect(await hmacHex("Jefe", "what do ya want for nothing?")).toBe(
      "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843");
  });
  it("matches the Python wire format", async () => {
    const w = JSON.parse(await makeCommand("SET_FIXED_LOT", { lot: 0.05 }, "local-user-secret",
      { confirm: true, now: 1796205600, id: "cmdvec01", ttl: 30 }));
    expect(w.payload).toBe('{"action":"SET_FIXED_LOT","command_id":"cmdvec01","confirm":1,"expires_at":1796205630,' +
      '"issued_at":1796205600,"p_lot":0.05,"schema":"xai.command","source":"dashboard_user","version":1}');
    // value produced by python/xai/commands.py make() with the same inputs
    expect(w.hmac).toBe("e944280897f427ab0049c3f2700c2eda91b566f35b72d8b74f7ccecc63112e70");
  });
});
