"""v2 dashboard pages (SRS FR-16): Overview, Forecast and Error, Alerts and Model History, Strategy Comparison.
It only READS the saved files in results/v2/ (it never runs the simulation).
Used by dashboard.py after you run:  python src/apply_v2_ui.py
"""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

R = Path("results/v2")
COL = {"S0": "#94A3B8", "S1": "#60A5FA", "S2": "#FBBF24"}
NAME = {"S0": "S0 No retraining", "S1": "S1 Scheduled (every 30 days)", "S2": "S2 When error stays high"}
SCEN = {"N": "N  Real series, no change", "D1": "D1  Load x1.30 from 1 Jan 2014"}


def _read(path, **kw):
    return pd.read_csv(path, **kw)


def _status(daily, thr):
    r = daily["rolling_7d_mae_kw"].dropna()
    if r.empty:
        return "WAITING", "Fewer than 7 scored days so far."
    if len(r) >= 3 and (r.tail(3) > thr).all():
        return "ALERT", "The 7-day error has been above the limit for 3 days in a row."
    if r.iloc[-1] > thr:
        return "WATCH", "The 7-day error is above the limit but not yet for 3 days."
    return "NORMAL", "The 7-day error is below the limit."


def _answer(comp):
    """One honest sentence per scenario: did watching the error help compared with a calendar, and at what cost."""
    lines = []
    for sc in ("N", "D1"):
        c = comp[comp.scenario == sc].set_index("strategy")
        if not {"S1", "S2"} <= set(c.index):
            continue
        s1, s2 = c.loc["S1"], c.loc["S2"]
        diff = (s1["MAE_kW"] - s2["MAE_kW"]) / s1["MAE_kW"] * 100
        if abs(diff) < 1:
            verdict = "S2 and S1 performed about the same (within 1%)"
        elif diff > 0:
            verdict = "S2 had %.1f%% lower error than S1" % diff
        else:
            verdict = "S1 had %.1f%% lower error than S2" % -diff
        lines.append("Scenario %s: %s, with %d retraining attempts for S2 against %d for S1 (S0: %.2f kW)."
                     % (sc, verdict, s2["retrain_attempts"], s1["retrain_attempts"], c.loc["S0", "MAE_kW"]))
    return lines


def render(card, label, note, style, show):
    st.markdown('<div class="ptitle">SRS v2: day-ahead forecasting</div><div class="psub">Hourly load forecast for the '
                'next 24 hours, scored when the actual values arrive. Reads saved results only.</div>', unsafe_allow_html=True)
    if not (R / "comparison.csv").exists():
        st.info("No v2 results yet. In the terminal run: python src/v2_prep.py, python src/v2_forecast.py, python src/v2_sim.py")
        return
    cfg = json.loads(Path("src/v2_config.json").read_text()) if Path("src/v2_config.json").exists() else {}
    ref = json.loads((R / "reference.json").read_text())["reference_mae_kw"]
    thr = cfg.get("monitor", {}).get("trigger_factor", 1.25) * ref
    onset = pd.Timestamp(cfg.get("drift_onset", "2014-01-01"))
    c1, c2 = st.columns(2)
    sc = c1.selectbox("Scenario", list(SCEN), format_func=SCEN.get, key="v2_sc")
    stg = c2.selectbox("Strategy", list(NAME), format_func=NAME.get, index=2, key="v2_st")
    run = R / "runs" / f"{sc}_{stg}"
    if not (run / "daily.csv").exists():
        st.warning("Missing results for this choice. Run: python src/v2_sim.py")
        return
    daily = _read(run / "daily.csv", parse_dates=["date"])
    note(f"Target: hourly mean load of meter {cfg.get('series_name', 'MT_250')} in kW. Scenario: {SCEN[sc]}. Strategy: {NAME[stg]}.")
    t1, t2, t3, t4 = st.tabs(["Overview", "Forecast and Error", "Alerts and Model History", "Strategy Comparison"])

    with t1:
        status, why = _status(daily, thr)
        last = daily.iloc[-1]
        k = st.columns(4)
        for col, (title, value, sub) in zip(k, [
                ("Active model", "v%d" % int(last["model_id"]), "on the last scored day"),
                ("Rolling 7-day MAE", "%.2f kW" % last["rolling_7d_mae_kw"], "reference %.2f kW, limit %.2f kW" % (ref, thr)),
                ("Drift indication (KS)", "%.2f" % last["ks_vs_training_window"], "FLAGGED above 0.20" if last["ks_flag"] else "not flagged (limit 0.20)"),
                ("Status", status, why)]):
            with col:
                with card("v2k_" + title[:4]):
                    label(title)
                    st.markdown(f'<div class="big">{value}</div><div class="sub">{sub}</div>', unsafe_allow_html=True)
        note("The drift indication is a signal only. It never starts retraining. Seasonal change can raise it without any real fault.")

    with t2:
        with card("v2_fc"):
            label("Forecast versus actual")
            p = _read(run / "predictions.csv", parse_dates=["timestamp"]).set_index("timestamp")
            d0 = st.date_input("Show 7 days starting", value=(onset - pd.Timedelta(days=3)).date() if sc == "D1" else p.index[len(p) // 2].date(),
                               min_value=p.index[0].date(), max_value=p.index[-1].date(), key="v2_d0")
            w = p.loc[pd.Timestamp(d0): pd.Timestamp(d0) + pd.Timedelta(days=7)]
            fig = go.Figure()
            fig.add_scatter(x=w.index, y=w["actual_kw"], name="Actual", line=dict(color="#94A3B8", width=2))
            fig.add_scatter(x=w.index, y=w["forecast_kw"], name="Forecast", line=dict(color=COL[stg], width=2))
            fig.update_yaxes(title="Load (kW)")
            show(style(fig, 320))
        with card("v2_err"):
            label("Daily error and 7-day rolling error")
            fig = go.Figure()
            fig.add_scatter(x=daily["date"], y=daily["mae_kw"], name="Daily MAE", line=dict(color="#64748B", width=1))
            fig.add_scatter(x=daily["date"], y=daily["rolling_7d_mae_kw"], name="7-day rolling MAE", line=dict(color=COL[stg], width=2.5))
            fig.add_hline(y=thr, line_dash="dash", line_color="#F87171", annotation_text="trigger limit (1.25 x reference)")
            if sc == "D1":
                fig.add_vline(x=onset, line_dash="dot", line_color="#8A97B1", annotation_text="drift starts (fake)")
            fig.update_yaxes(title="Error (kW)")
            show(style(fig, 340))

    with t3:
        with card("v2_al"):
            label("Alerts")
            a = _read(run / "alerts.csv")
            st.dataframe(a, hide_index=True, width="stretch") if len(a) else st.write("No alerts in this run.")
        with card("v2_mh"):
            label("Model history: retraining events, promotions and rejections")
            h = _read(run / "model_history.csv")
            st.dataframe(h.fillna("-").astype(str), hide_index=True, width="stretch")
            note("A candidate replaces the active model only if its error on the latest 7 scored days is no worse.")

    with t4:
        comp = _read(R / "comparison.csv")
        sub = comp[comp.scenario == sc]
        with card("v2_cmp"):
            label(f"Results, scenario {sc}")
            show_cols = ["strategy", "MAE_kW", "RMSE_kW", "retrain_attempts", "promotions", "failed_candidates",
                         "alert_delay_days", "s2_trigger_delay_days", "ks_flag_delay_days", "run_seconds"]
            st.dataframe(sub[show_cols].fillna("-").astype(str), hide_index=True, width="stretch")
        with card("v2_cum"):
            label("Cumulative absolute error (kWh)")
            fig = go.Figure()
            for s in NAME:
                f = R / "runs" / f"{sc}_{s}" / "daily.csv"
                if f.exists():
                    d = _read(f, parse_dates=["date"])
                    fig.add_scatter(x=d["date"], y=d["cumulative_abs_error"], name=NAME[s], line=dict(color=COL[s], width=2.5))
            if sc == "D1":
                fig.add_vline(x=onset, line_dash="dot", line_color="#8A97B1")
            fig.update_yaxes(title="kWh")
            show(style(fig, 340))
        with card("v2_ans"):
            label("Did watching the error help compared with a calendar, and at what cost?")
            for line in _answer(comp):
                st.write(line)
            note("One meter and two scenarios, with fake drift. These results show behaviour under these conditions only, "
                 "not a guarantee that error-triggered retraining beats a calendar.")
