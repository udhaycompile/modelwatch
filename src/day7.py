"""Day 7: run the 3 policies on a DEMO window and test the rules.

Run:  python src/day7.py
"""
import json
from pathlib import Path

import joblib
import pandas as pd

from drift import inject
from policies import CONFIG, decide, run_policy, summarize

s = pd.read_csv("data/processed/series.csv", index_col=0, parse_dates=True)["power_kw"]
split = json.loads(Path("results/split.json").read_text())
threshold = json.loads(Path("results/monitor_config.json").read_text())["threshold_mae"]
model0 = joblib.load("models/model_v1.joblib")

# ---------- 1. Self-tests of the rules (no data needed) ----------
t0 = pd.Timestamp("2011-04-01")
day = pd.Timedelta(days=1)
assert decide("none", t0 + 30 * day, t0, 9, t0)[0] is False, "'none' must never retrain"
assert decide("scheduled", t0 + 6 * day, t0, 0, t0)[0] is False, "too early for scheduled"
assert decide("scheduled", t0 + 7 * day, t0, 0, t0) == (True, "scheduled"), "7 days = retrain"
assert decide("triggered", t0 + 3 * day, t0, 1, t0)[0] is False, "1 bad day is not enough"
assert decide("triggered", t0 + 3 * day, t0, 2, t0) == (True, "alert"), "2 bad days = retrain"
assert decide("triggered", t0 + 3 * day, t0, 2, t0 + 5 * day) == (False, "suppressed_by_cooldown")
print("Rule tests passed (never / 7 days / alert / cooldown)")

# ---------- 2. Demo run on the 4 weeks right AFTER validation (not the final test) ----------
start = pd.Timestamp(split["validation"][1])
days = 28
inject_at = start + pd.Timedelta(days=7)
fake = inject(s, "level_shift", inject_at)       # a copy; raw data is untouched
print("Demo window:", start.date(), "for", days, "days | level shift (+20%) on", inject_at.date())

all_preds, all_daily, all_events, rows = [], [], [], []
for policy in ["none", "scheduled", "triggered"]:
    p, d, e = run_policy(policy, fake, start, days, model0, threshold, inject_at)
    all_preds.append(p); all_daily.append(d); all_events.append(e)
    rows.append(summarize(policy, p, d, e, inject_at))
    print("finished:", policy)

summary = pd.DataFrame(rows)
events = pd.concat(all_events, ignore_index=True)
daily = pd.concat(all_daily, ignore_index=True)
print(summary.to_string(index=False))
print(events.to_string(index=False))
Path("results").mkdir(exist_ok=True)
summary.to_csv("results/day7_demo_summary.csv", index=False)
events.to_csv("results/day7_demo_events.csv", index=False)
daily.to_csv("results/day7_demo_daily.csv", index=False)

# ---------- 3. Checks on the run ----------
by = {r["policy"]: r for r in rows}
assert by["none"]["retrains"] == 0, "'none' retrained!"
assert by["scheduled"]["retrains"] == 3, "scheduled should retrain on day 7, 14, 21"
ret = events[events["event"].str.startswith("retrain")]
sch = ret[ret["policy"] == "scheduled"]
assert sch["training_rows"].is_monotonic_increasing, "window must keep growing"
assert (sch["training_cutoff"] == sch["time"]).all(), "cutoff must be the retrain time"
for pol in ["none", "scheduled", "triggered"]:
    first = all_preds[["none", "scheduled", "triggered"].index(pol)].iloc[0]
    assert first["model_version"] == 1, "all policies must start from the same model"
tr = ret[ret["policy"] == "triggered"]
gaps = tr["time"].diff().dropna()
assert (gaps >= pd.Timedelta(days=CONFIG["cooldown_days"])).all(), "cooldown broken"
print("Run checks passed (isolation, growing window, cooldown)")
