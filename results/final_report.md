# ModelWatch: final results

12 runs: 3 fake-drift types and a no-drift control, at 3 start points (2011-06-06, 2012-06-04, 2013-06-03), 28 days each. Alert limit 4.291 kW.

## What we found

- Retraining helps. Never retraining had the highest error in 12 of 12 runs, and the two retraining strategies cut the average error by 20% to 50% (in the three drift types).
- 'Only on alert' and 'every 7 days' are about the same: the alert version was lower in 4 runs, the 7-day version in 2, and 6 were too close to call (under 2%). On average the difference was -1.0%.
- Both strategies tried about the same number of retrains (3.2 and 3.0 per run).
- Compared with the no-drift control, the level shift added 6.8 kW (105%) for 'never retrain', the variability shift added 1.8 kW (26%) and the pattern shift made almost no difference (+0.3 kW).
- Even with NO drift, retraining cut the error by 24% (every 7 days) and 23% (only on alert), and the never-retrain model was above the alert limit on 17 of 28 days. The first model simply gets old (the seasons change), so an alert alone cannot tell fake drift from ageing.
- Alerts came 2.2 days after the drift on average (found in 9 of 9 drift runs). Because the old model was already above the limit, this delay is close to the minimum possible (2 days) and says little about detection skill.

## Average over the start points

| scenario | policy | MAE | RMSE | change_vs_none_pct | tries | kept | rejected | wasted_tries | alert_days | delay_days |
|---|---|---|---|---|---|---|---|---|---|---|
| level_shift | Never retrain | 13.37 | 19.04 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 21.67 | 2.0 |
| level_shift | Every 7 days | 6.67 | 8.84 | -49.5 | 3.0 | 1.67 | 1.33 | 1.0 | 17.67 | 2.0 |
| level_shift | Only on alert | 6.55 | 8.71 | -49.7 | 3.33 | 2.33 | 1.0 | 1.0 | 17.0 | 2.0 |
| no_drift | Never retrain | 6.6 | 8.97 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 17.0 |  |
| no_drift | Every 7 days | 4.9 | 6.56 | -23.57 | 3.0 | 2.0 | 1.0 | 3.0 | 12.33 |  |
| no_drift | Only on alert | 4.85 | 6.44 | -22.83 | 2.67 | 1.67 | 1.0 | 2.67 | 12.0 |  |
| pattern_shift | Never retrain | 6.94 | 9.38 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 19.0 | 2.0 |
| pattern_shift | Every 7 days | 5.39 | 7.21 | -20.47 | 3.0 | 2.0 | 1.0 | 1.0 | 15.33 | 2.67 |
| pattern_shift | Only on alert | 5.24 | 7.01 | -21.83 | 3.33 | 2.67 | 0.67 | 1.0 | 14.67 | 2.0 |
| variability_shift | Never retrain | 8.37 | 11.79 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 20.33 | 2.67 |
| variability_shift | Every 7 days | 5.93 | 7.85 | -26.8 | 3.0 | 1.67 | 1.33 | 1.0 | 17.0 | 2.0 |
| variability_shift | Only on alert | 5.77 | 7.67 | -27.97 | 3.33 | 3.0 | 0.33 | 1.0 | 15.67 | 2.67 |

## Error of every run (MAE, kW)

| start | scenario | Never retrain | Every 7 days | Only on alert |
|---|---|---|---|---|
| 2011-06-06 | level_shift | 18.85 | 9.17 | 8.58 |
| 2011-06-06 | no_drift | 9.76 | 6.52 | 6.07 |
| 2011-06-06 | pattern_shift | 10.09 | 7.17 | 6.7 |
| 2011-06-06 | variability_shift | 12.32 | 7.85 | 7.34 |
| 2012-06-04 | level_shift | 12.33 | 6.02 | 6.0 |
| 2012-06-04 | no_drift | 5.6 | 4.64 | 4.61 |
| 2012-06-04 | pattern_shift | 5.93 | 5.05 | 5.03 |
| 2012-06-04 | variability_shift | 7.37 | 5.7 | 5.66 |
| 2013-06-03 | level_shift | 8.92 | 4.83 | 5.06 |
| 2013-06-03 | no_drift | 4.45 | 3.54 | 3.87 |
| 2013-06-03 | pattern_shift | 4.79 | 3.94 | 3.99 |
| 2013-06-03 | variability_shift | 5.41 | 4.25 | 4.31 |

## Limits

- One meter (MT_250), three start points, 28 days per run: treat the numbers as a worked example, not proof.
- The alert limit was set once on the first weeks and never updated, so it can fire when the model is only old.
- The drift is fake (added by us), so real drift may behave differently.
- A new model is checked on the 14 days before the retrain, so it cannot learn from those last 14 days.
- Absolute errors are not comparable across start points: later starts have more history to learn from. Compare strategies within the same start point.
