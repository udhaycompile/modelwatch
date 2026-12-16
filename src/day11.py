"""Day 11: final summary of the 12 evaluation runs.

Reads the saved runs, double-checks the numbers, and writes:
  results/final_by_scenario.csv   average per drift type and strategy
  results/final_drift_cost.csv    extra error caused by the fake drift (compared with the no-drift control)
  results/final_head_to_head.csv  "only on alert" against "every 7 days", run by run
  results/final_findings.json     the findings as sentences + numbers (the dashboard reads this)
  results/final_report.md         the same report as a readable page

Run:  python src/day11.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from checks import install_guard, need

install_guard("day11")

POLICIES = ["none", "scheduled", "triggered"]
NICE = {"none": "Never retrain", "scheduled": "Every 7 days", "triggered": "Only on alert"}
SCEN = ["level_shift", "variability_shift", "pattern_shift"]
CLOSE = 2.0          # a difference under 2% is called "too close to call"
DAYS = 28

res = Path("results")
need(res / "day10_summary.csv", res / "drift_plan.json", res / "monitor_config.json", res / "series_info.json")
allrows = pd.read_csv(res / "day10_summary.csv")
plan = json.loads((res / "drift_plan.json").read_text())
mon = json.loads((res / "monitor_config.json").read_text())

# ---------- 1. Check the inputs ----------
runs = sorted(allrows["run_id"].unique())
n_starts = len(plan["start_points"])
assert len(runs) == n_starts * (len(SCEN) + 1), f"expected {n_starts * 4} runs, found {len(runs)}"
assert len(allrows) == len(runs) * len(POLICIES), "every run needs 3 strategies"
assert set(allrows["policy"]) == set(POLICIES)
print(f"Found {len(runs)} runs, {len(allrows)} rows.")

# recompute the error of every run straight from the saved forecasts
for run in runs:
    pred = pd.read_csv(res / "runs" / run / "predictions.csv", index_col=0, parse_dates=True)
    for p in POLICIES:
        part = pred[pred["policy"] == p]
        assert len(part) == DAYS * 96, f"{run} {p}: wrong number of readings"
        err = part["actual"] - part["forecast"]
        mae = round(float(err.abs().mean()), 2)
        rmse = round(float(np.sqrt((err ** 2).mean())), 2)
        row = allrows[(allrows["run_id"] == run) & (allrows["policy"] == p)].iloc[0]
        assert abs(mae - row["MAE"]) < 0.011 and abs(rmse - row["RMSE"]) < 0.011, f"{run} {p}: numbers differ"
print("Recomputed MAE and RMSE from the saved forecasts: all match.")

# ---------- 2. Tables ----------
by = (allrows.groupby(["scenario", "policy"])
      .agg(MAE=("MAE", "mean"), RMSE=("RMSE", "mean"), change_vs_none_pct=("MAE_vs_none_pct", "mean"),
           tries=("attempts", "mean"), kept=("promoted", "mean"), rejected=("rejected", "mean"),
           wasted_tries=("attempts_before_drift", "mean"), alert_days=("alert_days", "mean"),
           delay_days=("detection_delay_days", "mean")).round(2).reset_index())
by["policy"] = pd.Categorical(by["policy"], POLICIES)
by = by.sort_values(["scenario", "policy"])
by.to_csv(res / "final_by_scenario.csv", index=False)

# extra error caused by the drift = the run with drift minus the control run at the same start point
piv = allrows.pivot_table(index=["start", "policy"], columns="scenario", values="MAE").reset_index()
cost_rows = []
for sc in SCEN:
    piv[sc + "_extra"] = piv[sc] - piv["no_drift"]
    for p in POLICIES:
        d = piv[piv["policy"] == p]
        cost_rows.append({"scenario": sc, "policy": p,
                          "extra_kw": round(float(d[sc + "_extra"].mean()), 2),
                          "extra_pct": round(float((d[sc + "_extra"] / d["no_drift"]).mean() * 100), 1)})
cost = pd.DataFrame(cost_rows)
cost.to_csv(res / "final_drift_cost.csv", index=False)

# head to head: "only on alert" against "every 7 days"
w = allrows.pivot_table(index=["run_id", "start", "scenario"], columns="policy", values="MAE").reset_index()
w["alert_vs_7days_pct"] = ((w["triggered"] - w["scheduled"]) / w["scheduled"] * 100).round(2)
w["result"] = np.where(w["alert_vs_7days_pct"].abs() < CLOSE, "too close",
                       np.where(w["alert_vs_7days_pct"] < 0, "alert lower", "7 days lower"))
w.to_csv(res / "final_head_to_head.csv", index=False)

# ---------- 3. Findings (every sentence is built from the numbers) ----------
f = {}
drift_runs = allrows[allrows["scenario"].isin(SCEN)]
g = lambda sc, p, col: float(by[(by["scenario"] == sc) & (by["policy"] == p)][col].iloc[0])

gains = {sc: {p: -g(sc, p, "change_vs_none_pct") for p in ["scheduled", "triggered"]} for sc in SCEN}
lo = min(v for d in gains.values() for v in d.values())
hi = max(v for d in gains.values() for v in d.values())
f["retrain_gain_range"] = [round(lo), round(hi)]
f["never_worst_runs"] = int((allrows.groupby("run_id")["MAE"].idxmax().map(allrows["policy"]) == "none").sum())

diff = w["alert_vs_7days_pct"]
f["alert_lower_runs"] = int((w["result"] == "alert lower").sum())
f["seven_lower_runs"] = int((w["result"] == "7 days lower").sum())
f["too_close_runs"] = int((w["result"] == "too close").sum())
f["mean_diff_pct"] = round(float(diff.mean()), 1)
f["max_abs_diff_pct"] = round(float(diff.abs().max()), 1)
f["tries_scheduled"] = round(float(allrows[allrows["policy"] == "scheduled"]["attempts"].mean()), 1)
f["tries_triggered"] = round(float(allrows[allrows["policy"] == "triggered"]["attempts"].mean()), 1)

ctrl = by[by["scenario"] == "no_drift"].set_index("policy")
f["control_gain_pct"] = {p: round(-float(ctrl.loc[p, "change_vs_none_pct"]), 1) for p in ["scheduled", "triggered"]}
f["control_alert_days_never"] = round(float(ctrl.loc["none", "alert_days"]), 1)
f["control_wasted_tries"] = {p: round(float(ctrl.loc[p, "wasted_tries"]), 1) for p in ["scheduled", "triggered"]}
f["drift_cost_never_kw"] = {sc: float(cost[(cost["scenario"] == sc) & (cost["policy"] == "none")]["extra_kw"].iloc[0])
                            for sc in SCEN}
f["drift_cost_never_pct"] = {sc: float(cost[(cost["scenario"] == sc) & (cost["policy"] == "none")]["extra_pct"].iloc[0])
                             for sc in SCEN}
delays = drift_runs["detection_delay_days"].dropna()
f["delay_mean_days"] = round(float(delays.mean()), 1) if len(delays) else None
f["delay_found_runs"] = int(drift_runs[drift_runs["policy"] == "none"]["detection_delay_days"].notna().sum())
f["wins"] = {p: int((allrows.loc[allrows.groupby("run_id")["MAE"].idxmin()]["policy"] == p).sum()) for p in POLICIES}
f["runs"] = len(runs)
f["threshold"] = mon["threshold_mae"]

same = abs(f["mean_diff_pct"]) < CLOSE and f["max_abs_diff_pct"] < 10
stale = f["control_alert_days_never"] >= 0.25 * DAYS and min(f["control_gain_pct"].values()) >= 5


def kw_phrase(sc):
    v, pc = f["drift_cost_never_kw"][sc], f["drift_cost_never_pct"][sc]
    return (f"added {v:.1f} kW ({pc:.0f}%)" if v >= 0.5 else
            f"made almost no difference ({v:+.1f} kW)")


sentences = []
if lo >= 3:
    sentences.append(
        f"Retraining helps. Never retraining had the highest error in {f['never_worst_runs']} of {f['runs']} runs, "
        f"and the two retraining strategies cut the average error by {lo:.0f}% to {hi:.0f}% (in the three drift types).")
elif hi >= 3:
    sentences.append(
        f"Retraining helped in some cases only: the average error changed between {-hi:+.0f}% and {-lo:+.0f}% "
        f"(never retraining was the worst in {f['never_worst_runs']} of {f['runs']} runs).")
else:
    sentences.append(f"Retraining made little difference here (average change under 3%); never retraining was the "
                     f"worst in {f['never_worst_runs']} of {f['runs']} runs.")
sentences.append(
    (f"'Only on alert' and 'every 7 days' are about the same: the alert version was lower in "
     f"{f['alert_lower_runs']} runs, the 7-day version in {f['seven_lower_runs']}, and {f['too_close_runs']} were "
     f"too close to call (under {CLOSE:.0f}%). On average the difference was {f['mean_diff_pct']:+.1f}%."
     if same else
     f"'Only on alert' was lower in {f['alert_lower_runs']} runs and 'every 7 days' in {f['seven_lower_runs']} "
     f"({f['too_close_runs']} too close). On average the difference was {f['mean_diff_pct']:+.1f}% "
     f"(positive means the alert version had the higher error), up to {f['max_abs_diff_pct']:.1f}% in one run."))
ts, tt = f["tries_scheduled"], f["tries_triggered"]
sentences.append(
    f"Waiting for an alert saved work: {tt} retrain tries per run on average, against {ts} for every 7 days."
    if tt <= ts - 0.3 else
    f"Waiting for an alert did not save work: {tt} retrain tries per run on average, against {ts} for every 7 days."
    if tt >= ts + 0.3 else
    f"Both strategies tried about the same number of retrains ({tt} and {ts} per run).")
sentences.append(
    f"Compared with the no-drift control, the level shift {kw_phrase('level_shift')} for 'never retrain', the "
    f"variability shift {kw_phrase('variability_shift')} and the pattern shift {kw_phrase('pattern_shift')}.")
if stale:
    sentences.append(
        f"Even with NO drift, retraining cut the error by {f['control_gain_pct']['scheduled']:.0f}% (every 7 days) and "
        f"{f['control_gain_pct']['triggered']:.0f}% (only on alert), and the never-retrain model was above the alert "
        f"limit on {f['control_alert_days_never']:.0f} of {DAYS} days. The first model simply gets old (the seasons "
        f"change), so an alert alone cannot tell fake drift from ageing.")
else:
    sentences.append(
        f"With NO drift, retraining changed the error by {-f['control_gain_pct']['scheduled']:+.0f}% (every 7 days) and "
        f"{-f['control_gain_pct']['triggered']:+.0f}% (only on alert); the never-retrain model was above the alert "
        f"limit on {f['control_alert_days_never']:.0f} of {DAYS} days.")
if f["delay_mean_days"] is not None:
    extra = (" Because the old model was already above the limit, this delay is close to the minimum possible "
             "(2 days) and says little about detection skill." if stale else "")
    sentences.append(
        f"Alerts came {f['delay_mean_days']:.1f} days after the drift on average (found in {f['delay_found_runs']} of "
        f"{len(drift_runs['run_id'].unique())} drift runs).{extra}")
limits = [
    "One meter (" + json.loads((res / "series_info.json").read_text())["client"] + "), three start points, "
    "28 days per run: treat the numbers as a worked example, not proof.",
    "The alert limit was set once on the first weeks and never updated, so it can fire when the model is only old.",
    "The drift is fake (added by us), so real drift may behave differently.",
    "A new model is checked on the 14 days before the retrain, so it cannot learn from those last 14 days.",
    "Absolute errors are not comparable across start points: later starts have more history to learn from. "
    "Compare strategies within the same start point.",
]
f["sentences"], f["limits"] = sentences, limits
(res / "final_findings.json").write_text(json.dumps(f, indent=2))

# ---------- 4. Report ----------
def md_table(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |")
    return "\n".join(out)

show_by = by.copy()
show_by["policy"] = show_by["policy"].map(NICE)
runs_tbl = allrows.pivot_table(index=["start", "scenario"], columns="policy", values="MAE")[POLICIES].round(2)
runs_tbl.columns = [NICE[c] for c in runs_tbl.columns]
report = ["# ModelWatch: final results", "",
          f"{len(runs)} runs: {len(SCEN)} fake-drift types and a no-drift control, at {n_starts} start points "
          f"({', '.join(plan['start_points'])}), {DAYS} days each. Alert limit {f['threshold']:.3f} kW.", "",
          "## What we found", ""] + [f"- {s}" for s in sentences] + [
          "", "## Average over the start points", "", md_table(show_by), "",
          "## Error of every run (MAE, kW)", "", md_table(runs_tbl.reset_index()), "",
          "## Limits", ""] + [f"- {s}" for s in limits] + [""]
(res / "final_report.md").write_text("\n".join(report))

# ---------- 5. Tests ----------
assert (by.groupby("scenario")["policy"].count() == 3).all()
for sc in SCEN + ["no_drift"]:
    assert abs(g(sc, "none", "change_vs_none_pct")) < 1e-9, "none must be 0% against itself"
assert len(w) == len(runs) and set(w["result"]) <= {"alert lower", "7 days lower", "too close"}
assert f["alert_lower_runs"] + f["seven_lower_runs"] + f["too_close_runs"] == len(runs)
assert sum(f["wins"].values()) == len(runs)
assert all(np.isfinite(v) for v in f["drift_cost_never_kw"].values())
for p in POLICIES:       # the "none" row of the cost table equals scenario minus control, checked by hand
    row = piv[piv["policy"] == p]
    for sc in SCEN:
        manual = float((row[sc] - row["no_drift"]).mean())
        assert abs(manual - float(cost[(cost["scenario"] == sc) & (cost["policy"] == p)]["extra_kw"].iloc[0])) < 0.011
for name in ["final_by_scenario.csv", "final_drift_cost.csv", "final_head_to_head.csv",
             "final_findings.json", "final_report.md"]:
    assert (res / name).exists(), name + " missing"
print("Tests passed (tables add up, control is 0%, head-to-head covers every run, files written).\n")

print("\n".join(["WHAT WE FOUND"] + ["- " + s for s in sentences]))
print("\nSaved: results/final_report.md (open it to read the whole report)")
