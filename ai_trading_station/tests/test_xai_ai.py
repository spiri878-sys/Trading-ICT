"""AI adapter: strict parsing, dissent -> WAIT, timeout/budget -> UNAVAILABLE, C8 gate, cost ledger.
No real API calls: a scripted provider stands in (the Anthropic provider is exercised only on the VPS)."""
import json

import pytest

from xai import ai as A

GOOD = {"verdict": "AGREE", "direction": "BUY", "confidence": "MEDIUM", "evidence": ["struttura H1 rialzista"],
        "contrary": [], "risks": ["CPI domani"], "invalidation": "chiusura H1 sotto 2640"}


def adapter(answers, delay=0.0, budget=2.0, cfg=None, tmp=None):
    p = A.ScriptedProvider(answers, delay)
    cm = A.CostManager(daily_budget_usd=budget, path=tmp)
    return A.AIAdapter({"anthropic": p}, cm, cfg or A.AIConfig(deadline_s=0.5, min_interval_s=0)), p, cm


@pytest.mark.parametrize("bad,err", [
    ("not json", "NOT_JSON"), (json.dumps({"verdict": "AGREE"}), "SCHEMA_MISSING_FIELDS"),
    (json.dumps(dict(GOOD, verdict="BUY_NOW")), "SCHEMA_BAD_VERDICT"),
    (json.dumps(dict(GOOD, confidence="87%")), "SCHEMA_BAD_CONFIDENCE"),
    (json.dumps(dict(GOOD, evidence="x")), "SCHEMA_BAD_EVIDENCE"),
])
def test_parse_strict(bad, err):
    o = A.parse_opinion(bad)
    assert not o.ok and o.error == err


def test_agree_level2():
    ad, p, cm = adapter([GOOD])
    r = ad.review("proposta", level=2, now=1_800_000_000)
    assert r["decision"] == "AGREE" and p.calls == 1
    o = r["opinions"][0]
    assert o.model == "claude-opus-5-5" and o.expires_utc - o.created_utc == 120
    assert o.cost_usd == pytest.approx(1500 / 1e6 * 4 + 300 / 1e6 * 20)


def test_second_opinion_dissent_is_wait():
    ad, p, _ = adapter([GOOD, dict(GOOD, verdict="DISAGREE")])
    r = ad.review("proposta", level=3, now=1_800_000_000)
    assert r["decision"] == "WAIT" and "dissenso" in r["why"] and p.calls == 2
    assert [o.model for o in r["opinions"]] == ["claude-opus-5-5", "claude-sonnet-5-5"]


def test_second_opinion_other_direction_is_wait():
    ad, _, _ = adapter([GOOD, dict(GOOD, direction="SELL")])
    assert ad.review("p", 3, now=1_800_000_000)["decision"] == "WAIT"


def test_timeout_unavailable_and_charged():
    ad, _, cm = adapter([GOOD], delay=1.5)
    r = ad.review("p", 2, now=1_800_000_000)
    assert r["decision"] == "UNAVAILABLE" and "AI_TIMEOUT" in r["why"]
    assert cm.spent("2027-01-15")[0] > 0                        # worst case charged


def test_provider_error_and_garbage():
    ad, _, _ = adapter([RuntimeError("REFUSAL")])
    assert "REFUSAL" in ad.review("p", 2, now=1_800_000_000)["why"]
    ad, _, _ = adapter(["{oops"])
    assert ad.review("p", 2, now=1_800_000_000)["decision"] == "UNAVAILABLE"


def test_budget_blocks_before_call():
    ad, p, _ = adapter([GOOD], budget=0.01)
    r = ad.review("p", 2, now=1_800_000_000)
    assert r["decision"] == "UNAVAILABLE" and "BUDGET_DAY" in r["why"] and p.calls == 0


def test_rate_limit_and_levels(tmp_path):
    ad, p, _ = adapter([GOOD, GOOD], cfg=A.AIConfig(min_interval_s=60, deadline_s=1))
    assert ad.review("p", 0, now=100)["decision"] == "SKIPPED" and p.calls == 0
    assert ad.review("p", 1, now=1000)["opinions"][0].model == "claude-haiku-5-5"
    assert ad.review("p", 2, now=1030)["why"] == "RATE_LIMIT"


def test_ledger_persisted(tmp_path):
    f = tmp_path / "ai_costs.json"
    ad, _, cm = adapter([GOOD], tmp=f)
    ad.review("p", 2, now=1_800_000_000)
    again = A.CostManager(path=f)
    assert again.spent("2027-01-15")[0] == pytest.approx(cm.spent("2027-01-15")[0])


@pytest.mark.parametrize("dec,qo,exp", [
    ("AGREE", False, "BUY"), ("WAIT", True, "WAIT"), ("UNAVAILABLE", True, "BUY"), ("UNAVAILABLE", False, "WAIT"),
    ("SKIPPED", False, "WAIT"), ("SKIPPED", True, "BUY"),
])
def test_final_gate(dec, qo, exp):
    ops = [A.Opinion(True, "AGREE", "BUY")] if dec == "AGREE" else []
    assert A.final_gate("BUY", qo, {"decision": dec, "opinions": ops, "why": "x"})[0] == exp


def test_final_gate_ai_other_direction():
    assert A.final_gate("SELL", False, {"decision": "AGREE", "opinions": [A.Opinion(True, "AGREE", "BUY")], "why": ""})[0] == "WAIT"


def test_anthropic_provider_request_shape(monkeypatch):
    """Checks the exact request the SDK would send (no network): schema, effort, fallback only where supported."""
    pytest.importorskip("anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-dummy")
    prov = A.AnthropicProvider()
    seen = {}

    class R:
        stop_reason = "end_turn"
        content = [type("B", (), {"type": "text", "text": json.dumps(GOOD)})()]
        usage = type("U", (), {"input_tokens": 10, "output_tokens": 5})()

    def beta_create(**kw):
        seen["beta"] = kw
        return R()

    def create(**kw):
        seen["plain"] = kw
        return R()
    monkeypatch.setattr(prov.client.beta.messages, "create", beta_create)
    monkeypatch.setattr(prov.client.messages, "create", create)
    prov.ask("claude-opus-5-5", "medium", "x", 2000)
    prov.ask("claude-haiku-5-5", "low", "x", 2000)
    b, p = seen["beta"], seen["plain"]
    assert b["fallbacks"] == "default" and b["betas"] == ["server-side-fallback-2026-07-01"]
    assert b["output_config"]["format"]["schema"] == A.OPINION_SCHEMA and b["output_config"]["effort"] == "medium"
    assert "fallbacks" not in p and "thinking" not in b and "temperature" not in b
    R.stop_reason = "refusal"
    with pytest.raises(RuntimeError, match="REFUSAL"):
        prov.ask("claude-opus-5-5", "medium", "x", 2000)
