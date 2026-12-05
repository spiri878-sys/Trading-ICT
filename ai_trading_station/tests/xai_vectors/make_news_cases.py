"""Writes news_phase_cases.csv: event phase at offset (seconds after the event), expected BY HAND.
Defaults: preparation 60 min, before 15, after 5, stabilizing until 15. Shared by pytest and XAI_SelfTest.mq5."""
import csv
from pathlib import Path

T = 1796205600
cases = [
    ("far_before", -3601, "NONE"), ("prep_start", -3600, "PREPARATION"), ("prep_end", -901, "PREPARATION"),
    ("pre_start", -900, "PRE_EVENT"), ("pre_last", -1, "PRE_EVENT"), ("shock_start", 0, "SHOCK"),
    ("shock_last", 299, "SHOCK"), ("stabil_start", 300, "STABILIZING"), ("stabil_last", 899, "STABILIZING"),
    ("after_stabil", 900, "NONE"),
]
with open(Path(__file__).parent / "news_phase_cases.csv", "w", newline="") as f:
    w = csv.writer(f, delimiter=";", lineterminator="\r\n")
    w.writerow(["name", "event", "now", "expected"])
    for n, d, e in cases:
        w.writerow([n, T, T + d, e])
print(f"{len(cases)} news phase cases")
