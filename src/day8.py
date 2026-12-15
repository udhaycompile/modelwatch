"""Day 8: promotion check + saved records + policy tests.

Run:  python src/day8.py
"""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from drift import inject
from policies import CONFIG, MODEL_SETTINGS, FEATURES, promotion_decision, run_policy, summarize
from records import save_run

s = pd.read_csv("data/processed/series.csv", index_col=0, parse_dates=True)["power_kw"]
split = json.loads(Path("results/split.json").read_text())
mon = json.loads(Path("results/monitor_config.json").read_text())
threshold = mon["threshold_mae"]
model0 = joblib.load("models/model_v1.joblib")
info0 = json.loads(Path("results/model_v1.json").read_text())

# ---------- 1. Promotion rule tests (AC-07) ----------
good, bad = {"mae": 4.0, "rmse": 6.0}, {"mae": 5.0, "rmse": 7.0}
assert promotion_decision({"mae": 4.0, "rmse": 6.0}, bad) is True, "both better = keep"
assert promotion_decision({"mae": 5.0, "rmse": 7.0}, bad) is True, "equal = keep"
assert promotion_decision({"mae": 4.0, "rmse": 8.0}, bad) is False, "worse RMSE = reject"
assert promotion_decision({"mae": 6.0, "rmse": 6.0}, bad) is False, "worse MAE = reject"
print("Promotion tests passed (worse on MAE or RMSE = rejected)")

# ---------- 2. Update the plan: inject at day 10, not day 7 ----------
plan = json.loads(Path("results/drift_plan.json").read_text())
plan["injection_after_days"] = 10
plan["revision_note"] = ("Day 8: injection moved from day 7 to day 10 so it does not line up "
                         "with the 7-day schedule. Done before any evaluation run.")
Path("results/drift_plan.json").write_text(json.dumps(plan, indent=2))

# ---------- 3. Demo run (4 weeks right after validation, NOT the final test) ----------
start = pd.Timestamp(split["validation"][1])
days = 28
inject_at = start + pd.Timedelta(days=plan["injection_after_days"])
fake = inject(s, "level_shift", inject_at)
print("Demo window:", start.date(), "| level shift (+20%) on", inject_at.date())

POLICIES = ["none", "scheduled", "triggered"]
outputs = {p: run_policy(p, fake, start, days, model0, threshold, info0) for p in POLICIES}
summary = pd.DataFrame([summarize(p, outputs[p], inject_at) for p in POLICIES])
print(summary.to_string(index=False))

attempts = pd.concat([o["events"] for o in outputs.values()], ignore_index=True)
attempts = attempts[attempts["event"].str.startswith(("promoted", "rejected"))]
print(attempts[["policy", "time", "event", "cand_mae", "inc_mae", "cand_rmse", "inc_rmse"]].to_string(index=False))

config = {
    "dataset": "UCI ElectricityLoadDiagrams20112014 (DOI 10.24432/C58C86, CC BY 4.0)",
    "series": json.loads(Path("results/series_info.json").read_text())["client"],
    "date_ranges": {"series": [str(s.index.min()), str(s.index.max())], "demo_window": [str(start), days],
                    "split": split},
    "features": FEATURES, "model": MODEL_SETTINGS, "policy_settings": CONFIG,
    "alert_threshold_mae": threshold,
    "scenario": {"type": "level_shift", "magnitude": "+20%", "injected_at": str(inject_at)},
    "random_seed": 42, "policies": POLICIES,
}
folder = save_run("demo_level_shift", config, outputs, summary)
print("Saved experiment records in", folder)

# ---------- 4. Policy tests (AC-06, AC-07, AC-08) ----------
by = summary.set_index("policy")
assert by.loc["none", "attempts"] == 0, "'none' must never retrain"
assert by.loc["scheduled", "attempts"] == 3, "scheduled: day 7, 14, 21"
for p in POLICIES:
    assert outputs[p]["daily"]["model_version"].iloc[0] == 1, "same starting model"
for p in ["scheduled", "triggered"]:
    a = attempts[attempts["policy"] == p]
    assert a["training_rows"].is_monotonic_increasing, p + ": window must keep growing"
    assert (a["training_cutoff"] <= a["time"] - pd.Timedelta(days=CONFIG["validation_days"])).all(), \
        p + ": training must stop before the validation window"
    ok = (a["cand_mae"] <= a["inc_mae"]) & (a["cand_rmse"] <= a["inc_rmse"])
    assert (ok == a["event"].str.startswith("promoted")).all(), p + ": promotion rule broken"
tr = attempts[attempts["policy"] == "triggered"]["time"].diff().dropna()
assert (tr >= pd.Timedelta(days=CONFIG["cooldown_days"])).all(), "cooldown broken"
for f in ["config.json", "predictions.csv", "daily_metrics.csv", "alerts.csv",
          "events.csv", "summary.csv", "model_versions.json"]:
    assert (folder / f).exists(), f + " missing"
print("Policy tests passed (same start, growing window, no peeking, rule, cooldown, files)")

# ---------- 5. Rerun test (same settings = same answer) ----------
again = run_policy("scheduled", fake, start, days, model0, threshold, info0)
assert np.allclose(again["daily"]["mae"], outputs["scheduled"]["daily"]["mae"]), "rerun differs!"
print("Rerun test passed (same settings give the same result)")
