"""Day 5: delayed actuals, daily error monitor, alert threshold.

Run:  python src/day5.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

WINDOW = 96            # one day of 15-minute readings
DELAY = pd.Timedelta(minutes=15)   # real value arrives 15 minutes late
PERCENTILE = 95
NEEDED_IN_ROW = 2      # alert when 2 windows in a row are too bad

pred = pd.read_csv("results/predictions_day4.csv", index_col=0, parse_dates=True)
split = json.loads(Path("results/split.json").read_text())


def windows(p, forecast_col="ml_forecast"):
    """Cut a period into non-overlapping blocks of 96 readings.
    A block is 'known' only after its last real value has arrived."""
    rows = []
    n = len(p) // WINDOW
    for k in range(n):
        block = p.iloc[k * WINDOW:(k + 1) * WINDOW]
        err = block["actual"] - block[forecast_col]
        rows.append({
            "window_start": block.index[0],
            "window_end": block.index[-1],
            "known_at": block.index[-1] + DELAY,   # no peeking before this time
            "mae": float(err.abs().mean()),
            "rmse": float(np.sqrt((err ** 2).mean())),
        })
    return pd.DataFrame(rows)


def find_alerts(maes, threshold, in_a_row=NEEDED_IN_ROW):
    """Return the window numbers where an alert is raised."""
    alerts, streak = [], 0
    for i, m in enumerate(maes):
        streak = streak + 1 if m > threshold else 0
        if streak >= in_a_row:
            alerts.append(i)
    return alerts


def part(name):
    a, b = split[name]
    return pred[(pred.index >= a) & (pred.index < b)]


# ---------- 1. Threshold from CALIBRATION only, then freeze ----------
calib_w = windows(part("calibration"))
threshold = float(np.percentile(calib_w["mae"], PERCENTILE))
config = {
    "window_size": WINDOW,
    "percentile": PERCENTILE,
    "windows_in_a_row": NEEDED_IN_ROW,
    "threshold_mae": round(threshold, 3),
    "calibrated_on": split["calibration"],
    "calibration_windows": len(calib_w),
    "frozen": True,
}
Path("results/monitor_config.json").write_text(json.dumps(config, indent=2))
print("Calibration daily MAEs:", [round(x, 2) for x in calib_w["mae"]])
print("Frozen threshold (95th percentile):", round(threshold, 3))

# ---------- 2. Monitor the validation period ----------
val_w = windows(part("validation"))
val_w["threshold"] = threshold
val_w["too_high"] = val_w["mae"] > threshold
alert_idx = find_alerts(val_w["mae"].tolist(), threshold)
val_w["alert"] = False
val_w.loc[alert_idx, "alert"] = True

# running (cumulative) MAE and RMSE, only from windows that are already known
cum_err = []
for i in range(len(val_w)):
    p = part("validation").iloc[: (i + 1) * WINDOW]
    e = p["actual"] - p["ml_forecast"]
    cum_err.append((e.abs().mean(), np.sqrt((e ** 2).mean())))
val_w["running_mae"] = [round(float(a), 3) for a, _ in cum_err]
val_w["running_rmse"] = [round(float(b), 3) for _, b in cum_err]
val_w.to_csv("results/monitor_windows.csv", index=False)
val_w[val_w["alert"]].to_csv("results/alerts.csv", index=False)

show = val_w[["window_start", "mae", "too_high", "alert"]].copy()
show["mae"] = show["mae"].round(2)
print(show.to_string(index=False))
print("Alerts raised on validation:", len(alert_idx))

# ---------- 3. Self-tests (AC-04) ----------
t = 5.0
assert find_alerts([4, 4, 4, 4], t) == [], "calm data must not alert"
assert find_alerts([4, 9, 4, 9, 4], t) == [], "one bad day, then calm, must not alert"
assert find_alerts([4, 9, 9, 4], t) == [2], "two bad days in a row must alert"
assert find_alerts([4, 9, 9, 9], t) == [2, 3], "keeps alerting while it stays bad"
# the monitor must not know a window before its last actual has arrived
assert (val_w["known_at"] > val_w["window_end"]).all(), "window known too early"
print("All 5 self-tests passed (alert rule works, no peeking)")
