"""v2 step 2: day-ahead forecasting, baselines and the leakage test (SRS FR-04, FR-05, FR-06).

Run:  python src/v2_forecast.py
A forecast for day D is made at 00:00 of day D using data up to 23:00 of day D-1 only.
That is why the lags are 24, 48 and 168 hours (never 1 hour).
Writes results/v2/baseline_scores.csv, results/v2/reference.json, results/v2/leakage_test.json
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CFG = json.loads((HERE / "v2_config.json").read_text())
LAGS = CFG["lags_hours"]
FEATURES = [f"lag_{k}" for k in LAGS] + ["hour", "dayofweek", "weekend"]


def load_hourly(path=None):
    return pd.read_csv(path or ROOT / "data/processed/v2_hourly.csv", index_col=0, parse_dates=True)


def features_for(index, filled, cutoff=None):
    """Feature table for the hours in `index`. Every lag looks back at least 24 hours.
    If `cutoff` is given, any value after it is refused (that would be looking at the future)."""
    X = pd.DataFrame(index=index)
    for k in LAGS:
        src = index - pd.Timedelta(hours=k)
        if cutoff is not None and (src > cutoff).any():
            raise ValueError("leakage: lag_%d needs data after %s" % (k, cutoff))
        X[f"lag_{k}"] = filled.reindex(src).to_numpy()
    X["hour"] = index.hour
    X["dayofweek"] = index.dayofweek
    X["weekend"] = (index.dayofweek >= 5).astype(int)
    return X


def new_model():
    return HistGradientBoostingRegressor(max_iter=200, learning_rate=0.1, random_state=CFG["seed"])


def fit(df, start, end, model=None):
    """Train on hours between start and end. Invalid (daylight-saving) hours are not used as targets."""
    part = df.loc[start:end]
    part = part[part["valid"]]
    X = features_for(part.index, df["kw_filled"])
    ok = X.notna().all(axis=1)
    m = model or new_model()
    m.fit(X[ok], part["kw"][ok])
    return m


def forecast_day(model, df, day):
    """The 24 hourly forecasts of `day`, made at 00:00 with data up to 23:00 the day before."""
    day = pd.Timestamp(day).normalize()
    idx = pd.date_range(day, periods=24, freq="h")
    cutoff = day - pd.Timedelta(hours=1)
    X = features_for(idx, df["kw_filled"], cutoff=cutoff)
    return pd.Series(model.predict(X[FEATURES]), index=idx)


def baseline_day(df, day, lag):
    day = pd.Timestamp(day).normalize()
    idx = pd.date_range(day, periods=24, freq="h")
    return pd.Series(df["kw_filled"].reindex(idx - pd.Timedelta(hours=lag)).to_numpy(), index=idx)


def daily_mae(pred, df, day):
    """Score a forecast day. Daylight-saving hours are left out."""
    actual = df["kw"].reindex(pred.index)
    ok = actual.notna() & pred.notna()
    return float((actual[ok] - pred[ok]).abs().mean()), float(np.sqrt(((actual[ok] - pred[ok]) ** 2).mean())), int(ok.sum())


def score_window(df, start, end, predictor):
    errs, sq, n = 0.0, 0.0, 0
    for day in pd.date_range(start, end, freq="D"):
        p = predictor(day)
        a = df["kw"].reindex(p.index)
        ok = a.notna() & p.notna()
        errs += float((a[ok] - p[ok]).abs().sum()); sq += float(((a[ok] - p[ok]) ** 2).sum()); n += int(ok.sum())
    return errs / n, (sq / n) ** 0.5, n


def leakage_test(model, df, days=8):
    """Two checks. (1) The forecast is identical if every value after 23:00 of the previous day is destroyed.
    (2) Asking for a lag that reaches into the future is refused."""
    rng = np.random.default_rng(CFG["seed"])
    lo, hi = pd.Timestamp(CFG["validation"][0]), pd.Timestamp(CFG["validation"][1])
    picks = pd.to_datetime(rng.choice(pd.date_range(lo, hi, freq="D").to_numpy(), size=days, replace=False))
    same = []
    for day in picks:
        base = forecast_day(model, df, day)
        broken = df.copy()
        cut = day - pd.Timedelta(hours=1)
        broken.loc[broken.index > cut, ["kw", "kw_filled"]] = 1e9          # the future is garbage
        same.append(bool(np.allclose(base.to_numpy(), forecast_day(model, broken, day).to_numpy())))
    refused = False
    try:
        features_for(pd.date_range("2013-03-01", periods=24, freq="h"), df["kw_filled"], cutoff=pd.Timestamp("2013-02-27 23:00"))
    except ValueError:
        refused = True
    return {"days_checked": [str(d.date()) for d in picks], "future_destroyed_forecast_unchanged": all(same),
            "future_lag_refused": refused, "passed": bool(all(same) and refused)}


def main():
    df = load_hourly()
    tr0, tr1 = CFG["initial_train"]; v0, v1 = CFG["validation"]
    model = fit(df, tr0, tr1)
    rows = []
    for name, pred in [("ML model (HistGradientBoosting)", lambda d: forecast_day(model, df, d)),
                       ("Same hour yesterday", lambda d: baseline_day(df, d, 24)),
                       ("Same hour last week", lambda d: baseline_day(df, d, 168))]:
        mae, rmse, n = score_window(df, v0, v1, pred)
        rows.append({"model": name, "MAE_kW": round(mae, 3), "RMSE_kW": round(rmse, 3), "hours_scored": n})
    out = ROOT / "results" / "v2"; out.mkdir(parents=True, exist_ok=True)
    table = pd.DataFrame(rows); table.to_csv(out / "baseline_scores.csv", index=False)
    (out / "reference.json").write_text(json.dumps({"reference_mae_kw": rows[0]["MAE_kW"], "window": [v0, v1],
                                                    "note": "MAE of the initial model on the validation window"}, indent=2))
    leak = leakage_test(model, df)
    (out / "leakage_test.json").write_text(json.dumps(leak, indent=2))
    print(table.to_string(index=False))
    print("ML model beats both baselines:", rows[0]["MAE_kW"] < min(rows[1]["MAE_kW"], rows[2]["MAE_kW"]))
    print("Leakage test passed:", leak["passed"])
    print("Saved: results/v2/baseline_scores.csv, reference.json, leakage_test.json")
    return 0 if leak["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
