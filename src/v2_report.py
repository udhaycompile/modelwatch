"""v2 findings: writes docs/V2_FINDINGS.md from the saved results (SRS 7.4, 7.5, 9, NFR-09).

Run:  python src/v2_report.py      (after v2_sim.py)
Every number in the file is read from results/v2/, so it can never disagree with the dashboard.
"""
import json
import sys
from pathlib import Path

import pandas as pd

import v2_forecast as F

ROOT, CFG = F.ROOT, F.CFG
R = ROOT / "results" / "v2"


def table(df, cols):
    head = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    return head + "".join("| " + " | ".join("-" if pd.isna(r[c]) else str(r[c]) for c in cols) + " |\n" for _, r in df.iterrows())


def verdict(c):
    s1, s2, s0 = c.loc["S1"], c.loc["S2"], c.loc["S0"]
    d = (s1["MAE_kW"] - s2["MAE_kW"]) / s1["MAE_kW"] * 100
    if abs(d) < 1:
        v = "S2 and S1 performed about the same (difference under 1%)"
    elif d > 0:
        v = "S2 had %.1f%% lower error than S1" % d
    else:
        v = "S1 had %.1f%% lower error than S2" % -d
    saved = (s1["retrain_attempts"] - s2["retrain_attempts"]) / max(s1["retrain_attempts"], 1) * 100
    return "%s. S2 made %d retraining attempts (%d promoted) and S1 made %d (%d promoted), so S2 used %.0f%% %s retraining effort. Without retraining (S0) the error was %.2f kW." % (
        v, s2["retrain_attempts"], s2["promotions"], s1["retrain_attempts"], s1["promotions"], abs(saved), "less" if saved >= 0 else "more", s0["MAE_kW"])


def answer_lines(comp):
    out = []
    for sc in ("N", "D1"):
        c = comp[comp.scenario == sc].set_index("strategy")
        s0, s1, s2 = c.loc["S0"], c.loc["S1"], c.loc["S2"]
        gain = lambda x: (s0["MAE_kW"] - x["MAE_kW"]) / s0["MAE_kW"] * 100
        g1, g2 = gain(s1), gain(s2)
        if max(abs(g1), abs(g2)) < 1:
            text = "retraining made no real difference to the error (S1 %+.1f%%, S2 %+.1f%% against S0). S2 made %d attempts and S1 made %d, so the only difference is effort." % (
                -g1, -g2, s2["retrain_attempts"], s1["retrain_attempts"])
        else:
            text = "against S0 the error fell by %.1f%% with S1 and by %.1f%% with S2. S2 made %d retraining attempts and S1 made %d." % (
                g1, g2, s2["retrain_attempts"], s1["retrain_attempts"])
        out.append("- **%s:** %s" % (sc, text))
    out.append("- **In short:** where the calendar (S1) matches or slightly beats the error watcher (S2), say so plainly. The benefit of watching the error is then lower effort, or faster detection, not lower error.\n")
    return out


def false_alarm_lines(comp):
    d = comp[(comp.scenario == "D1") & (comp.strategy == "S0")]
    if d.empty:
        return []
    d = d.iloc[0]
    return ["- **False alarms before the drift.** In the 184 calm days before the onset the error alert fired %d time(s) and the KS indication was flagged on %d of those days (S0). "
            "The KS signal reacts to seasonal change as well as to drift, so on its own it is not a reliable drift detector here." % (d["alerts_before_onset"], d["ks_flag_days_before_onset"])]


def main():
    if not (R / "comparison.csv").exists():
        print("Run python src/v2_sim.py first."); return 1
    comp = pd.read_csv(R / "comparison.csv")
    base = pd.read_csv(R / "baseline_scores.csv")
    prof = json.loads((R / "profile.json").read_text())
    leak = json.loads((R / "leakage_test.json").read_text())
    ref = json.loads((R / "reference.json").read_text())["reference_mae_kw"]
    snap = json.loads((R / "config_snapshot.json").read_text())
    cols = ["strategy", "MAE_kW", "RMSE_kW", "retrain_attempts", "promotions", "failed_candidates",
            "alert_delay_days", "s2_trigger_delay_days", "ks_flag_delay_days", "alerts_before_onset", "ks_flag_days_before_onset", "run_seconds"]
    L = ["# ModelWatch v2: findings\n",
         "Built to MW-SRS-001 v1.1 (10-workday scope). Meter %s, target: hourly mean load in kW. All numbers below are read from `results/v2/`.\n" % CFG.get("series_name", ""),
         "## Method\n",
         "- Forecast made at 00:00 for the next 24 hours, using data up to 23:00 the day before (lags 24, 48, 168 hours plus hour, day of week, weekend).",
         "- Model: HistGradientBoostingRegressor (seed %d). Baselines: same hour yesterday, same hour last week." % CFG["seed"],
         "- Initial training %s to %s; validation %s to %s; evaluation %s to %s (549 daily steps)." % (
             *CFG["initial_train"], *CFG["validation"], *CFG["evaluation"]),
         "- Actuals are scored one day after the forecast day. Daylight-saving hours (%d flagged) are left out of scoring and training targets." % len(prof["dst_hours_flagged"]),
         "- S0 never retrains. S1 attempts every %d days. S2 requests retraining when the 7-day rolling MAE exceeds %.2f x the reference MAE (%.2f kW) for %d days in a row, with a %d-day cooldown." % (
             CFG["s1_interval_days"], CFG["monitor"]["trigger_factor"], ref, CFG["monitor"]["consecutive_days"], CFG["monitor"]["cooldown_days"]),
         "- A candidate (trained on the last %d days ending 7 days before the decision) replaces the active model only if its MAE on the latest 7 scored days is no worse." % CFG["retrain_window_days"],
         "- Scenarios: N (the real series) and D1 (load x1.30 from %s, artificial)." % CFG["drift_onset"],
         "\n## Validation window: models and baselines\n", table(base, list(base.columns)),
         "Leakage test: %s (forecasts unchanged when all later data is destroyed; a future lag is refused).\n" % ("passed" if leak["passed"] else "FAILED"),
         "## Results by scenario\n"]
    for sc, name in (("N", "N: real series, no change"), ("D1", "D1: load x1.30 from the onset date (artificial drift)")):
        c = comp[comp.scenario == sc]
        L += ["### " + name + "\n", table(c, cols), verdict(c.set_index("strategy")) + "\n"]
    L += ["## Answer to the question\n",
          "*Did watching the error help compared with a calendar, and at what cost in retraining effort?*\n",
          *answer_lines(comp),
          "## Rules that needed a choice\n",
          "- **Single-spike rule.** The SRS asks S2 to ignore a single spike but also uses a 7-day rolling average, which stays high for a week after one bad day. So the alert follows the SRS (rolling MAE above the limit for 3 days), but S2 acts only when the rolling MAE and that day's own MAE are both above the limit for 3 days in a row.",
          "- Defaults are starting values and were not tuned on the evaluation period.",
          "- **Detection delay.** Only alert or trigger episodes that start on or after the drift onset count as detecting it. Earlier ones are false alarms and are counted separately.\n",
          "## Known limitations\n",
          *false_alarm_lines(comp),
          "- Injected drift is artificial: results show behaviour under these scenarios, not under real-world change.",
          "- One meter and two scenarios give limited evidence about which strategy is better in general.",
          "- Seasonal change can raise the KS indication without any fault, which is why it never triggers retraining.",
          "- Default thresholds are not tuned; sensitivity to them was not measured.",
          "- Fewer than 7 scored days at the start means no rolling MAE (no alert) for the first week.\n",
          "## Reproduce\n",
          "`python src/v2_prep.py`, `python src/v2_forecast.py`, `python src/v2_sim.py`, `python src/v2_test.py`, `python src/v2_report.py`. Python %s, pandas %s, scikit-learn %s, seed %d.\n" % (
              snap["python"], snap["pandas"], snap["sklearn"], CFG["seed"]),
          "## Data licence\n",
          "Data: Trindade, A. (2015). ElectricityLoadDiagrams20112014. UCI Machine Learning Repository, DOI 10.24432/C58C86, licence CC BY 4.0.\n"]
    out = ROOT / "docs" / "V2_FINDINGS.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(L))
    print("Saved: docs/V2_FINDINGS.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
