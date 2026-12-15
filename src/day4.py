"""Day 4: train one AI model (random forest) and predict the next 15 minutes.

Run:  python src/day4.py
"""
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

FEATURES = ["lag_1", "lag_96", "lag_672", "hour", "weekday"]
SEED = 42

df = pd.read_csv("data/processed/features.csv", index_col=0, parse_dates=True)
split = json.loads(Path("results/split.json").read_text())
Path("models").mkdir(exist_ok=True)


def part(name):
    a, b = split[name]
    return df[(df.index >= a) & (df.index < b)]


train, calib, valid = part("train"), part("calibration"), part("validation")
print("Rows -> train:", len(train), "| calibration:", len(calib), "| validation:", len(valid))

# ---------- Train (time it, SRS wants under 60 seconds) ----------
model = RandomForestRegressor(n_estimators=200, min_samples_leaf=2,
                              n_jobs=-1, random_state=SEED)
t0 = time.time()
model.fit(train[FEATURES], train["target"])
fit_seconds = round(time.time() - t0, 1)
print("Training took", fit_seconds, "seconds")


def score(actual, pred):
    e = actual - pred
    return round(float(e.abs().mean()), 2), round(float(np.sqrt((e ** 2).mean())), 2)


# ---------- Predict on calibration + validation (NOT the final test) ----------
out = pd.concat([calib, valid])
pred = pd.DataFrame(index=out.index)
pred["actual"] = out["target"]
pred["ml_forecast"] = model.predict(out[FEATURES])
pred["naive_yesterday"] = out["lag_96"]
pred["naive_15min"] = out["lag_1"]
pred["model_version"] = "v1"
pred["trained_until"] = split["train"][1]
pred.to_csv("results/predictions_day4.csv", index_label="timestamp")

# ---------- Compare ----------
rows = {}
for label, (a, b) in {"calibration": split["calibration"], "validation": split["validation"]}.items():
    p = pred[(pred.index >= a) & (pred.index < b)]
    for col in ["ml_forecast", "naive_yesterday", "naive_15min"]:
        rows.setdefault(col, {})[f"{label}_MAE"], rows[col][f"{label}_RMSE"] = score(p["actual"], p[col])
table = pd.DataFrame(rows).T
print(table.to_string())
table.to_csv("results/model_scores.csv")

# ---------- Save model + record ----------
joblib.dump(model, "models/model_v1.joblib")
meta = {
    "model": "RandomForestRegressor",
    "version": "v1",
    "features": FEATURES,
    "settings": {"n_estimators": 200, "min_samples_leaf": 2, "random_state": SEED},
    "trained_from": split["train"][0],
    "training_cutoff": split["train"][1],
    "training_rows": len(train),
    "fit_seconds": fit_seconds,
}
Path("results/model_v1.json").write_text(json.dumps(meta, indent=2))
print("Saved model, predictions and scores")
