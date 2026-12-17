"""report_ui.py - the "Final report" panel for the Results page.

What it does, in simple words:
  1. Shows a "Create report" button.
  2. While the report is really being built, a small animation shows a page
     being written (text lines, a chart drawing itself, a table, a check mark).
  3. Then it shows three buttons: Download PDF, Download Word, Print.

The real work is done by report.py. This file only draws the screen.
"""
import json
import time

import streamlit as st
import streamlit.components.v1 as components

import report

MIN_SECONDS = 5.6          # the animation always plays at least this long
SS_KEY = "mw_report_files"  # where the finished files are kept for this visit

PDF_NAME = "ModelWatch_final_report.pdf"
DOCX_NAME = "ModelWatch_final_report.docx"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

_CSS = """
<style>
.rp-wrap{position:relative;display:flex;gap:26px;align-items:center;justify-content:center;
  padding:22px 18px;border-radius:16px;overflow:hidden;
  background:radial-gradient(120% 120% at 20% 0%,#10234d 0%,#0a1530 55%,#070d20 100%);
  border:1px solid rgba(96,165,250,.35);box-shadow:0 0 40px rgba(56,189,248,.14) inset,0 10px 30px rgba(0,0,0,.35);
  flex-wrap:wrap;color:#dbeafe;font-family:Inter,system-ui,sans-serif}
.rp-stage{perspective:900px;width:230px;height:300px;display:flex;align-items:center;justify-content:center}
.rp-paper{position:relative;width:206px;height:276px;border-radius:8px;background:linear-gradient(160deg,#ffffff,#e8eefc);
  box-shadow:0 18px 40px rgba(0,0,0,.5),0 0 28px rgba(56,189,248,.35);padding:16px 15px;overflow:hidden;
  transform:rotateY(-14deg) rotateX(6deg);animation:rp-float 3.2s ease-in-out infinite;transform-style:preserve-3d}
@keyframes rp-float{0%,100%{transform:rotateY(-14deg) rotateX(6deg) translateY(0)}
  50%{transform:rotateY(-8deg) rotateX(3deg) translateY(-7px)}}
.rp-ln{height:7px;border-radius:4px;background:#1e3a8a;margin-bottom:7px;transform:scaleX(0);transform-origin:left;
  animation:rp-type .55s ease-out forwards}
.rp-ln.t{height:12px;width:70%;background:#0f1f4d;margin-bottom:10px}
.rp-ln.g{background:#a9b6d6;height:5px;margin-bottom:6px}
@keyframes rp-type{to{transform:scaleX(1)}}
.rp-chart{display:flex;align-items:flex-end;gap:7px;height:62px;margin:10px 0 10px;border-bottom:2px solid #cbd5ee;padding:0 4px}
.rp-bar{flex:1;border-radius:3px 3px 0 0;transform:scaleY(0);transform-origin:bottom;animation:rp-grow .6s cubic-bezier(.2,.9,.3,1.2) forwards}
.rp-tb{display:grid;grid-template-columns:1.4fr 1fr 1fr;gap:4px;margin-bottom:4px;opacity:0;animation:rp-fade .4s forwards}
.rp-tb i{display:block;height:6px;border-radius:3px;background:#c3cde8}
.rp-tb.h i{background:#0f1f4d}
@keyframes rp-grow{to{transform:scaleY(1)}}
@keyframes rp-fade{to{opacity:1}}
.rp-beam{position:absolute;left:0;right:0;height:46px;top:-46px;
  background:linear-gradient(180deg,transparent,rgba(56,189,248,.55),transparent);
  animation:rp-scan 1.7s linear infinite}
@keyframes rp-scan{to{top:290px}}
.rp-stamp{position:absolute;right:14px;bottom:14px;width:46px;height:46px;border-radius:50%;
  background:#16a34a;color:#fff;font-size:28px;line-height:46px;text-align:center;font-weight:700;
  box-shadow:0 0 18px rgba(34,197,94,.7);transform:scale(0) rotate(-40deg);
  animation:rp-pop .5s 5.0s cubic-bezier(.2,1.6,.4,1) forwards}
@keyframes rp-pop{to{transform:scale(1) rotate(0)}}
.rp-spark{position:absolute;width:5px;height:5px;border-radius:50%;background:#fde68a;
  box-shadow:0 0 8px 2px rgba(251,191,36,.9);opacity:0;animation:rp-tw 2.1s ease-in-out infinite}
@keyframes rp-tw{0%{opacity:0;transform:translateY(8px) scale(.4)}40%{opacity:1}100%{opacity:0;transform:translateY(-26px) scale(1)}}
.rp-side{min-width:230px;max-width:290px;flex:1}
.rp-title{font-size:15px;font-weight:600;margin-bottom:12px;color:#e0f2fe}
.rp-st{display:flex;align-items:center;gap:10px;margin:9px 0;font-size:13.5px;color:#7f93bd;
  animation:rp-act .01s forwards;animation-delay:var(--d)}
.rp-st b{position:relative;width:18px;height:18px;border-radius:50%;border:2px solid #334777;flex:none;
  animation:rp-ring .01s forwards;animation-delay:var(--d)}
.rp-st b::after{content:"";position:absolute;inset:-2px;border-radius:50%;border:2px solid transparent;
  border-top-color:#38bdf8;opacity:0;animation:rp-spin .8s linear var(--d) 1 forwards,rp-spinshow var(--len) linear var(--d) forwards}
@keyframes rp-act{to{color:#e0f2fe}}
@keyframes rp-ring{to{border-color:#38bdf8}}
@keyframes rp-spin{to{transform:rotate(1080deg)}}
@keyframes rp-spinshow{0%{opacity:1}99%{opacity:1}100%{opacity:0}}
.rp-st em{font-style:normal;margin-left:auto;color:#22c55e;font-weight:700;opacity:0;
  animation:rp-fade .2s forwards;animation-delay:var(--e)}
.rp-prog{height:8px;border-radius:6px;background:#12214a;margin-top:16px;overflow:hidden}
.rp-prog span{display:block;height:100%;width:0;border-radius:6px;
  background:linear-gradient(90deg,#2563eb,#38bdf8,#fbbf24);box-shadow:0 0 14px #38bdf8;
  animation:rp-fill 5.4s cubic-bezier(.35,.1,.3,1) forwards}
@keyframes rp-fill{to{width:100%}}
.rp-note{font-size:12px;color:#7f93bd;margin-top:8px}
@media (prefers-reduced-motion:reduce){.rp-paper,.rp-beam,.rp-spark{animation:none}}
</style>
"""


def _animation_html():
    bars = "".join(
        f'<div class="rp-bar" style="height:{h}%;background:{c};animation-delay:{d}s"></div>'
        for h, c, d in [(55, "#8b9ac2", 2.0), (80, "#3b82f6", 2.15), (68, "#f59e0b", 2.3),
                        (48, "#8b9ac2", 2.5), (72, "#3b82f6", 2.65), (60, "#f59e0b", 2.8)]
    )
    lines = '<div class="rp-ln t" style="animation-delay:.2s"></div>'
    for i, w in enumerate([100, 92, 96, 60]):
        lines += f'<div class="rp-ln g" style="width:{w}%;animation-delay:{0.6 + i * 0.25}s"></div>'
    rows = '<div class="rp-tb h" style="animation-delay:3.2s"><i></i><i></i><i></i></div>'
    for i in range(4):
        rows += f'<div class="rp-tb" style="animation-delay:{3.4 + i * 0.3}s"><i></i><i></i><i></i></div>'
    sparks = "".join(
        f'<span class="rp-spark" style="left:{x}%;top:{y}%;animation-delay:{d}s"></span>'
        for x, y, d in [(8, 70, 0.2), (30, 85, 1.0), (55, 78, 0.6), (80, 66, 1.4), (92, 82, 0.1), (45, 90, 1.7)]
    )
    stages = [("Collecting your results", 0.0, 1.3), ("Drawing charts", 1.3, 2.6),
              ("Writing the findings", 2.6, 3.9), ("Building PDF and Word files", 3.9, 5.2)]
    st_html = "".join(
        f'<div class="rp-st" style="--d:{a}s;--e:{b}s;--len:{round(b - a, 2)}s"><b></b>{name}<em>&#10003;</em></div>'
        for name, a, b in stages
    )
    return (
        _CSS
        + '<div class="rp-wrap"><div class="rp-stage"><div class="rp-paper">'
        + lines + '<div class="rp-chart">' + bars + "</div>" + rows
        + '<div class="rp-beam"></div><div class="rp-stamp">&#10003;</div></div></div>'
        + sparks
        + '<div class="rp-side"><div class="rp-title">Creating your final report&hellip;</div>'
        + st_html
        + '<div class="rp-prog"><span></span></div>'
        + '<div class="rp-note">Almost done. PDF, Word and Print will appear here.</div></div></div>'
    )


def _btn(fn, *a, **kw):
    """Streamlit buttons changed their width option between versions."""
    try:
        return fn(*a, width="stretch", **kw)
    except TypeError:
        return fn(*a, use_container_width=True, **kw)


def _download(label, data, name, mime, key):
    try:
        return _btn(st.download_button, label, data=data, file_name=name, mime=mime, key=key, on_click="ignore")
    except TypeError:
        return _btn(st.download_button, label, data=data, file_name=name, mime=mime, key=key)


def _print_button(html_text):
    """A button that prints the report. The click happens inside this small
    frame, so the browser allows the print window."""
    payload = json.dumps(html_text).replace("</", "<\\/")
    components.html(
        """
<style>
 html,body{margin:0;background:transparent}
 button{width:100%;height:42px;border-radius:10px;border:1px solid rgba(96,165,250,.55);
  background:linear-gradient(180deg,#1d3a78,#142a5c);color:#e0f2fe;font:600 14px Inter,system-ui,sans-serif;
  cursor:pointer;box-shadow:0 0 16px rgba(56,189,248,.18);transition:.18s}
 button:hover{box-shadow:0 0 22px rgba(56,189,248,.5);transform:translateY(-1px)}
</style>
<button id="p">&#128424;&#65039;&nbsp; Print report</button>
<script>
const HTML = __HTML__;
document.getElementById('p').onclick = function(){
  let f = document.getElementById('pf');
  if(f) f.remove();
  f = document.createElement('iframe');
  f.id = 'pf';
  f.style.cssText = 'position:fixed;width:0;height:0;border:0;right:0;bottom:0';
  document.body.appendChild(f);
  const d = f.contentWindow.document;
  d.open(); d.write(HTML); d.close();
  setTimeout(function(){ f.contentWindow.focus(); f.contentWindow.print(); }, 350);
};
</script>
""".replace("__HTML__", payload),
        height=46,
    )


def _build_with_animation(slot):
    """Play the animation and build the files at the same time."""
    started = time.time()
    slot.markdown(_animation_html(), unsafe_allow_html=True)
    try:
        files = report.build_all("results")
    except FileNotFoundError as e:
        slot.empty()
        st.warning(str(e))
        return None
    except Exception as e:  # keep the dashboard alive, show a plain message
        slot.empty()
        st.error("The report could not be built. " + type(e).__name__ + ": " + str(e)[:200])
        return None
    left = MIN_SECONDS - (time.time() - started)
    if left > 0:
        time.sleep(left)
    slot.empty()
    return files


def report_panel():
    """Call this once at the end of the Results page."""
    with st.container(key="card_report"):
        st.markdown("### Final report")
        st.caption("Save these results as a document: PDF, Word, or print it straight away.")
        slot = st.empty()
        files = st.session_state.get(SS_KEY)
        label = "Create report again" if files else "Create report"
        if st.button(label, type="primary", key="mw_report_create"):
            files = _build_with_animation(slot)
            if files:
                st.session_state[SS_KEY] = files
        if files:
            st.success(
                f"Report is ready ({files['runs']} runs, made {files['created']}). "
                "Pick how you want to save it."
            )
            c1, c2, c3 = st.columns(3)
            with c1:
                _download("Download PDF", files["pdf"], PDF_NAME, "application/pdf", "mw_dl_pdf")
            with c2:
                _download("Download Word", files["docx"], DOCX_NAME, DOCX_MIME, "mw_dl_docx")
            with c3:
                _print_button(files["html"])
