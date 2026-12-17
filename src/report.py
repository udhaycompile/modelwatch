"""Final report builder: turns the saved results into a PDF, a Word file and a printable page.

No screen code here (nothing from Streamlit), so it can be tested on its own.
Needs two free libraries: reportlab (PDF) and python-docx (Word).
"""
import base64
import io
import json
import tempfile
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

POLICIES = ["none", "scheduled", "triggered"]
NICE = {"none": "Never retrain", "scheduled": "Every 7 days", "triggered": "Only on alert"}
SCN = {"level_shift": "Level shift (+20%)", "variability_shift": "More variation (+30%)",
       "pattern_shift": "Daily pattern shift (1 hour)", "no_drift": "No change (control)"}
SCN_ORDER = ["level_shift", "variability_shift", "pattern_shift", "no_drift"]
COLORS = {"none": "#8A97B1", "scheduled": "#3B82F6", "triggered": "#F59E0B"}
NAVY = "#12203F"


def _read_json(p):
    try:
        return json.loads(Path(p).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def collect(results="results"):
    """Read every number the report needs from the saved files. Raises FileNotFoundError with a clear message."""
    r = Path(results)
    need = ["final_findings.json", "final_by_scenario.csv", "final_drift_cost.csv", "day10_summary.csv",
            "series_info.json", "split.json", "monitor_config.json", "drift_plan.json"]
    missing = [n for n in need if not (r / n).exists()]
    if missing:
        raise FileNotFoundError("missing result files: " + ", ".join(missing) +
                                ". Run python src/day10.py and python src/day11.py first.")
    F = _read_json(r / "final_findings.json")
    sm = pd.read_csv(r / "day10_summary.csv")
    by = pd.read_csv(r / "final_by_scenario.csv")
    cost = pd.read_csv(r / "final_drift_cost.csv")
    split = _read_json(r / "split.json")
    plan = _read_json(r / "drift_plan.json")
    info = _read_json(r / "series_info.json")
    thr = _read_json(r / "monitor_config.json")["threshold_mae"]

    never = float(sm[sm["policy"] == "none"]["MAE"].mean())
    strat = []
    for p in POLICIES:
        d = sm[sm["policy"] == p]
        mae = float(d["MAE"].mean())
        strat.append({"name": NICE[p], "mae": mae, "rmse": float(d["RMSE"].mean()),
                      "vs_never": (mae - never) / never * 100, "tries": float(d["attempts"].mean()),
                      "kept": float(d["promoted"].mean()), "rejected": float(d["rejected"].mean())})

    scen = []
    for sc in SCN_ORDER:
        row = {"scenario": SCN[sc]}
        vals = {}
        for p in POLICIES:
            v = by[(by["scenario"] == sc) & (by["policy"] == p)]["MAE"]
            vals[p] = float(v.iloc[0]) if len(v) else float("nan")
        row.update({NICE[p]: vals[p] for p in POLICIES})
        row["best"] = NICE[min(vals, key=lambda k: vals[k])]
        scen.append(row)

    costs = []
    for sc in SCN_ORDER[:3]:
        row = {"scenario": SCN[sc]}
        for p in POLICIES:
            v = cost[(cost["scenario"] == sc) & (cost["policy"] == p)]["extra_kw"]
            row[NICE[p]] = float(v.iloc[0]) if len(v) else float("nan")
        costs.append(row)

    piv = sm.pivot_table(index=["start", "scenario"], columns="policy", values="MAE")
    runs = []
    for sc in SCN_ORDER:
        for (st_, sc_), row in piv.iterrows():
            if sc_ == sc:
                runs.append({"start": st_, "scenario": SCN[sc_], **{NICE[p]: float(row[p]) for p in POLICIES},
                             "best": NICE[row[POLICIES].astype(float).idxmin()]})

    d14 = _read_json(r / "day14_report.json")
    tm = None
    if (r / "timings.csv").exists():
        t = pd.read_csv(r / "timings.csv")
        tm = [{"test": x["test"].split(" (")[0], "median": float(x["median_s"]), "limit": float(x["limit_s"])}
              for _, x in t.iterrows()]
    raw = _read_json(r / "raw_checksum.json")
    env = _read_json(r / "environment.json")
    return {
        "generated": datetime.now().strftime("%d %B %Y, %H:%M"), "meter": info["client"],
        "dataset": "UCI Electricity Load Diagrams 2011-2014 (DOI 10.24432/C58C86, CC BY 4.0)",
        "threshold": thr, "split": {k: [str(a)[:10] for a in v] for k, v in split.items() if isinstance(v, list)},
        "plan": plan, "n_runs": int(sm["run_id"].nunique()), "findings": F["sentences"], "limits": F["limits"],
        "strategy": strat, "scenario": scen, "cost": costs, "runs": runs, "validation": d14, "timings": tm,
        "fingerprint": (raw or {}).get("sha256"), "env": env, "F": F,
    }


# ---------------------------------------------------------------- charts
def make_charts(data, folder):
    """Two clean charts for a white page. Returns {name: png path}."""
    folder = Path(folder)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.edgecolor": "#B8C1D6", "axes.labelcolor": "#334160",
                         "xtick.color": "#334160", "ytick.color": "#334160"})
    out = {}
    labels = [r["scenario"].replace(" (", "\n(") for r in data["scenario"]]
    fig, ax = plt.subplots(figsize=(7.2, 3.3), dpi=200)
    w = 0.26
    for i, p in enumerate(POLICIES):
        xs = [k + (i - 1) * w for k in range(len(labels))]
        vals = [r[NICE[p]] for r in data["scenario"]]
        bars = ax.bar(xs, vals, w * 0.92, color=COLORS[p], label=NICE[p])
        for b_, v in zip(bars, vals):
            ax.text(b_.get_x() + b_.get_width() / 2, v + 0.15, f"{v:.1f}", ha="center", va="bottom", fontsize=7, color="#334160")
    ax.set_xticks(range(len(labels)), labels)
    ax.set_ylabel("Average error, MAE (kW)")
    ax.grid(axis="y", color="#E3E8F2", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.14))
    fig.tight_layout()
    out["mae"] = folder / "chart_mae.png"
    fig.savefig(out["mae"])
    plt.close(fig)

    labels = [r["scenario"].replace(" (", "\n(") for r in data["cost"]]
    fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=200)
    for i, p in enumerate(POLICIES):
        xs = [k + (i - 1) * w for k in range(len(labels))]
        vals = [r[NICE[p]] for r in data["cost"]]
        bars = ax.bar(xs, vals, w * 0.92, color=COLORS[p], label=NICE[p])
        for b_, v in zip(bars, vals):
            ax.text(b_.get_x() + b_.get_width() / 2, v + (0.1 if v >= 0 else -0.1), f"{v:.1f}", ha="center",
                    va="bottom" if v >= 0 else "top", fontsize=7, color="#334160")
    ax.axhline(0, color="#B8C1D6", linewidth=0.8)
    ax.set_xticks(range(len(labels)), labels)
    ax.set_ylabel("Extra error from the fake change (kW)")
    ax.grid(axis="y", color="#E3E8F2", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.16))
    fig.tight_layout()
    out["cost"] = folder / "chart_cost.png"
    fig.savefig(out["cost"])
    plt.close(fig)
    return out


# ---------------------------------------------------------------- one neutral document model
def blocks(d):
    """The report as a list of simple blocks. Every format is drawn from this same list."""
    f = lambda v, n=2: f"{v:.{n}f}"
    s = d["split"]
    plan = d["plan"]
    st = d["strategy"]
    B = [("title", "ModelWatch", "Final results report"),
         ("meta", f"Generated {d['generated']}  |  Meter {d['meter']}  |  {d['n_runs']} experiment runs"),
         ("h1", "1. Summary"),
         ("p", "A forecasting model slowly gets worse as the world changes. ModelWatch replays real electricity data day by day, "
               "adds fake changes on purpose, and measures which way of retraining works best: never retrain, retrain every "
               "7 days, or retrain only when the error gets too high. Each run covers 28 days."),
         ("table", ["Strategy", "Error MAE (kW)", "Error RMSE (kW)", "Change vs never", "Tries / run", "Kept / run", "Rejected / run"],
          [[x["name"], f(x["mae"]), f(x["rmse"]), "-" if x["name"] == "Never retrain" else f"{x['vs_never']:+.1f}%",
            f(x["tries"], 1), f(x["kept"], 1), f(x["rejected"], 1)] for x in st],
          [1.5, 1, 1, 1.1, 0.9, 0.9, 1], "Average over all experiment runs. Lower error is better."),
         ("h1", "2. What we found"),
         ("bullets", d["findings"]),
         ("h1", "3. Average error by scenario"),
         ("image", "mae", "Average error (MAE) for each strategy in each scenario, averaged over the start dates."),
         ("table", ["Scenario"] + [NICE[p] for p in POLICIES] + ["Lowest"],
          [[r["scenario"]] + [f(r[NICE[p]]) for p in POLICIES] + [r["best"]] for r in d["scenario"]],
          [2.1, 1, 1, 1, 1.1], "Average error in kW for each scenario. 'Lowest' only names the smallest number; differences of "
                                "a few percent are too small to call."),
         ("h1", "4. Extra error caused by the fake change"),
         ("p", "For each strategy, this is the error in a drift run minus the error in the no-change run from the same start date."),
         ("image", "cost", "Extra error (kW) caused by each fake change, compared with the no-change control."),
         ("table", ["Scenario"] + [NICE[p] for p in POLICIES],
          [[r["scenario"]] + [f"{r[NICE[p]]:+.2f}" for p in POLICIES] for r in d["cost"]], [2.4, 1.2, 1.2, 1.2], None),
         ("h1", "5. How the test was done"),
         ("bullets", [
             f"Data: {d['dataset']}, meter {d['meter']}, one reading every 15 minutes.",
             "Model: a random forest that predicts the next 15 minutes from the last reading, the same time yesterday and the same time last week.",
             f"Time split, never shuffled: training {s['train'][0]} to {s['train'][1]}, calibration {s['calibration'][0]} to "
             f"{s['calibration'][1]}, validation {s['validation'][0]} to {s['validation'][1]}. The evaluation weeks were used once.",
             f"Alert rule: the daily error is above {d['threshold']:.3f} kW on 2 days in a row. The limit is the 95th percentile of the "
             "calibration days and was frozen before the evaluation.",
             "Retraining: every retrain uses all data up to 14 days before. A new model is kept only if it is not worse than the old one "
             "on both MAE and RMSE over those 14 days. After a try there is a 7-day cooldown.",
             "Fake changes were added to a copy of the data, never to the raw file: " +
             "; ".join(f"{SCN.get(k, k)}: {v}" for k, v in plan["scenarios"].items()) +
             f". The change starts {plan['injection_after_days']} days into each run.",
             "Start dates: " + ", ".join(plan["start_points"]) + ". Every start date also has a no-change control run."]),
         ("h1", "6. Every run"),
         ("table", ["Start", "Scenario"] + [NICE[p] for p in POLICIES] + ["Lowest"],
          [[r["start"], r["scenario"]] + [f(r[NICE[p]]) for p in POLICIES] + [r["best"]] for r in d["runs"]],
          [1.1, 2.0, 1, 1, 1, 1.1], "Average error (kW) of each run. Compare strategies inside one row: later start dates have more training history."),
         ("h1", "7. Known limits"),
         ("bullets", d["limits"])]
    v = d.get("validation")
    checks = []
    if v:
        checks.append(f"Final validation on {str(v.get('finished_at', ''))[:10]}: {v['passed']} of {v['total']} checks passed"
                      + ("; all 13 acceptance criteria of the requirements document pass." if v.get("all_13_acceptance_criteria_pass") else "."))
    if d.get("timings"):
        checks.append("Speed (median of 3 runs): " + "; ".join(f"{t['test']} {t['median']:.1f}s (limit {t['limit']:.0f}s)" for t in d["timings"]) + ".")
    checks.append("Every run saves its settings (dataset, meter, dates, model, policies, scenario, seed) so it can be rebuilt and compared.")
    if d.get("fingerprint"):
        checks.append(f"The raw data file was never changed. Its SHA-256 fingerprint starts with {d['fingerprint'][:16]}.")
    if d.get("env"):
        checks.append(f"Built with Python {d['env']['python']} on {d['env']['system']}; free open-source libraries only.")
    B += [("h1", "8. Checks and reproducibility"), ("bullets", checks),
          ("small", "Generated by ModelWatch. Data: UCI Electricity Load Diagrams 2011-2014, DOI 10.24432/C58C86, licence CC BY 4.0.")]
    return B


# ---------------------------------------------------------------- PDF
def _ascii(t):
    rep = {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "−": "-", "≈": "~",
           "×": "x", "≥": ">=", "≤": "<=", "→": "->"}
    for a, b in rep.items():
        t = t.replace(a, b)
    return t.encode("latin-1", "replace").decode("latin-1")


def _esc(t):
    return _ascii(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_pdf(blks, charts):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, KeepTogether, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    navy, blue, grey = colors.HexColor(NAVY), colors.HexColor("#3B82F6"), colors.HexColor("#5B6985")
    body = ParagraphStyle("body", fontName="Helvetica", fontSize=9.6, leading=14, textColor=colors.HexColor("#1F2A44"), alignment=TA_LEFT)
    small = ParagraphStyle("small", parent=body, fontSize=8, leading=11, textColor=grey)
    cap = ParagraphStyle("cap", parent=small, spaceBefore=3, spaceAfter=8)
    h1 = ParagraphStyle("h1", parent=body, fontName="Helvetica-Bold", fontSize=13, leading=17, textColor=navy, spaceBefore=14, spaceAfter=6, keepWithNext=1)
    title = ParagraphStyle("title", parent=body, fontName="Helvetica-Bold", fontSize=30, leading=34, textColor=navy)
    sub = ParagraphStyle("sub", parent=body, fontSize=15, leading=20, textColor=blue, spaceAfter=4)
    cell = ParagraphStyle("cell", parent=body, fontSize=8.4, leading=10.5)
    head = ParagraphStyle("head", parent=cell, fontName="Helvetica-Bold", textColor=colors.white)
    W = 174 * mm

    def footer(canv, doc):
        canv.saveState()
        canv.setFont("Helvetica", 8)
        canv.setFillColor(grey)
        canv.drawString(18 * mm, 10 * mm, "ModelWatch - final results report")
        canv.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canv.setStrokeColor(colors.HexColor("#D5DBE8"))
        canv.line(18 * mm, 14 * mm, A4[0] - 18 * mm, 14 * mm)
        canv.restoreState()

    story = []
    for b in blks:
        k = b[0]
        if k == "title":
            story += [Spacer(1, 4 * mm), Paragraph(_esc(b[1]), title), Paragraph(_esc(b[2]), sub)]
        elif k == "meta":
            story += [Paragraph(_esc(b[1]), small), Spacer(1, 3 * mm)]
        elif k == "h1":
            story.append(Paragraph(_esc(b[1]), h1))
        elif k == "p":
            story += [Paragraph(_esc(b[1]), body), Spacer(1, 3 * mm)]
        elif k == "small":
            story += [Spacer(1, 6 * mm), Paragraph(_esc(b[1]), small)]
        elif k == "bullets":
            story.append(ListFlowable([ListItem(Paragraph(_esc(t), body), leftIndent=12) for t in b[1]],
                                      bulletType="bullet", start="•", leftIndent=12, bulletFontSize=8))
        elif k == "image":
            from PIL import Image as PILImage
            w, h = PILImage.open(charts[b[1]]).size
            img = Image(str(charts[b[1]]), width=W, height=W * h / w)
            story.append(KeepTogether([img, Paragraph(_esc(b[2]), cap)]))
        elif k == "table":
            head_row, rows, rel, caption = b[1], b[2], b[3], b[4]
            tot = sum(rel)
            data = [[Paragraph(_esc(str(c)), head) for c in head_row]] + [[Paragraph(_esc(str(c)), cell) for c in r] for r in rows]
            t = Table(data, colWidths=[W * x / tot for x in rel], repeatRows=1)
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), navy), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                   ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F5FB")]),
                                   ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DBE8")),
                                   ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
            story += [t] + ([Paragraph(_esc(caption), cap)] if caption else [Spacer(1, 3 * mm)])
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=20 * mm,
                      title="ModelWatch final results report", author="ModelWatch").build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


# ---------------------------------------------------------------- Word
def build_docx(blks, charts):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Inches(0.9)
    sec.top_margin, sec.bottom_margin = Inches(0.8), Inches(0.8)
    base = doc.styles["Normal"]
    base.font.name, base.font.size = "Calibri", Pt(10.5)
    navy = RGBColor(0x12, 0x20, 0x3F)

    def shade(cell, hexcolor):
        tcPr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), hexcolor)
        tcPr.append(shd)

    def para(text, size=None, bold=False, color=None, italic=False, after=6):
        p = doc.add_paragraph()
        r = p.add_run(text)
        r.bold, r.italic = bold, italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = color
        p.paragraph_format.space_after = Pt(after)
        return p

    for b in blks:
        k = b[0]
        if k == "title":
            para(b[1], 30, True, navy, after=0)
            para(b[2], 15, False, RGBColor(0x3B, 0x82, 0xF6), after=4)
        elif k == "meta":
            para(b[1], 9, color=RGBColor(0x5B, 0x69, 0x85), after=10)
        elif k == "h1":
            h = doc.add_heading(b[1], level=1)
            for r in h.runs:
                r.font.color.rgb, r.font.size, r.font.name = navy, Pt(14), "Calibri"
        elif k == "p":
            para(b[1])
        elif k == "small":
            para(b[1], 8.5, color=RGBColor(0x5B, 0x69, 0x85), after=0)
        elif k == "bullets":
            for t in b[1]:
                p = doc.add_paragraph(t, style="List Bullet")
                p.paragraph_format.space_after = Pt(3)
        elif k == "image":
            doc.add_picture(str(charts[b[1]]), width=Inches(6.3))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            para(b[2], 8.5, italic=True, color=RGBColor(0x5B, 0x69, 0x85), after=8)
        elif k == "table":
            head_row, rows, rel, caption = b[1], b[2], b[3], b[4]
            t = doc.add_table(rows=1, cols=len(head_row))
            t.style = "Table Grid"
            tot = sum(rel)
            for i, c in enumerate(head_row):
                cell = t.rows[0].cells[i]
                cell.text = ""
                r = cell.paragraphs[0].add_run(str(c))
                r.bold, r.font.size, r.font.color.rgb = True, Pt(9), RGBColor(255, 255, 255)
                shade(cell, NAVY.lstrip("#"))
            for n, row in enumerate(rows):
                cells = t.add_row().cells
                for i, c in enumerate(row):
                    cells[i].text = ""
                    cells[i].paragraphs[0].add_run(str(c)).font.size = Pt(9)
                    if n % 2:
                        shade(cells[i], "F2F5FB")
            for row in t.rows:
                for i, cell in enumerate(row.cells):
                    cell.width = Inches(6.7 * rel[i] / tot)
            if caption:
                para(caption, 8.5, italic=True, color=RGBColor(0x5B, 0x69, 0x85), after=8)
            else:
                para("", after=4)
    # footer with page number
    fp = sec.footer.paragraphs[0]
    fp.text = "ModelWatch - final results report    Page "
    run = fp.add_run()
    for tag, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        if tag:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
        else:
            el = OxmlElement("w:instrText")
            el.text = txt
        run._r.append(el)
    for r in fp.runs:
        r.font.size = Pt(8)
    doc.core_properties.title = "ModelWatch final results report"
    doc.core_properties.author = "ModelWatch"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------- printable page
def build_html(blks, charts, auto_print=False):
    from html import escape as e
    img = {k: "data:image/png;base64," + base64.b64encode(Path(p).read_bytes()).decode() for k, p in charts.items()}
    out = []
    for b in blks:
        k = b[0]
        if k == "title":
            out.append(f"<h1 class='title'>{e(b[1])}</h1><div class='sub'>{e(b[2])}</div>")
        elif k == "meta":
            out.append(f"<div class='meta'>{e(b[1])}</div>")
        elif k == "h1":
            out.append(f"<h2>{e(b[1])}</h2>")
        elif k == "p":
            out.append(f"<p>{e(b[1])}</p>")
        elif k == "small":
            out.append(f"<div class='small'>{e(b[1])}</div>")
        elif k == "bullets":
            out.append("<ul>" + "".join(f"<li>{e(t)}</li>" for t in b[1]) + "</ul>")
        elif k == "image":
            out.append(f"<figure><img src='{img[b[1]]}'><figcaption>{e(b[2])}</figcaption></figure>")
        elif k == "table":
            th = "".join(f"<th>{e(str(c))}</th>" for c in b[1])
            tr = "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in r) + "</tr>" for r in b[2])
            out.append(f"<table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>" +
                       (f"<div class='small'>{e(b[4])}</div>" if b[4] else ""))
    css = """@page{size:A4;margin:16mm}*{box-sizing:border-box}body{font:11pt/1.5 -apple-system,Helvetica,Arial,sans-serif;color:#1F2A44;margin:0 auto;max-width:800px;padding:12px}
.title{font-size:34pt;margin:12px 0 0;color:#12203F}.sub{font-size:16pt;color:#3B82F6;margin-bottom:4px}.meta,.small{font-size:9pt;color:#5B6985}
h2{font-size:14pt;color:#12203F;margin:20px 0 6px;break-after:avoid}table{border-collapse:collapse;width:100%;margin:8px 0 4px;font-size:9.5pt;break-inside:avoid}
th{background:#12203F;color:#fff;text-align:left;padding:5px 7px}td{padding:5px 7px;border-bottom:1px solid #D5DBE8}tr:nth-child(even) td{background:#F2F5FB}
figure{margin:8px 0;break-inside:avoid}figure img{width:100%}figcaption{font-size:9pt;color:#5B6985;font-style:italic}li{margin:3px 0}"""
    script = "<script>window.addEventListener('load',function(){setTimeout(function(){window.focus();window.print();},400);});</script>" if auto_print else ""
    return f"<!doctype html><html><head><meta charset='utf-8'><title>ModelWatch final results report</title><style>{css}</style></head><body>{''.join(out)}{script}</body></html>"


def build_all(results="results", progress=None):
    """Make all three formats. progress(stage) is called before each stage so a screen can show real progress."""
    say = progress or (lambda s: None)
    say("collect")
    data = collect(results)
    blk = blocks(data)
    with tempfile.TemporaryDirectory() as tmp:
        say("charts")
        charts = make_charts(data, tmp)
        say("pdf")
        pdf = build_pdf(blk, charts)
        say("word")
        docx = build_docx(blk, charts)
        say("print")
        html = build_html(blk, charts)
        html_print = build_html(blk, charts, auto_print=True)
    return {"pdf": pdf, "docx": docx, "html": html, "html_print": html_print,
            "created": datetime.now().strftime("%d %b %Y, %H:%M"), "runs": data["n_runs"]}
