"""Writes quality_cases.csv. Expected status/reasons are written BY HAND. Bars encoded as t:o:h:l:c|t:o:h:l:c...
Shared by pytest and the MT5 script XAI_SelfTest.mq5. Run: python tests/xai_vectors/make_quality_cases.py"""
import calendar, csv
from pathlib import Path

T0 = calendar.timegm((2026, 12, 2, 8, 0, 0))   # Wednesday, market open
TF = 300                                       # M5


def series(n=60, start=T0, tf=TF):
    out, p = [], 2650.0
    for i in range(n):
        o = p; c = p + (0.5 if i % 2 == 0 else -0.3)
        out.append([start + i * tf, o, max(o, c) + 0.2, min(o, c) - 0.2, c]); p = c
    return out


def enc(b):
    return "|".join(":".join(f"{v:.2f}" if k else str(int(v)) for k, v in enumerate(x)) for x in b)


def now_after(b, bars_late=0):
    return b[-1][0] + TF + bars_late * TF + 10


cases = []
b = series(); cases.append(("clean", b, now_after(b), 1, "VALID", ""))
b = series(10); cases.append(("too_few_bars", b, now_after(b), 1, "INVALID", "INSUFFICIENT_BARS"))
b = series(); b[5][2] = b[5][4] - 1; cases.append(("high_below_close", b, now_after(b), 1, "INVALID", "OHLC_INCONSISTENT"))
b = series(); b[7][3] = 0; cases.append(("zero_low", b, now_after(b), 1, "INVALID", "NONPOSITIVE_PRICE"))
b = series(); b[10][0], b[11][0] = b[11][0], b[10][0]; cases.append(("time_not_ascending", b, now_after(b), 1, "INVALID", "TIME_ORDER"))
b = series(); del b[20]; cases.append(("one_missing_bar_ok", b, now_after(b), 1, "VALID", ""))
b = series(); del b[20:22]; cases.append(("two_missing_degraded", b, now_after(b), 1, "DEGRADED", "MISSING_BARS"))
b = series(); del b[10:18]; cases.append(("many_missing_invalid", b, now_after(b), 1, "INVALID", "MISSING_BARS_SEVERE"))
b = series(20) + [[x[0] + 48 * 3600 + 20 * TF] + x[1:] for x in series(20)]
cases.append(("weekend_gap_ignored", b, now_after(b), 1, "VALID", ""))
MID = calendar.timegm((2026, 12, 3, 0, 0, 0))             # server midnight
b = [x for x in series(80, MID - 40 * TF) if not (MID - 2 * 60 <= x[0] < MID + 3600)]
cases.append(("daily_break_across_midnight_ignored", b, now_after(b), 1, "VALID", ""))
b = [x for x in series(80, MID + 3600) if not (MID + 3 * 3600 <= x[0] < MID + 4 * 3600)]   # same server day
cases.append(("one_hour_hole_inside_the_day", b, now_after(b), 1, "INVALID", "MISSING_BARS_SEVERE"))
FRI = calendar.timegm((2026, 12, 4, 0, 0, 0))             # Friday, server day
D1 = [[FRI - (59 - i) * 86400, 2650.0, 2655.0, 2645.0, 2651.0] for i in range(60)]
D1 = [x for x in D1 if (x[0] // 86400 + 3) % 7 < 5]                       # trading days only
cases.append(("monday_d1_last_bar_is_friday", D1, calendar.timegm((2026, 12, 7, 10, 0, 0)), 1, "VALID", "", 86400))
cases.append(("wednesday_d1_last_bar_friday_is_old", D1, calendar.timegm((2026, 12, 9, 10, 0, 0)), 1, "STALE", "LAST_BAR_OLD", 86400))
M30 = series(60, MID - 60 * 1800, 1800)
cases.append(("m30_after_daily_break", M30, MID + 3600 + 15 * 60, 1, "VALID", "", 1800))
cases.append(("m30_old_in_the_day", M30, MID + 3600 + 75 * 60, 1, "STALE", "LAST_BAR_OLD", 1800))
b = series(); b[-1][2] += 20; cases.append(("spike_last_bar", b, now_after(b), 1, "DEGRADED", "SPIKE"))
b = series(); b[5][2] += 20; cases.append(("old_spike_ignored", b, now_after(b), 1, "VALID", ""))
b = series(); cases.append(("last_bar_old", b, now_after(b, 3), 1, "STALE", "LAST_BAR_OLD"))
b = series(); cases.append(("old_but_market_closed", b, now_after(b, 30), 0, "VALID", ""))
b = series()
for x in b[-5:]:
    x[1] = x[2] = x[3] = x[4] = b[-6][4]
cases.append(("frozen_price", b, now_after(b), 1, "STALE", "FROZEN_PRICE"))
b = series(); b[-1][2] += 20; cases.append(("stale_and_spike", b, now_after(b, 4), 1, "STALE", "LAST_BAR_OLD,SPIKE"))

with open(Path(__file__).with_name("quality_cases.csv"), "w", newline="") as f:
    w = csv.writer(f, delimiter=";", lineterminator="\r\n")
    w.writerow(["name", "tf_sec", "now", "market_open", "expected", "reasons", "bars"])
    for name, bars, now, mo, exp, rs, *tf in cases:
        w.writerow([name, tf[0] if tf else TF, now, mo, exp, rs, enc(bars)])
print(f"{len(cases)} quality cases")
