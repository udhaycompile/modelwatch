# ModelWatch: interview guide

## 30-second answer

"Models get worse over time when the data changes. I built ModelWatch to test when a model should be retrained.
It replays real electricity data day by day, adds a 30% load jump on purpose, and compares three rules: never retrain, retrain every 30 days, and retrain only when the error stays high.
I built it twice, to two specifications, tested it, and deployed it online with a login."

## Resume lines (pick two)

- Built ModelWatch, a model-drift monitoring tool on UCI electricity data: day-ahead hourly forecast (HistGradientBoosting), KS drift signal and three retraining strategies tested over 549 days; deployed on Streamlit Cloud.
- Cut forecast error by about 22% under a 30% load shift (6.30 to 4.94 kW MAE) by retraining on a schedule; showed that error-triggered retraining gives similar accuracy with far fewer retrains in normal conditions.
- Added a leakage test, daylight-saving handling and 19 automated checks; two releases (v1, v2) from two specifications in one repository.

## Questions to expect

1. **What is drift?** The data changes, so an old model gets worse.
2. **What is leakage?** The model sees information from the future. I wrote a test that refuses any feature reaching past the forecast time.
3. **Why compare against baselines?** To prove the model is better than "same as yesterday".
4. **Which strategy won?** S1 and S2 are almost equal in error. S2 retrains less often. Never retraining is clearly worst under drift.
5. **What would you do next?** More meters, other drift types, and a better drift detector, because KS also fires on seasonal change.
6. **What went wrong and how did you fix it?** Early delay numbers counted false alarms before the drift began (negative delays). I changed it to count only alert episodes that start after the drift.
7. **Why two versions?** Two different specifications. I kept v1 true to its own and built v2 beside it.

## Be honest about

One meter, one dataset, small scale. Say "worked example", not "proof".
