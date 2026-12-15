"""Day 3: time split, features, 'copy the past' baseline.

Run:  python src/day3.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

STEPS_DAY = 96        # 15-minute readings in one day
STEPS_WEEK = 96 * 7

s = pd.read_csv("data/processed/series.csv", index_col=0, parse_dates=True)["power_kw"]
Path("results").mkdir(exist_ok=True)

# ---------- 1. Fixed time split (SRS section 6) ----------
start = s.index.min()
train_end = start + pd.Timedelta(weeks=8)
calib_end = train_end + pd.Timedelta(weeks=2)
valid_end = calib_end + pd.Timedelta(weeks=2)
split = {
    "train": [str(start), str(train_end)],
    "calibration": [str(train_end), str(calib_end)],
    "validation": [str(calib_end), str(valid_end)],
    "evaluation": "NOT USED YET - kept for Day 10",
}
Path("results/split.json").write_text(json.dumps(split, indent=2))
print("Split saved to results/split.json")

# ---------- 2. Features: only the PAST ----------
df = pd.DataFrame({"target": s})
df["lag_1"] = s.shift(1)               # 15 minutes ago
df["lag_96"] = s.shift(STEPS_DAY)      # same time yesterday
df["lag_672"] = s.shift(STEPS_WEEK)    # same time last week
df["hour"] = s.index.hour + s.index.minute / 60
df["weekday"] = s.index.weekday
df = df.dropna()
df.to_csv("data/processed/features.csv")

# ---------- 3. Leak test (AC-02) ----------
assert df.index.is_monotonic_increasing, "rows are shuffled!"
i = 1000
t = df.index[i]
assert df["lag_1"].iloc[i] == s.loc[t - pd.Timedelta(minutes=15)], "lag_1 sees wrong time"
assert df["lag_96"].iloc[i] == s.loc[t - pd.Timedelta(days=1)], "lag_96 sees wrong time"
print("Leak test passed: features use only the past")


# ---------- 4. Baseline score ----------
def score(a, p):
    e = a - p
    return round(float(e.abs().mean()), 2), round(float(np.sqrt((e ** 2).mean())), 2)


rows = {}
for name, col in [("copy 15 min ago", "lag_1"),
                  ("copy yesterday", "lag_96"),
                  ("copy last week", "lag_672")]:
    rows[name] = {}
    for part, (a, b) in {"train": split["train"], "calibration": split["calibration"],
                         "validation": split["validation"]}.items():
        d = df[(df.index >= a) & (df.index < b)]
        d = d.dropna(subset=[col])
        mae, rmse = score(d["target"], d[col]) if len(d) else (None, None)
        rows[name][f"{part}_MAE"] = mae
        rows[name][f"{part}_RMSE"] = rmse

result = pd.DataFrame(rows).T
print(result.to_string())
result.to_csv("results/baseline_scores.csv")
print("Saved results/baseline_scores.csv")
