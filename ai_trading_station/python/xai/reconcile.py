"""M5b - Reconciler (reference; MQL5 twin: mql5/Include/XAI/Reconciler.mqh).

Runs at start-up, after a reconnection and periodically. The broker is the truth: the internal state is rebuilt from
it, and NOTHING is ever re-sent after a restart (no duplicate orders):
- every order is preceded by an intent written to the journal; an intent without a result is resolved by looking
  for the decision id in the broker positions/history and is never resent;
- position comment "X|<decision_id>|<initial_sl>" lets the state be rebuilt if the state file is lost;
- state missing and comment unreadable -> PROTECT_ONLY (no new trades, existing protections kept, alert);
  a position of ours without stop and without known initial stop is closed (levels are never invented);
- manual changes: tighter stop/smaller volume/new TP are accepted and synchronised; a wider or removed stop is
  restored (policy RESTORE, configurable ACCEPT); volume increased from outside (netting) -> PROTECT_ONLY;
- positions with another magic number or manual trades are never touched (they block new entries in the Risk
  Manager); two positions of ours (impossible by design) -> the newest is closed.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

EPS = 1e-9


@dataclass
class BrokerPos:
    ticket: int
    magic: int
    symbol: str
    side: int
    volume: float
    entry: float
    sl: float
    tp: float
    comment: str = ""


@dataclass
class PosState:
    ticket: int
    decision_id: str
    initial_sl: float
    sl: float
    tp: float
    volume: float
    partial_done: bool = False
    be_done: bool = False
    unknown_risk: bool = False


def make_comment(decision_id: str, initial_sl: float, digits: int = 2) -> str:
    c = f"X|{decision_id}|{initial_sl:.{digits}f}"
    if len(c) > 31:                                  # MT5 comment limit
        raise ValueError("comment too long: use a shorter decision id")
    return c


def parse_comment(c: str):
    parts = (c or "").split("|")
    if len(parts) != 3 or parts[0] != "X" or not parts[1]:
        return None
    try:
        sl = float(parts[2])
    except ValueError:
        return None
    return parts[1], sl


def reconcile_one(b: BrokerPos | None, st: PosState | None, sl_policy: str = "RESTORE"):
    """One position. Returns (actions, new_state_or_None, protect_only, events)."""
    acts, ev = [], []
    if b is None and st is None:
        return acts, None, False, ev
    if b is None:
        ev.append("CLOSED_WHILE_AWAY")               # result read from the deal history by the caller
        return acts, None, False, ev
    if st is None:
        pc = parse_comment(b.comment)
        if pc:
            st = PosState(b.ticket, pc[0], pc[1], b.sl, b.tp, b.volume)
            ev.append("STATE_REBUILT_FROM_COMMENT")
            # the rebuilt state already matches the broker: only a missing stop needs action
            if b.sl <= 0:
                acts.append({"type": "MODIFY_SL", "sl": st.initial_sl, "reason": "STOP_MISSING_RESTORED"})
                st = replace(st, sl=st.initial_sl)
            return acts, st, False, ev
        if b.sl <= 0:
            ev.append("UNPROTECTED_UNKNOWN_POSITION")
            return [{"type": "CLOSE", "reason": "NO_STOP_NO_STATE"}], None, True, ev
        ev.append("STATE_UNKNOWN_PROTECT_ONLY")
        return acts, PosState(b.ticket, "?", b.sl, b.sl, b.tp, b.volume, unknown_risk=True), True, ev

    new = replace(st)
    protect = st.unknown_risk
    s = b.side
    if b.volume > st.volume + EPS:
        ev.append("VOLUME_INCREASED_EXTERNALLY")
        protect = True
        new.volume = b.volume
    elif b.volume < st.volume - EPS:
        ev.append("MANUAL_PARTIAL_CLOSE")
        new.volume = b.volume
        new.partial_done = True
    if abs(b.tp - st.tp) > EPS:
        ev.append("MANUAL_TP_CHANGE")
        new.tp = b.tp
    if b.sl <= 0:
        ev.append("STOP_REMOVED")
        acts.append({"type": "MODIFY_SL", "sl": st.sl, "reason": "STOP_RESTORED"})
    elif abs(b.sl - st.sl) > EPS:
        if (b.sl - st.sl) * s > 0:
            ev.append("MANUAL_SL_TIGHTER")
            new.sl = b.sl
        elif sl_policy == "ACCEPT":
            ev.append("MANUAL_SL_WIDER_ACCEPTED")
            new.sl = b.sl
        else:
            ev.append("MANUAL_SL_WIDER_RESTORED")
            acts.append({"type": "MODIFY_SL", "sl": st.sl, "reason": "STOP_RESTORED"})
    return acts, new, protect, ev


def reconcile(positions: list[BrokerPos], states: dict[int, PosState], magic: int, symbol: str,
              sl_policy: str = "RESTORE"):
    """All positions. Returns (actions, states, protect_only, events)."""
    mine = sorted([p for p in positions if p.magic == magic and p.symbol == symbol], key=lambda p: p.ticket)
    acts, out, protect, ev = [], {}, False, []
    for p in positions:
        if p not in mine:
            ev.append(f"FOREIGN_POSITION:{p.ticket}")      # never touched
    if len(mine) > 1:
        keep, extra = mine[0], mine[1:]
        for x in extra:
            acts.append({"type": "CLOSE", "ticket": x.ticket, "reason": "DUPLICATE_POSITION"})
            ev.append(f"DUPLICATE_POSITION:{x.ticket}")
        mine = [keep]
    tickets = {p.ticket for p in mine} | set(states)
    for t in sorted(tickets):
        b = next((p for p in mine if p.ticket == t), None)
        a, st, pr, e = reconcile_one(b, states.get(t), sl_policy)
        acts += [dict(x, ticket=t) for x in a]
        ev += [f"{x}:{t}" for x in e]
        protect |= pr
        if st is not None:
            out[t] = st
    return acts, out, protect, ev


def resolve_intents(journal: list[dict], positions: list[BrokerPos], history_comments: list[str]):
    """Intents written before OrderSend and never confirmed. Each is resolved, never resent."""
    res = {}
    open_ids = {pc[0] for pc in (parse_comment(p.comment) for p in positions) if pc}
    hist_ids = {pc[0] for pc in (parse_comment(c) for c in history_comments) if pc}
    for it in journal:
        if it.get("status") != "SENT":
            continue
        d = it["decision_id"]
        res[d] = "FILLED_OPEN" if d in open_ids else "FILLED_CLOSED" if d in hist_ids else "NOT_FILLED"
    return res
