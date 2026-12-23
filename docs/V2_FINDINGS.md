# ModelWatch v2: findings

Built to MW-SRS-001 v1.1 (10-workday scope). Meter MT_250, target: hourly mean load in kW. All numbers below are read from `results/v2/`.

## Method

- Forecast made at 00:00 for the next 24 hours, using data up to 23:00 the day before (lags 24, 48, 168 hours plus hour, day of week, weekend).
- Model: HistGradientBoostingRegressor (seed 42). Baselines: same hour yesterday, same hour last week.
- Initial training 2012-01-01 to 2012-12-31; validation 2013-01-01 to 2013-06-30; evaluation 2013-07-01 to 2014-12-31 (549 daily steps).
- Actuals are scored one day after the forecast day. Daylight-saving hours (8 flagged) are left out of scoring and training targets.
- S0 never retrains. S1 attempts every 30 days. S2 requests retraining when the 7-day rolling MAE exceeds 1.25 x the reference MAE (3.96 kW) for 3 days in a row, with a 14-day cooldown.
- A candidate (trained on the last 365 days ending 7 days before the decision) replaces the active model only if its MAE on the latest 7 scored days is no worse.
- Scenarios: N (the real series) and D1 (load x1.30 from 2014-01-01, artificial).

## Validation window: models and baselines

| model | MAE_kW | RMSE_kW | hours_scored |
|---|---|---|---|
| ML model (HistGradientBoosting) | 3.956 | 5.635 | 4343 |
| Same hour yesterday | 4.478 | 7.158 | 4343 |
| Same hour last week | 5.484 | 7.864 | 4343 |

Leakage test: passed (forecasts unchanged when all later data is destroyed; a future lag is refused).

## Results by scenario

### N: real series, no change

| strategy | MAE_kW | RMSE_kW | retrain_attempts | promotions | failed_candidates | alert_delay_days | s2_trigger_delay_days | ks_flag_delay_days | alerts_before_onset | ks_flag_days_before_onset | run_seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S0 | 4.0386 | 6.1872 | 0 | 0 | 0 | - | - | - | 0 | 0 | 6.5 |
| S1 | 3.9846 | 6.1556 | 18 | 10 | 8 | - | - | - | 0 | 0 | 11.0 |
| S2 | 4.025 | 6.1785 | 2 | 1 | 1 | - | - | - | 0 | 0 | 6.9 |

S1 had 1.0% lower error than S2. S2 made 2 retraining attempts (1 promoted) and S1 made 18 (10 promoted), so S2 used 89% less retraining effort. Without retraining (S0) the error was 4.04 kW.

### D1: load x1.30 from the onset date (artificial drift)

| strategy | MAE_kW | RMSE_kW | retrain_attempts | promotions | failed_candidates | alert_delay_days | s2_trigger_delay_days | ks_flag_delay_days | alerts_before_onset | ks_flag_days_before_onset | run_seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S0 | 6.2986 | 8.9812 | 0 | 0 | 0 | 25.0 | - | 0.0 | 5 | 102 | 9.9 |
| S1 | 4.9386 | 7.6252 | 18 | 12 | 6 | 24.0 | - | 15.0 | 5 | 134 | 13.7 |
| S2 | 4.9959 | 7.7054 | 11 | 10 | 1 | 24.0 | 31.0 | 15.0 | 5 | 98 | 11.5 |

S1 had 1.2% lower error than S2. S2 made 11 retraining attempts (10 promoted) and S1 made 18 (12 promoted), so S2 used 39% less retraining effort. Without retraining (S0) the error was 6.30 kW.

## Answer to the question

*Did watching the error help compared with a calendar, and at what cost in retraining effort?*

- **N:** against S0 the error fell by 1.3% with S1 and by 0.3% with S2. S2 made 2 retraining attempts and S1 made 18.
- **D1:** against S0 the error fell by 21.6% with S1 and by 20.7% with S2. S2 made 11 retraining attempts and S1 made 18.
- **In short:** where the calendar (S1) matches or slightly beats the error watcher (S2), say so plainly. The benefit of watching the error is then lower effort, or faster detection, not lower error.

## Rules that needed a choice

- **Single-spike rule.** The SRS asks S2 to ignore a single spike but also uses a 7-day rolling average, which stays high for a week after one bad day. So the alert follows the SRS (rolling MAE above the limit for 3 days), but S2 acts only when the rolling MAE and that day's own MAE are both above the limit for 3 days in a row.
- Defaults are starting values and were not tuned on the evaluation period.
- **Detection delay.** Only alert or trigger episodes that start on or after the drift onset count as detecting it. Earlier ones are false alarms and are counted separately.

## Known limitations

- **False alarms before the drift.** In the 184 calm days before the onset the error alert fired 5 time(s) and the KS indication was flagged on 102 of those days (S0). The KS signal reacts to seasonal change as well as to drift, so on its own it is not a reliable drift detector here.
- Injected drift is artificial: results show behaviour under these scenarios, not under real-world change.
- One meter and two scenarios give limited evidence about which strategy is better in general.
- Seasonal change can raise the KS indication without any fault, which is why it never triggers retraining.
- Default thresholds are not tuned; sensitivity to them was not measured.
- Fewer than 7 scored days at the start means no rolling MAE (no alert) for the first week.

## Reproduce

`python src/v2_prep.py`, `python src/v2_forecast.py`, `python src/v2_sim.py`, `python src/v2_test.py`, `python src/v2_report.py`. Python 3.14.7, pandas 3.1.2, scikit-learn 1.10.0, seed 42.

## Data licence

Data: Trindade, A. (2015). ElectricityLoadDiagrams20112014. UCI Machine Learning Repository, DOI 10.24432/C58C86, licence CC BY 4.0.
