"""Day 7: the three retraining policies (never / every 7 days / only on alert)."""
import copy
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from drift import make_features

FEATURES = ["lag_1", "lag_96", "lag_672", "hour", "weekday"]
WINDOW = 96                      # one day of 15-minute readings
STEP = pd.Timedelta(minutes=15)
CONFIG = {"schedule_days": 7, "cooldown_days": 7, "alerts_in_a_row": 2}


def new_model():
    """Same settings as Day 4, so every retrain is an equal fresh start."""
    return RandomForestRegressor(n_estimators=200, min_samples_leaf=2,
                                 n_jobs=-1, random_state=42)


def decide(policy, now, last_retrain, streak, cooldown_until, cfg=CONFIG):
    """The brain. Returns (retrain_now, reason)."""
    alert = streak >= cfg["alerts_in_a_row"]
    if policy == "scheduled":
        if now - last_retrain >= pd.Timedelta(days=cfg["schedule_days"]):
            return True, "scheduled"
    if policy == "triggered" and alert:
        if now < cooldown_until:
            return False, "suppressed_by_cooldown"
        return True, "alert"
    return False, ""


def run_policy(policy, series, start, days, initial_model, threshold,
               inject_at=None, cfg=CONFIG):
    """Replay 'days' days, one day at a time, for ONE policy.
    Each policy gets its own copy of the model, so they never affect each other."""
    feat = make_features(series)              # clues use only the past
    todo = feat[feat.index >= pd.Timestamp(start)]
    model = copy.deepcopy(initial_model)
    version, streak = 1, 0
    last_retrain = pd.Timestamp(start)
    cooldown_until = pd.Timestamp(start)
    preds, daily, events = [], [], []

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
        retrain, reason = decide(policy, now, last_retrain, streak, cooldown_until, cfg)

        daily.append({"policy": policy, "day": d + 1, "day_end": now, "mae": mae,
                      "rmse": float(np.sqrt((err ** 2).mean())), "too_high": mae > threshold,
                      "alert": alert, "model_version": version, "action": reason})
        if reason == "suppressed_by_cooldown":
            events.append({"policy": policy, "time": now, "event": reason})

        if retrain and d < days - 1:
            train = feat[feat.index < now]    # expanding window: everything known so far
            t0 = time.time()
            model = new_model().fit(train[FEATURES], train["target"])
            version += 1
            last_retrain = now
            cooldown_until = now + pd.Timedelta(days=cfg["cooldown_days"])
            streak = 0
            events.append({"policy": policy, "time": now, "event": "retrain_" + reason,
                           "new_version": version, "training_cutoff": now,
                           "training_rows": len(train),
                           "fit_seconds": round(time.time() - t0, 1)})
    return pd.concat(preds), pd.DataFrame(daily), pd.DataFrame(events)


def summarize(policy, preds, daily, events, inject_at=None):
    e = preds["actual"] - preds["forecast"]
    n_retrain = 0 if events.empty else int(events["event"].str.startswith("retrain").sum())
    delay = None
    if inject_at is not None and daily["alert"].any():
        first = daily.loc[daily["alert"] & (daily["day_end"] > inject_at), "day_end"]
        if len(first):
            delay = round((first.iloc[0] - inject_at).total_seconds() / 86400, 1)
    return {"policy": policy, "MAE": round(float(e.abs().mean()), 2),
            "RMSE": round(float(np.sqrt((e ** 2).mean())), 2),
            "retrains": n_retrain, "alert_days": int(daily["alert"].sum()),
            "detection_delay_days": delay}
