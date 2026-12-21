"""Day 12: negative tests, timings and integration tests.

Covers AC-09 (dashboard works on every run), AC-11 (timings), AC-12 (bad file fails safely,
raw data unchanged), NFR-03, NFR-04, NFR-06.

Run:        python src/day12.py
Faster:     python src/day12.py --quick     (dashboard sweep on 3 runs instead of all)
Takes about 5 to 10 minutes. It never changes your results or your raw data.
"""
import hashlib
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

import checks
from checks import DataError, check_series, install_guard, load_series
from drift import make_features
from policies import FEATURES, new_model

install_guard("day12")
QUICK = "--quick" in sys.argv
SRC = Path(__file__).resolve().parent
PY = sys.executable
RAW = Path("data/raw/LD2011_2014.txt")
RESULTS = Path("results")
tests = []


def record(tid, name, ok, detail=""):
    tests.append({"id": tid, "test": name, "passed": bool(ok), "detail": detail})
    print(("PASS  " if ok else "FAIL  ") + f"{tid:<8}{name}" + (f"  ({detail})" if detail else ""), flush=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_py(args, cwd, env_extra=None):
    env = dict(os.environ, PYTHONPATH=str(SRC), **(env_extra or {}))
    return subprocess.run([PY] + args, cwd=cwd, env=env, capture_output=True, text=True)


# ====================================================================== 0. raw data fingerprint (NFR-06)
if not RAW.exists():
    record("NFR-06", "raw file is present", False, f"{RAW} not found")
    sys.exit(1)
before = sha256(RAW)
print(f"Raw file fingerprint (SHA-256): {before}\n")
base_file = RESULTS / "raw_checksum.json"
if base_file.exists():
    saved = json.loads(base_file.read_text())["sha256"]
    record("NFR-06", "raw file matches the fingerprint saved earlier", saved == before,
           "same as the saved record" if saved == before else "DIFFERENT from the saved record")
else:
    base_file.write_text(json.dumps({"file": str(RAW), "sha256": before,
                                     "recorded": pd.Timestamp.now().isoformat(timespec="seconds")}, indent=2))
    print("(first time: fingerprint saved to results/raw_checksum.json)")

s = load_series("data/processed/series.csv")
info = json.loads((RESULTS / "series_info.json").read_text())
client = info["client"]

# ====================================================================== 1. bad input files (AC-12, NFR-03)
print("\n--- Bad files must fail with a clear message ---")
tmp = Path(tempfile.mkdtemp(prefix="mw_day12_"))
real_log = checks.LOG
checks.LOG = tmp / "errors.log"              # keep the real log clean during these tests
base = s.iloc[:9000].rename("power_kw")


def csv(name, frame=None, text=None):
    p = tmp / name
    if text is not None:
        p.write_text(text)
    else:
        frame.to_csv(p, index_label="timestamp")
    return p


def expect_error(tid, name, path, words):
    try:
        load_series(path)
    except DataError as err:
        record(tid, name, words in str(err), f"message: {err}"[:110])
    except Exception as err:                                  # the wrong kind of failure
        record(tid, name, False, f"unclear error {type(err).__name__}: {err}"[:110])
    else:
        record(tid, name, False, "bad file was accepted!")


bad_text = base.astype(object)
bad_text.iloc[100] = "abc"
bad_nan = base.copy(); bad_nan.iloc[100] = np.nan
bad_neg = base.copy(); bad_neg.iloc[10] = -5.0
dup = pd.concat([base, base.iloc[[5]]]).sort_index(kind="stable")
expect_error("NEG-01", "file does not exist", tmp / "nope.csv", "file not found")
expect_error("NEG-02", "empty file", csv("empty.csv", text=""), "empty")
expect_error("NEG-03", "header only, no rows", csv("hdr.csv", text="timestamp,power_kw\n"), "empty")
expect_error("NEG-04", "required column missing", csv("col.csv", base.to_frame("kw")), "no column")
expect_error("NEG-05", "text instead of a number", csv("txt.csv", bad_text.to_frame("power_kw")), "not a number")
expect_error("NEG-06", "empty reading (missing value)", csv("nan.csv", bad_nan.to_frame()), "missing")
expect_error("NEG-07", "same timestamp twice", csv("dup.csv", dup.to_frame()), "twice")
expect_error("NEG-08", "timestamps not in order", csv("rev.csv", base.iloc[::-1].to_frame()), "time order")
expect_error("NEG-09", "negative power", csv("neg.csv", bad_neg.to_frame()), "negative")
expect_error("NEG-10", "too few readings", csv("short.csv", base.iloc[:500].to_frame()), "only")
gap = base.drop(base.index[100:103])
load_series(csv("gap.csv", gap.to_frame()))
record("NEG-11", "gap in readings is reported (warning, not silent)",
       "not exactly 15 minutes" in (tmp / "errors.log").read_text(), "logged as a warning")
checks.LOG = real_log

# ---- a whole run on a bad file must stop, say so, and leave nothing that looks successful
print("\n--- A whole experiment on bad input must stop and not look successful ---")


def mini_project(name, series_src, drop=()):
    d = tmp / name
    (d / "results").mkdir(parents=True)
    (d / "data" / "processed").mkdir(parents=True)
    (d / "models").mkdir()
    for f in ["split.json", "monitor_config.json", "drift_plan.json", "model_v1.json", "series_info.json"]:
        if f not in drop:
            shutil.copy(RESULTS / f, d / "results" / f)
    os.symlink(Path("models/model_v1.joblib").resolve(), d / "models" / "model_v1.joblib")
    if isinstance(series_src, Path):
        os.symlink(series_src.resolve(), d / "data" / "processed" / "series.csv")
    else:
        shutil.copy(series_src, d / "data" / "processed" / "series.csv")
    return d


def nothing_successful(d):
    return not list((d / "results" / "runs").glob("*/model_versions.json")) if (d / "results" / "runs").exists() else True


p1 = mini_project("badcol", csv("badcol_series.csv", base.to_frame("kw")))
r = run_py([str(SRC / "day10.py")], p1)
log = (p1 / "results" / "errors.log").read_text() if (p1 / "results" / "errors.log").exists() else ""
record("NEG-12", "day10 on a file with a missing column stops with an error",
       r.returncode != 0 and "RUN FAILED" in r.stderr and "no column" in log and nothing_successful(p1),
       f"exit code {r.returncode}, logged, no finished run")

p2 = mini_project("nofile", Path("data/processed/series.csv"), drop=("monitor_config.json",))
r = run_py([str(SRC / "day10.py")], p2)
log = (p2 / "results" / "errors.log").read_text() if (p2 / "results" / "errors.log").exists() else ""
record("NEG-13", "day10 with a required file missing stops with an error",
       r.returncode != 0 and "missing file" in log and nothing_successful(p2), f"exit code {r.returncode}")

p3 = mini_project("failtrain", Path("data/processed/series.csv"))
code = (f"import sys, runpy; sys.path.insert(0, r'{SRC}'); import policies\n"
        "def boom():\n    raise RuntimeError('simulated training failure')\n"
        "policies.new_model = boom\n"
        f"runpy.run_path(r'{SRC / 'day10.py'}', run_name='__main__')\n")
r = run_py(["-c", code], p3)
log = (p3 / "results" / "errors.log").read_text() if (p3 / "results" / "errors.log").exists() else ""
record("NEG-14", "a training failure stops the run, is logged and nothing is marked successful",
       r.returncode != 0 and "simulated training failure" in log and "RUN FAILED" in r.stderr and nothing_successful(p3),
       f"exit code {r.returncode}")

# ---- the dashboard must show a broken run as an error message, not crash
RUNNER = r'''
import json, sys
from streamlit.testing.v1 import AppTest
dash, runs = sys.argv[1], json.loads(sys.argv[2])
PAGES = ["Overview", "Forecast", "Monitoring", "3D view", "Retraining", "Results", "Settings"]
out = {"failures": [], "errors_shown": 0, "n": 0}
at = AppTest.from_file(dash, default_timeout=180)
at.session_state["official_authenticated"] = True      # the test visitor is signed in (the login itself is tested separately)
at = at.run()
if at.exception:
    out["failures"].append(["first load", str(at.exception[0].value)[:200]])
if not at.selectbox:
    out["failures"].append(["first load", "no run selector on the page. exceptions: %s | errors: %s" % (
        [str(e.value)[:160] for e in at.exception], [str(e.value)[:160] for e in at.error])])
    print("@@" + json.dumps(out))
    sys.exit(0)
for r in runs:
    if r is not None:
        at.selectbox[0].select(r).run()
    out["errors_shown"] += len(at.error)
    for pg in PAGES:
        at.radio[0].set_value(pg).run()
        out["n"] += 1
        if at.exception:
            out["failures"].append([f"{r} / {pg}", str(at.exception[0].value)[:200]])
print("@@" + json.dumps(out))
'''


def dash_sweep(cwd, runs):
    r = run_py(["-c", RUNNER, str(SRC / "dashboard.py"), json.dumps(runs)], cwd)
    line = [x for x in r.stdout.splitlines() if x.startswith("@@")]
    if not line:
        return {"failures": [["runner", (r.stderr or r.stdout)[-300:]]], "errors_shown": 0, "n": 0}
    return json.loads(line[0][2:])


run_names = sorted(p.name for p in (RESULTS / "runs").iterdir() if (p / "config.json").exists())
p4 = tmp / "dashbad"
(p4 / "results" / "runs").mkdir(parents=True)
for item in RESULTS.iterdir():
    if item.name not in ("runs", "errors.log"):
        os.symlink(item.resolve(), p4 / "results" / item.name)
os.symlink(Path("data").resolve(), p4 / "data")
shutil.copytree(RESULTS / "runs" / run_names[0], p4 / "results" / "runs" / "zz_good")
shutil.copytree(RESULTS / "runs" / run_names[0], p4 / "results" / "runs" / "aa_broken")
(p4 / "results" / "runs" / "aa_broken" / "summary.csv").write_text("")        # damaged file
out = dash_sweep(p4, [None])
record("NEG-15", "dashboard shows a damaged run as an error message (no crash)",
       not out["failures"] and out["errors_shown"] >= 1, f"{out['errors_shown']} error message shown")

# ---- the login: visitors who are not signed in must not see the dashboard
LOGIN_TEST = r"""
import json, sys
from streamlit.testing.v1 import AppTest
dash = sys.argv[1]
sys.path.insert(0, sys.argv[2])
from official_auth import check_login, password_hash
salt = "00112233445566778899aabbccddeeff"
cfg = {"username": "demo_user", "salt": salt, "password_hash": password_hash("correct-horse-battery", salt)}
out = {}
out["unit"] = (check_login("demo_user", "correct-horse-battery", cfg) is True
               and check_login("demo_user", "wrong-password-1", cfg) is False
               and check_login("someone_else", "correct-horse-battery", cfg) is False
               and check_login("", "", cfg) is False
               and check_login("demo_user", "correct-horse-battery", {}) is False
               and check_login("demo_user", "correct-horse-battery", {"username": "demo_user", "salt": "zz", "password_hash": "x"}) is False)
def fresh():
    at = AppTest.from_file(dash, default_timeout=180)
    at.secrets["official_login"] = cfg           # test-only login; your real secrets file is not used
    return at.run()
def signed_in(at):
    return bool(at.session_state["official_authenticated"]) if "official_authenticated" in at.session_state else False
def submit(at, uid, pw):
    ti = list(at.text_input)
    pw_i = next(i for i, t in enumerate(ti) if t.proto.type == 1 or t.label == "Password")
    id_i = next(i for i in range(len(ti)) if i != pw_i)
    ti[id_i].input(uid)
    ti[pw_i].input(pw)
    at.button[0].click().run()
    return at
try:
    at = fresh()
    out["anon_blocked"] = (not at.exception) and len(at.selectbox) == 0 and len(at.text_input) >= 2 and not signed_in(at)
    at = submit(fresh(), "demo_user", "wrong-password-1")
    out["wrong_password_rejected"] = (not signed_in(at)) and len(at.selectbox) == 0 and len(at.error) >= 1
    at = submit(fresh(), "someone_else", "correct-horse-battery")
    out["wrong_id_rejected"] = (not signed_in(at)) and len(at.selectbox) == 0
    at = submit(fresh(), "demo_user", "correct-horse-battery")
    out["right_login_opens"] = signed_in(at) and len(at.selectbox) >= 1 and not at.exception
except Exception as err:
    out["error"] = type(err).__name__ + ": " + str(err)[:200]
print("@@" + json.dumps(out))
"""
print("\n--- The login must keep strangers out ---")
if "official_authenticated" not in (SRC / "dashboard.py").read_text():
    record("NEG-16", "login screen blocks strangers", True, "this dashboard has no login screen (not applicable)")
else:
    r = run_py(["-c", LOGIN_TEST, str(SRC / "dashboard.py"), str(SRC)], Path.cwd())
    line = [x for x in r.stdout.splitlines() if x.startswith("@@")]
    res = json.loads(line[0][2:]) if line else {"error": (r.stderr or r.stdout)[-200:]}
    err = res.get("error", "")
    record("NEG-16", "password check: right ID + password only (6 cases)", res.get("unit", False), err[:100])
    record("NEG-17", "a visitor who is not signed in sees only the login form, not the dashboard",
           res.get("anon_blocked", False), err[:100])
    record("NEG-18", "wrong password and wrong ID are rejected, the right ones open the dashboard",
           res.get("wrong_password_rejected", False) and res.get("wrong_id_rejected", False)
           and res.get("right_login_opens", False), err[:100] or str(res)[:100])

# ====================================================================== 2. integration (AC-09, AC-08, NFR-04)
print("\n--- Integration: every piece fits together ---")
need_files = ["series_info.json", "split.json", "model_v1.json", "monitor_config.json", "drift_plan.json",
              "day10_summary.csv", "final_by_scenario.csv", "final_drift_cost.csv", "final_findings.json",
              "final_report.md"]
missing = [f for f in need_files if not (RESULTS / f).exists()] + \
          ([] if Path("models/model_v1.joblib").exists() else ["models/model_v1.joblib"])
record("INT-01", "all result files from Days 2 to 11 exist", not missing, "missing: " + ", ".join(missing) if missing else "")

split = json.loads((RESULTS / "split.json").read_text())
thr = json.loads((RESULTS / "monitor_config.json").read_text())["threshold_mae"]
order_ok = (pd.Timestamp(split["train"][1]) <= pd.Timestamp(split["calibration"][0]) and
            pd.Timestamp(split["calibration"][1]) <= pd.Timestamp(split["validation"][0]))
plan = json.loads((RESULTS / "drift_plan.json").read_text())
order_ok &= all(pd.Timestamp(st) >= pd.Timestamp(split["validation"][1]) for st in plan["start_points"])
record("INT-02", "train, calibration, validation and evaluation are in time order, no overlap", order_ok)

need_keys = ["dataset", "series", "date_ranges", "features", "model", "policy_settings", "alert_threshold_mae",
             "scenario", "random_seed", "policies", "run_id", "created_at"]
files_ok = ["config.json", "predictions.csv", "daily_metrics.csv", "alerts.csv", "events.csv", "summary.csv",
            "model_versions.json"]
daily_cols = {"policy", "day", "day_end", "mae", "rmse", "alert", "model_version"}
bad = []
for rn in run_names:
    d = RESULTS / "runs" / rn
    cfg = json.loads((d / "config.json").read_text())
    if any(k not in cfg for k in need_keys):
        bad.append(f"{rn}: config keys")
    if any(not (d / f).exists() for f in files_ok):
        bad.append(f"{rn}: files")
    if not daily_cols <= set(pd.read_csv(d / "daily_metrics.csv", nrows=1).columns):
        bad.append(f"{rn}: daily columns")
    if abs(cfg["alert_threshold_mae"] - thr) > 1e-9:
        bad.append(f"{rn}: threshold differs from the frozen one")
record("INT-03", f"all {len(run_names)} runs have complete records and the same frozen alert limit (AC-08, NFR-04)",
       not bad, "; ".join(bad)[:110])

sweep_runs = run_names if not QUICK else run_names[:1] + run_names[len(run_names) // 2:len(run_names) // 2 + 1] + run_names[-1:]
t0 = time.time()
out = dash_sweep(Path.cwd(), sweep_runs)
record("INT-04", f"dashboard opens all 7 pages for {len(sweep_runs)} runs without errors (AC-09)",
       not out["failures"] and out["n"] == 7 * len(sweep_runs),
       (f"{out['n']} page views in {time.time() - t0:.0f}s" if not out["failures"] else str(out["failures"][:2])[:400]))

before_f = sha256(RESULTS / "final_findings.json")
r = run_py([str(SRC / "day11.py")], Path.cwd())
after_f = sha256(RESULTS / "final_findings.json")
record("INT-05", "day11 reruns cleanly and gives identical findings (repeatable)", r.returncode == 0 and before_f == after_f,
       "same fingerprint" if before_f == after_f else "output changed")

# ====================================================================== 2b. final report (PDF, Word, print page)
print("\n--- Final report: PDF, Word and print page ---")
REPORT_RUNNER = r"""
import json, sys
from streamlit.testing.v1 import AppTest
dash = sys.argv[1]
out = {}
try:
    at = AppTest.from_file(dash, default_timeout=180)
    at.session_state["official_authenticated"] = True
    at = at.run()
    at.radio[0].set_value("Results").run()
    btn = [b for b in at.button if b.key == "mw_report_create"]
    out["panel_shown"] = bool(btn) and not at.exception
    if btn:
        btn[0].click().run()
        files = at.session_state["mw_report_files"] if "mw_report_files" in at.session_state else None
        out["built"] = bool(files) and bool(files["pdf"]) and bool(files["docx"]) and not at.exception
        out["error_shown"] = len(at.error) + len(at.warning)
except Exception as err:
    out["error"] = type(err).__name__ + ": " + str(err)[:200]
print("@@" + json.dumps(out))
"""
if not (SRC / "report.py").exists():
    for tid in ("REP-1", "REP-2", "REP-3", "REP-4", "REP-5", "REP-6"):
        record(tid, "final report", True, "this project has no report feature (not applicable)")
else:
    import io
    import re as _re
    import zipfile
    sys.path.insert(0, str(SRC))
    import report as report_mod
    try:
        rep, rep_err = report_mod.build_all(str(RESULTS)), ""
    except Exception as e:
        rep, rep_err = None, type(e).__name__ + ": " + str(e)[:150]
    pdf = rep["pdf"] if rep else b""
    pages = len(_re.findall(rb"/Type\s*/Page[^s]", pdf))
    record("REP-1", "report PDF is a real PDF with several pages", pdf[:4] == b"%PDF" and len(pdf) > 20000 and pages >= 2,
           rep_err or f"{len(pdf) // 1024} KB, {pages} pages")
    text, n_tables, n_pics, doc_ok = "", 0, 0, False
    if rep:
        try:
            import docx as _docx
            d = _docx.Document(io.BytesIO(rep["docx"]))
            text = "\n".join(p.text for p in d.paragraphs)
            for t in d.tables:
                n_tables += 1
                text += "\n" + "\n".join(c.text for r in t.rows for c in r.cells)
            n_pics = len(d.inline_shapes)
            doc_ok = zipfile.is_zipfile(io.BytesIO(rep["docx"]))
        except Exception as e:
            rep_err = type(e).__name__ + ": " + str(e)[:120]
    record("REP-2", "report Word file opens and has the sections, tables and charts",
           doc_ok and "Summary" in text and "Every run" in text and n_tables >= 3 and n_pics >= 2,
           rep_err or f"{n_tables} tables, {n_pics} charts")
    fs = pd.read_csv(RESULTS / "final_by_scenario.csv")
    wanted = {f"{v:.2f}" for v in fs["MAE"]}
    missing_nums = sorted(x for x in wanted if x not in text)
    record("REP-3", "numbers in the report match the saved result files", bool(rep) and not missing_nums,
           f"{len(wanted)} numbers checked" if not missing_nums else "not found: " + ", ".join(missing_nums[:4]))
    h, hp = (rep or {}).get("html", ""), (rep or {}).get("html_print", "")
    external = _re.findall(r"""(?:src|href)=["']https?://""", h)
    record("REP-4", "print page is one self-contained file (no internet needed) and prints only when asked",
           bool(h) and not external and "<img" in h and "window.print" not in h and "window.print" in hp,
           f"external links: {len(external)}")
    try:
        report_mod.build_all(str(tmp / "nothing_here"))
        ok5, msg5 = False, "no error raised"
    except FileNotFoundError as e:
        ok5, msg5 = len(str(e)) > 20, str(e)[:80]
    except Exception as e:
        ok5, msg5 = False, type(e).__name__
    record("REP-5", "report on missing results stops with a clear message", ok5, msg5)
    r = run_py(["-c", REPORT_RUNNER, str(SRC / "dashboard.py")], Path.cwd())
    line = [x for x in r.stdout.splitlines() if x.startswith("@@")]
    res = json.loads(line[0][2:]) if line else {"error": (r.stderr or r.stdout)[-200:]}
    if "report_panel" not in (SRC / "dashboard.py").read_text():
        record("REP-6", "Results page has the Final report panel", False, "run: python src/apply_ui_update.py")
    else:
        record("REP-6", "Results page shows the Final report panel and the button builds the files",
               res.get("panel_shown", False) and res.get("built", False) and res.get("error_shown", 1) == 0,
               res.get("error", "") or str(res)[:100])

# ====================================================================== 3. timings (AC-11, NFR-02)
print("\n--- Timings: 3 runs each ---")
timings = []


def timed(name, fn, limit):
    secs = []
    for _ in range(3):
        t0 = time.time()
        fn()
        secs.append(round(time.time() - t0, 2))
    med, mx = statistics.median(secs), max(secs)
    timings.append({"test": name, "run1": secs[0], "run2": secs[1], "run3": secs[2], "median_s": med, "max_s": mx,
                    "limit_s": limit, "passed": mx <= limit})
    record("TIME", f"{name}: median {med:.1f}s, max {mx:.1f}s, limit {limit}s", mx <= limit)


def load_and_profile():
    col = int(client.split("_")[1])
    df = pd.read_csv(RAW, sep=";", decimal=",", usecols=[0, col], index_col=0, parse_dates=True)
    x = df.iloc[:, 0]
    x = x[x[x > 0].index.min():]
    _ = (x.mean(), x.std(), (x == 0).mean(), x.diff().abs().max(),
         x.groupby((x != x.shift()).cumsum()).size().max())


feat = make_features(s)
rows = 0
for rn in run_names:
    e = pd.read_csv(RESULTS / "runs" / rn / "events.csv") if (RESULTS / "runs" / rn / "events.csv").stat().st_size > 5 else None
    if e is not None and "training_rows" in e:
        rows = max(rows, int(e["training_rows"].max()))
train_big = feat.iloc[:rows] if rows else feat.iloc[:len(feat) // 2]
tr = pd.Timestamp(split["train"][0]), pd.Timestamp(split["train"][1])
train_first = feat[(feat.index >= tr[0]) & (feat.index < tr[1])]

TIMER = r'''
import sys, time
from streamlit.testing.v1 import AppTest
t0 = time.time()
at = AppTest.from_file(sys.argv[1], default_timeout=120)
at.session_state["official_authenticated"] = True
at = at.run()
print("@@%.2f %d" % (time.time() - t0, len(at.exception)))
'''


def dashboard_load():
    r = run_py(["-c", TIMER, str(SRC / "dashboard.py")], Path.cwd())
    line = [x for x in r.stdout.splitlines() if x.startswith("@@")]
    assert line and line[0].endswith(" 0"), "dashboard failed to load: " + r.stderr[-200:]
    return float(line[0][2:].split()[0])


def timed_dash(limit):
    secs = [dashboard_load() for _ in range(3)]
    med, mx = statistics.median(secs), max(secs)
    timings.append({"test": "dashboard first load (after results exist)", "run1": secs[0], "run2": secs[1],
                    "run3": secs[2], "median_s": med, "max_s": mx, "limit_s": limit, "passed": mx <= limit})
    record("TIME", f"dashboard first load: median {med:.1f}s, max {mx:.1f}s, limit {limit}s", mx <= limit)


timed(f"load and profile {client} from the raw file", load_and_profile, 180)
timed(f"one model fit, first model ({len(train_first):,} rows)", lambda: new_model().fit(train_first[FEATURES], train_first["target"]), 60)
timed(f"one model fit, biggest retrain in the experiments ({len(train_big):,} rows)",
      lambda: new_model().fit(train_big[FEATURES], train_big["target"]), 60)
timed_dash(10)
pd.DataFrame(timings).to_csv(RESULTS / "timings.csv", index=False)

# ====================================================================== 4. raw data still untouched (AC-12)
after = sha256(RAW)
record("AC-12", "raw dataset fingerprint is unchanged after all tests", before == after)
record("NFR-06", "results are written to separate folders, never into data/raw",
       not any(p.is_file() and p.name != RAW.name for p in RAW.parent.iterdir() if p.suffix in (".csv", ".json")))
shutil.rmtree(tmp, ignore_errors=True)

# ====================================================================== 5. report
passed = sum(t["passed"] for t in tests)
report = {"finished_at": pd.Timestamp.now().isoformat(timespec="seconds"), "passed": passed, "total": len(tests),
          "raw_sha256": before, "quick_mode": QUICK, "tests": tests, "timings": timings}
(RESULTS / "day12_report.json").write_text(json.dumps(report, indent=2))
print(f"\n=== {passed} of {len(tests)} checks passed ===")
print(pd.DataFrame(timings)[["test", "median_s", "max_s", "limit_s", "passed"]].to_string(index=False))
failed = [t for t in tests if not t["passed"]]
if failed:
    print("\nFAILED:")
    for t in failed:
        print(" -", t["id"], t["test"], t["detail"])
print("\nSaved: results/day12_report.json, results/timings.csv, results/raw_checksum.json")
sys.exit(1 if failed else 0)
