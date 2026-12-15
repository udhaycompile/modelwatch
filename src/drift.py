"""Reusable tools for Day 6: drift check (PSI) and fake drift scenarios."""
import numpy as np
import pandas as pd


def psi(reference, current, bins=10):
    """Population Stability Index: how different is 'current' from 'reference'?
    Under 0.10 = same, 0.10-0.25 = small change, over 0.25 = big change."""
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    ref = np.histogram(reference, edges)[0] / len(reference)
    cur = np.histogram(current, edges)[0] / len(current)
    ref, cur = np.clip(ref, 1e-4, None), np.clip(cur, 1e-4, None)
    return float(np.sum((cur - ref) * np.log(cur / ref)))


def inject(series, scenario, start):
    """Return a COPY of the series with fake drift from 'start' onward."""
    s = series.copy()
    after = s.index >= start
    if scenario == "level_shift":            # everything 20% higher
        s[after] = s[after] * 1.20
    elif scenario == "variability_shift":    # ups and downs 30% bigger
        local = series.rolling(96, min_periods=1).mean()   # past only
        s[after] = local[after] + 1.30 * (series[after] - local[after])
    elif scenario == "pattern_shift":        # daily pattern moves 1 hour later
        s[after] = series.shift(4)[after]
    else:
        raise ValueError("unknown scenario: " + scenario)
    return s


def make_features(s):
    """Same clues as Day 3 (only the past)."""
    df = pd.DataFrame({"target": s})
    df["lag_1"] = s.shift(1)
    df["lag_96"] = s.shift(96)
    df["lag_672"] = s.shift(672)
    df["hour"] = s.index.hour + s.index.minute / 60
    df["weekday"] = s.index.dayofweek
    return df.dropna()
