# ModelWatch releases

ModelWatch compares ways of retraining a forecasting model when the world changes (drift).
It has two releases in one repository. Each release follows its own specification and still passes its own checks.

| | v1 | v2 |
|---|---|---|
| Specification | MW-SRS-1.1 (14 workdays) | MW-SRS-001 v1.1 (10 workdays) |
| Data step | 15 minutes | 1 hour (mean kW) |
| What is forecast | the next 15 minutes | the next 24 hours, made at 00:00 |
| Model | random forest | HistGradientBoosting |
| Baselines | simple naive rules | same hour yesterday, same hour last week |
| Retraining rules | none, every 7 days, when error is high | S0 never, S1 every 30 days, S2 when error stays high (14-day cooldown) |
| Drift | injected from 3 start points | scenario N (none) and D1 (load x1.30 from 1 Jan 2014) |
| Test period | 28 days per run, 12 runs | 549 days (Jul 2013 to Dec 2014), 6 runs |
| Extra safety | alert limit, cooldown, candidate validation | leakage test, daylight-saving hours excluded, KS drift signal |
| Dashboard pages | Overview, Forecast, Monitoring, 3D view, Retraining, Results, Settings | page "SRS v2" with 4 tabs |
| Main files | `day2.py` to `day14.py`, `policies.py`, `records.py` | `v2_prep.py`, `v2_forecast.py`, `v2_sim.py`, `v2_test.py`, `v2_report.py`, `v2_ui.py` |
| Written results | `results/final_report.md` | `docs/V2_FINDINGS.md` |

## What is shared

- Dataset: UCI Electricity Load Diagrams 2011-2014 (DOI 10.24432/C58C86, CC BY 4.0), meter MT_250.
- One Streamlit dashboard with a private login, deployed on Streamlit Community Cloud.
- One repository. v2 sits beside v1 in `v2_*` files; nothing in v1 was changed.

## Why two releases

v1 was built first from the first specification. A stricter second specification then asked for a day-ahead forecast, leakage control and a longer test.
Instead of bending v1, v2 was built beside it so that each release stays true to its own specification.

## Honest results (v2, real data, one meter)

- With no drift (N), all strategies are about equal (MAE 3.98 to 4.04 kW). S1 is about 1% better.
- With drift (D1), never retraining is worst (6.30 kW). S1 (4.94 kW) and S2 (5.00 kW) fix most of the damage.
- S1 and S2 are almost equal in error. S2 retrains less often (2 times against 18 in N).
- The KS drift signal also fires on seasonal change, so it is a signal only and never starts a retrain.
- These are results from one meter, so they are a worked example, not proof.

Limits: `docs/KNOWN_LIMITATIONS.md`. v2 details and reproduce commands: `docs/V2_FINDINGS.md`.
