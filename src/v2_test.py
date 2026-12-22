"""v2 tests: checks the SRS acceptance outcomes that apply to the simulation.

Run:  python src/v2_test.py      (after v2_prep.py, v2_forecast.py and v2_sim.py)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import v2_forecast as F
import v2_sim as S

R = F.ROOT / "results" / "v2"
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + name + (("  (" + str(detail) + ")") if detail else ""))


def runfile(sc, st, name):
    return R / "runs" / f"{sc}_{st}" / name


df0 = F.load_hourly()
ref = json.loads((R / "reference.json").read_text())["reference_mae_kw"]
thr = S.MON["trigger_factor"] * ref

# 1. leakage and DST (acceptance 3, 4, 5)
check("leakage test passed", json.loads((R / "leakage_test.json").read_text())["passed"])
prof = json.loads((R / "profile.json").read_text())
check("daylight-saving hours flagged (March and October each year)", len(prof["dst_hours_flagged"]) >= 6, len(prof["dst_hours_flagged"]))
d = pd.read_csv(runfile("N", "S0", "daily.csv"), parse_dates=["date"]).set_index("date")
mar = [t for t in pd.to_datetime(prof["dst_hours_flagged"]) if t.month == 3 and t.year == 2014]
check("a daylight-saving day is scored with 23 hours, not 24", mar and int(d.loc[mar[0].normalize(), "hours"]) == 23)
check("549 daily steps scored", len(d) == 549, len(d))

# 2. alerts (acceptance 6) and drift indication (acceptance 7)
a = pd.read_csv(runfile("D1", "S0", "alerts.csv"))
need = {"condition", "detection_date", "metric", "value", "threshold"}
check("D1 / S0: alert logged with all required fields", len(a) >= 1 and need <= set(a.columns))
check("D1 / S0: rolling MAE exceeds the trigger threshold after the onset",
      (pd.read_csv(runfile("D1", "S0", "daily.csv"), parse_dates=["date"]).query("date >= '2014-01-01'")["rolling_7d_mae_kw"] > thr).any())
k = pd.read_csv(runfile("D1", "S0", "daily.csv"), parse_dates=["date"])
check("D1: KS indication flagged at least once after the onset", bool(k.query("date >= '2014-01-01'")["ks_flag"].any()))
print("INFO  alerts in the calm series N: %d" % len(pd.read_csv(runfile("N", "S0", "alerts.csv"))))

cmp_ = pd.read_csv(R / "comparison.csv")
d1 = cmp_[cmp_.scenario == "D1"]
dl = d1[["alert_delay_days", "s2_trigger_delay_days", "ks_flag_delay_days"]].stack().dropna()
check("detection delays are never negative (only detections after the onset count)", bool((dl >= 0).all()), dl.min() if len(dl) else "")

# 3. S1 attempts (acceptance 8)
for sc in ("N", "D1"):
    h = pd.read_csv(runfile(sc, "S1", "model_history.csv"))
    check("S1 / %s: 18 attempts over 549 days" % sc, len(h) - 1 == 18, len(h) - 1)

# 4. S2: needs 3 consecutive days, cooldown, ignores a single spike (acceptance 9)
roll = conf = 0
for rl, dm in [(13, 14), (13, 14), (13, 9)]:
    roll, conf = S.update_streaks(rl, dm, 12.5, roll, conf)
check("S2 rule: three days above threshold are needed, a day below resets it", conf == 0 and roll == 3)
roll = conf = 0
trig = False
for rl, dm in [(14, 40)] + [(14, 9)] * 6:                    # ONE spike keeps the rolling mean high for a week
    roll, conf = S.update_streaks(rl, dm, 12.5, roll, conf)
    trig = trig or conf >= 3
check("S2 ignores a single spike (rolling mean stays high, but only one day is bad)", not trig)
h2 = pd.read_csv(runfile("D1", "S2", "model_history.csv"))
dates = pd.to_datetime(h2[h2["reason"] != "initial model"]["decision_date"])
gaps = dates.diff().dropna().dt.days
check("S2: cooldown of 14 days respected between attempts", bool((gaps >= 14).all()), "smallest gap %s days" % (gaps.min() if len(gaps) else "n/a"))
print("INFO  S2 attempts in the calm series N: %d" % (len(pd.read_csv(runfile("N", "S2", "model_history.csv"))) - 1))

# 5. a deliberately poor candidate is rejected and the active model stays (acceptance 10)
df = S.apply_scenario(df0, "N")
TR = F.CFG["initial_train"]
good = F.fit(df, *TR)
poor = F.fit(df.assign(kw=df["kw"] * 3), *TR)                       # trained on wrong targets on purpose
v = S.validate_candidate(poor, good, df, pd.Timestamp("2013-09-15"))
check("poor candidate is rejected (not promoted)", v["promote"] is False, "candidate %.1f vs active %.1f kW" % (v["candidate_mae"], v["active_mae"]))
v2 = S.validate_candidate(good, good, df, pd.Timestamp("2013-09-15"))
check("an equal candidate may be promoted (no worse rule)", v2["promote"] is True)

# 6. same rules for every strategy and reproducibility (NFR-04)
one = S.run("N", "S0", df0, ref)[3]
two = S.run("N", "S0", df0, ref)[3]
check("same inputs give identical numbers (seed 42)", one["MAE_kW"] == two["MAE_kW"] and one["RMSE_kW"] == two["RMSE_kW"])
comp = pd.read_csv(R / "comparison.csv")
check("comparison table has 6 rows (N and D1 x S0, S1, S2)", len(comp) == 6)
check("S0 never retrains", int(comp[comp.strategy == "S0"]["retrain_attempts"].sum()) == 0)
check("one run under 5 minutes, all six under 30 minutes (NFR-02)", comp["run_seconds"].max() < 300 and comp["run_seconds"].sum() < 1800,
      "max %.0f s, total %.0f s" % (comp["run_seconds"].max(), comp["run_seconds"].sum()))

print("\n=== %d of %d v2 checks passed ===" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
