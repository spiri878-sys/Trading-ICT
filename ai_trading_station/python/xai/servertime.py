"""MT5 server time <-> UTC (defect A1). ONE convention for the whole system: every timestamp inside Python is UTC.

MT5 returns bar and tick times as the SERVER's wall clock encoded as epoch seconds. Most brokers (very likely
Vantage too, TO BE VERIFIED on the VPS with `infer_rule` and `live_check`) run the server on "New York close" time:
server = New York local time + 7 h, i.e. GMT+2 in winter and GMT+3 in summer, switching on the US daylight-saving
dates. Other possible rules: EU daylight-saving dates (GMT+2/+3 switching on the European dates) or a fixed offset.

Rules (`ServerClock(rule)`):
  "NY_CLOSE"        server wall clock = America/New_York wall clock + 7 h      (default)
  "EU_DST"          server wall clock = Europe/Athens (GMT+2/+3, EU dates)
  "FIXED:+7200"     fixed offset in seconds
  any IANA zone     e.g. "Etc/GMT-2"
A wrong rule shifts sessions, days and the daily bias by 1-3 hours: so the Brain verifies the rule on the live tick
(`live_check`) and refuses new entries when it does not match (uncertainty = no trade).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

NY_SHIFT = 7 * 3600


@dataclass(frozen=True)
class ServerClock:
    rule: str = "NY_CLOSE"

    def _zone(self) -> str:
        if self.rule == "NY_CLOSE":
            return "America/New_York"
        if self.rule == "EU_DST":
            return "Europe/Athens"
        return self.rule

    def to_utc(self, server_secs) -> pd.DatetimeIndex:
        """Server wall-clock epoch seconds -> UTC DatetimeIndex. The few non-existent/ambiguous wall-clock times at a
        DST change fall on a weekend for NY_CLOSE (Sunday 01:00-03:00 New York); they are shifted, not invented."""
        s = np.asarray(server_secs, dtype="int64")
        if self.rule.startswith("FIXED:"):
            off = int(self.rule.split(":")[1])
            return pd.to_datetime(s - off, unit="s", utc=True)
        shift = NY_SHIFT if self.rule == "NY_CLOSE" else 0
        wall = pd.to_datetime(s - shift, unit="s")
        loc = wall.tz_localize(self._zone(), ambiguous=np.zeros(len(wall), bool), nonexistent="shift_forward")
        return loc.tz_convert("UTC")

    def offset_at(self, utc_ts: pd.Timestamp) -> int:
        """server - UTC in seconds at a UTC instant."""
        utc_ts = pd.Timestamp(utc_ts)
        utc_ts = utc_ts.tz_localize("UTC") if utc_ts.tzinfo is None else utc_ts.tz_convert("UTC")
        if self.rule.startswith("FIXED:"):
            return int(self.rule.split(":")[1])
        loc = utc_ts.tz_convert(self._zone())
        off = int(loc.utcoffset().total_seconds())
        return off + (NY_SHIFT if self.rule == "NY_CLOSE" else 0)

    def server_secs_index(self, utc_index) -> np.ndarray:
        """UTC DatetimeIndex -> server wall-clock epoch seconds (vectorised; inverse of to_utc)."""
        idx = pd.DatetimeIndex(utc_index)
        idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
        if self.rule.startswith("FIXED:"):
            return idx.as_unit("s").asi8 + int(self.rule.split(":")[1])
        wall = idx.tz_convert(self._zone()).tz_localize(None).as_unit("s").asi8
        return wall + (NY_SHIFT if self.rule == "NY_CLOSE" else 0)

    def server_secs(self, utc_ts: pd.Timestamp) -> int:
        """UTC instant -> server wall-clock epoch seconds (for MT5 functions that take server times)."""
        return int(pd.Timestamp(utc_ts).timestamp()) + self.offset_at(utc_ts)


def live_check(clock: ServerClock, tick_server_secs: int, utc_now: float, max_tick_age_s: int = 120) -> dict:
    """Compare the rule with the live market. diff = last tick (server clock) - PC clock (UTC, NTP-synchronised).
    OK            diff = expected offset (within max_tick_age_s: fresh tick, rule right);
    MISMATCH      diff is a plausible offset on a half-hour grid but not the expected one (fresh tick, rule wrong);
    UNVERIFIABLE  anything else (old tick: market closed, daily break): the check is repeated later.
    A MISMATCH must stop new entries."""
    expected = clock.offset_at(pd.Timestamp(utc_now, unit="s", tz="UTC"))
    diff = tick_server_secs - utc_now
    if abs(diff - expected) <= max_tick_age_s:
        return {"status": "OK", "expected_s": expected, "measured_s": expected, "tick_age_s": round(expected - diff)}
    grid = round(diff / 1800.0) * 1800
    if -12 * 3600 <= grid <= 14 * 3600 and abs(diff - grid) <= max_tick_age_s:
        return {"status": "MISMATCH", "expected_s": expected, "measured_s": int(grid)}
    return {"status": "UNVERIFIABLE", "expected_s": expected, "why": "ultimo tick vecchio (mercato chiuso o pausa)"}


def infer_rule(server_index_secs, gap_hours: float = 30.0) -> dict:
    """Evidence from the broker's own history (H1 or M15 bars, SERVER times): the time of day of the first bar of
    every week. Spot gold reopens on Sunday at a fixed New York time in every season, so in server time:
      NY_CLOSE  same hour in every week of the year;
      EU_DST    same hour in normal weeks, 1 hour different in the 2-3 weeks per year when the US and EU
                daylight-saving dates disagree (March, late October/early November);
      FIXED     1 hour different between US summer and US winter.
    Returns the hours seen and the rule consistent with them, or AMBIGUOUS. Never guesses silently."""
    s = np.sort(np.asarray(server_index_secs, dtype="int64"))
    if len(s) < 100:
        return {"rule": "AMBIGUOUS", "why": "storico troppo corto"}
    opens = s[1:][np.diff(s) > gap_hours * 3600]
    if len(opens) < 8:
        return {"rule": "AMBIGUOUS", "why": "meno di 8 riaperture settimanali"}
    rows = []
    for o in opens:
        wall = pd.Timestamp(int(o), unit="s")
        utc_guess = pd.Timestamp(int(o) - 7200, unit="s", tz="UTC")           # only to classify the season
        rows.append((wall.hour + wall.minute / 60, bool(utc_guess.tz_convert("America/New_York").dst()),
                     bool(utc_guess.tz_convert("Europe/Athens").dst())))
    r = pd.DataFrame(rows, columns=["hour", "us_dst", "eu_dst"])
    r["hour"] = r["hour"].where(r["hour"] >= 12, r["hour"] + 24)               # 23:00 and 00:00 are 1 h apart
    split = r.us_dst != r.eu_dst
    norm = r[~split]
    med = lambda x: round(float(x.median()) % 24, 2) if len(x) else None      # noqa: E731
    out = {"weekly_opens": len(r), "open_hour_us_summer": med(norm.loc[norm.us_dst, "hour"]),
           "open_hour_us_winter": med(norm.loc[~norm.us_dst, "hour"]), "weeks_us_eu_differ": int(split.sum()),
           "open_hour_split_weeks": med(r.loc[split, "hour"])}
    hs, hw = norm.loc[norm.us_dst, "hour"].median(), norm.loc[~norm.us_dst, "hour"].median()
    if np.isnan(hs) or np.isnan(hw):
        out.update(rule="AMBIGUOUS", why="manca una delle due stagioni nello storico")
    elif abs(hs - hw) >= 0.5:
        out.update(rule="FIXED", why="la riapertura si sposta di 1 ora tra estate e inverno USA: offset fisso, "
                                     "valore da leggere con live_check")
    elif not split.any():
        out.update(rule="NY_CLOSE_OR_EU_DST", why="stessa ora in tutte le stagioni; nessuna settimana marzo/novembre "
                                                  "per distinguere NY_CLOSE da EU_DST")
    elif abs(r.loc[split, "hour"].median() - hs) < 0.5:
        out.update(rule="NY_CLOSE", why="stessa ora server in ogni settimana, anche quando le date USA/UE differiscono")
    else:
        out.update(rule="EU_DST", why="stessa ora nelle settimane normali, 1 ora diversa a marzo/novembre")
    return out
