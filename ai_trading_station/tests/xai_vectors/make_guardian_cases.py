"""guardian_cases.csv and reconcile_cases.csv. Expected actions written BY HAND; shared with XAI_SelfTest.mq5.
Expected format: ACTION[:value] joined by ',' (e.g. "PARTIAL:0.05,MODIFY_SL:2652.40")."""
import csv
from pathlib import Path

H = Path(__file__).parent
G = dict(side=1, entry=2650.00, sl=2640.00, tp=2680.00, volume=0.10, initial_sl=2640.00, bars_open=5,
         partial_done=0, be_done=0, bid=2655.00, ask=2655.20, point=0.01, atr=3.00, stops_level_points=10,
         freeze_level_points=0, vol_min=0.01, vol_step=0.01, swing=0, invalidated=0, news_phase="NONE",
         news_policy="BE_BEFORE", profile="STANDARD")
T = dict(profile="TREND_H4", atr=8.00)
I = dict(profile="INTRADAY_3R")             # INTRADAY_3R: fixed stop/target, closed after 48 M15 bars      # TREND_H4: atr = ATR(14) H4, trailing 3 x ATR from the start
GC = [  # R = 10. bid 2655 = +0.5R
    ("nothing_to_do_at_half_r", {}, ""),
    ("stop_missing_restored", dict(sl=0), "MODIFY_SL:2640.00"),
    ("stop_missing_price_below_initial", dict(sl=0, bid=2639.00, ask=2639.20), "CLOSE:STOP_MISSING_CANNOT_RESTORE"),
    ("stop_not_executed_gap", dict(bid=2638.00, ask=2638.20), "CLOSE:STOP_NOT_EXECUTED"),
    ("invalidated", dict(invalidated=1), "CLOSE:INVALIDATED"),
    ("time_stop", dict(bars_open=48, bid=2652.00, ask=2652.20), "CLOSE:TIME_STOP"),
    ("time_stop_not_when_in_profit", dict(bars_open=48, bid=2656.00, ask=2656.20), ""),
    ("break_even_at_1r", dict(bid=2660.00, ask=2660.20), "MODIFY_SL:2650.30"),
    ("partial_and_be_at_1_5r", dict(bid=2665.00, ask=2665.20), "PARTIAL:0.05,MODIFY_SL:2650.30"),
    ("partial_already_done", dict(bid=2665.00, ask=2665.20, partial_done=1, sl=2650.30), ""),
    ("partial_skipped_min_volume", dict(bid=2665.00, ask=2665.20, volume=0.01), "NOTE:PARTIAL_SKIPPED_MIN_VOLUME,MODIFY_SL:2650.30"),
    ("trail_atr_at_2r", dict(bid=2670.00, ask=2670.20, partial_done=1, sl=2650.30), "MODIFY_SL:2666.40"),
    ("trail_swing_tighter", dict(bid=2670.00, ask=2670.20, partial_done=1, sl=2650.30, swing=2668.00), "MODIFY_SL:2667.80"),
    ("trail_never_widens", dict(bid=2670.00, ask=2670.20, partial_done=1, sl=2668.00), ""),
    ("tiny_improvement_skipped", dict(bid=2670.00, ask=2670.20, partial_done=1, sl=2666.35), ""),
    ("freeze_level_blocks", dict(bid=2660.00, ask=2660.20, sl=2640.00, freeze_level_points=2500), "NOTE:FREEZE_LEVEL"),
    ("news_close_before", dict(news_phase="PRE_EVENT", news_policy="CLOSE_BEFORE"), "CLOSE:NEWS_CLOSE_BEFORE"),
    ("news_be_before", dict(news_phase="PRE_EVENT"), "MODIFY_SL:2650.30"),
    ("news_hold", dict(news_phase="PRE_EVENT", news_policy="HOLD"), ""),
    ("sell_break_even", dict(side=-1, entry=2650.00, sl=2660.00, tp=2620.00, initial_sl=2660.00, bid=2639.80, ask=2640.00), "MODIFY_SL:2649.70"),
    ("sell_trail", dict(side=-1, entry=2650.00, sl=2649.70, tp=2620.00, initial_sl=2660.00, bid=2629.80, ask=2630.00, partial_done=1), "MODIFY_SL:2633.60"),
    ("trend_trail_from_start", dict(T, bid=2665.00, ask=2665.20), "MODIFY_SL:2641.00"),
    ("trend_no_be_no_partial", dict(T, bid=2660.00, ask=2660.20), ""),
    ("trend_no_time_stop", dict(T, bars_open=200, bid=2652.00, ask=2652.20), ""),
    ("trend_keeps_news_be_before", dict(T, news_phase="PRE_EVENT"), "MODIFY_SL:2650.30"),
    ("trend_keeps_news_close_before", dict(T, news_phase="PRE_EVENT", news_policy="CLOSE_BEFORE"), "CLOSE:NEWS_CLOSE_BEFORE"),
    ("trend_sell_trail", dict(T, side=-1, entry=2650.00, sl=2660.00, tp=2570.00, initial_sl=2660.00, bid=2629.80, ask=2630.00), "MODIFY_SL:2654.00"),
    ("trend_never_widens", dict(T, bid=2665.00, ask=2665.20, sl=2645.00), ""),
    ("intraday_no_be_no_partial_no_trail", dict(I, bid=2675.00, ask=2675.20), ""),
    ("intraday_time_stop_even_in_profit", dict(I, bars_open=48, bid=2665.00, ask=2665.20), "CLOSE:TIME_STOP"),
    ("intraday_before_time_stop", dict(I, bars_open=47, bid=2645.00, ask=2645.20), ""),
    ("intraday_keeps_news_be_before", dict(I, news_phase="PRE_EVENT"), "MODIFY_SL:2650.30"),
    ("intraday_stop_missing_restored", dict(I, sl=0), "MODIFY_SL:2640.00"),
]
with open(H / "guardian_cases.csv", "w", newline="") as f:
    w = csv.writer(f, delimiter=";", lineterminator="\r\n")
    w.writerow(["name", "expected"] + list(G))
    for n, ov, e in GC:
        r = dict(G, **ov)
        w.writerow([n, e] + [r[k] for k in G])

R = dict(b_present=1, b_side=1, b_volume=0.10, b_entry=2650.00, b_sl=2640.00, b_tp=2680.00, b_comment="X|D1A2B3|2640.00",
         s_present=1, s_initial_sl=2640.00, s_sl=2640.00, s_tp=2680.00, s_volume=0.10, policy="RESTORE")
RC = [  # expected: actions | protect | events
    ("in_sync", {}, "|0|"),
    ("closed_while_away", dict(b_present=0), "|0|CLOSED_WHILE_AWAY"),
    ("rebuilt_from_comment", dict(s_present=0), "|0|STATE_REBUILT_FROM_COMMENT"),
    ("rebuilt_and_stop_restored", dict(s_present=0, b_sl=0), "MODIFY_SL:2640.00|0|STATE_REBUILT_FROM_COMMENT"),
    ("unknown_with_stop_protect_only", dict(s_present=0, b_comment="manual"), "|1|STATE_UNKNOWN_PROTECT_ONLY"),
    ("unknown_without_stop_closed", dict(s_present=0, b_comment="", b_sl=0), "CLOSE:NO_STOP_NO_STATE|1|UNPROTECTED_UNKNOWN_POSITION"),
    ("manual_sl_tighter_accepted", dict(b_sl=2645.00), "|0|MANUAL_SL_TIGHTER"),
    ("manual_sl_wider_restored", dict(b_sl=2630.00), "MODIFY_SL:2640.00|0|MANUAL_SL_WIDER_RESTORED"),
    ("manual_sl_wider_accepted_policy", dict(b_sl=2630.00, policy="ACCEPT"), "|0|MANUAL_SL_WIDER_ACCEPTED"),
    ("stop_removed_restored", dict(b_sl=0), "MODIFY_SL:2640.00|0|STOP_REMOVED"),
    ("manual_partial_close", dict(b_volume=0.05), "|0|MANUAL_PARTIAL_CLOSE"),
    ("volume_added_externally", dict(b_volume=0.20), "|1|VOLUME_INCREASED_EXTERNALLY"),
    ("manual_tp_change", dict(b_tp=2690.00), "|0|MANUAL_TP_CHANGE"),
    ("sell_tighter_is_lower", dict(b_side=-1, b_sl=2655.00, s_sl=2660.00, s_initial_sl=2660.00, b_comment="X|D9|2660.00"), "|0|MANUAL_SL_TIGHTER"),
]
with open(H / "reconcile_cases.csv", "w", newline="") as f:
    w = csv.writer(f, delimiter=";", lineterminator="\r\n")
    w.writerow(["name", "expected"] + list(R))
    for n, ov, e in RC:
        r = dict(R, **ov)
        w.writerow([n, e] + [r[k] for k in R])
print(len(GC), "guardian,", len(RC), "reconcile cases")
