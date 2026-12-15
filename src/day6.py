"""Day 6: drift check (PSI) and fake drift scenarios.

Run:  python src/day6.py
"""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from drift import inject, make_features, psi

FEATURES = ["lag_1", "lag_96", "lag_672", "hour", "weekday"]
SCENARIOS = ["level_shift", "variability_shift", "pattern_shift"]
WEEK = 672

s = pd.read_csv("data/processed/series.csv", index_col=0, parse_dates=True)["power_kw"]
split = json.loads(Path("results/split.json").read_text())
cfg = json.loads(Path("results/monitor_config.json").read_text())
model = joblib.load("models/model_v1.joblib")
threshold = cfg["threshold_mae"]

# ---------- 1. Fixed reference = the training weeks ----------
ref = s[(s.index >= split["train"][0]) & (s.index < split["train"][1])]
print("Reference weeks:", split["train"][0][:10], "to", split["train"][1][:10], "|", len(ref), "readings")

# ---------- 2. Write the PLAN for Day 10 now (before seeing any results) ----------
plan = {
    "evaluation_length_weeks": 4,
    "injection_after_days": 7,
    "start_points": ["2011-06-06", "2012-06-04", "2013-06-03"],
    "scenarios": {
        "level_shift": "+20% after the injection point",
        "variability_shift": "+30% deviation from the past-96-step average",
        "pattern_shift": "daily pattern moves 4 steps (1 hour) later",
    },
    "random_seed": "not needed (no randomness)",
    "note": "Chosen and recorded before running any comparison.",
}
Path("results/drift_plan.json").write_text(json.dumps(plan, indent=2))

# ---------- 3. Demo on the VALIDATION weeks (not the final test) ----------
v_start = pd.Timestamp(split["validation"][0])
v_end = pd.Timestamp(split["validation"][1])
inject_at = v_start + pd.Timedelta(days=7)
print("Demo: drift is injected on", inject_at.date(), "inside the validation weeks")

# real data should NOT look drifted
clean_psi = psi(ref, s[(s.index >= v_start) & (s.index < inject_at)].iloc[-WEEK:])
print("PSI on real data before injection:", round(clean_psi, 3), "(should be small)")

rows = []
for name in SCENARIOS:
    fake = inject(s, name, inject_at)
    part = fake[(fake.index >= v_start - pd.Timedelta(days=8)) & (fake.index < v_end)]

    # --- PSI on the last 7 days, checked at the end of each day ---
    psi_after = []
    for end in pd.date_range(inject_at + pd.Timedelta(days=1), v_end, freq="D"):
        win = fake[(fake.index < end)].iloc[-WEEK:]
        psi_after.append(psi(ref, win))

    # --- model error per day, using the frozen Day 5 threshold ---
    f = make_features(fake)
    f = f[(f.index >= inject_at) & (f.index < v_end)]
    err = (f["target"] - model.predict(f[FEATURES])).abs()
    daily = [err.iloc[i:i + 96].mean() for i in range(0, len(err) - 95, 96)]
    streak, alert_day = 0, None
    for d, m in enumerate(daily):
        streak = streak + 1 if m > threshold else 0
        if streak >= 2:
            alert_day = d + 1
            break

    rows.append({
        "scenario": name,
        "PSI_max_after": round(max(psi_after), 3),
        "drift_flag": "YES" if max(psi_after) > 0.25 else ("small" if max(psi_after) > 0.10 else "no"),
        "MAE_first_day": round(daily[0], 2),
        "MAE_last_day": round(daily[-1], 2),
        "alert_on_day": alert_day if alert_day else "never",
    })

table = pd.DataFrame(rows)
print(table.to_string(index=False))
table.to_csv("results/drift_demo.csv", index=False)

# ---------- 4. Self-tests ----------
rng = np.random.default_rng(0)
a = rng.normal(100, 10, 5000)
assert psi(a, rng.normal(100, 10, 5000)) < 0.1, "same data must give a small PSI"
assert psi(a, rng.normal(120, 10, 5000)) > 0.25, "a big shift must give a big PSI"
x = inject(s, "level_shift", inject_at)
assert (x[x.index < inject_at] == s[s.index < inject_at]).all(), "before the start nothing may change"
assert np.allclose(x[x.index >= inject_at], s[s.index >= inject_at] * 1.2), "level shift must be +20%"
print("All 3 self-tests passed (PSI works, injection changes only a copy)")
