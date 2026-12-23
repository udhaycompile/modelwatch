"""v2 step 3: the daily simulation (SRS sections 4.1, 4.2, 7 and 8; FR-06 to FR-14).

Run:  python src/v2_sim.py            # scenarios N and D1, strategies S0, S1, S2 (six runs)
Steps through 1 Jul 2013 - 31 Dec 2014 one day at a time:
  start of day D  -> day D-1 actuals are due and get scored (actuals delay: 1 day)
                  -> rolling 7-day MAE, KS drift indication, alert check
                  -> strategy rule (S0 nothing, S1 every 30 days, S2 error condition + cooldown)
                  -> a candidate is trained and validated; promoted only if no worse than the active model
                  -> the 24 forecasts of day D are made with data up to 23:00 of D-1
Writes results/v2/runs/<scenario>_<strategy>/ and results/v2/comparison.csv
"""
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from scipy.stats import ks_2samp

import v2_forecast as F

CFG = F.CFG
ROOT = F.ROOT
MON = CFG["monitor"]
DAY = pd.Timedelta(days=1)
ALERT_COLS = ["condition", "detection_date", "metric", "value", "threshold", "scenario", "strategy", "episode_start"]


def apply_scenario(df, scenario):
    """N = the real series. D1 = from the onset date multiply the load by 1.30 (a copy; the file is untouched)."""
    out = df.copy()
    if scenario == "D1":
        m = out.index >= pd.Timestamp(CFG["drift_onset"])
        out.loc[m, ["kw", "kw_filled"]] = out.loc[m, ["kw", "kw_filled"]] * 1.30
    elif scenario != "N":
        raise ValueError("unknown scenario " + scenario)
    return out


def update_streaks(rolling, daily, threshold, roll_streak, conf_streak):
    """Two counters. roll_streak: the 7-day rolling MAE is above the threshold (this raises the ALERT).
    conf_streak: the rolling MAE AND that day's own MAE are above it (this is what S2 acts on, so one
    single bad day, which keeps the rolling mean high for a week, can never trigger retraining)."""
    above_roll = bool(rolling is not None and not np.isnan(rolling) and rolling > threshold)
    above_day = bool(daily > threshold)
    return (roll_streak + 1 if above_roll else 0), (conf_streak + 1 if (above_roll and above_day) else 0)


def validate_candidate(candidate, active, df, decision_day):
    """Compare both models on the latest 7 scored days (the days the candidate was not trained on)."""
    k = CFG["candidate_validation_days"]
    start, end = decision_day - k * DAY, decision_day - DAY
    mae_c, _, _ = F.score_window(df, start, end, lambda d: F.forecast_day(candidate, df, d))
    mae_a, _, _ = F.score_window(df, start, end, lambda d: F.forecast_day(active, df, d))
    return {"candidate_mae": mae_c, "active_mae": mae_a, "promote": bool(mae_c <= mae_a),
            "validation_days": [str(start.date()), str(end.date())]}


def run(scenario, strategy, df0, ref_mae):
    t0 = time.time()
    df = apply_scenario(df0, scenario)
    days = pd.date_range(*CFG["evaluation"], freq="D")
    tr = CFG["initial_train"]
    active = F.fit(df, *tr)
    active_id, active_train = 1, (tr[0], tr[1])
    threshold = MON["trigger_factor"] * ref_mae
    onset = pd.Timestamp(CFG["drift_onset"])
    history = [{"model_id": 1, "decision_date": CFG["evaluation"][0], "train_start": tr[0], "train_end": tr[1],
                "reason": "initial model", "candidate_mae": np.nan, "active_mae": np.nan, "outcome": "initial"}]
    preds, daily, alerts, ks_rows = {}, [], [], {}
    roll_streak = conf_streak = 0
    run_start = None          # first day of the current stretch with rolling MAE above the limit
    cooldown_until = None
    maes = []
    attempts = promotions = rejections = 0
    s2_triggers = []
    cum = 0.0

    def score(d):
        nonlocal roll_streak, conf_streak, cum, run_start
        p, mid = preds[d]
        a = F.score_window(df, d, d, lambda _: p)
        mae = a[0]
        n = a[2]
        maes.append(mae)
        rolling = float(np.mean(maes[-MON["rolling_days"]:])) if len(maes) >= MON["rolling_days"] else np.nan
        roll_streak, conf_streak = update_streaks(rolling, mae, threshold, roll_streak, conf_streak)
        run_start = (run_start or d) if (not np.isnan(rolling) and rolling > threshold) else None
        cum += mae * n
        row = {"date": str(d.date()), "model_id": mid, "mae_kw": round(mae, 4), "rmse_kw": round(a[1], 4), "hours": n,
               "sum_abs_error": mae * n, "sum_sq_error": a[1] ** 2 * n, "rolling_7d_mae_kw": rolling,
               "threshold_kw": threshold, "cumulative_abs_error": cum}
        daily.append(row)
        if roll_streak == MON["consecutive_days"]:
            alerts.append({"condition": "rolling 7-day MAE above %.2f x reference for %d days" % (MON["trigger_factor"], MON["consecutive_days"]),
                           "detection_date": str(d.date()), "metric": "rolling_7d_mae_kw", "value": round(rolling, 3),
                           "threshold": round(threshold, 3), "scenario": scenario, "strategy": strategy,
                           "episode_start": str(run_start.date())})
        return row

    for i, d in enumerate(days):
        prev = d - DAY
        if prev in preds:
            score(prev)
        # KS indication: last 28 days of load vs the active model's training window (a signal only)
        recent = df["kw"][d - CFG["ks_recent_days"] * DAY: d - pd.Timedelta(hours=1)].dropna()
        ref = df["kw"][active_train[0]:active_train[1]].dropna()
        ks = float(ks_2samp(recent, ref).statistic) if len(recent) > 24 else np.nan
        ks_rows[str(d.date())] = ks
        # strategy rule
        attempt, reason = False, ""
        if strategy == "S1" and i > 0 and i % CFG["s1_interval_days"] == 0:
            attempt, reason = True, "scheduled (every %d days)" % CFG["s1_interval_days"]
        elif strategy == "S2" and conf_streak >= MON["consecutive_days"] and (cooldown_until is None or d >= cooldown_until):
            attempt, reason = True, "error condition for %d days" % MON["consecutive_days"]
            s2_triggers.append((d, run_start))
        if attempt:
            attempts += 1
            cooldown_until = d + MON["cooldown_days"] * DAY
            conf_streak = 0
            end_train = d - CFG["candidate_validation_days"] * DAY
            start_train = end_train - CFG["retrain_window_days"] * DAY
            cand = F.fit(df, start_train, end_train - pd.Timedelta(hours=1))
            v = validate_candidate(cand, active, df, d)
            new_id = max(h["model_id"] for h in history) + 1
            if v["promote"]:
                active, active_id, active_train = cand, new_id, (str(start_train.date()), str((end_train - DAY).date()))
                promotions += 1
                outcome = "promoted"
            else:
                rejections += 1
                outcome = "rejected (active model kept)"
            history.append({"model_id": new_id, "decision_date": str(d.date()), "train_start": str(start_train.date()),
                            "train_end": str((end_train - DAY).date()), "reason": reason,
                            "candidate_mae": round(v["candidate_mae"], 4), "active_mae": round(v["active_mae"], 4), "outcome": outcome})
        preds[d] = (F.forecast_day(active, df, d), active_id)
    score(days[-1])                                   # the last day's actuals are due after the end
    D = pd.DataFrame(daily)
    D["ks_vs_training_window"] = [ks_rows.get(x, np.nan) for x in D["date"]]
    D["ks_flag"] = D["ks_vs_training_window"] > CFG["ks_flag_above"]
    D["date"] = pd.to_datetime(D["date"])
    after = D[D["date"] >= onset]
    first_ks = after.loc[after["ks_flag"], "date"].min() if scenario == "D1" else pd.NaT
    alert_dates = pd.to_datetime([a["detection_date"] for a in alerts])
    alert_starts = pd.to_datetime([a["episode_start"] for a in alerts])
    # detection delay counts only episodes that START on or after the onset. An alert condition that began
    # earlier (a false alarm in the calm months) and kept running is not a detection of the drift.
    first_alert = next((t for t, st0 in zip(alert_dates, alert_starts) if st0 >= onset), pd.NaT)
    first_s2_trigger = next((t for t, st0 in s2_triggers if st0 is not None and st0 >= onset), None)
    before = lambda xs: int(sum(1 for t in xs if t < onset)) if scenario == "D1" else 0
    delay = lambda t: int((t - onset).days) if (scenario == "D1" and pd.notna(t)) else np.nan
    q = D.assign(q=D["date"].dt.to_period("Q").astype(str)).groupby("q").apply(
        lambda g: g["sum_abs_error"].sum() / g["hours"].sum(), include_groups=False)
    summary = {"scenario": scenario, "strategy": strategy, "days": len(D),
               "MAE_kW": round(D["sum_abs_error"].sum() / D["hours"].sum(), 4),
               "RMSE_kW": round(float(np.sqrt(D["sum_sq_error"].sum() / D["hours"].sum())), 4),
               "retrain_attempts": attempts, "promotions": promotions, "failed_candidates": rejections,
               "alerts_total": len(alerts), "alerts_before_onset": before(alert_dates),
               "s2_triggers_before_onset": before([t for t, _ in s2_triggers]),
               "ks_flag_days_before_onset": int(D[D["date"] < onset]["ks_flag"].sum()) if scenario == "D1" else 0,
               "first_alert_date": str(first_alert.date()) if pd.notna(first_alert) else "",
               "alert_delay_days": delay(first_alert),
               "first_s2_trigger_date": str(first_s2_trigger.date()) if first_s2_trigger is not None else "",
               "s2_trigger_delay_days": delay(first_s2_trigger) if first_s2_trigger is not None else np.nan,
               "first_ks_flag_after_onset": str(first_ks.date()) if pd.notna(first_ks) else "",
               "ks_flag_delay_days": delay(first_ks),
               "run_seconds": round(time.time() - t0, 1)}
    P = pd.concat([pd.DataFrame({"forecast_kw": p.round(3), "actual_kw": df["kw"].reindex(p.index), "model_id": mid})
                   for p, mid in preds.values()])
    P.index.name = "timestamp"
    return D, pd.DataFrame(alerts), pd.DataFrame(history), summary, q.round(4).to_dict(), P


def save(scenario, strategy, D, A, H, S, Q, P):
    out = ROOT / "results" / "v2" / "runs" / f"{scenario}_{strategy}"
    out.mkdir(parents=True, exist_ok=True)
    D.drop(columns=["sum_abs_error", "sum_sq_error"]).to_csv(out / "daily.csv", index=False)
    A.reindex(columns=ALERT_COLS).to_csv(out / "alerts.csv", index=False)
    H.to_csv(out / "model_history.csv", index=False)
    P.to_csv(out / "predictions.csv")
    (out / "summary.json").write_text(json.dumps(dict(S, mae_by_quarter=Q), indent=2, default=str))


def main():
    df0 = F.load_hourly()
    ref = json.loads((ROOT / "results/v2/reference.json").read_text())["reference_mae_kw"]
    base = ROOT / "results" / "v2"
    (base / "config_snapshot.json").write_text(json.dumps(
        {"config": CFG, "reference_mae_kw": ref, "python": platform.python_version(),
         "pandas": pd.__version__, "numpy": np.__version__, "sklearn": sklearn.__version__}, indent=2))
    rows = []
    for sc in ("N", "D1"):
        for st in ("S0", "S1", "S2"):
            D, A, H, S, Q, P = run(sc, st, df0, ref)
            save(sc, st, D, A, H, S, Q, P)
            rows.append(S)
            print(f"{sc} {st}: MAE {S['MAE_kW']} kW | attempts {S['retrain_attempts']} | promoted {S['promotions']} | rejected {S['failed_candidates']} | {S['run_seconds']} s")
    comp = pd.DataFrame(rows)
    comp.to_csv(base / "comparison.csv", index=False)
    print("\n" + comp[["scenario", "strategy", "MAE_kW", "RMSE_kW", "retrain_attempts", "promotions", "failed_candidates",
                       "alert_delay_days", "s2_trigger_delay_days", "ks_flag_delay_days", "run_seconds"]].to_string(index=False))
    print("\nSaved: results/v2/comparison.csv and results/v2/runs/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
