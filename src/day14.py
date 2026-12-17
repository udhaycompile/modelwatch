"""Day 14: final validation.

1. Re-runs the earlier checks (day10 skip-check, day11, day12, day13)
2. Starts the real dashboard server and checks it answers
3. Checks all 13 acceptance criteria (AC-01 to AC-13) against the real files
4. Writes docs/FINAL_VALIDATION.md and docs/KNOWN_LIMITATIONS.md

Run:  python src/day14.py          (about 3 to 6 minutes)
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from checks import install_guard, load_series, need
from drift import make_features, psi
from policies import CONFIG, FEATURES, decide, promotion_decision, run_policy

install_guard("day14")
SRC = Path(__file__).resolve().parent
PY = sys.executable
RESULTS, DOCS = Path("results"), Path("docs")
DOCS.mkdir(exist_ok=True)
checks = []          # every line of the acceptance matrix


def add(cid, requirement, evidence, ok, detail=""):
    checks.append({"id": cid, "requirement": requirement, "evidence": evidence, "passed": bool(ok), "detail": detail})
    print(("PASS  " if ok else "FAIL  ") + f"{cid:<8}{requirement}" + (f"  ({detail})" if detail else ""), flush=True)


def run_script(name, *args):
    t0 = time.time()
    r = subprocess.run([PY, str(SRC / name), *args], capture_output=True, text=True,
                       env=dict(os.environ, PYTHONPATH=str(SRC)))
    return r.returncode == 0, time.time() - t0, (r.stdout + r.stderr)[-600:]


# ====================================================================== 1. re-run the earlier checks
print("--- 1. Re-running the earlier checks ---")
reruns = {}
for name, args, why in [("day10.py", (), "evaluation runs are all complete (nothing is redone)"),
                        ("day11.py", (), "final summary rebuilds and matches the saved runs"),
                        ("day12.py", (), "bad-file tests, timings, dashboard on every run, raw-data fingerprint"),
                        ("day13.py", (), "runs rebuilt from saved settings, code and dependency review, documents")]:
    ok, secs, tail = run_script(name, *args)
    reruns[name] = ok
    add("RERUN", f"python src/{name}: {why}", f"src/{name}", ok, f"{secs:.0f}s" if ok else "FAILED: " + tail.replace("\n", " ")[-200:])

# ====================================================================== 2. the real dashboard server
print("\n--- 2. Real dashboard server ---")
sock = socket.socket()
sock.bind(("127.0.0.1", 0))
port = sock.getsockname()[1]
sock.close()
proc = subprocess.Popen([PY, "-m", "streamlit", "run", str(SRC / "dashboard.py"), "--server.headless", "true",
                         "--server.port", str(port), "--server.address", "localhost",
                         "--browser.gatherUsageStats", "false"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
t0, ready, home = time.time(), False, 0
try:
    while time.time() - t0 < 40:
        try:
            if urllib.request.urlopen(f"http://localhost:{port}/_stcore/health", timeout=2).read().strip() == b"ok":
                ready = True
                home = urllib.request.urlopen(f"http://localhost:{port}/", timeout=5).status
                break
        except Exception:
            time.sleep(0.5)
finally:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
boot = time.time() - t0
add("LIVE", "dashboard server starts and answers in a browser-style request", "streamlit run src/dashboard.py",
    ready and home == 200, f"ready after {boot:.1f}s" if ready else "did not answer within 40s")

# ====================================================================== 3. the 13 acceptance criteria
print("\n--- 3. Acceptance criteria ---")
need(RESULTS / "series_info.json", RESULTS / "split.json", RESULTS / "monitor_config.json", RESULTS / "drift_plan.json",
     RESULTS / "day10_summary.csv", RESULTS / "final_findings.json", RESULTS / "day12_report.json",
     RESULTS / "day13_report.json", RESULTS / "timings.csv", "models/model_v1.joblib")
import joblib  # noqa: E402

s = load_series("data/processed/series.csv")
model0 = joblib.load("models/model_v1.joblib")
info0 = json.loads((RESULTS / "model_v1.json").read_text())
series_info = json.loads((RESULTS / "series_info.json").read_text())
split = json.loads((RESULTS / "split.json").read_text())
thr = json.loads((RESULTS / "monitor_config.json").read_text())["threshold_mae"]
plan = json.loads((RESULTS / "drift_plan.json").read_text())
F = json.loads((RESULTS / "final_findings.json").read_text())
d12_all = json.loads((RESULTS / "day12_report.json").read_text())
d13 = json.loads((RESULTS / "day13_report.json").read_text())
run_names = sorted(p.name for p in (RESULTS / "runs").iterdir() if (p / "config.json").exists())
eval_runs = [r for r in run_names if r.startswith("eval_")]
dash_src = (SRC / "dashboard.py").read_text()


def load_events(r):
    try:
        e = pd.read_csv(RESULTS / "runs" / r / "events.csv")
    except pd.errors.EmptyDataError:
        return pd.DataFrame(columns=["policy", "time", "event"])
    for c in ("time", "training_cutoff"):
        if c in e:
            e[c] = pd.to_datetime(e[c])
    return e


# AC-01  series loads, profile and rationale saved
reason = str(series_info.get("reason", ""))
add("AC-01", "Selected series loads; profiling summary and selected-series rationale are saved",
    "results/series_info.json, profile.csv, candidates.png",
    (RESULTS / "profile.csv").exists() and (RESULTS / "candidates.png").exists() and len(reason) > 20
    and "WRITE YOUR REASON" not in reason, f"series {series_info['client']}, {len(s):,} readings")

# AC-02  chronological split, no future leakage
feat = make_features(s)
leak_ok = True
for q in (0.2, 0.4, 0.6, 0.8):
    cut = s.index[int(len(s) * q)]
    s2 = s.copy()
    s2[s2.index > cut] = s2[s2.index > cut] * 3 + 100          # change only the future
    f2 = make_features(s2)
    same_past = feat[feat.index <= cut][FEATURES].equals(f2[f2.index <= cut][FEATURES])
    future_changed = not feat[feat.index > cut][FEATURES].equals(f2[f2.index > cut][FEATURES])
    leak_ok &= same_past and future_changed
order_ok = (pd.Timestamp(split["train"][1]) <= pd.Timestamp(split["calibration"][0])
            and pd.Timestamp(split["calibration"][1]) <= pd.Timestamp(split["validation"][0])
            and all(pd.Timestamp(x) >= pd.Timestamp(split["validation"][1]) for x in plan["start_points"]))
add("AC-02", "Chronological split; features use no future values",
    "results/split.json; changing the future leaves every earlier feature unchanged",
    leak_ok and order_ok and feat.index.is_monotonic_increasing, "4 future-change tests")

# AC-03  baseline + ML model, timestamped one-step forecasts
pf = RESULTS / "predictions_day4.csv"
pred_ok = pf.exists() and isinstance(pd.read_csv(pf, index_col=0, parse_dates=True, nrows=5).index, pd.DatetimeIndex)
add("AC-03", "Baseline and one ML model produce timestamped one-step forecasts",
    "results/baseline_scores.csv, model_scores.csv, predictions_day4.csv",
    (RESULTS / "baseline_scores.csv").exists() and (RESULTS / "model_scores.csv").exists() and pred_ok)

# AC-04  alert rule on a sequence deliberately above the limit; results only after actuals arrive
start0 = pd.Timestamp(plan["start_points"][0])
bad = s.copy()
bad[bad.index >= start0] = bad[bad.index >= start0] * 3                      # errors far above the limit
out = run_policy("none", bad, start0, 4, model0, thr, info0)
flags = [bool(x) for x in out["daily"]["alert"]]
rule_ok = flags == [False, True, True, True]
now = pd.Timestamp("2012-01-10")
dec_ok = (decide("triggered", now, now, 1, now) == (False, "") and decide("triggered", now, now, 2, now) == (True, "alert")
          and decide("triggered", now, now, 2, now + pd.Timedelta(days=3)) == (False, "suppressed_by_cooldown"))
timing_ok, streak_ok = True, True
for r in run_names:
    dm = pd.read_csv(RESULTS / "runs" / r / "daily_metrics.csv", parse_dates=["day_end"])
    pr = pd.read_csv(RESULTS / "runs" / r / "predictions.csv", index_col=0, parse_dates=True)
    n_ = dm[dm["policy"] == "none"].reset_index(drop=True)
    last_reading = pr[pr["policy"] == "none"].index[95::96]
    timing_ok &= bool(((last_reading + pd.Timedelta(minutes=15)) == n_["day_end"].to_numpy()[:len(last_reading)]).all())
    streak = 0
    for _, row in n_.iterrows():
        streak = streak + 1 if row["mae"] > thr else 0
        streak_ok &= bool(row["alert"]) == (streak >= CONFIG["alerts_in_a_row"])
add("AC-04", "Error updates only after actuals arrive; sustained-error rule alerts on a test sequence above the limit",
    "src/policies.py rule; live test sequence; every saved run re-checked",
    rule_ok and dec_ok and timing_ok and streak_ok,
    f"test sequence alerts {flags}; {len(run_names)} runs re-checked")

# AC-05  PSI against a fixed reference window, shown in dashboard
ref = s[(s.index >= split["train"][0]) & (s.index < split["train"][1])]
same = psi(ref, ref.sample(1000, random_state=1))
shifted = psi(ref, ref * 1.5)
add("AC-05", "PSI is calculated against a fixed reference window and shown in the dashboard",
    "src/drift.py psi(); results/drift_demo.csv; Monitoring page",
    same < 0.10 and shifted > 0.25 and (RESULTS / "drift_demo.csv").exists() and "PSI" in dash_src
    and 'split["train"]' in dash_src, f"same data {same:.3f}, +50% data {shifted:.2f}")

# AC-06  all policies from equal start, independent, expanding window
equal_start, expanding = True, True
for r in run_names:
    pr = pd.read_csv(RESULTS / "runs" / r / "predictions.csv", index_col=0, parse_dates=True)
    day1 = [g.iloc[:96]["forecast"].to_numpy() for _, g in pr.groupby("policy")]
    equal_start &= all(np.allclose(day1[0], x) for x in day1[1:])
    ev = load_events(r)
    tries = ev[ev["event"].astype(str).str.startswith(("promoted", "rejected"))]
    for _, g in tries.groupby("policy"):
        expanding &= g["training_rows"].is_monotonic_increasing
add("AC-06", "Three policies run independently from equal start; retraining uses an expanding window",
    "results/runs/*/predictions.csv, events.csv", equal_start and expanding, f"{len(run_names)} runs")

# AC-07  promotion rule and cooldown
rule_ok, cool_ok, n_rej, n_prom, n_sup = True, True, 0, 0, 0
for r in run_names:
    ev = load_events(r)
    tries = ev[ev["event"].astype(str).str.startswith(("promoted", "rejected"))]
    n_sup += int((ev["event"].astype(str) == "suppressed_by_cooldown").sum())
    for _, e in tries.iterrows():
        should = promotion_decision({"mae": e["cand_mae"], "rmse": e["cand_rmse"]}, {"mae": e["inc_mae"], "rmse": e["inc_rmse"]})
        rule_ok &= should == str(e["event"]).startswith("promoted")
        n_prom += str(e["event"]).startswith("promoted")
        n_rej += str(e["event"]).startswith("rejected")
    for p, g in tries.groupby("policy"):
        if p == "triggered":
            cool_ok &= bool((g["time"].diff().dropna() >= pd.Timedelta(days=CONFIG["cooldown_days"])).all())
add("AC-07", "A candidate worse on MAE or RMSE is rejected; cooldown blocks repeat triggers for 7 days",
    "results/runs/*/events.csv", rule_ok and cool_ok and n_rej > 0,
    f"{n_prom} kept, {n_rej} rejected, {n_sup} triggers blocked by cooldown")

# AC-08  records
add("AC-08", "CSV/JSON records contain run, metric, alert, model and retraining metadata",
    "results/runs/<run>/ (7 files each)", d12_all["tests"] and any(t["id"] == "INT-03" and t["passed"] for t in d12_all["tests"]),
    f"{len(run_names)} runs checked by day12")

# AC-09  dashboard shows the four things
pages_ok = all(x in dash_src for x in ['"Forecast"', '"Monitoring"', '"Retraining"', '"Results"'])
add("AC-09", "Dashboard shows forecast/error, monitoring state, retraining history and strategy comparison",
    "src/dashboard.py; day12 INT-04, NEG-15",
    pages_ok and any(t["id"] == "INT-04" and t["passed"] for t in d12_all["tests"]) and ready,
    "all pages open for every run; real server answered")

# AC-10  3 scenarios x 3 start points
sm = pd.read_csv(RESULTS / "day10_summary.csv")
drift_runs = sm[sm["scenario"] != "no_drift"]["run_id"].nunique()
pairs = sm[sm["scenario"] != "no_drift"][["scenario", "start"]].drop_duplicates()
add("AC-10", "Three scenarios at three start points; per-run and aggregate results saved",
    "results/day10_summary.csv, final_by_scenario.csv, final_report.md",
    drift_runs == 9 and len(pairs) == 9 and (RESULTS / "final_by_scenario.csv").exists() and (RESULTS / "final_report.md").exists(),
    f"{drift_runs} drift runs + {sm['run_id'].nunique() - drift_runs} control runs")

# AC-11  timings
tm = pd.read_csv(RESULTS / "timings.csv")
add("AC-11", "Three timing runs recorded and checked against the targets", "results/timings.csv",
    bool(tm["passed"].all()) and len(tm) >= 4,
    "; ".join(f"{r['test'].split(' (')[0]} {r['max_s']:.1f}s/{r['limit_s']}s" for _, r in tm.iterrows()))

# AC-12  bad file fails safely; raw data unchanged
neg = [t for t in d12_all["tests"] if t["id"].startswith("NEG-")]
add("AC-12", "Invalid-file tests fail safely; raw dataset fingerprint unchanged", "results/day12_report.json, raw_checksum.json",
    all(t["passed"] for t in neg) and len(neg) >= 14 and any(t["id"] == "AC-12" and t["passed"] for t in d12_all["tests"]),
    f"{len(neg)} negative tests")

# AC-13  metadata rerun, module review, dependency review
add("AC-13", "Metadata rerun, module review and dependency/cost review completed", "results/day13_report.json",
    d13["passed"] == d13["total"] and reruns.get("day13.py", False), f"{d13['passed']} of {d13['total']} checks")

sec_names = ("NEG-16", "NEG-17", "NEG-18")
login_ok = all(any(t["id"] == n and t["passed"] for t in d12_all["tests"]) for n in sec_names)
sec_ok = all(t["passed"] for t in d13["tests"] if t["id"].startswith("SEC-"))
add("SEC", "Login keeps strangers out; private login file stays out of Git", "day12 NEG-16 to NEG-18, day13 SEC-1/2",
    login_ok and sec_ok, "password check, blocked visitors, wrong ID/password rejected, secrets file ignored by Git")

rep_ids = [f"REP-{i}" for i in range(1, 7)]
rep_ok = all(any(t["id"] == n and t["passed"] for t in d12_all["tests"]) for n in rep_ids)
add("REP", "Final report (PDF, Word, print) builds from the saved results and matches them", "day12 REP-1 to REP-6",
    rep_ok, "PDF and Word open, numbers match the result files, print page is self-contained, missing results stop clearly")

# ====================================================================== 4. documents
print("\n--- 4. Documents ---")
ac = [c for c in checks if c["id"].startswith("AC-")]
all_ac = len(ac) == 13 and all(c["passed"] for c in ac)
stale = F["control_alert_days_never"] >= 7
tm_text = "; ".join(f"{r['test'].split(' (')[0]}: {r['median_s']:.1f}s (limit {r['limit_s']}s)" for _, r in tm.iterrows())

rows = ["| ID | Requirement | Evidence | Result |", "|---|---|---|---|"]
for c in checks:
    rows.append(f"| {c['id']} | {c['requirement']} | {c['evidence']} | {'PASS' if c['passed'] else 'FAIL'}"
                f"{' - ' + c['detail'] if c['detail'] and c['passed'] else ''} |")
nfr = [("NFR-01 Usability", "Demonstration checklist below (you tick it during the demo)"),
       ("NFR-02 Performance", "results/timings.csv (AC-11)"), ("NFR-03 Reliability", "Negative tests NEG-01 to NEG-15 (AC-12)"),
       ("NFR-04 Reproducibility", "config.json in every run; runs rebuilt in day13 (AC-13)"),
       ("NFR-05 Maintainability", "results/module_review.md (AC-13)"), ("NFR-06 Data integrity", "raw fingerprint (AC-12)"),
       ("NFR-07 Cost", "results/dependencies.md (AC-13)")]
FINAL = f"""# ModelWatch: final validation (MW-SRS-1.1)

Generated by `python src/day14.py` on {pd.Timestamp.now():%d %b %Y, %H:%M}.

**Result: {'all 13 acceptance criteria pass. The MVP is complete.' if all_ac else 'NOT ALL criteria pass. See the FAIL rows below.'}**
Items that are limits rather than failures are listed in `docs/KNOWN_LIMITATIONS.md`.

## Acceptance criteria and live checks

{chr(10).join(rows)}

## Non-functional requirements

| Requirement | Evidence |
|---|---|
{chr(10).join(f'| {a} | {b} |' for a, b in nfr)}

Timings (median of 3 runs): {tm_text}. The dashboard load time is measured without a browser (page built in a test harness); the real server answered after {boot:.1f}s.

## Demonstration checklist (NFR-01)

Run the dashboard and tick each item without opening any code:

- [ ] I can launch the dashboard with one command
- [ ] I can say which meter is used (Overview, top left card)
- [ ] I can say whether the model is OK or in ALERT right now (Overview, status block)
- [ ] I can show when each strategy retrained and whether the new model was kept (Retraining page)
- [ ] I can say which strategy had the lowest error in this run (Overview, top right card)
- [ ] I can show the comparison of all runs and its limits (Results page)

Signed off by: ____________________  Date: ______________
"""
(DOCS / "FINAL_VALIDATION.md").write_text(FINAL)

LIM = [
    ("L1", "Alert limit", "The alert limit was set once on the first weeks and never updated.",
     (f"With no drift, the never-retrain model was above the limit on {F['control_alert_days_never']:.0f} of 28 days, so an alert "
      f"cannot tell fake drift from an old model." if stale else
      f"With no drift the never-retrain model was above the limit on {F['control_alert_days_never']:.0f} of 28 days."),
     "Re-calibrate the limit on a rolling window; compare against the control run.", "FR-07"),
    ("L2", "Alert limit", "One false alarm on a weekend day in the validation weeks (Day 5).",
     "Weekends look different from weekdays; a single threshold fits both loosely.",
     "A separate limit for weekends, or a day-of-week aware error.", "FR-07"),
    ("L3", "Retraining", "A new model is checked on the 14 days before the retrain, so it cannot learn from those last 14 days.",
     "Retraining helps less than it could after a sudden change.",
     "Try a shorter validation window as an extra experiment (not run).", "FR-11"),
    ("L4", "Evidence", "One meter, three start points, 28 days per run, no randomness.",
     "Differences of a few percent (for example alert vs every 7 days) are not reliable.",
     "More meters and start points, then report ranges.", "FR-15"),
    ("L5", "Evidence", "Drift is fake (added by us to a copy of the data).",
     "Real drift can be slower, partial or mixed.", "Test on a dataset with a documented real change.", "FR-09"),
    ("L6", "Evidence", "The pattern shift (1 hour later) barely changes the error for this model.",
     f"Extra error was {F['drift_cost_never_kw']['pattern_shift']:+.1f} kW for never retrain, so it cannot separate the strategies.",
     "Use a larger shift (for example 3 hours).", "FR-09"),
    ("L7", "Evidence", "Detection delay is close to its minimum (2 days).",
     "The alert rule needs two bad days, and the old model was often already above the limit." if stale
     else "The alert rule needs two bad days in a row.", "Measure on a model that starts below the limit.", "FR-08"),
    ("L8", "Evidence", "Absolute errors cannot be compared across start points.",
     "Later start points have more training history.", "Compare strategies inside one start point (the report does).", "FR-15"),
    ("L9", "Performance", "Dashboard load time is measured without a browser drawing the page.",
     "The real browser time is slightly longer.", "Time it in the browser with developer tools.", "NFR-02"),
    ("L10", "Data", "A gap in the 15-minute readings only raises a warning when the series is loaded.",
     "The evaluation windows fail hard on gaps; other places do not.", "Fill or reject gaps at load time.", "NFR-03"),
    ("L11", "Interface", "The dashboard loads a free font from the internet.",
     "Offline, it falls back to a system font; nothing else leaves the laptop.", "Bundle the font locally.", "NFR-07"),
    ("L12", "Access", "One showcase login (a single ID), meant for a local demo.",
     "No limit on wrong attempts, no password reset, no separate users; not suitable for public hosting.",
     "Use a proper identity service if the dashboard is ever hosted online.", "NFR-07"),
    ("L13", "Scope", "Local only: no cloud hosting, no live data, one client.", "Outside the MVP by design.",
     "Phase 2 in the SRS.", "Section 8.1"),
    ("L14", "Report", "The final report is a snapshot of the saved result files, made when you press Create report.",
     "If you rerun experiments later, press Create report again; an old report is not updated by itself. Print uses your browser's print window.",
     "Optional: add a date stamp check or auto-refresh in a later version.", "Extra (not in SRS)"),
]
decisions = [
    "Start points (2011-06-06, 2012-06-04, 2013-06-03) were kept as planned and fixed before any evaluation run.",
    "The drift injection day was moved from day 7 to day 10 on Day 8, before any evaluation run, so it does not line up with the 7-day schedule.",
    "The alert limit (95th percentile of calibration days) was frozen on Day 5 and never changed afterwards.",
    "The Day 5 weekend false alarm was kept as a limit instead of re-tuning the limit on the validation weeks.",
    "The evaluation weeks were used once (Day 10) and not used to change any setting.",
]
KL = ("# Known limitations register\n\nGenerated by `python src/day14.py`. Required by SRS section 8.1: anything not fully met is "
      "documented here.\n\n| ID | Area | Limitation | Effect | Next step | Related |\n|---|---|---|---|---|---|\n" +
      "\n".join(f"| {a} | {b} | {c} | {d} | {e} | {f} |" for a, b, c, d, e, f in LIM) +
      "\n\n## Decisions taken before looking at results\n\n" + "\n".join(f"- {x}" for x in decisions) + "\n")
(DOCS / "KNOWN_LIMITATIONS.md").write_text(KL)
add("DOC", "docs/FINAL_VALIDATION.md and docs/KNOWN_LIMITATIONS.md written", "docs/", True, f"{len(LIM)} limitations listed")

# ====================================================================== 5. report
passed = sum(c["passed"] for c in checks)
(RESULTS / "day14_report.json").write_text(json.dumps(
    {"finished_at": pd.Timestamp.now().isoformat(timespec="seconds"), "passed": passed, "total": len(checks),
     "all_13_acceptance_criteria_pass": all_ac, "checks": checks}, indent=2))
print(f"\n=== {passed} of {len(checks)} final checks passed; acceptance criteria: "
      f"{sum(c['passed'] for c in ac)} of 13 ===")
for c in checks:
    if not c["passed"]:
        print("FAILED:", c["id"], c["requirement"], c["detail"])
print("\nWritten: docs/FINAL_VALIDATION.md, docs/KNOWN_LIMITATIONS.md, results/day14_report.json")
sys.exit(0 if passed == len(checks) else 1)
