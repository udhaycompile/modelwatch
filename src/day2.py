"""Day 2: check the data and pick one meter.

Step A:  python src/day2.py            -> compares 5 meters
Step B:  python src/day2.py MT_124     -> saves the meter you picked
"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

RAW = "data/raw/LD2011_2014.txt"
CANDIDATES = [124, 158, 200, 250, 320]  # column numbers, same as MT_ numbers

print("Loading... this can take a minute")
df = pd.read_csv(RAW, sep=";", decimal=",", usecols=[0] + CANDIDATES,
                 index_col=0, parse_dates=True)
df.index.name = "timestamp"
Path("results").mkdir(exist_ok=True)
Path("data/processed").mkdir(parents=True, exist_ok=True)

print("Duplicate times:", df.index.duplicated().sum())
print("Times in order:", df.index.is_monotonic_increasing)


def profile(s):
    start = s[s > 0].index.min()  # ignore zeros before the meter started
    s = s[start:]
    same_run = s.groupby((s != s.shift()).cumsum()).size().max()
    return {
        "starts": str(start.date()),
        "rows": len(s),
        "missing": int(s.isna().sum()),
        "zero_%": round(float((s == 0).mean()) * 100, 2),
        "longest_flat": int(same_run),
        "average": round(float(s.mean()), 1),
        "spread": round(float(s.std()), 1),
        "biggest_jump": round(float(s.diff().abs().max()), 1),
    }


table = pd.DataFrame({c: profile(df[c]) for c in df.columns}).T
print(table)
table.to_csv("results/profile.csv")

df.resample("D").mean().plot(subplots=True, figsize=(10, 10))
plt.tight_layout()
plt.savefig("results/candidates.png")
print("Saved results/profile.csv and results/candidates.png")

if len(sys.argv) > 1:
    name = sys.argv[1]
    s = df[name]
    s = s[s[s > 0].index.min():]
    out = s.to_frame("power_kw")
    t = out.index

    # Clock-change days: last Sunday of March / October, 1 AM to 2 AM
    last_sunday = (t.dayofweek == 6) & (t.day >= 25) & (t.hour == 1)
    out["dst_march"] = last_sunday & (t.month == 3)
    out["dst_october"] = last_sunday & (t.month == 10)

    # March zeros are fake: reuse the last real value (past data only)
    out.loc[out["dst_march"], "power_kw"] = float("nan")
    out["power_kw"] = out["power_kw"].ffill()

    out.to_csv("data/processed/series.csv")
    info = {
        "dataset": "UCI ElectricityLoadDiagrams20112014",
        "client": name,
        "start": str(t.min()),
        "end": str(t.max()),
        "profile": profile(df[name]),
        "dst_rule": "March 1-2 AM forward-filled; October 1-2 AM kept and flagged",
        "reason": "WRITE YOUR REASON HERE",
    }
    Path("results/series_info.json").write_text(json.dumps(info, indent=2))
    print("Saved", name, "with", len(out), "rows")
