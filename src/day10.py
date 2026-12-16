"""Day 10: the real evaluation.

3 fake-drift types x 3 start points, plus a "no drift" control run at every start point.
Every run replays 28 days for 3 retraining strategies (none, scheduled, triggered).

Run:           python src/day10.py
Run again:     python src/day10.py          (finished runs are skipped, so it can be stopped and resumed)
Force a redo:  python src/day10.py --force
"""
import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from checks import install_guard, load_series, need
from drift import inject, make_features
from policies import CONFIG, FEATURES, MODEL_SETTINGS, run_policy, summarize
from records import save_run

install_guard("day10")        # any crash is shown clearly and written to results/errors.log
FORCE = "--force" in sys.argv
DAYS = 28
POLICIES = ["none", "scheduled", "triggered"]
WINDOW = 96

need("results/split.json", "results/monitor_config.json", "results/drift_plan.json", "results/model_v1.json",
     "results/series_info.json", "models/model_v1.joblib")
s = load_series("data/processed/series.csv")       # stops with a clear message if the file is wrong
split = json.loads(Path("results/split.json").read_text())
threshold = json.loads(Path("results/monitor_config.json").read_text())["threshold_mae"]
plan = json.loads(Path("results/drift_plan.json").read_text())
model0 = joblib.load("models/model_v1.joblib")
info0 = json.loads(Path("results/model_v1.json").read_text())
series_name = json.loads(Path("results/series_info.json").read_text())["client"]

SCENARIOS = list(plan["scenarios"]) + ["no_drift"]
STARTS = plan["start_points"]
assert plan["evaluation_length_weeks"] * 7 == DAYS, "plan says a different evaluation length"

# ---------- 1. Safety checks BEFORE any run ----------
feat = make_features(s)
val_end = pd.Timestamp(split["validation"][1])
demo_end = val_end + pd.Timedelta(days=DAYS)          # the Day 8 demo window
for st in STARTS:
    a = pd.Timestamp(st)
    b = a + pd.Timedelta(days=DAYS)
    assert a >= demo_end, f"{st}: overlaps the Day 8 demo window"
    assert a > val_end, f"{st}: starts before validation ended"
    block = feat[(feat.index >= a) & (feat.index < b)]
    assert len(block) == DAYS * WINDOW, f"{st}: needs {DAYS * WINDOW} readings, found {len(block)}"
    steps = block.index.to_series().diff().dropna()
    assert (steps == pd.Timedelta(minutes=15)).all(), f"{st}: gaps in the readings"
print(f"Checks passed: {len(STARTS)} start points, all inside the data, after validation, no overlap with the demo.")
print(f"Meter {series_name} | alert limit {threshold:.3f} | {len(SCENARIOS)} scenarios "
      f"x {len(STARTS)} start points = {len(SCENARIOS) * len(STARTS)} runs\n")

# ---------- 2. Run everything ----------
t_all = time.time()
run_ids = []
for st in STARTS:
    start = pd.Timestamp(st)
    inject_at = start + pd.Timedelta(days=plan["injection_after_days"])
    for sc in SCENARIOS:
        run_id = f"eval_{st}_{sc}"
        run_ids.append(run_id)
        folder = Path("results/runs") / run_id
        # a run counts as finished only when its LAST file (model_versions.json) was also written
        if (folder / "summary.csv").exists() and (folder / "model_versions.json").exists() and not FORCE:
            print(f"[skip] {run_id} (already done)")
            continue
        t0 = time.time()
        control = sc == "no_drift"
        series = s if control else inject(s, sc, inject_at)
        outputs = {p: run_policy(p, series, start, DAYS, model0, threshold, info0) for p in POLICIES}
        # control run: nothing was injected, so EVERY try and EVERY alert counts as a false one
        marker = start + pd.Timedelta(days=DAYS + 1) if control else inject_at
        summary = pd.DataFrame([summarize(p, outputs[p], marker) for p in POLICIES])
        config = {
            "dataset": "UCI ElectricityLoadDiagrams20112014 (DOI 10.24432/C58C86, CC BY 4.0)",
            "series": series_name,
            "date_ranges": {"series": [str(s.index.min()), str(s.index.max())],
                            "evaluation_window": [str(start), DAYS], "split": split},
            "features": FEATURES, "model": MODEL_SETTINGS, "policy_settings": CONFIG,
            "alert_threshold_mae": threshold,
            "scenario": {"type": sc, "magnitude": "none" if control else plan["scenarios"][sc],
                         "injected_at": None if control else str(inject_at)},
            "start_point": st, "kind": "evaluation",
            "detection_delay_rule": "first ALERT whose two bad days both come after the drift started",
            "random_seed": 42, "policies": POLICIES,
        }
        save_run(run_id, config, outputs, summary)
        m = summary.set_index("policy")["MAE"]
        print(f"[done] {run_id:<40} MAE none {m['none']:>6.2f} | 7 days {m['scheduled']:>6.2f} "
              f"| alert {m['triggered']:>6.2f}   ({time.time() - t0:.0f}s)")

# ---------- 3. Tests on the saved files (AC-06, AC-07, AC-08) ----------
for run_id in run_ids:
    folder = Path("results/runs") / run_id
    for f in ["config.json", "predictions.csv", "daily_metrics.csv", "alerts.csv",
              "events.csv", "summary.csv", "model_versions.json"]:
        assert (folder / f).exists(), f"{run_id}: {f} missing"
    summ = pd.read_csv(folder / "summary.csv").set_index("policy")
    daily = pd.read_csv(folder / "daily_metrics.csv")
    try:
        ev = pd.read_csv(folder / "events.csv")
    except pd.errors.EmptyDataError:
        ev = pd.DataFrame(columns=["policy", "time", "event"])
    for col in ["time", "training_cutoff"]:
        if col in ev.columns:
            ev[col] = pd.to_datetime(ev[col])
    assert summ.loc["none", "attempts"] == 0, f"{run_id}: 'none' must never retrain"
    assert summ.loc["scheduled", "attempts"] == 3, f"{run_id}: scheduled must try on day 7, 14, 21"
    assert (daily[daily["day"] == 1]["model_version"] == 1).all(), f"{run_id}: different starting model"
    assert (daily.groupby("policy")["day"].count() == DAYS).all(), f"{run_id}: not {DAYS} days"
    tries = ev[ev["event"].astype(str).str.startswith(("promoted", "rejected"))]
    for p in ["scheduled", "triggered"]:
        a = tries[tries["policy"] == p]
        if a.empty:
            continue
        assert a["training_rows"].is_monotonic_increasing, f"{run_id} {p}: window must keep growing"
        assert (a["training_cutoff"] <= a["time"] - pd.Timedelta(days=CONFIG["validation_days"])).all(), \
            f"{run_id} {p}: training must stop before the validation window"
        ok = (a["cand_mae"] <= a["inc_mae"]) & (a["cand_rmse"] <= a["inc_rmse"])
        assert (ok == a["event"].str.startswith("promoted")).all(), f"{run_id} {p}: promotion rule broken"
        gaps = a["time"].diff().dropna()
        if p == "triggered":
            assert (gaps >= pd.Timedelta(days=CONFIG["cooldown_days"])).all(), f"{run_id}: cooldown broken"
    if run_id.endswith("no_drift"):
        cfg = json.loads((folder / "config.json").read_text())
        assert cfg["scenario"]["injected_at"] is None, f"{run_id}: control must have no drift"
print(f"\nPolicy tests passed on all {len(run_ids)} runs (none never retrains, scheduled tries 3 times, "
      "same start, growing window, no peeking, rule, cooldown, files)")

# one rerun check: same settings must give the same answer
st0, sc0 = STARTS[0], "level_shift"
start0 = pd.Timestamp(st0)
again = run_policy("scheduled", inject(s, sc0, start0 + pd.Timedelta(days=plan["injection_after_days"])),
                   start0, DAYS, model0, threshold, info0)
saved = pd.read_csv(f"results/runs/eval_{st0}_{sc0}/daily_metrics.csv")
saved = saved[saved["policy"] == "scheduled"]["mae"].to_numpy()
assert np.allclose(again["daily"]["mae"].to_numpy(), saved), "rerun differs!"
print("Rerun test passed (same settings give the same result)")

# ---------- 4. Combined summary ----------
rows = []
for run_id in run_ids:
    folder = Path("results/runs") / run_id
    cfg = json.loads((folder / "config.json").read_text())
    summ = pd.read_csv(folder / "summary.csv")
    daily = pd.read_csv(folder / "daily_metrics.csv")
    none_mae = float(summ.loc[summ["policy"] == "none", "MAE"].iloc[0])
    for _, r in summ.iterrows():
        d = daily[daily["policy"] == r["policy"]]
        rows.append({"run_id": run_id, "start": cfg["start_point"], "scenario": cfg["scenario"]["type"],
                     **r.to_dict(), "alert_days": int(d["alert"].sum()),
                     "MAE_vs_none_pct": round((r["MAE"] - none_mae) / none_mae * 100, 1)})
allrows = pd.DataFrame(rows)
allrows.to_csv("results/day10_summary.csv", index=False)

by = (allrows.groupby(["scenario", "policy"])
      .agg(MAE=("MAE", "mean"), RMSE=("RMSE", "mean"), change_vs_none_pct=("MAE_vs_none_pct", "mean"),
           tries=("attempts", "mean"), kept=("promoted", "mean"), rejected=("rejected", "mean"),
           wasted_tries=("attempts_before_drift", "mean"), alert_days=("alert_days", "mean"),
           delay_days=("detection_delay_days", "mean"))
      .round(2).reset_index())
by["policy"] = pd.Categorical(by["policy"], POLICIES)
by = by.sort_values(["scenario", "policy"])
by.to_csv("results/day10_by_scenario.csv", index=False)

winner = allrows.loc[allrows.groupby("run_id")["MAE"].idxmin()]["policy"].value_counts()
wins = {p: int(winner.get(p, 0)) for p in POLICIES}
Path("results/day10_log.json").write_text(json.dumps({
    "finished_at": pd.Timestamp.now().isoformat(timespec="seconds"),
    "runs": run_ids, "days_per_run": DAYS, "policies": POLICIES, "alert_threshold_mae": threshold,
    "lowest_error_count": wins, "plan_used": plan}, indent=2))

pd.set_option("display.width", 200)
print("\n=== Average over the 3 start points ===")
print(by.to_string(index=False))
print("\n=== Which strategy had the lowest error, out of", len(run_ids), "runs ===")
print(wins)
print("\nSaved: results/day10_summary.csv, results/day10_by_scenario.csv, results/day10_log.json")
print(f"Total time: {(time.time() - t_all) / 60:.1f} min")
