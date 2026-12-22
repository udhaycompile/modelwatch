"""v2 step 1: hourly series, daylight-saving flags and the profiling report (SRS FR-02, FR-03).

Run:  python src/v2_prep.py
Reads  data/processed/series.csv (15-minute kW of the chosen meter)  - the raw file is never touched.
Writes data/processed/v2_hourly.csv   (hourly mean kW, a 'valid' flag, a gap-filled copy for features)
       results/v2/profile.json        (coverage, zero share, flat runs, selection evidence)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CFG = json.loads((HERE / "v2_config.json").read_text())


def last_sunday(year, month):
    d = pd.Timestamp(year=year, month=month, day=1) + pd.offsets.MonthEnd(0)
    return (d - pd.Timedelta(days=(d.day_of_week + 1) % 7)).normalize()


def dst_bad_hours(index):
    """Hours that the UCI page says are wrong: 01:00-02:00 on the last Sunday of March (zeros)
    and of October (two hours added together)."""
    bad = pd.Series(False, index=index)
    for y in sorted(set(index.year)):
        for m in (3, 10):
            t = last_sunday(y, m) + pd.Timedelta(hours=1)
            if t in bad.index:
                bad[t] = True
    return bad


def to_hourly(s15):
    """Mean of the four 15-minute readings; an hour with fewer than four readings is invalid."""
    g = s15.resample("h")
    hourly, n = g.mean(), g.count()
    hourly[n < 4] = np.nan
    return hourly


def longest_flat_run(x):
    run = best = 1
    for a, b in zip(x[:-1], x[1:]):
        run = run + 1 if a == b else 1
        best = max(best, run)
    return best


def build(series_csv=None, out_dir=None):
    series_csv = Path(series_csv or ROOT / CFG["series_csv"])
    s15 = pd.read_csv(series_csv, index_col=0, parse_dates=True)[CFG["series_column"]].astype(float)
    hourly = to_hourly(s15)
    bad = dst_bad_hours(hourly.index)
    valid = (~bad) & hourly.notna()
    clean = hourly.where(valid)
    filled = clean.interpolate(limit_direction="both")       # only used where a feature needs continuity
    df = pd.DataFrame({"kw": clean, "valid": valid, "kw_filled": filled})
    p = Path(out_dir or ROOT / "data/processed")
    p.mkdir(parents=True, exist_ok=True)
    df.to_csv(p / "v2_hourly.csv", index_label="timestamp")

    per = clean["2012-01-01":"2014-12-31"]
    flat = longest_flat_run(per.fillna(-1).to_numpy())
    hod = per.groupby(per.index.hour).mean()
    profile = {
        "series_csv": str(series_csv),
        "rows_15min": int(len(s15)), "rows_hourly": int(len(df)),
        "first": str(df.index[0]), "last": str(df.index[-1]),
        "dst_hours_flagged": [str(t) for t in df.index[bad.to_numpy()]],
        "invalid_hours_total": int((~valid).sum()),
        "selection_evidence": {
            "nonzero_through_2012_2014": bool((per.dropna() > 0).all()),
            "zero_share_2012_2014_percent": round(float((per.fillna(0) == 0).mean() * 100), 3),
            "zero_share_below_1_percent": bool((per.fillna(0) == 0).mean() < 0.01),
            "longest_flat_run_hours": int(flat), "flat_run_at_most_24h": bool(flat <= 24),
            "daily_pattern_peak_to_trough_ratio": round(float(hod.max() / max(hod.min(), 1e-9)), 2),
            "clear_daily_pattern": bool(hod.max() / max(hod.min(), 1e-9) >= 1.2),
        },
        "unit": "kW (hourly mean of four 15-minute readings)",
        "note": "Flagged hours are excluded from scoring and from training targets; they are gap-filled only inside features.",
    }
    ev = profile["selection_evidence"]
    profile["series_meets_selection_rules"] = bool(
        ev["nonzero_through_2012_2014"] and ev["zero_share_below_1_percent"] and ev["flat_run_at_most_24h"])
    r = Path(out_dir or ROOT / "results") / "v2" if out_dir is None else Path(out_dir) / "v2_results"
    r.mkdir(parents=True, exist_ok=True)
    (r / "profile.json").write_text(json.dumps(profile, indent=2))
    return df, profile


if __name__ == "__main__":
    df, prof = build()
    print("Hourly rows:", prof["rows_hourly"], "| flagged DST hours:", len(prof["dst_hours_flagged"]))
    print("Selection evidence:", json.dumps(prof["selection_evidence"]))
    print("Series meets the SRS selection rules:", prof["series_meets_selection_rules"])
    if not prof["selection_evidence"]["clear_daily_pattern"]:
        print("WARNING: the daily pattern is weak (peak/trough below 1.2). Tell me; we may pick another meter.")
    print("Saved: data/processed/v2_hourly.csv, results/v2/profile.json")
    sys.exit(0 if prof["series_meets_selection_rules"] else 1)
