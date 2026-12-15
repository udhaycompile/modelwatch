"""Day 8: policies with candidate validation (version 2 of policies.py)."""
import copy
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from drift import make_features

FEATURES = ["lag_1", "lag_96", "lag_672", "hour", "weekday"]
WINDOW = 96                      # one day of 15-minute readings
STEP = pd.Timedelta(minutes=15)
CONFIG = {"schedule_days": 7, "cooldown_days": 7, "alerts_in_a_row": 2,
          "validation_days": 14}
MODEL_SETTINGS = {"type": "RandomForestRegressor", "n_estimators": 200,
                  "min_samples_leaf": 2, "random_state": 42}


def new_model():
    """Same settings as Day 4, so every retrain is an equal fresh start."""
    return RandomForestRegressor(n_estimators=200, min_samples_leaf=2,
                                 n_jobs=-1, random_state=42)


def decide(policy, now, last_retrain, streak, cooldown_until, cfg=CONFIG):
    """When should this policy TRY to retrain? Returns (try_now, reason)."""
    alert = streak >= cfg["alerts_in_a_row"]
    if policy == "scheduled":
        if now - last_retrain >= pd.Timedelta(days=cfg["schedule_days"]):
            return True, "scheduled"
    if policy == "triggered" and alert:
        if now < cooldown_until:
            return False, "suppressed_by_cooldown"
        return True, "alert"
    return False, ""


def promotion_decision(candidate, incumbent):
    """Keep the new model ONLY if it is not worse on BOTH MAE and RMSE."""
    return candidate["mae"] <= incumbent["mae"] and candidate["rmse"] <= incumbent["rmse"]


def _score(model, block):
    e = block["target"].to_numpy() - model.predict(block[FEATURES])
    return {"mae": float(np.abs(e).mean()), "rmse": float(np.sqrt((e ** 2).mean()))}


def run_policy(policy, series, start, days, initial_model, threshold,
               initial_info=None, cfg=CONFIG):
    """Replay 'days' days, one day at a time, for ONE policy.
    Each policy gets its own copy of the model, so they never affect each other."""
    feat = make_features(series)              # clues use only the past
    todo = feat[feat.index >= pd.Timestamp(start)]
    model = copy.deepcopy(initial_model)
    version, streak = 1, 0
    last_retrain = pd.Timestamp(start)
    cooldown_until = pd.Timestamp(start)
    preds, daily, events = [], [], []
    models = [(1, model, initial_info or {"note": "initial model"})]

    for d in range(days):
        block = todo.iloc[d * WINDOW:(d + 1) * WINDOW]
        if len(block) < WINDOW:
            break
        forecast = model.predict(block[FEATURES])
        err = block["target"].to_numpy() - forecast
        preds.append(pd.DataFrame({"actual": block["target"], "forecast": forecast,
                                   "policy": policy, "model_version": version},
                                  index=block.index))

        now = block.index[-1] + STEP          # the day's last real value has arrived
        mae = float(np.abs(err).mean())
        streak = streak + 1 if mae > threshold else 0
        alert = streak >= cfg["alerts_in_a_row"]
        try_now, reason = decide(policy, now, last_retrain, streak, cooldown_until, cfg)

        daily.append({"policy": policy, "day": d + 1, "day_end": now, "mae": mae,
                      "rmse": float(np.sqrt((err ** 2).mean())), "too_high": mae > threshold,
                      "alert": alert, "model_version": version, "action": reason})
        if reason == "suppressed_by_cooldown":
            events.append({"policy": policy, "time": now, "event": reason})

        if try_now and d < days - 1:
            # Train on data BEFORE the validation window, test on the 2 weeks just before now
            val_start = now - pd.Timedelta(days=cfg["validation_days"])
            train = feat[feat.index < val_start]
            valid = feat[(feat.index >= val_start) & (feat.index < now)]
            t0 = time.time()
            candidate = new_model().fit(train[FEATURES], train["target"])
            fit_s = round(time.time() - t0, 1)
            inc, cand = _score(model, valid), _score(candidate, valid)
            promoted = promotion_decision(cand, inc)
            if promoted:
                model, version = candidate, version + 1
                models.append((version, model, {
                    "trained_from": str(train.index[0]), "training_cutoff": str(val_start),
                    "training_rows": len(train), "promoted_at": str(now), "reason": reason,
                    "validation_mae": cand["mae"], "validation_rmse": cand["rmse"],
                    "fit_seconds": fit_s}))
            # an ATTEMPT always starts the cooldown, accepted or not
            last_retrain, cooldown_until, streak = now, now + pd.Timedelta(days=cfg["cooldown_days"]), 0
            events.append({"policy": policy, "time": now,
                           "event": ("promoted_" if promoted else "rejected_") + reason,
                           "model_version_after": version, "training_cutoff": val_start,
                           "training_rows": len(train), "validation_start": val_start,
                           "cand_mae": round(cand["mae"], 3), "cand_rmse": round(cand["rmse"], 3),
                           "inc_mae": round(inc["mae"], 3), "inc_rmse": round(inc["rmse"], 3),
                           "fit_seconds": fit_s})
    return {"preds": pd.concat(preds), "daily": pd.DataFrame(daily),
            "events": pd.DataFrame(events), "models": models}


def summarize(policy, out, inject_at=None):
    p, d, e = out["preds"], out["daily"], out["events"]
    err = p["actual"] - p["forecast"]
    attempts = promoted = rejected = 0
    wasted = 0
    if not e.empty:
        ev = e["event"].astype(str)
        promoted = int(ev.str.startswith("promoted").sum())
        rejected = int(ev.str.startswith("rejected").sum())
        attempts = promoted + rejected
        if inject_at is not None:
            wasted = int(((ev.str.startswith("promoted") | ev.str.startswith("rejected"))
                          & (e["time"] <= inject_at)).sum())
    delay = None
    alerts_before = 0
    if inject_at is not None:
        alerts_before = int((d["alert"] & (d["day_end"] <= inject_at)).sum())
        # a VALID alert needs both bad days to be after the drift started
        valid = d[d["alert"] & (d["day_end"] - pd.Timedelta(days=2) >= inject_at)]
        if len(valid):
            delay = round((valid["day_end"].iloc[0] - inject_at).total_seconds() / 86400, 1)
    return {"policy": policy, "MAE": round(float(err.abs().mean()), 2),
            "RMSE": round(float(np.sqrt((err ** 2).mean())), 2),
            "attempts": attempts, "promoted": promoted, "rejected": rejected,
            "accept_rate": round(promoted / attempts, 2) if attempts else None,
            "attempts_before_drift": wasted, "alerts_before_drift": alerts_before,
            "detection_delay_days": delay}
