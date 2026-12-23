"""Day 13: reproducibility, code review, dependency/cost review, and documents.

Checks (AC-13):  NFR-04 rerun from the saved settings, NFR-05 module structure, NFR-07 free + local.
Writes:          README.md, docs/DEMO_SCRIPT.md, requirements.txt,
                 results/module_review.md, results/dependencies.md, results/environment.json,
                 results/day13_report.json

Run:  python src/day13.py
"""
import ast
import importlib.metadata as md
import json
import platform
import re
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from checks import install_guard, load_series, need
from drift import inject
from policies import FEATURES, MODEL_SETTINGS, run_policy

install_guard("day13")
SRC = Path(__file__).resolve().parent
RESULTS = Path("results")
DOCS = Path("docs")
tests = []


def record(tid, name, ok, detail=""):
    tests.append({"id": tid, "test": name, "passed": bool(ok), "detail": detail})
    print(("PASS  " if ok else "FAIL  ") + f"{tid:<8}{name}" + (f"  ({detail})" if detail else ""), flush=True)


need(RESULTS / "final_findings.json", RESULTS / "day12_report.json", RESULTS / "timings.csv",
     RESULTS / "series_info.json", RESULTS / "split.json", RESULTS / "monitor_config.json",
     RESULTS / "drift_plan.json", "models/model_v1.joblib")
s = load_series("data/processed/series.csv")
model0 = joblib.load("models/model_v1.joblib")
info0 = json.loads((RESULTS / "model_v1.json").read_text())
run_names = sorted(p.name for p in (RESULTS / "runs").iterdir() if (p / "config.json").exists())

# ====================================================================== 1. rerun from the saved settings (NFR-04)
print("--- Reproducibility: rebuild runs from their saved settings and compare ---")


def rerun(run_id):
    d = RESULTS / "runs" / run_id
    cfg = json.loads((d / "config.json").read_text())
    if cfg["model"] != MODEL_SETTINGS or cfg["features"] != FEATURES:
        return False, "saved model/feature settings differ from the code"
    start = pd.Timestamp(cfg["date_ranges"].get("evaluation_window", cfg["date_ranges"].get("demo_window"))[0])
    days = int(cfg["date_ranges"].get("evaluation_window", cfg["date_ranges"].get("demo_window"))[1])
    sc = cfg["scenario"]
    series = s if not sc["injected_at"] else inject(s, sc["type"], pd.Timestamp(sc["injected_at"]))
    saved = pd.read_csv(d / "predictions.csv", index_col=0, parse_dates=True)
    try:
        saved_ev = pd.read_csv(d / "events.csv")
    except pd.errors.EmptyDataError:
        saved_ev = pd.DataFrame(columns=["policy", "time", "event"])
    for p in cfg["policies"]:
        out = run_policy(p, series, start, days, model0, cfg["alert_threshold_mae"], info0, cfg=cfg["policy_settings"])
        sp = saved[saved["policy"] == p]
        same_pred = (len(sp) == len(out["preds"]) and
                     np.allclose(sp["forecast"].to_numpy(), out["preds"]["forecast"].to_numpy(), atol=1e-9) and
                     (sp["model_version"].to_numpy() == out["preds"]["model_version"].to_numpy()).all())
        old = saved_ev[saved_ev["policy"] == p][["time", "event"]].astype(str).to_numpy().tolist()
        new = (out["events"][["time", "event"]].astype(str).to_numpy().tolist() if len(out["events"]) else [])
        if not same_pred or old != new:
            return False, f"{p}: forecasts {'match' if same_pred else 'DIFFER'}, events {'match' if old == new else 'DIFFER'}"
    return True, f"{len(cfg['policies'])} strategies, forecasts and retrain events identical"


controls = [r for r in run_names if r.endswith("no_drift")]
drifted = [r for r in run_names if r.startswith("eval_") and not r.endswith("no_drift")]
picks = ([drifted[0]] if drifted else []) + ([controls[-1]] if controls else [])
if not picks:
    picks = run_names[:1]
for i, rid in enumerate(picks, 1):
    t0 = time.time()
    ok, why = rerun(rid)
    record(f"REPRO-{i}", f"rebuild {rid} from config.json: same result", ok, f"{why}, {time.time() - t0:.0f}s")
cfg0 = json.loads((RESULTS / "runs" / picks[0] / "config.json").read_text())
need_keys = ["dataset", "series", "date_ranges", "features", "model", "policy_settings", "scenario",
             "random_seed", "alert_threshold_mae", "run_id", "created_at"]
record("REPRO-3", "every run records dataset, series, dates, model, policy, scenario and seed",
       all(all(k in json.loads((RESULTS / "runs" / r / "config.json").read_text()) for k in need_keys) for r in run_names))

# ====================================================================== 2. module review (NFR-05)
print("\n--- Code structure: one job per file, clean layers ---")
ROLES = {
    "checks.py": "Input checks and visible failures",
    "day2.py": "Ingestion: read raw file, profile meters, pick one",
    "day3.py": "Chronological split, features, baselines",
    "day4.py": "Train the random forest forecaster",
    "day5.py": "Delayed actuals, daily error monitor, alert limit",
    "day6.py": "Drift check (PSI) and fake-drift demo",
    "drift.py": "Shared tools: PSI, fake drift, features",
    "policies.py": "Retraining strategies, cooldown, promotion rule",
    "records.py": "Save every experiment as CSV/JSON",
    "day8.py": "Policy tests and demo run",
    "day10.py": "Evaluation runs (12 experiments)",
    "day11.py": "Final summary and findings",
    "day12.py": "Negative tests, timings, integration tests",
    "day13.py": "Reproducibility, reviews, documents",
    "day14.py": "Final validation and limitations register",
    "official_auth.py": "Dashboard login: password check",
    "setup_official_login.py": "One-time setup of the private login",
    "login_view.py": "Animated login screen (display only)",
    "report.py": "Builds the final report: PDF, Word, printable page",
    "report_ui.py": "Final report panel on the Results page",
    "fix_effects.py": "One-time helper that fixes the dashboard effects",
    "upgrade_look.py": "One-time helper for the 3D tilt look",
    "fix_cloud.py": "One-time helper that makes the effects work on Streamlit Cloud",
    "fix_mobile.py": "One-time helper that makes the dashboard fit phones",
    "fix_layout.py": "One-time helper for less empty space and separate scrolling",
    "fix_bottom.py": "One-time helper that adds space under the last line of each page",
    "v2_prep.py": "v2: hourly data, daylight-saving flags and profiling",
    "v2_forecast.py": "v2: day-ahead forecast, baselines and leakage test",
    "v2_sim.py": "v2: daily simulation of S0, S1 and S2 with scenarios N and D1",
    "v2_test.py": "v2: tests for the new SRS acceptance outcomes",
    "v2_ui.py": "v2: dashboard pages that read the saved v2 results",
    "apply_v2_ui.py": "One-time helper that adds the SRS v2 page to the dashboard",
    "v2_report.py": "v2: writes the findings document from the saved results",
    "upgrade_glass.py": "One-time helper for glass blocks and wires",
    "apply_ui_update.py": "One-time helper that adds the new login and report panel",
    "dashboard.py": "Dashboard (display only)",
}
FORBIDDEN = {                      # layer rules: file -> imports it must NOT use
    "dashboard.py": {"sklearn", "joblib", "policies", "records"},      # no training inside the screen
    "policies.py": {"streamlit", "plotly", "matplotlib"},
    "records.py": {"streamlit", "plotly", "matplotlib", "sklearn"},
    "drift.py": {"streamlit", "plotly", "matplotlib", "sklearn"},
    "checks.py": {"streamlit", "plotly", "matplotlib", "sklearn"},
    "report.py": {"streamlit", "plotly", "sklearn", "login_view", "report_ui"},   # the builder has no screen code
}
STD = set(sys.stdlib_module_names)
files = sorted(p for p in SRC.glob("*.py"))
imports, lines, doc = {}, {}, {}
for p in files:
    tree = ast.parse(p.read_text())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module.split(".")[0])
    imports[p.name] = names
    lines[p.name] = len(p.read_text().splitlines())
    doc[p.name] = (ast.get_docstring(tree) or "").splitlines()[0] if ast.get_docstring(tree) else ""
local = {p.stem for p in files}
violations = [f"{f} imports {', '.join(sorted(imports[f] & bad))}" for f, bad in FORBIDDEN.items()
              if f in imports and imports[f] & bad]
record("MOD-1", "layer rules hold (screen does not train, logic does not draw)", not violations, "; ".join(violations))
unknown = [p.name for p in files if p.name not in ROLES]
record("MOD-2", "every file in src has a described job", not unknown, "not described: " + ", ".join(unknown) if unknown else "")
no_doc = [f for f in imports if not doc[f]]
record("MOD-3", "every file starts with a short description", not no_doc, "missing: " + ", ".join(no_doc) if no_doc else "")

rows = ["| File | Job | Lines | Uses (own files) | Uses (libraries) |", "|---|---|---|---|---|"]
for f in imports:
    own = ", ".join(sorted(n + ".py" for n in imports[f] & local - {Path(f).stem})) or "-"
    libs = ", ".join(sorted(n for n in imports[f] - local - STD)) or "-"
    rows.append(f"| {f} | {ROLES.get(f, '?')} | {lines[f]} | {own} | {libs} |")
RESULTS.mkdir(exist_ok=True)
(RESULTS / "module_review.md").write_text(
    "# Module review (NFR-05)\n\nGenerated by `python src/day13.py`.\n\n" + "\n".join(rows) +
    "\n\nLayer rules checked: the dashboard never imports training code; policies, records, drift and checks never import "
    "any drawing library.\n")

# ====================================================================== 3. dependencies and cost (NFR-07)
print("\n--- Dependencies and cost: free, open source, local ---")
third = sorted({n for f in imports for n in imports[f] if n not in local and n not in STD})
dist_of = md.packages_distributions()
OSI_WORDS = re.compile(r"\b(osi approved|mit|bsd|apache|psf|python software foundation|mpl|mozilla|isc|0bsd)\b", re.I)
pkgs, bad_lic = [], []
for name in third:
    dist = (dist_of.get(name) or [name])[0]
    try:
        meta = md.metadata(dist)
    except md.PackageNotFoundError:
        bad_lic.append(f"{name}: not installed")
        continue
    cls = [c for c in (meta.get_all("Classifier") or []) if c.startswith("License")]
    expr = meta.get("License-Expression") or ""
    short = (meta.get("License") or "")
    short = short if len(short) <= 80 else ""
    label = expr or (cls[-1].split("::")[-1].strip() if cls else short) or "unknown"
    if not OSI_WORDS.search(" ".join(cls + [expr, short])):
        bad_lic.append(f"{dist}: {label}")
    pkgs.append({"import": name, "package": dist, "version": md.version(dist), "license": label})
record("DEP-1", f"all {len(pkgs)} libraries are open source", not bad_lic, "; ".join(bad_lic))
(Path("requirements.txt")).write_text(
    f"# Python {platform.python_version()} - generated by src/day13.py\n" +
    "".join(f"{p['package']}=={p['version']}\n" for p in sorted(pkgs, key=lambda x: x["package"].lower())))
record("DEP-2", "requirements.txt written with exact versions", True, f"{len(pkgs)} packages")

CLOUD = {"boto3", "botocore", "azure", "google", "openai", "anthropic", "requests", "urllib3", "httpx", "psycopg2", "sqlalchemy"}
cloud = sorted({n for f in imports for n in imports[f] & CLOUD})
record("DEP-3", "no cloud, database or paid-API library is used", not cloud, ", ".join(cloud))

cfg_path = Path(".streamlit/config.toml")
cfg_text = cfg_path.read_text() if cfg_path.exists() else ""
parsed = tomllib.loads(cfg_text) if cfg_text else {}
if parsed.get("browser", {}).get("gatherUsageStats") is False:
    record("DEP-4", "dashboard usage statistics are switched off (stays fully local)", True)
elif "browser" not in parsed:
    cfg_path.parent.mkdir(exist_ok=True)
    cfg_path.write_text(cfg_text.rstrip("\n") + "\n\n[browser]\ngatherUsageStats = false\n")
    record("DEP-4", "dashboard usage statistics switched off in .streamlit/config.toml", True, "setting added now")
else:
    record("DEP-4", "dashboard usage statistics are switched off", False,
           "add  gatherUsageStats = false  under [browser] in .streamlit/config.toml")

hosts = {}
for p in files:
    for h in re.findall(r"https?://([A-Za-z0-9.-]+)", p.read_text()):
        hosts.setdefault(h, set()).add(p.name)
runtime_hosts = sorted(h for h, fs in hosts.items() if "dashboard.py" in fs)
dep_lines = ["# Dependency and cost review (NFR-07)", "",
             "| Package | Version | License |", "|---|---|---|"] + \
            [f"| {p['package']} | {p['version']} | {p['license']} |" for p in sorted(pkgs, key=lambda x: x["package"].lower())] + [
             "", "All libraries are free and open source. Nothing here needs an account, an API key or a paid service.",
             "", "External web addresses written in the code: " + (", ".join(sorted(hosts)) or "none"),
             "Used by the dashboard while it runs: " + (", ".join(runtime_hosts) or "none") +
             " (a free font; if it cannot be reached the dashboard uses a system font)."]
(RESULTS / "dependencies.md").write_text("\n".join(dep_lines) + "\n")
(RESULTS / "environment.json").write_text(json.dumps({
    "python": platform.python_version(), "system": f"{platform.system()} {platform.release()}",
    "machine": platform.machine(), "packages": {p["package"]: p["version"] for p in pkgs},
    "recorded": pd.Timestamp.now().isoformat(timespec="seconds")}, indent=2))

# ====================================================================== 4. documents
sec = Path(".streamlit/secrets.toml")
if sec.exists():
    ignored = ".streamlit/secrets.toml" in Path(".gitignore").read_text().splitlines() if Path(".gitignore").exists() else False
    tracked = subprocess.run(["git", "ls-files", ".streamlit/secrets.toml"], capture_output=True, text=True).stdout.strip() \
        if shutil.which("git") else ""
    record("SEC-1", "private login file is kept out of Git", ignored and not tracked,
           "listed in .gitignore, not tracked" if ignored and not tracked else
           "add .streamlit/secrets.toml to .gitignore" + (" and remove it from Git" if tracked else ""))
    record("SEC-2", "private login file can only be read by you", (sec.stat().st_mode & 0o077) == 0,
           "permissions " + oct(sec.stat().st_mode & 0o777))
else:
    record("SEC-1", "private login file is kept out of Git", True, "no secrets file in this folder")

print("\n--- Documents ---")
F = json.loads((RESULTS / "final_findings.json").read_text())
series_info = json.loads((RESULTS / "series_info.json").read_text())
split = json.loads((RESULTS / "split.json").read_text())
thr = json.loads((RESULTS / "monitor_config.json").read_text())["threshold_mae"]
plan = json.loads((RESULTS / "drift_plan.json").read_text())
d12 = json.loads((RESULTS / "day12_report.json").read_text())
tm = pd.read_csv(RESULTS / "timings.csv")
tm_text = "; ".join(f"{r['test']}: {r['median_s']:.1f}s (limit {r['limit_s']}s)" for _, r in tm.iterrows())
d = lambda x: str(x)[:10]
client = series_info["client"]
bullets = "\n".join("- " + x for x in F["sentences"])
limits = "\n".join("- " + x for x in F["limits"])
starts = ", ".join(plan["start_points"])

README = r"""<!-- generated by src/day13.py: rerun it to refresh the numbers -->
# ModelWatch

**A small local tool that compares three ways of retraining a forecasting model: never, every 7 days, or only when its error gets too high.**

A forecasting model slowly gets worse as the world changes. Retraining costs time, and retraining too early can even make things worse.
ModelWatch replays real electricity data day by day, watches the model's error, adds fake changes (drift) on purpose, and measures which retraining rule works best.

- Data: UCI *Electricity Load Diagrams 2011-2014* (DOI 10.24432/C58C86, CC BY 4.0), meter **@@SERIES@@**, one reading every 15 minutes.
- Model: random forest that predicts the next 15 minutes from the last reading, yesterday and last week.
- Everything runs on one laptop, with free open-source tools.

## What we found

@@FINDINGS@@

Full report: `results/final_report.md`. These are the results of one meter, three start points and 28 days per run: a worked example, not proof.

## How it works

```mermaid
flowchart LR
  RAW[Raw UCI file] --> PICK[day2: pick a meter] --> SER[series.csv]
  SER --> SPLIT[day3: split + features] --> MODEL[day4: train model]
  MODEL --> MON[day5: error monitor + alert limit]
  SER --> DRIFT[day6: drift check and fake drift]
  MODEL --> POL[policies.py: 3 retraining rules]
  MON --> POL
  DRIFT --> POL
  POL --> REC[records.py: saved runs]
  REC --> EVAL[day10: 12 experiments] --> SUM[day11: summary]
  REC --> DASH[dashboard.py]
  SUM --> DASH
```

- **Split by time, never shuffled:** train @@TRAIN@@, calibration @@CAL@@, validation @@VAL@@. The evaluation weeks were not touched until Day 10.
- **Alert rule:** the daily error is above @@THR@@ kW (the 95th percentile of the calibration days, frozen) on 2 days in a row.
- **Retraining rules:** *none*; *every 7 days*; *only on alert* (with a 7-day cooldown). Each retrain uses all data up to 14 days ago (expanding window).
- **A new model is kept only if** it is not worse than the old one on both MAE and RMSE over the 14 days before the retrain.
- **Fake drift** (added to a copy, never to the raw file): level shift (+20%), variability shift (+30%), pattern shift (1 hour later), plus a no-drift control. Start points: @@STARTS@@.

## Run it

Python 3.11 or newer. From the project folder:

```
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

The dashboard has a private showcase login. First time only, create your login (it is saved in `.streamlit/secrets.toml`, which is never committed):

```
python src/setup_official_login.py
```

The login screen is animated (3D scene, no sound). The Results page has a **Final report** panel that saves the results as a PDF, a Word file, or prints them (`src/report.py` builds it; it needs `python-docx` and `reportlab`, both in `requirements.txt`).

Put the unzipped dataset file at `data/raw/LD2011_2014.txt` (download from the UCI page above). Then run the steps in order:

```
python src/day2.py             # compare meters (then: python src/day2.py @@SERIES@@)
python src/day3.py             # split, features, baselines
python src/day4.py             # train the model
python src/day5.py             # error monitor and alert limit
python src/day6.py             # drift check and plan
python src/day8.py             # policy tests and a demo run
python src/day10.py            # the 12 evaluation runs
python src/day11.py            # final summary
streamlit run src/dashboard.py --server.address localhost
```

Pages: Overview, Forecast, Monitoring, 3D view, Retraining, Results, Settings.

## SRS v2 (day-ahead hourly forecast)

A second build sits beside the first one and follows SRS MW-SRS-001 v1.1 (10-workday scope). Nothing in v1 was changed.

- Forecast at 00:00 for the next 24 hourly values (mean kW), using lags of 24, 48 and 168 hours plus hour, day of week and weekend. Model: HistGradientBoosting. Baselines: same hour yesterday and same hour last week.
- Six runs: scenarios N (normal) and D1 (load x1.30 from 1 Jan 2014), each with strategy S0 (never retrain), S1 (try every 30 days) or S2 (retrain when the error stays high, 14-day cooldown). Evaluation: 549 days (Jul 2013 to Dec 2014).
- Drift (KS test above 0.20) is only a signal. It never starts a retrain. A new model is promoted only if it is no worse than the active one.
- Daylight-saving hours are flagged and left out of scoring. A leakage test checks that no feature looks past the forecast time.
- S2 acts only when the rolling 7-day error and that day's own error are both above the limit for 3 days in a row, so one spike cannot cause a retrain. The alert itself follows the SRS exactly. Details: `docs/V2_FINDINGS.md`.

Run in this order:

```
python src/v2_prep.py
python src/v2_forecast.py
python src/v2_sim.py
python src/v2_test.py
python src/v2_report.py
```

Then open the dashboard and choose the page **SRS v2** (4 tabs: Overview, Forecast and Error, Alerts and Model History, Strategy Comparison). Results are in `results/v2/`; the written findings are in `docs/V2_FINDINGS.md`.

## Checks

- `python src/day8.py`: promotion rule, cooldown, expanding window, rerun test.
- `python src/day12.py`: bad-file tests, dashboard on every run, timings, raw-file fingerprint (@@NTESTS@@ checks passed on the last run).
- `python src/day14.py`: final validation of all 13 acceptance criteria, plus a live start of the dashboard.
- `python src/day13.py`: rebuilds runs from their saved settings and compares, reviews the code structure and dependencies.

Timings on the development laptop: @@TIMINGS@@.

## Folders

| Folder | What is inside |
|---|---|
| `src/` | The code, one job per file (see `results/module_review.md`) |
| `results/runs/<run>/` | One folder per experiment: settings, forecasts, daily errors, alerts, retrain events, summary |
| `results/final_*` | Final tables and the report |
| `results/v2/` | SRS v2 runs, scores and comparison |
| `data/`, `models/` | Not in Git (large or rebuilt by the scripts) |

## Known limits

@@LIMITS@@

Full register: `docs/KNOWN_LIMITATIONS.md`. Acceptance results (AC-01 to AC-13): `docs/FINAL_VALIDATION.md`.

## Reproducibility and cost

- Every run saves its settings in `config.json` (dataset, meter, dates, model, policies, scenario, seed). `src/day13.py` rebuilds runs from that file and checks the forecasts are identical.
- The raw data file is never changed; its SHA-256 fingerprint is in `results/raw_checksum.json`.
- Free and open-source libraries only (`results/dependencies.md`). No account, API key or cloud service.

## License and data

Code: add a license of your choice before publishing it (for example MIT). Data: UCI Electricity Load Diagrams 2011-2014, CC BY 4.0, DOI 10.24432/C58C86.
"""
for k, v in {"@@SERIES@@": client, "@@FINDINGS@@": bullets, "@@TRAIN@@": f"{d(split['train'][0])} to {d(split['train'][1])}",
             "@@CAL@@": f"{d(split['calibration'][0])} to {d(split['calibration'][1])}",
             "@@VAL@@": f"{d(split['validation'][0])} to {d(split['validation'][1])}", "@@THR@@": f"{thr:.3f}",
             "@@STARTS@@": starts, "@@NTESTS@@": f"{d12['passed']} of {d12['total']}", "@@TIMINGS@@": tm_text,
             "@@LIMITS@@": limits}.items():
    README = README.replace(k, v)

readme_path = Path("README.md")
if readme_path.exists() and "generated by src/day13.py" not in readme_path.read_text():
    readme_path.rename("README.old.md")
    print("(your old README.md was kept as README.old.md)")
readme_path.write_text(README)

g = F["control_gain_pct"]
DEMO = r"""<!-- generated by src/day13.py -->
# ModelWatch: demo script (about 7 minutes)

**Before you start (2 minutes):**
1. Close other apps. Open Terminal in the project folder, then `source .venv/bin/activate`.
2. `streamlit run src/dashboard.py --server.address localhost`, hard-refresh the page (`Cmd + Shift + R`), then sign in with your showcase login (created with `python src/setup_official_login.py`).
3. Click once on the page (this lets the sound play). Pick the run `eval_@@START1@@_level_shift` and the strategy "Only on alert".
4. Have `results/final_report.md` open in another tab as a backup.

## The talk

| Time | Screen | What to say (simple words) |
|---|---|---|
| 0:00 | Overview | "A forecasting model slowly gets old. When should we retrain it? Too early wastes effort, too late gives bad forecasts. ModelWatch tests three rules on real electricity data: never, every 7 days, or only when the error gets too high." |
| 0:45 | Overview, top cards | "One meter, @@SERIES@@. We add a fake change on purpose, here a 20% jump, so we know exactly when the world changed. The alert limit is @@THR@@ kW and it is frozen: we set it once on separate weeks and never touched it." |
| 1:30 | Overview, status + gauge | "Each strategy has its own copy of the model. The red ALERT means the error was above the limit two days in a row." (Click anywhere: the thunder shows where you click. Smoke and blinking mark the risk areas.) |
| 2:15 | Forecast | "Black is the real power, colour is the forecast. The lower panel is the error. The dotted line is where we added the drift." |
| 3:00 | Monitoring | "Top: the daily error against the limit. Bottom: a drift score called PSI. It compares the last 7 days with fixed reference weeks. Above 0.25 means a big change." |
| 3:45 | Retraining | "Every retrain try is listed. A new model is kept only if it is not worse on both MAE and RMSE over the 14 days before. After a try there is a 7-day cooldown. Some new models are rejected, and that is the safety net working." |
| 4:30 | 3D view | "Same results as ribbons, one per strategy. Drag to turn it." (Optional, 20 seconds.) |
| 5:00 | Results | "All 12 runs together: 3 kinds of drift, 3 start points, and a no-drift control." Read the key lines below. |
| 6:15 | Results, known limits | "What I would not claim, and what I would do next." |
| 6:45 | Close | "Everything runs locally with free tools, every run can be rebuilt from its saved settings, and the raw data was never changed." |

## Key lines for the Results page

@@FINDINGS@@

**The honest finding to say out loud:** with no drift at all, retraining still changed the error by @@GAIN_E@@% (every 7 days) and @@GAIN_T@@% (only on alert), and the never-retrain model was above the alert limit on @@CTRL_DAYS@@ of 28 days. "@@STALE@@"

## If something goes wrong
- Dashboard will not start: `source .venv/bin/activate`, then run the command again from the project folder.
- Page looks empty: hard-refresh with `Cmd + Shift + R`. Turn off "Motion effects" in the sidebar if the laptop is slow.
- No sound: click the page once and check the "Sound" toggle.
- Last resort: show `results/final_report.md`.

## Likely questions and short answers

1. **What problem does it solve?** Deciding when to retrain a model, using evidence instead of guessing.
2. **Why these three rules?** They are the simplest real choices: never, on a calendar, or when the error says so.
3. **How can you trust an alert?** It needs two bad days in a row above a limit set on separate calibration weeks. @@Q3@@
4. **What is PSI?** A score of how different the recent readings look from fixed reference weeks. Under 0.10 is the same, over 0.25 is a big change.
5. **How did you avoid cheating?** Time-ordered split, no shuffling, clues only from the past, the alert limit frozen before the evaluation weeks, and new models checked only on data before the retrain.
6. **Why reject a new model?** If it is worse on MAE or RMSE on the 14 days before, keeping the old one is safer.
7. **Is the drift real?** No, it is added by us on a copy of the data, so we know the exact day. The raw file is never changed; its fingerprint is saved.
8. **Which strategy is best?** @@Q8@@
9. **What would you do next?** Test more meters, update the alert limit over time, try real drift instead of fake, and try a shorter validation window so new models can learn from the latest days.
10. **What did it cost, and is it fast?** Nothing: free open-source tools on a laptop. Timings: @@TIMINGS@@.

## Slide outline (if you present with slides)
1. The problem: models get old
2. The three rules
3. How we test fairly (time split, frozen alert limit, fake drift, control)
4. The dashboard (one screenshot, then live demo)
5. Results: the chart of average error by scenario
6. The honest finding: the control run
7. Limits and next steps
"""
stale_ = F["control_alert_days_never"] >= 7
lo_, hi_ = F["retrain_gain_range"]
Q3 = ("But the control runs show it can also fire when the model is just old, and I report that as a limit."
      if stale_ else "In the no-drift control it stayed mostly quiet, which is what we want.")
Q8 = ((f"Retraining clearly beats never retraining (the average error was {lo_}% to {hi_}% lower in the drift runs). "
       if lo_ >= 3 else f"Retraining helped only in some cases here (average change {-hi_:+d}% to {-lo_:+d}%). ") +
      f"Between 'only on alert' and 'every 7 days': {F['alert_lower_runs']} runs went to the alert version, "
      f"{F['seven_lower_runs']} to the 7-day version and {F['too_close_runs']} were too close to call; the tries per run were "
      f"{F['tries_triggered']} vs {F['tries_scheduled']}.")
for k, v in {"@@Q3@@": Q3, "@@Q8@@": Q8, "@@START1@@": plan["start_points"][0], "@@SERIES@@": client, "@@THR@@": f"{thr:.3f}",
             "@@FINDINGS@@": bullets, "@@GAIN_E@@": f"{-g['scheduled']:+.0f}", "@@GAIN_T@@": f"{-g['triggered']:+.0f}",
             "@@CTRL_DAYS@@": f"{F['control_alert_days_never']:.0f}",
             "@@STALE@@": ("The first model simply gets old as the seasons change, so an alert alone cannot tell fake drift from ageing."
                           if F["control_alert_days_never"] >= 7 else "So the alert limit stayed quiet when nothing changed, which is what we want."),
             "@@GAIN_LO@@": str(F["retrain_gain_range"][0]), "@@GAIN_HI@@": str(F["retrain_gain_range"][1]),
             "@@TRIES_T@@": str(F["tries_triggered"]), "@@TRIES_S@@": str(F["tries_scheduled"]),
             "@@TIMINGS@@": tm_text}.items():
    DEMO = DEMO.replace(k, v)
DOCS.mkdir(exist_ok=True)
(DOCS / "DEMO_SCRIPT.md").write_text(DEMO)

# every "python src/xxx.py" mentioned in the documents must exist
mentioned = set(re.findall(r"python src/(\w+\.py)", README + DEMO))
missing_cmd = sorted(m for m in mentioned if not (SRC / m).exists())
record("DOC-1", "README.md and docs/DEMO_SCRIPT.md written", True, "")
record("DOC-2", "every script named in the documents exists", not missing_cmd, "missing: " + ", ".join(missing_cmd))
leftover = [n for n, t in [("README", README), ("DEMO", DEMO)] if "@@" in t]
record("DOC-3", "no empty placeholders left in the documents", not leftover, ", ".join(leftover))

# ====================================================================== 5. report
passed = sum(t["passed"] for t in tests)
(RESULTS / "day13_report.json").write_text(json.dumps(
    {"finished_at": pd.Timestamp.now().isoformat(timespec="seconds"), "passed": passed, "total": len(tests),
     "tests": tests}, indent=2))
print(f"\n=== {passed} of {len(tests)} checks passed ===")
for t in tests:
    if not t["passed"]:
        print("FAILED:", t["id"], t["test"], t["detail"])
print("\nWritten: README.md, docs/DEMO_SCRIPT.md, requirements.txt, results/module_review.md, "
      "results/dependencies.md, results/environment.json, results/day13_report.json")
sys.exit(0 if passed == len(tests) else 1)
