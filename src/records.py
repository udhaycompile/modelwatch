"""Day 8: save every experiment as files (CSV and JSON)."""
import json
from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd


def _clean(x):
    return x.item() if hasattr(x, "item") else str(x)


def save_run(run_id, config, outputs, summary):
    """Write one experiment to results/runs/<run_id>/ (models go to models/runs/)."""
    out = Path("results/runs") / run_id
    mdir = Path("models/runs") / run_id
    out.mkdir(parents=True, exist_ok=True)
    mdir.mkdir(parents=True, exist_ok=True)

    config = dict(config, run_id=run_id, created_at=datetime.now().isoformat(timespec="seconds"))
    (out / "config.json").write_text(json.dumps(config, indent=2, default=_clean))

    pd.concat([o["preds"] for o in outputs.values()]).to_csv(out / "predictions.csv", index_label="timestamp")
    daily = pd.concat([o["daily"] for o in outputs.values()], ignore_index=True)
    daily.to_csv(out / "daily_metrics.csv", index=False)
    daily[daily["alert"]].to_csv(out / "alerts.csv", index=False)
    events = pd.concat([o["events"] for o in outputs.values()], ignore_index=True)
    events.to_csv(out / "events.csv", index=False)
    summary.to_csv(out / "summary.csv", index=False)

    versions = []
    for policy, o in outputs.items():
        for version, model, info in o["models"]:
            joblib.dump(model, mdir / f"{policy}_v{version}.joblib")
            versions.append({"policy": policy, "version": version, **info})
    (out / "model_versions.json").write_text(json.dumps(versions, indent=2, default=_clean))
    return out
