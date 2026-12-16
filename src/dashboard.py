"""ModelWatch dashboard (glass style).

Run from the project folder:  streamlit run src/dashboard.py
"""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from plotly.subplots import make_subplots

from drift import psi

RUNS = Path("results/runs")
POLICIES = ["none", "scheduled", "triggered"]
NICE = {"none": "Never retrain", "scheduled": "Every 7 days", "triggered": "Only on alert"}
COL = {"none": "#94A3B8", "scheduled": "#60A5FA", "triggered": "#FBBF24"}
OK, BAD, MUTE, TEXT, SOFT = "#34D399", "#F87171", "#8A97B1", "#E6EBF5", "#A9B4CC"
WEEK = 672
PAGES = ["Overview", "Forecast", "Monitoring", "3D view", "Retraining", "Results", "Settings"]

st.set_page_config(page_title="ModelWatch", layout="wide", initial_sidebar_state="expanded")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');
.stApp :is(p, span, div, label, li, td, th, h1, h2, h3, h4, input, button, textarea):not([data-testid="stIconMaterial"]) {
  font-family: 'Inter', -apple-system, 'Segoe UI', Helvetica, sans-serif; }
html, body {
  background-color: #0A0F1C;
  background-image:
    radial-gradient(900px 520px at 85% -10%, rgba(96,165,250,.18), transparent 60%),
    radial-gradient(700px 520px at -5% 110%, rgba(99,102,241,.14), transparent 60%),
    linear-gradient(160deg, #0A0F1C, #101A30);
  background-attachment: fixed; min-height: 100%;
}
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], header[data-testid="stHeader"] { background: transparent !important; }
header[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbar"], [data-testid="stDecoration"], footer { display: none !important; }
.block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1380px; }
section[data-testid="stSidebar"] { background: rgba(255,255,255,.03); border-right: 1px solid rgba(255,255,255,.08); }
section[data-testid="stSidebar"] > div { background: transparent; }

div[class*="st-key-card"] {
  background: rgba(255,255,255,.045); border: 1px solid rgba(255,255,255,.09);
  border-radius: 14px; padding: 18px 20px; backdrop-filter: blur(14px);
  box-shadow: 0 8px 30px rgba(0,0,0,.25);
}
.lab { font-size: 12px; color: #8A97B1; letter-spacing: .05em; text-transform: uppercase; font-weight: 500; }
.big { font-size: 26px; font-weight: 600; margin-top: 6px; color: #E6EBF5; line-height: 1.2; }
.sub { font-size: 12.5px; color: #8A97B1; margin-top: 6px; }
.note { font-size: 13px; color: #A9B4CC; margin-top: 8px; line-height: 1.5; }
.ptitle { font-size: 24px; font-weight: 600; color: #E6EBF5; margin: 0; }
.psub { font-size: 14px; color: #8A97B1; margin: 4px 0 18px 0; }
.brand { font-size: 19px; font-weight: 600; color: #E6EBF5; }
.brandsub { font-size: 12px; color: #8A97B1; margin-bottom: 18px; }
.dot { display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:7px; }
.pill { display:inline-block; font-size: 11px; font-weight: 600; letter-spacing:.04em; padding: 3px 10px; border-radius: 99px; margin-top: 8px; }
.pill.ok { color:#34D399; border:1px solid rgba(52,211,153,.45); }
.pill.warn { color:#F87171; border:1px solid rgba(248,113,113,.5); }
.pill.bad { color:#fff; background: rgba(248,113,113,.85); }
.stat { padding: 10px 0; border-bottom: 1px solid rgba(255,255,255,.06); display:flex; justify-content:space-between; font-size:14px; color:#A9B4CC; }
.stat b { color:#E6EBF5; font-weight:600; }
.stat:last-child { border-bottom: none; }
.tl { position: relative; padding-left: 22px; margin-bottom: 16px; border-left: 1px solid rgba(255,255,255,.12); }
.tl .d { position:absolute; left:-5px; top:5px; width:9px; height:9px; border-radius:50%; }
.tl .t { font-size: 14px; color:#E6EBF5; font-weight:500; }
.tl .s { font-size: 12.5px; color:#8A97B1; margin-top:3px; line-height:1.5; }
.tl .when { font-size: 11.5px; color:#8A97B1; letter-spacing:.04em; text-transform:uppercase; }

/* sidebar navigation looks like pills */
section[data-testid="stSidebar"] div[role="radiogroup"] { gap: 4px; }
section[data-testid="stSidebar"] div[role="radiogroup"] label {
  padding: 8px 12px; border-radius: 10px; border: 1px solid transparent; width: 100%; }
section[data-testid="stSidebar"] label[data-baseweb="radio"] > div:first-child { display: none; }
div[class*="st-key-card_kpi"] { min-height: 122px; }
div[class*="st-key-card_status"], div[class*="st-key-card_health"], div[class*="st-key-card_drift"] { min-height: 318px; }
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
  background: rgba(96,165,250,.14); border: 1px solid rgba(96,165,250,.35); }
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover { background: rgba(255,255,255,.05); }

/* ---------- motion ---------- */
@keyframes mwrise { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
div[class*="st-key-card"] { position: relative; animation: mwrise .55s ease backwards; transition: border-color .25s, box-shadow .25s; }
div[class*="st-key-card"]:hover { border-color: rgba(96,165,250,.42); box-shadow: 0 8px 30px rgba(0,0,0,.25), 0 0 26px rgba(96,165,250,.16); }
div[class*="st-key-card"]::before {
  content: ""; position: absolute; top: -1px; left: 18px; right: 18px; height: 1px; pointer-events: none;
  background: linear-gradient(90deg, transparent 0%, rgba(147,197,253,.9) 50%, transparent 100%);
  background-size: 220% 100%; opacity: .5; animation: mwflow 6s linear infinite;
}
@keyframes mwflow { from { background-position: 220% 0; } to { background-position: -120% 0; } }
.pill.bad { animation: mwpulse 2.4s ease-in-out infinite; }
@keyframes mwpulse { 0%,100% { box-shadow: 0 0 0 0 rgba(248,113,113,.0); } 50% { box-shadow: 0 0 14px 2px rgba(248,113,113,.45); } }
.stElementContainer:has(iframe[height="0"]) { height: 0; margin: 0; overflow: hidden; position: absolute; }
@media (prefers-reduced-motion: reduce) {
  .stApp::before, div[class*="st-key-card"], div[class*="st-key-card"]::before, .pill.bad { animation: none !important; }
}

/* ---------- glow, raise, 3D tilt, danger ---------- */
div[class*="st-key-card"] {
  border-color: rgba(120,170,255,.16);
  box-shadow: 0 8px 30px rgba(0,0,0,.25), 0 0 18px rgba(96,165,250,.07), inset 0 1px 0 rgba(255,255,255,.06);
  transition: transform .15s ease-out, border-color .25s, box-shadow .25s;
}
div[class*="st-key-card"]:hover {
  transform: translateY(-5px);
  border-color: rgba(96,165,250,.6);
  box-shadow: 0 22px 46px rgba(0,0,0,.45), 0 0 34px rgba(96,165,250,.32), inset 0 1px 0 rgba(255,255,255,.10);
}
div[class*="st-key-card"]::after {
  content: ""; position: absolute; inset: 0; border-radius: inherit; pointer-events: none; opacity: 0; transition: opacity .25s;
  background: radial-gradient(280px circle at var(--mx,50%) var(--my,0%), rgba(255,255,255,.09), transparent 62%);
}
div[class*="st-key-card"]:hover::after { opacity: 1; }
.big { text-shadow: 0 0 18px rgba(96,165,250,.28); }
div[class*="st-key-card"]:hover .big { text-shadow: 0 0 22px rgba(147,197,253,.6); }
.lab { text-shadow: 0 0 10px rgba(96,165,250,.18); }
.pill { transition: box-shadow .2s, transform .2s; }
.pill:hover { transform: translateY(-2px); box-shadow: 0 0 16px rgba(147,197,253,.5); }
section[data-testid="stSidebar"] div[role="radiogroup"] label { transition: box-shadow .2s, background .2s, transform .15s; }
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover { transform: translateX(3px); box-shadow: 0 0 16px rgba(96,165,250,.35); }
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) { box-shadow: 0 0 18px rgba(96,165,250,.35); }
[data-baseweb="select"]:hover > div { box-shadow: 0 0 16px rgba(96,165,250,.35); border-color: rgba(96,165,250,.6); }
label[data-baseweb="checkbox"]:hover { filter: drop-shadow(0 0 8px rgba(96,165,250,.6)); }

.pill.bad { animation: mwblink 1s ease-in-out infinite; }
.pill.bad::before { content: ""; display: inline-block; width: 6px; height: 6px; margin-right: 6px; border-radius: 50%; background: #fff; vertical-align: middle; }
@keyframes mwblink { 0%,100% { opacity: 1; box-shadow: 0 0 16px 3px rgba(248,113,113,.75); } 50% { opacity: .35; box-shadow: 0 0 0 0 rgba(248,113,113,0); } }
.riskbox .big { color: #FECACA; text-shadow: 0 0 16px rgba(248,113,113,.7); animation: mwtext 1s ease-in-out infinite; }
@keyframes mwtext { 0%,100% { opacity: 1; } 50% { opacity: .6; } }
div[class*="st-key-card"].mw-danger { border-color: rgba(248,113,113,.7); animation: mwrise .55s ease backwards, mwdanger 1.2s ease-in-out infinite; }
@keyframes mwdanger {
  0%,100% { box-shadow: 0 8px 30px rgba(0,0,0,.25), 0 0 0 0 rgba(248,113,113,0); }
  50% { box-shadow: 0 8px 30px rgba(0,0,0,.25), 0 0 34px 2px rgba(248,113,113,.45); } }
.stElementContainer:has(i[data-risk]) { display: none; }
@media (prefers-reduced-motion: reduce) { .pill.bad, .riskbox .big, .mw-danger { animation: none !important; } }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)



FX_JS = """
<script>
(function () {
  const P = window.parent, D = P.document;
  const opts = __OPTS__;
  if (P.__mw) { P.__mw.opts = opts; return; }
  const reduce = P.matchMedia && P.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const rnd = (a, b) => a + Math.random() * (b - a);

  function mkCanvas(id, z) {
    const c = D.createElement('canvas'); c.id = id;
    Object.assign(c.style, {position: 'fixed', left: 0, top: 0, width: '100vw', height: '100vh',
                            pointerEvents: 'none', zIndex: z});
    D.body.appendChild(c); return c;
  }
  const bgc = mkCanvas('mw-bg', -1), fgc = mkCanvas('mw-fx', 999999), smc = mkCanvas('mw-smoke', 40);
  const bg = bgc.getContext('2d'), fg = fgc.getContext('2d'), sm = smc.getContext('2d');
  const puffs = []; let sacc = 0, sx = 0, sy = 0, riskList = [];
  let W = 0, H = 0, S = 1, clouds = [], wires = [], sparkles = [];

  function make(x1, y1, x2, y2, factor) {          // jagged line by midpoint displacement
    let pts = [[x1, y1], [x2, y2]], disp = Math.hypot(x2 - x1, y2 - y1) * (factor || 0.28);
    for (let i = 0; i < 5; i++) {
      const n = [];
      for (let j = 0; j < pts.length - 1; j++) {
        const a = pts[j], b = pts[j + 1];
        n.push(a, [(a[0] + b[0]) / 2 + (Math.random() - .5) * disp, (a[1] + b[1]) / 2 + (Math.random() - .5) * disp]);
      }
      n.push(pts[pts.length - 1]); pts = n; disp *= 0.55;
    }
    return pts;
  }
  function trace(ctx, pts) { ctx.beginPath(); pts.forEach((p, k) => k ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); }

  /* ---------------- scene: clouds, cables, sparkles ---------------- */
  function cloudSprite(w, h) {
    const c = D.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d');
    const n = 10 + Math.floor(Math.random() * 4);
    for (let i = 0; i < n; i++) {
      const cx = w * (0.14 + 0.72 * Math.random()), cy = h * (0.42 + 0.22 * Math.random()), r = h * (0.26 + 0.30 * Math.random());
      const g = x.createRadialGradient(cx, cy, 0, cx, cy, r);
      g.addColorStop(0, 'rgba(52,68,104,0.60)'); g.addColorStop(0.55, 'rgba(34,47,78,0.30)'); g.addColorStop(1, 'rgba(24,34,60,0)');
      x.fillStyle = g; x.beginPath(); x.arc(cx, cy, r, 0, 6.2832); x.fill();
    }
    x.globalCompositeOperation = 'source-atop';
    const rim = x.createLinearGradient(0, 0, 0, h);
    rim.addColorStop(0, 'rgba(130,175,255,0.22)'); rim.addColorStop(0.55, 'rgba(130,175,255,0)');
    x.fillStyle = rim; x.fillRect(0, 0, w, h);
    return c;
  }
  function buildScene() {
    clouds = [];
    const count = Math.max(5, Math.round(W / 260));
    for (let i = 0; i < count; i++) {
      const far = i % 2 === 0, s = far ? rnd(0.7, 0.95) : rnd(1.0, 1.4);
      clouds.push({sprite: cloudSprite(620, 250), w: 620, h: 250, s: s, x: rnd(-300, W), y: far ? rnd(-20, H * 0.12) : rnd(H * 0.03, H * 0.22),
                   v: far ? rnd(5, 9) : rnd(10, 17), a: far ? 0.55 : 0.85});
    }
    wires = [{y0: H * 0.115, y1: H * 0.155, sag: H * 0.05}, {y0: H * 0.20, y1: H * 0.175, sag: H * 0.035},
             {y0: H * 0.935, y1: H * 0.905, sag: H * 0.045}];
    wires.forEach(w => { w.pulses = [{t: Math.random(), v: rnd(0.05, 0.10)}, {t: Math.random(), v: rnd(0.04, 0.09)}]; });
    sparkles = [];
    for (let i = 0; i < 55; i++) sparkles.push({x: rnd(0, W), y: rnd(0, H), vy: rnd(3, 10), ph: rnd(0, 6.28), sp: rnd(0.8, 2.2), sz: rnd(0.8, 2.0)});
  }
  function fit() {
    S = Math.min(P.devicePixelRatio || 1, 1.5); W = P.innerWidth; H = P.innerHeight;
    [bgc, fgc, smc].forEach(c => { c.width = W * S; c.height = H * S; });
    bg.setTransform(S, 0, 0, S, 0, 0); fg.setTransform(S, 0, 0, S, 0, 0); sm.setTransform(S, 0, 0, S, 0, 0);
    buildScene();
  }
  fit(); P.addEventListener('resize', fit);

  const NODES = [0.18, 0.5, 0.82];
  function wirePt(w, t) { return [-30 + (W + 60) * t, w.y0 + (w.y1 - w.y0) * t + w.sag * 4 * t * (1 - t)]; }

  /* ---------------- background lightning and thunder ---------------- */
  const strikes = [];
  function strike() {
    if (!P.__mw.opts.fx || reduce || !clouds.length) return;
    const c = clouds[Math.floor(Math.random() * clouds.length)];
    const sx = c.x + c.w * c.s * rnd(0.25, 0.75), sy = c.y + c.h * c.s * 0.72;
    const main = make(sx, sy, sx + rnd(-W * 0.10, W * 0.10), H * rnd(0.45, 0.80), 0.22);
    const segs = [main], nb = 2 + Math.floor(Math.random() * 2);
    for (let i = 0; i < nb; i++) {
      const k = Math.floor(rnd(main.length * 0.25, main.length * 0.8)), b = main[k], len = rnd(60, 170), dir = Math.random() < 0.5 ? -1 : 1;
      segs.push(make(b[0], b[1], b[0] + dir * len * rnd(0.5, 1), b[1] + len * rnd(0.5, 0.9), 0.3));
    }
    strikes.push({segs: segs, t: 0, life: 560, ox: sx, oy: sy});
    thunder(rnd(0.4, 1.0));
  }
  function level(t) {                                  // flicker pattern of a real strike
    if (t < 60) return 1; if (t < 110) return 0.25; if (t < 190) return 0.95;
    return Math.max(0, 0.45 * (1 - (t - 190) / 370));
  }
  (function nextStrike() { setTimeout(function () { if (!D.hidden) strike(); nextStrike(); }, rnd(9000, 18000)); })();
  setTimeout(strike, 4500);

  function syncRisk() {                                  // find alert areas: blink their card, feed the smoke
    const marked = new Set(); riskList = [];
    D.querySelectorAll('[data-risk]').forEach(n => {
      const host = n.getAttribute('data-risk') === 'card' ? (n.closest('[class*="st-key-card"]') || n) : n;
      riskList.push(host);
      const card = host.closest ? host.closest('[class*="st-key-card"]') : null;
      if (card) marked.add(card);
    });
    D.querySelectorAll('.mw-danger').forEach(c => { if (!marked.has(c)) c.classList.remove('mw-danger'); });
    marked.forEach(c => c.classList.add('mw-danger'));
  }
  setInterval(syncRisk, 400);

  let last = performance.now();
  function bgFrame(now) {
    P.requestAnimationFrame(bgFrame);
    if (now - last < 30) return;                        // about 30 frames per second
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    if (!P.__mw.opts.fx || reduce || D.hidden) { bgc.style.display = 'none'; smc.style.display = 'none'; return; }
    bgc.style.display = ''; smc.style.display = '';
    sx += (P.__mw.px - sx) * 0.08; sy += (P.__mw.py - sy) * 0.08;
    const ox = sx * 28, oy = sy * 16;
    bg.clearRect(0, 0, W, H);

    clouds.forEach(c => {                               // clouds
      c.x += c.v * dt; if (c.x > W + 20) c.x = -c.w * c.s - 20;
      const dp = c.a < 0.7 ? 0.5 : 1;
      bg.globalAlpha = c.a; bg.drawImage(c.sprite, c.x + ox * dp, c.y + oy * dp, c.w * c.s, c.h * c.s);
    });
    bg.globalAlpha = 1;

    bg.save(); bg.translate(ox * 0.7, oy * 0.7);
    wires.forEach(w => {                                // cables
      for (let strand = 0; strand < 2; strand++) {
        bg.beginPath();
        for (let i = 0; i <= 48; i++) { const p = wirePt(w, i / 48); i ? bg.lineTo(p[0], p[1] + strand * 6) : bg.moveTo(p[0], p[1] + strand * 6); }
        bg.strokeStyle = strand ? 'rgba(130,165,220,0.09)' : 'rgba(130,165,220,0.18)'; bg.lineWidth = strand ? 0.8 : 1.2; bg.stroke();
      }
      NODES.forEach((nt, k) => {                        // insulators
        const p = wirePt(w, nt), glow = 0.35 + 0.25 * Math.sin(now / 700 + k * 2 + w.y0);
        bg.strokeStyle = 'rgba(130,165,220,0.30)'; bg.lineWidth = 1.2;
        bg.beginPath(); bg.moveTo(p[0], p[1] - 7); bg.lineTo(p[0], p[1] + 13); bg.stroke();
        bg.fillStyle = 'rgba(160,205,255,' + glow + ')'; bg.shadowColor = 'rgba(96,165,250,0.8)'; bg.shadowBlur = 8;
        bg.beginPath(); bg.arc(p[0], p[1], 2.2, 0, 6.2832); bg.fill(); bg.shadowBlur = 0;
      });
      w.pulses.forEach(pl => {                          // glowing current pulses
        const before = pl.t; pl.t += pl.v * dt; if (pl.t > 1) pl.t -= 1;
        NODES.forEach(nt => { if (before < nt && pl.t >= nt && Math.random() < 0.3) miniSpark(wirePt(w, nt)); });
        for (let k = 0; k < 10; k++) {
          const p = wirePt(w, Math.max(0, pl.t - k * 0.006)), a = (1 - k / 10) * 0.9;
          bg.fillStyle = 'rgba(190,222,255,' + a + ')'; bg.shadowColor = 'rgba(96,165,250,0.9)'; bg.shadowBlur = k ? 0 : 12;
          bg.beginPath(); bg.arc(p[0], p[1], k ? 1.6 * (1 - k / 12) : 2.4, 0, 6.2832); bg.fill();
        }
        bg.shadowBlur = 0;
      });
    });

    bg.restore();
    bg.save(); bg.translate(ox * 0.3, oy * 0.3);
    sparkles.forEach(s => {                             // twinkling sparkles
      s.y -= s.vy * dt; if (s.y < -5) { s.y = H + 5; s.x = rnd(0, W); }
      s.ph += s.sp * dt;
      const a = 0.12 + 0.5 * (0.5 + 0.5 * Math.sin(s.ph));
      bg.fillStyle = 'rgba(200,225,255,' + a + ')'; bg.strokeStyle = 'rgba(200,225,255,' + a * 0.8 + ')'; bg.lineWidth = 0.7;
      bg.beginPath(); bg.arc(s.x, s.y, s.sz * 0.6, 0, 6.2832); bg.fill();
      if (s.sz > 1.5) { bg.beginPath(); bg.moveTo(s.x - s.sz * 2.2, s.y); bg.lineTo(s.x + s.sz * 2.2, s.y); bg.moveTo(s.x, s.y - s.sz * 2.2); bg.lineTo(s.x, s.y + s.sz * 2.2); bg.stroke(); }
    });

    bg.restore();

    sm.clearRect(0, 0, W, H);                           // smoke rising from risk areas
    if (riskList.length) {
      sacc += dt * 7;
      while (sacc >= 1 && puffs.length < 140) {
        sacc -= 1;
        const r = riskList[Math.floor(Math.random() * riskList.length)].getBoundingClientRect();
        if (r.width < 20 || r.bottom < 0 || r.top > H) continue;
        puffs.push({x: r.left + r.width * rnd(0.1, 0.9), y: r.top + rnd(0, 10), r: rnd(7, 13), vy: rnd(16, 30), vx: rnd(-6, 6), t: 0, life: rnd(2.2, 3.6), ph: rnd(0, 6.28)});
      }
    }
    for (let i = puffs.length - 1; i >= 0; i--) {
      const p = puffs[i]; p.t += dt;
      if (p.t >= p.life) { puffs.splice(i, 1); continue; }
      const k = p.t / p.life, r = p.r + k * 30, a = 0.14 * Math.sin(Math.PI * Math.min(1, k * 1.15)), rgb = k < 0.3 ? '225,150,150' : '195,185,200';
      p.y -= p.vy * dt; p.x += (p.vx + Math.sin(p.ph + p.t * 1.6) * 8) * dt;
      const g = sm.createRadialGradient(p.x, p.y, 0, p.x, p.y, r);
      g.addColorStop(0, 'rgba(' + rgb + ',' + a + ')'); g.addColorStop(0.5, 'rgba(' + rgb + ',' + a * 0.55 + ')'); g.addColorStop(1, 'rgba(' + rgb + ',0)');
      sm.fillStyle = g; sm.beginPath(); sm.arc(p.x, p.y, r, 0, 6.2832); sm.fill();
    }

    for (let i = strikes.length - 1; i >= 0; i--) {     // lightning strikes
      const k = strikes[i]; k.t += dt * 1000;
      if (k.t >= k.life) { strikes.splice(i, 1); continue; }
      const f = level(k.t);
      bg.fillStyle = 'rgba(150,190,255,' + 0.05 * f + ')'; bg.fillRect(0, 0, W, H);
      const g = bg.createRadialGradient(k.ox, k.oy, 0, k.ox, k.oy, 260);
      g.addColorStop(0, 'rgba(160,200,255,' + 0.30 * f + ')'); g.addColorStop(1, 'rgba(160,200,255,0)');
      bg.fillStyle = g; bg.fillRect(k.ox - 260, k.oy - 260, 520, 520);
      bg.lineCap = 'round'; bg.lineJoin = 'round';
      k.segs.forEach((pts, si) => {
        trace(bg, pts); bg.shadowColor = 'rgba(96,165,250,' + f + ')'; bg.shadowBlur = 18;
        bg.strokeStyle = 'rgba(150,195,255,' + 0.6 * f + ')'; bg.lineWidth = si ? 2.4 : 4; bg.stroke();
        bg.shadowBlur = 0; bg.strokeStyle = 'rgba(245,250,255,' + f + ')'; bg.lineWidth = si ? 0.9 : 1.6; bg.stroke();
      });
    }
  }
  P.requestAnimationFrame(bgFrame);

  /* ---------------- foreground: card sparks and click shock ---------------- */
  const bolts = [], rings = [], impacts = []; let raf = null, flast = 0, sflash = 0;
  function addBolt(x1, y1, x2, y2, life, width, alpha, factor) { bolts.push({pts: make(x1, y1, x2, y2, factor), t: 0, life: life, width: width, alpha: alpha}); run(); }
  function miniSpark(p) {
    if (!P.__mw.opts.fx) return;
    for (let i = 0; i < 3; i++) { const a = rnd(0, 6.28), l = rnd(10, 26); addBolt(p[0], p[1], p[0] + Math.cos(a) * l, p[1] + Math.sin(a) * l, 220, 1, 0.7); }
  }
  function run() { if (!raf) { flast = performance.now(); raf = P.requestAnimationFrame(frame); } }
  function frame(now) {
    const dt = now - flast; flast = now;
    fg.clearRect(0, 0, W, H); fg.lineCap = 'round'; fg.lineJoin = 'round';
    for (let i = bolts.length - 1; i >= 0; i--) {
      const b = bolts[i]; b.t += dt;
      if (b.t >= b.life) { bolts.splice(i, 1); continue; }
      const a = b.alpha * (1 - b.t / b.life) * (0.65 + 0.35 * Math.random());
      trace(fg, b.pts); fg.shadowColor = 'rgba(96,165,250,' + a + ')'; fg.shadowBlur = 12;
      fg.strokeStyle = 'rgba(147,197,253,' + a + ')'; fg.lineWidth = b.width * 2.2; fg.stroke();
      fg.shadowBlur = 0; fg.strokeStyle = 'rgba(240,248,255,' + Math.min(1, a * 1.3) + ')'; fg.lineWidth = b.width; fg.stroke();
    }
    for (let i = rings.length - 1; i >= 0; i--) {
      const r = rings[i]; r.t += dt;
      if (r.t >= r.life) { rings.splice(i, 1); continue; }
      const k = r.t / r.life;
      fg.beginPath(); fg.arc(r.x, r.y, 4 + 44 * k, 0, 6.2832);
      fg.strokeStyle = 'rgba(147,197,253,' + 0.55 * (1 - k) + ')'; fg.lineWidth = 1.5; fg.stroke();
    }
    if (sflash > 0) { fg.fillStyle = 'rgba(170,200,255,' + 0.07 * sflash + ')'; fg.fillRect(0, 0, W, H); sflash = Math.max(0, sflash - dt / 260); }
    for (let i = impacts.length - 1; i >= 0; i--) {
      const m = impacts[i]; m.t += dt;
      if (m.t >= m.life) { impacts.splice(i, 1); continue; }
      const k = 1 - m.t / m.life, g = fg.createRadialGradient(m.x, m.y, 0, m.x, m.y, 70);
      g.addColorStop(0, 'rgba(235,245,255,' + 0.85 * k + ')'); g.addColorStop(0.35, 'rgba(147,197,253,' + 0.35 * k + ')'); g.addColorStop(1, 'rgba(96,165,250,0)');
      fg.fillStyle = g; fg.fillRect(m.x - 70, m.y - 70, 140, 140);
    }
    raf = (bolts.length || rings.length || impacts.length || sflash > 0) ? P.requestAnimationFrame(frame) : null;
    if (!raf) fg.clearRect(0, 0, W, H);
  }

  /* ---------------- sound: electric snap and crackle, distant thunder ---------------- */
  let ac = null;
  function ctxAudio() { ac = ac || new (P.AudioContext || P.webkitAudioContext)(); if (ac.state === 'suspended') ac.resume(); return ac; }
  function burst(a, dest, when, dur, type, freq, q, gain) {
    const len = Math.max(1, Math.floor(a.sampleRate * dur)), buf = a.createBuffer(1, len, a.sampleRate), d = buf.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / len);
    const s = a.createBufferSource(); s.buffer = buf;
    const f = a.createBiquadFilter(); f.type = type; f.frequency.value = freq; f.Q.value = q;
    const g = a.createGain(); g.gain.value = gain; s.connect(f); f.connect(g); g.connect(dest); s.start(when);
  }
  function zap() {
    if (!P.__mw.opts.sound) return;
    try {
      const a = ctxAudio(), t = a.currentTime, master = a.createGain();
      master.gain.value = 0.5; master.connect(a.destination);
      burst(a, master, t, 0.012, 'highpass', 2500, 0.6, 0.9);                       // sharp snap
      const n = 7 + Math.floor(Math.random() * 6);                                   // crackle
      for (let i = 0; i < n; i++) {
        const dt = 0.015 + Math.random() * 0.2;
        burst(a, master, t + dt, 0.002 + Math.random() * 0.004, 'bandpass', 2500 + Math.random() * 4500, 0.4 + Math.random() * 0.6,
              (0.3 + Math.random() * 0.4) * (1 - dt / 0.26));
      }
      const o = a.createOscillator(), og = a.createGain(), bp = a.createBiquadFilter();    // short electric buzz
      o.type = 'sawtooth'; o.frequency.value = 100 + Math.random() * 20; bp.type = 'bandpass'; bp.frequency.value = 1800; bp.Q.value = 1.2;
      og.gain.setValueAtTime(0.0001, t); og.gain.linearRampToValueAtTime(0.07, t + 0.01); og.gain.exponentialRampToValueAtTime(0.0001, t + 0.16);
      o.connect(bp); bp.connect(og); og.connect(master); o.start(t); o.stop(t + 0.18);
    } catch (e) {}
  }
  function thunder(delay) {                              // only after the first click, when audio is allowed
    if (!P.__mw.opts.sound || !ac || ac.state !== 'running') return;
    try {
      const t = ac.currentTime + delay, len = Math.floor(ac.sampleRate * 2.4), buf = ac.createBuffer(1, len, ac.sampleRate), d = buf.getChannelData(0);
      let v = 0;
      for (let i = 0; i < len; i++) { v = (v + 0.03 * (Math.random() * 2 - 1)) / 1.02; const k = i / len; d[i] = v * 2.5 * Math.min(1, k * 12) * Math.pow(1 - k, 1.6); }
      const s = ac.createBufferSource(); s.buffer = buf;
      const lp = ac.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 220;
      const g = ac.createGain(); g.gain.value = 0.5; s.connect(lp); lp.connect(g); g.connect(ac.destination); s.start(t);
    } catch (e) {}
  }

  function shock(x, y, target) {
    if (P.__mw.opts.fx && !reduce) {
      const sx = x + rnd(-120, 120);                       // thunder from the top of the screen to the click
      addBolt(sx, 0, x, y, 460, 2.6, 1, 0.18);
      for (let i = 0, nb = 2 + Math.floor(Math.random() * 2); i < nb; i++) {
        const u = rnd(0.2, 0.7), bx = sx + (x - sx) * u + rnd(-10, 10), by = y * u;
        addBolt(bx, by, bx + rnd(-90, 90), by + rnd(50, 130), 340, 1.3, 0.8, 0.3);
      }
      sflash = 1; impacts.push({x: x, y: y, t: 0, life: 300});
      rings.push({x: x, y: y, t: 0, life: 380});
      const n = 5 + Math.floor(Math.random() * 3);
      for (let i = 0; i < n; i++) { const a = Math.random() * 6.2832, l = 26 + Math.random() * 34; addBolt(x, y, x + Math.cos(a) * l, y + Math.sin(a) * l, 300, 1.3, 0.9); }
      run();
      const c = target && target.closest ? target.closest('[class*="st-key-card"]') : null;
      if (c && c.animate) {
        c.animate([{transform: 'translate(0,0)'}, {transform: 'translate(-2px,1px)'}, {transform: 'translate(2px,-1px)'},
                   {transform: 'translate(-1px,-1px)'}, {transform: 'translate(1px,1px)'}, {transform: 'translate(0,0)'}], {duration: 380});
        c.animate([{boxShadow: '0 0 0 1px rgba(191,219,254,.9), 0 0 34px rgba(96,165,250,.6)'}, {boxShadow: '0 0 0 0 rgba(0,0,0,0)'}], {duration: 480});
      }
    }
    zap();
  }
  function spark() {                                    // tiny spark on a random card edge
    if (!P.__mw.opts.fx || reduce || D.hidden) return;
    const cards = D.querySelectorAll('[class*="st-key-card"]');
    if (!cards.length) return;
    const r = cards[Math.floor(Math.random() * cards.length)].getBoundingClientRect();
    if (r.bottom < 0 || r.top > H || r.width < 40) return;
    const side = Math.floor(Math.random() * 4), f = 0.12 + Math.random() * 0.76;
    let x, y, dx, dy;
    if (side === 0) { x = r.left + r.width * f; y = r.top; dx = 1; dy = -0.6; }
    else if (side === 1) { x = r.left + r.width * f; y = r.bottom; dx = 1; dy = 0.6; }
    else if (side === 2) { x = r.left; y = r.top + r.height * f; dx = -0.6; dy = 1; }
    else { x = r.right; y = r.top + r.height * f; dx = 0.6; dy = 1; }
    const l = 22 + Math.random() * 38, s = Math.random() < 0.5 ? -1 : 1;
    addBolt(x, y, x + dx * l * s, y + dy * l * s, 240, 1.1, 0.6);
  }

  let tiltEl = null;
  D.addEventListener('pointermove', function (e) {
    P.__mw.px = e.clientX / W - 0.5; P.__mw.py = e.clientY / H - 0.5;
    if (!P.__mw.opts.fx || reduce) return;
    const c = e.target && e.target.closest ? e.target.closest('[class*="st-key-card"]') : null;
    if (tiltEl && tiltEl !== c) { tiltEl.style.transform = ''; tiltEl = null; }
    if (!c) return;
    tiltEl = c;
    const r = c.getBoundingClientRect(), nx = (e.clientX - r.left) / r.width - 0.5, ny = (e.clientY - r.top) / r.height - 0.5;
    const chart = c.querySelector('.js-plotly-plot'), gl = c.querySelector('.gl-container');
    const k = (r.width > 900 ? 0.5 : 1) * (chart ? 0.2 : 1) * ((gl || e.buttons) ? 0 : 1);   // charts stay almost flat so hovering stays exact
    c.style.transform = 'perspective(1000px) translateY(-5px)' + (chart ? '' : ' translateZ(14px)') +
                        ' rotateX(' + (-ny * 6 * k) + 'deg) rotateY(' + (nx * 7 * k) + 'deg)';
    c.style.setProperty('--mx', ((nx + 0.5) * 100) + '%'); c.style.setProperty('--my', ((ny + 0.5) * 100) + '%');
  }, true);
  D.documentElement.addEventListener('mouseleave', function () { if (tiltEl) { tiltEl.style.transform = ''; tiltEl = null; } });

  P.__mw = {opts: opts, spark: spark, shock: shock, zap: zap, strike: strike, thunder: thunder, px: 0, py: 0};
  D.addEventListener('pointerdown', function (e) { shock(e.clientX, e.clientY, e.target); }, true);
  (function loop() { spark(); setTimeout(loop, 3500 + Math.random() * 5000); })();
})();
</script>
"""

# ------------------------------------------------------------------ helpers
def rgba(hex_color, a):
    h = hex_color.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


def card(key):
    return st.container(key=f"card_{key}")


def label(text):
    st.markdown(f'<div class="lab">{text}</div>', unsafe_allow_html=True)


def note(text):
    st.markdown(f'<div class="note">{text}</div>', unsafe_allow_html=True)


def kpi(title, value, sub="", color=None):
    style = f' style="color:{color}"' if color else ""
    return (f'<div class="lab">{title}</div><div class="big"{style}>{value}</div>'
            f'<div class="sub">{sub}</div>')


def pill(state):
    cls = {"ALERT": "bad", "HIGH": "warn", "OK": "ok"}[state]
    return f'<span class="pill {cls}">{state}</span>'


def style(fig, height=330, legend=True):
    fig.update_layout(
        height=height, margin=dict(l=6, r=6, t=10, b=6),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Helvetica, Arial, sans-serif", color=SOFT, size=12),
        showlegend=legend, legend=dict(orientation="h", y=1.14, x=0, bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor="#16213A", font_color=TEXT, bordercolor="rgba(255,255,255,.15)"))
    fig.update_xaxes(showgrid=False, linecolor="rgba(255,255,255,.12)", zeroline=False)
    fig.update_yaxes(gridcolor="rgba(255,255,255,.07)", zeroline=False)
    return fig


def show(fig):
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def style3d(fig, height=540):
    axis = dict(showbackground=False, gridcolor="rgba(255,255,255,.10)", zerolinecolor="rgba(255,255,255,.15)",
                color=SOFT)
    fig.update_layout(
        height=height, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Helvetica, Arial, sans-serif", color=SOFT, size=12),
        legend=dict(orientation="h", y=1.04, x=0, bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor="#16213A", font_color=TEXT, bordercolor="rgba(255,255,255,.15)"),
        scene=dict(bgcolor="rgba(0,0,0,0)", xaxis=dict(axis), yaxis=dict(axis), zaxis=dict(axis),
                   camera=dict(eye=dict(x=1.5, y=-1.6, z=0.8)), aspectmode="manual", aspectratio=dict(x=2.0, y=1.0, z=0.9)))
    return fig


def drift_line(fig, when, text="drift starts"):
    if pd.isna(when):
        return
    x = when.to_pydatetime()
    fig.add_shape(type="line", x0=x, x1=x, y0=0, y1=1, xref="x", yref="paper",
                  line=dict(color=MUTE, width=1, dash="dot"))
    fig.add_annotation(x=x, y=1, xref="x", yref="paper", text=text, showarrow=False,
                       xanchor="left", yanchor="top", font=dict(size=11, color=MUTE))


def gauge(value, hi, bar_color, steps, limit=None):
    g = {"axis": {"range": [0, hi], "tickcolor": "rgba(255,255,255,.2)", "tickfont": {"size": 10}},
         "bar": {"color": bar_color, "thickness": 0.28}, "bgcolor": "rgba(255,255,255,.04)",
         "borderwidth": 0, "steps": steps}
    if limit is not None:
        g["threshold"] = {"line": {"color": BAD, "width": 3}, "thickness": 0.85, "value": limit}
    fig = go.Figure(go.Indicator(mode="gauge+number", value=value,
                                 number={"font": {"size": 34, "color": TEXT}, "valueformat": ".2f"},
                                 gauge=g))
    fig.update_layout(height=190, margin=dict(l=18, r=18, t=18, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Inter, sans-serif", color=SOFT))
    return fig


def fmt(x, digits=2):
    return "-" if x is None or pd.isna(x) else (f"{x:.{digits}f}" if isinstance(x, float) else str(x))


# ------------------------------------------------------------------ loading
@st.cache_data
def load(run):
    d = RUNS / run
    cfg = json.loads((d / "config.json").read_text())
    pred = pd.read_csv(d / "predictions.csv", index_col=0, parse_dates=True)
    daily = pd.read_csv(d / "daily_metrics.csv", parse_dates=["day_end"])
    try:
        events = pd.read_csv(d / "events.csv", parse_dates=["time"])
    except pd.errors.EmptyDataError:
        events = pd.DataFrame(columns=["policy", "time", "event"])
    summary = pd.read_csv(d / "summary.csv")
    versions = json.loads((d / "model_versions.json").read_text())
    return cfg, pred, daily, events, summary, versions


@st.cache_data
def load_final():
    """The Day 11 summary files (None until python src/day11.py has been run)."""
    r = Path("results")
    try:
        return (pd.read_csv(r / "final_by_scenario.csv"), pd.read_csv(r / "final_drift_cost.csv"),
                pd.read_csv(r / "day10_summary.csv"), json.loads((r / "final_findings.json").read_text()))
    except (FileNotFoundError, pd.errors.EmptyDataError, json.JSONDecodeError):
        return None


@st.cache_data
def drift_scores(run):
    """PSI of the last 7 days of real readings against the fixed reference weeks."""
    cfg, pred, daily, *_ = load(run)
    series = pd.read_csv("data/processed/series.csv", index_col=0, parse_dates=True)["power_kw"]
    split = cfg["date_ranges"]["split"]
    ref = series[(series.index >= split["train"][0]) & (series.index < split["train"][1])]
    seen = pred[pred["policy"] == "none"]["actual"]
    rows = []
    for end in daily[daily["policy"] == "none"]["day_end"]:
        win = seen[seen.index < end].iloc[-WEEK:]
        if len(win) >= 96:
            rows.append({"day_end": end, "PSI": psi(ref, win)})
    return pd.DataFrame(rows)


if not RUNS.exists() or not any(RUNS.iterdir()):
    st.error("No experiment results found. Run `python src/day8.py` first, then reload this page.")
    st.stop()

runs = sorted(p.name for p in RUNS.iterdir() if (p / "config.json").exists())

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown('<div class="brand">ModelWatch</div><div class="brandsub">Retraining monitor</div>',
                unsafe_allow_html=True)
    page = st.radio("Page", PAGES, label_visibility="collapsed")
    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
    label("Experiment run")
    run = st.selectbox("Experiment run", runs, label_visibility="collapsed")
    label("Strategy to inspect")
    policy = st.radio("Strategy", POLICIES, format_func=NICE.get, index=2, label_visibility="collapsed")
    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
    label("Effects")
    fx_on = st.toggle("Motion effects", value=True)
    sound_on = st.toggle("Sound", value=True)
    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
    st.caption("Data: UCI Electricity Load Diagrams 2011-2014, DOI 10.24432/C58C86, CC BY 4.0")
    _fx_html = FX_JS.replace("__OPTS__", json.dumps({"fx": fx_on, "sound": sound_on}))
    try:
        st.html(_fx_html, unsafe_allow_javascript=True)      # newer Streamlit: runs in the page itself
    except TypeError:
        components.html(_fx_html, height=0)                  # older Streamlit

try:
    cfg, pred, daily, events, summary, versions = load(run)
except Exception as err:  # a missing or broken file is shown, never hidden
    st.error(f"Could not read the files for run '{run}': {err}")
    st.stop()

threshold = cfg["alert_threshold_mae"]
_ia = cfg["scenario"].get("injected_at")
inject_at = pd.Timestamp(_ia) if _ia else pd.NaT      # control runs have no fake drift
drift_name = cfg["scenario"]["type"].replace("_", " ").capitalize()
best = summary.sort_values("MAE").iloc[0]
none_mae = float(summary.loc[summary["policy"] == "none", "MAE"].iloc[0])


def error_chart(focus, height=340):
    fig = go.Figure()
    order = [p for p in POLICIES if p != focus] + [focus]
    for p in order:
        d = daily[daily["policy"] == p]
        is_focus = p == focus
        fig.add_trace(go.Scatter(
            x=d["day_end"], y=d["mae"], mode="lines", name=NICE[p],
            line=dict(color=COL[p], width=3 if is_focus else 1.6), opacity=1 if is_focus else 0.55,
            fill="tozeroy" if is_focus else None, fillcolor=rgba(COL[p], 0.10),
            hovertemplate="%{x|%d %b}<br>%{y:.2f} kW<extra>" + NICE[p] + "</extra>"))
        ev = events[events["policy"] == p] if len(events) else events
        for kind, symbol in (("promoted", "triangle-up"), ("rejected", "x")):
            xs, ys = [], []
            for _, e in ev.iterrows():
                if str(e["event"]).startswith(kind):
                    row = d[d["day_end"] == e["time"]]
                    if len(row):
                        xs.append(e["time"])
                        ys.append(float(row["mae"].iloc[0]))
            if xs:
                fig.add_trace(go.Scatter(
                    x=xs, y=ys, mode="markers", showlegend=False,
                    marker=dict(symbol=symbol, size=11, color=COL[p], line=dict(width=1.5, color=COL[p])),
                    hovertemplate=("New model kept" if kind == "promoted" else "New model rejected")
                    + "<br>%{x|%d %b}<extra>" + NICE[p] + "</extra>"))
    fig.add_hline(y=threshold, line_dash="dash", line_color=BAD, line_width=1,
                  annotation_text="alert limit", annotation_font_color=BAD, annotation_position="top left")
    drift_line(fig, inject_at)
    fig.update_yaxes(title_text="Daily error (kW)")
    return style(fig, height)


# ------------------------------------------------------------------ pages
if page == "Overview":
    st.markdown(f'<div class="ptitle">Overview</div><div class="psub">Three ways of retraining a forecasting '
                f'model, compared on meter {cfg["series"]}.</div>', unsafe_allow_html=True)

    cols = st.columns(4)
    items = [kpi("Meter", cfg["series"], "15-minute power readings"),
             kpi("Fake drift", drift_name, (f'{cfg["scenario"]["magnitude"]} from {inject_at:%d %b %Y}'
                                   if pd.notna(inject_at) else "none added (control run)")),
             kpi("Alert limit", f"{threshold:.2f} kW", "95th percentile, frozen"),
             kpi("Lowest error", NICE[best["policy"]], f'{best["MAE"]:.2f} kW average, this run only',
                 COL[best["policy"]])]
    for c, html in zip(cols, items):
        with c:
            with card(f"kpi{items.index(html)}"):
                st.markdown(html, unsafe_allow_html=True)

    st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1.7, 1, 1])
    with c1:
        with card("status"):
            label("Current status")
            sc = st.columns(3)
            for col, p in zip(sc, POLICIES):
                d = daily[daily["policy"] == p].iloc[-1]
                state = "ALERT" if d["alert"] else ("HIGH" if d["too_high"] else "OK")
                with col:
                    open_tag = '<div class="riskbox" data-risk="self">' if state == "ALERT" else "<div>"
                    st.markdown(
                        open_tag + f'<div class="sub" style="margin-top:14px"><span class="dot" style="background:{COL[p]}">'
                        f'</span>{NICE[p]}</div><div class="big">{d["mae"]:.2f} kW</div>{pill(state)}'
                        f'<div class="sub">model version {int(d["model_version"])}</div></div>',
                        unsafe_allow_html=True)
            note("Status is for the last day. Error above the limit for two days in a row raises an ALERT.")
    d_focus = daily[daily["policy"] == policy].iloc[-1]
    with c2:
        with card("health"):
            label("Model health")
            hi = max(threshold * 2, float(d_focus["mae"]) * 1.2)
            good = d_focus["mae"] <= threshold
            if not good:
                st.markdown('<i data-risk="card"></i>', unsafe_allow_html=True)
            show(gauge(float(d_focus["mae"]), hi, OK if good else BAD,
                       [{"range": [0, threshold], "color": rgba(OK, 0.12)},
                        {"range": [threshold, hi], "color": rgba(BAD, 0.12)}], limit=threshold))
            note(f'{NICE[policy]}: last day\'s error in kW. The red mark is the alert limit.')
    with c3:
        with card("drift"):
            label("Drift score (PSI)")
            try:
                ps = drift_scores(run)
                v = float(ps["PSI"].iloc[-1])
                if v >= 0.25:
                    st.markdown('<i data-risk="card"></i>', unsafe_allow_html=True)
                hi = max(0.5, v * 1.15)
                show(gauge(v, hi, "#A5B4FC",
                           [{"range": [0, 0.10], "color": rgba(OK, 0.12)},
                            {"range": [0.10, 0.25], "color": "rgba(255,255,255,.07)"},
                            {"range": [0.25, hi], "color": rgba(BAD, 0.12)}]))
                word = "no change" if v < 0.10 else ("a small change" if v < 0.25 else "a big change")
                note(f"The last 7 days of readings show {word} compared with the reference weeks.")
            except FileNotFoundError:
                note("The drift check needs data/processed/series.csv, which was not found.")

    st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
    with card("trend"):
        label("Daily error by strategy")
        show(error_chart(policy))
        note("Each line is the model's average mistake per day. Above the red dashed line is a bad day. "
             "Triangles are new models that were kept, crosses are new models that were rejected.")

    st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
    c1, c2 = st.columns([1.5, 1])
    with c1:
        with card("compare"):
            label("Strategy comparison (lower is better)")
            names = [NICE[p] for p in summary["policy"]]
            colors = [COL[p] for p in summary["policy"]]
            fig = go.Figure()
            fig.add_trace(go.Bar(x=names, y=summary["MAE"], name="MAE (solid)", marker_color=colors,
                                 texttemplate="%{y:.1f}", textposition="outside"))
            fig.add_trace(go.Bar(x=names, y=summary["RMSE"], name="RMSE (faded)",
                                 marker_color=[rgba(c, 0.4) for c in colors],
                                 texttemplate="%{y:.1f}", textposition="outside"))
            fig.update_layout(barmode="group", bargap=0.35)
            fig.update_yaxes(title_text="Error (kW)")
            show(style(fig, 300))
            if best["policy"] == "none":
                msg = "Never retraining had the lowest error here, so retraining did not help in this run."
            else:
                gain = (none_mae - float(best["MAE"])) / none_mae * 100
                msg = (f'{NICE[best["policy"]]} had the lowest average error, {gain:.1f}% lower than never '
                       f'retraining.')
            note(msg + " This is one scenario at one start point, so treat it as an example, not proof.")
    with c2:
        with card("stats"):
            label(f"{NICE[policy]}: retraining facts")
            r = summary[summary["policy"] == policy].iloc[0]
            rows = [("Retrain tries", fmt(r["attempts"], 0)), ("New models kept", fmt(r["promoted"], 0)),
                    ("New models rejected", fmt(r["rejected"], 0)),
                    ("Accept rate", "-" if pd.isna(r["accept_rate"]) else f'{r["accept_rate"]:.0%}'),
                    ("Tries before the drift", fmt(r["attempts_before_drift"], 0)),
                    ("False alert days", fmt(r["alerts_before_drift"], 0)),
                    ("Detection delay", "-" if pd.isna(r["detection_delay_days"])
                     else f'{r["detection_delay_days"]:.1f} days')]
            st.markdown("".join(f'<div class="stat"><span>{a}</span><b>{b}</b></div>' for a, b in rows),
                        unsafe_allow_html=True)
            note("Tries before the drift and false alert days show wasted effort from false alarms.")

elif page == "Forecast":
    st.markdown(f'<div class="ptitle">Forecast</div><div class="psub">Real readings against what the model '
                f'predicted 15 minutes ahead ({NICE[policy]}).</div>', unsafe_allow_html=True)
    p = pred[pred["policy"] == policy]
    days = sorted(set(p.index.date))
    with card("pick"):
        a, b = st.columns(2)
        first = a.select_slider("First day to show", options=days, value=days[max(0, len(days) - 3)])
        n = b.slider("Days to show", 1, 7, 3)
    lo = pd.Timestamp(first)
    view = p[(p.index >= lo) & (p.index < lo + pd.Timedelta(days=n))]
    err = (view["actual"] - view["forecast"]).abs()
    with card("forecast"):
        label("Real value and forecast")
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.72, 0.28], vertical_spacing=0.06)
        fig.add_trace(go.Scatter(x=view.index, y=view["actual"], name="Real value",
                                 line=dict(color=TEXT, width=1.8)), row=1, col=1)
        fig.add_trace(go.Scatter(x=view.index, y=view["forecast"], name="Forecast",
                                 line=dict(color=COL[policy], width=1.8)), row=1, col=1)
        fig.add_trace(go.Scatter(x=view.index, y=err, name="Error", fill="tozeroy",
                                 line=dict(color=COL[policy], width=1), fillcolor=rgba(COL[policy], 0.25)),
                      row=2, col=1)
        if pd.notna(inject_at) and lo < inject_at < lo + pd.Timedelta(days=n):
            drift_line(fig, inject_at)
        fig.update_yaxes(title_text="Power (kW)", row=1, col=1)
        fig.update_yaxes(title_text="Error (kW)", row=2, col=1)
        show(style(fig, 470))
        note(f"Average error in this view: {err.mean():.2f} kW. The lower panel shows how far off each forecast was.")

elif page == "Monitoring":
    st.markdown('<div class="ptitle">Monitoring</div><div class="psub">Is the model getting worse, and has '
                'the input data changed?</div>', unsafe_allow_html=True)
    with card("err"):
        label("Daily error against the alert limit")
        if bool(daily[daily["policy"] == policy].iloc[-1]["alert"]):
            st.markdown('<i data-risk="card"></i>', unsafe_allow_html=True)
        show(error_chart(policy, 360))
        note("Two bad days in a row (both above the red line) raise an alert. The limit was set on calm weeks "
             "and frozen, so it never moves to suit the results.")
    st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
    c1, c2 = st.columns([1.6, 1])
    with c1:
        with card("psi"):
            label("Has the input data changed? (PSI)")
            try:
                ps = drift_scores(run)
                ymax = max(0.35, float(ps["PSI"].max()) * 1.15)
                fig = go.Figure()
                fig.add_hrect(y0=0, y1=0.10, fillcolor=rgba(OK, 0.07), line_width=0)
                fig.add_hrect(y0=0.25, y1=ymax, fillcolor=rgba(BAD, 0.07), line_width=0)
                fig.add_trace(go.Scatter(x=ps["day_end"], y=ps["PSI"], mode="lines", name="PSI",
                                         line=dict(color="#A5B4FC", width=3), fill="tozeroy",
                                         fillcolor=rgba("#A5B4FC", 0.10),
                                         hovertemplate="%{x|%d %b}<br>PSI %{y:.3f}<extra></extra>"))
                drift_line(fig, inject_at)
                fig.update_yaxes(range=[0, ymax], title_text="PSI")
                show(style(fig, 280, legend=False))
                last = float(ps["PSI"].iloc[-1])
                if last >= 0.25:
                    st.markdown('<i data-risk="card"></i>', unsafe_allow_html=True)
                word = "no change" if last < 0.10 else ("a small change" if last < 0.25 else "a big change")
                note(f"Latest PSI {last:.3f}: {word}. Green zone is under 0.10, red zone is above 0.25. "
                     "This check only informs you. It does not start retraining.")
            except FileNotFoundError:
                note("The drift check needs data/processed/series.csv, which was not found.")
    with c2:
        with card("alerts"):
            label(f"Alert days: {NICE[policy]}")
            a = daily[(daily["policy"] == policy) & daily["alert"]][["day_end", "mae", "model_version"]].copy()
            if a.empty:
                note("No alerts were raised for this strategy.")
            else:
                a["day_end"] = a["day_end"].dt.strftime("%d %b")
                a["mae"] = a["mae"].round(2)
                a.columns = ["Day", "Error (kW)", "Model"]
                st.dataframe(a, hide_index=True, width="stretch", height=230)

elif page == "3D view":
    st.markdown('<div class="ptitle">3D view</div><div class="psub">Drag to rotate, scroll to zoom. '
                'The same results as the flat charts, seen from any angle.</div>', unsafe_allow_html=True)
    n_days = int(daily["day"].max())
    zmax = float(daily["mae"].max()) * 1.1
    first_end = daily[daily["policy"] == "none"]["day_end"].iloc[0]
    x_drift = (inject_at - first_end).total_seconds() / 86400 + 1 if pd.notna(inject_at) else None
    with card("ribbons"):
        label("Daily error ribbons: one ribbon per strategy")
        fig = go.Figure()
        for i, pol in enumerate(POLICIES):
            d = daily[daily["policy"] == pol]
            xs, zs = [int(v) for v in d["day"]], [float(v) for v in d["mae"]]
            fig.add_trace(go.Scatter3d(
                x=xs, y=[i] * len(xs), z=zs, mode="lines+markers", name=NICE[pol],
                line=dict(color=COL[pol], width=7), marker=dict(size=3, color=COL[pol]),
                hovertemplate="Day %{x}<br>%{z:.2f} kW<extra>" + NICE[pol] + "</extra>"))
            vx = [v for x in xs for v in (x, x)]
            vz = [v for z in zs for v in (z, 0.0)]
            ii, jj, kk = [], [], []
            for k in range(len(xs) - 1):
                a = 2 * k
                ii += [a, a + 1]; jj += [a + 1, a + 3]; kk += [a + 2, a + 2]
            fig.add_trace(go.Mesh3d(x=vx, y=[i] * len(vx), z=vz, i=ii, j=jj, k=kk, color=COL[pol],
                                    opacity=0.16, hoverinfo="skip", showlegend=False))
        fig.add_trace(go.Mesh3d(x=[1, n_days, n_days, 1], y=[-0.5, -0.5, 2.5, 2.5], z=[threshold] * 4,
                                i=[0, 0], j=[1, 2], k=[2, 3], color=BAD, opacity=0.13,
                                hoverinfo="skip", showlegend=False))
        if x_drift is not None:
            fig.add_trace(go.Mesh3d(x=[x_drift] * 4, y=[-0.5, 2.5, 2.5, -0.5], z=[0, 0, zmax, zmax],
                                    i=[0, 0], j=[1, 2], k=[2, 3], color="#94A3B8", opacity=0.10,
                                    hoverinfo="skip", showlegend=False))
        style3d(fig)
        fig.update_scenes(
            xaxis_title="Day", zaxis_title="Daily error (kW)",
            yaxis=dict(tickmode="array", tickvals=[0, 1, 2], ticktext=[NICE[p] for p in POLICIES], title=""))
        show(fig)
        note("Height is the model's daily error. The red sheet is the alert limit and the grey sheet is the day the "
             "drift starts. A ribbon poking through the red sheet is a bad day.")

    with card("surface"):
        label(f"Error surface by day and hour: {NICE[policy]}")
        pp = pred[pred["policy"] == policy]
        e = (pp["actual"] - pp["forecast"]).abs().reset_index(drop=True)
        grid = e.groupby([e.index // 96, (e.index % 96) // 4]).mean().unstack()
        if len(grid) < 2:
            note("Not enough days to draw a surface.")
        else:
            fig = go.Figure(go.Surface(
                x=[int(c) for c in grid.columns], y=[int(r) + 1 for r in grid.index], z=grid.values,
                colorscale=[[0, "#1E3A8A"], [0.5, "#60A5FA"], [1, "#FBBF24"]],
                colorbar=dict(title="kW", thickness=12, len=0.6),
                contours=dict(z=dict(show=True, usecolormap=True, project_z=True)),
                hovertemplate="Hour %{x}<br>Day %{y}<br>%{z:.1f} kW<extra></extra>"))
            style3d(fig)
            fig.update_scenes(xaxis_title="Hour of day", yaxis_title="Day", zaxis_title="Average error (kW)")
            show(fig)
            note("Each point is the average error at that hour on that day. Hills show when and on which days the "
                 "model struggles most.")

elif page == "Retraining":
    st.markdown(f'<div class="ptitle">Retraining</div><div class="psub">Every time {NICE[policy].lower()} '
                f'tried to update the model, and what happened.</div>', unsafe_allow_html=True)
    ev = events[events["policy"] == policy].sort_values("time") if len(events) else events
    c1, c2 = st.columns([1.2, 1])
    with c1:
        with card("timeline"):
            label("Timeline")
            if ev.empty:
                note("This strategy never tried to retrain.")
            items, sup = [], []
            for _, e in ev.iterrows():
                if str(e["event"]).startswith("suppressed"):
                    sup.append(e["time"])
                else:
                    if sup:
                        items.append(("sup", list(sup))); sup.clear()
                    items.append(("ev", e))
            if sup:
                items.append(("sup", list(sup)))
            html = ""
            for kind_, e in items:
                if kind_ == "sup":
                    a_, b_ = e[0], e[-1]
                    when = f"{a_:%d %b}" if a_ == b_ else f"{a_:%d %b} to {b_:%d %b %Y}"
                    title, color = f"{len(e)} alert day{'s' if len(e) > 1 else ''} ignored", MUTE
                    detail = "A 7-day cooldown after the last retrain blocks new triggers. Monitoring continued."
                else:
                    kind, when = str(e["event"]), f'{e["time"]:%d %b %Y}'
                    why = kind.split("_", 1)[1].replace("_", " ") if "_" in kind else ""
                    kept = kind.startswith("promoted")
                    title = "New model kept" if kept else "New model rejected"
                    detail = (f'Trigger: {why}. New model {e["cand_mae"]:.2f} vs old {e["inc_mae"]:.2f} MAE, '
                              f'{e["cand_rmse"]:.2f} vs {e["inc_rmse"]:.2f} RMSE (kW). '
                              f'Trained on {int(e["training_rows"]):,} readings up to {str(e["training_cutoff"])[:10]}.')
                    if not kept:
                        detail += " Worse on MAE or RMSE, so the old model stays."
                    color = OK if kept else BAD
                html += (f'<div class="tl"><span class="d" style="background:{color}"></span>'
                         f'<div class="when">{when}</div><div class="t">{title}</div>'
                         f'<div class="s">{detail}</div></div>')
            if html:
                st.markdown(html, unsafe_allow_html=True)
    with c2:
        with card("versions"):
            label("Model versions")
            v = pd.DataFrame([x for x in versions if x["policy"] == policy])
            keep = [c for c in ["version", "training_cutoff", "training_rows", "validation_mae",
                                "validation_rmse", "fit_seconds"] if c in v]
            v = v[keep].copy()
            for c in ("validation_mae", "validation_rmse"):
                if c in v:
                    v[c] = pd.to_numeric(v[c], errors="coerce").round(2)
            v["version"] = "v" + v["version"].astype(str).str.lstrip("v")
            v["training_cutoff"] = v["training_cutoff"].astype(str).str[:10]
            st.dataframe(v.fillna("-").astype(str), hide_index=True, width="stretch")
            note("Version 1 is the starting model. Every strategy begins from the same one.")

elif page == "Results":
    st.markdown('<div class="ptitle">Results</div><div class="psub">All evaluation runs together: three kinds of '
                'fake drift and a no-drift control, at three start points. This page ignores the run and strategy '
                'picked in the sidebar.</div>', unsafe_allow_html=True)
    fin = load_final()
    if fin is None:
        st.info("No final results yet. Run `python src/day10.py`, then `python src/day11.py`, and reload this page.")
    else:
        by, cost, allrows, find = fin
        SC = ["level_shift", "variability_shift", "pattern_shift", "no_drift"]
        SCN = {"level_shift": "Level shift", "variability_shift": "Variability shift",
               "pattern_shift": "Pattern shift", "no_drift": "No drift (control)"}
        gain = find["retrain_gain_range"]
        w = find["wins"]
        cols = st.columns(4)
        items = [kpi("Runs", str(find["runs"]), "3 start points x 4 scenarios"),
                 kpi("Retraining vs never", f'{-gain[0]:+d}% to {-gain[1]:+d}%'.replace("+0%", "0%"),
                     "average error, drift runs"),
                 kpi("Only on alert vs 7 days", f'{find["alert_lower_runs"]} : {find["seven_lower_runs"]}',
                     f'runs won ({find["too_close_runs"]} too close)'),
                 kpi("Retrain tries per run", f'{find["tries_triggered"]} vs {find["tries_scheduled"]}',
                     "only on alert vs every 7 days")]
        for i, (c, html) in enumerate(zip(cols, items)):
            with c:
                with card(f"rk{i}"):
                    st.markdown(html, unsafe_allow_html=True)
        st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        with c1:
            with card("rbar"):
                label("Average error by scenario (kW, lower is better)")
                fig = go.Figure()
                for pol in POLICIES:
                    d = by[by["policy"] == pol].set_index("scenario").reindex(SC)
                    fig.add_trace(go.Bar(x=[SCN[s] for s in SC], y=d["MAE"], name=NICE[pol], marker_color=COL[pol],
                                         texttemplate="%{y:.1f}", textposition="outside"))
                fig.update_layout(barmode="group", bargap=0.3)
                fig.update_yaxes(title_text="MAE (kW)")
                show(style(fig, 330))
        with c2:
            with card("rcost"):
                label("Extra error caused by the fake drift (kW)")
                fig = go.Figure()
                for pol in POLICIES:
                    d = cost[cost["policy"] == pol].set_index("scenario").reindex(SC[:3])
                    fig.add_trace(go.Bar(x=[SCN[s] for s in SC[:3]], y=d["extra_kw"], name=NICE[pol],
                                         marker_color=COL[pol], texttemplate="%{y:.1f}", textposition="outside"))
                fig.update_layout(barmode="group", bargap=0.3)
                fig.update_yaxes(title_text="Drift run minus control (kW)")
                show(style(fig, 330))

        with card("rfind"):
            label("What the results show")
            st.markdown("".join(f'<div class="stat"><span style="max-width:100%">{s}</span></div>'
                                for s in find["sentences"]), unsafe_allow_html=True)

        c3, c4 = st.columns([1.5, 1])
        with c3:
            with card("rtable"):
                label("Every run (average error in kW)")
                t_ = allrows.pivot_table(index=["start", "scenario"], columns="policy", values="MAE")[POLICIES]
                tbl = pd.DataFrame({"Start": [i[0] for i in t_.index],
                                    "Scenario": [SCN.get(i[1], i[1]) for i in t_.index],
                                    **{NICE[p]: [f"{v:.2f}" for v in t_[p]] for p in POLICIES},
                                    "Lowest": [{"none": "Never", "scheduled": "7 days", "triggered": "Alert"}[v] for v in t_.idxmin(axis=1)]})
                st.dataframe(tbl, hide_index=True, width="stretch", height=300)
                note("Compare strategies inside one row. Errors fall in later start points because there is more history.")
        with c4:
            with card("rlimit"):
                label("Known limits")
                st.markdown("".join(f'<div class="stat"><span style="max-width:100%">{s}</span></div>'
                                    for s in find["limits"]), unsafe_allow_html=True)

else:
    st.markdown('<div class="ptitle">Settings</div><div class="psub">Everything needed to repeat this '
                'experiment exactly.</div>', unsafe_allow_html=True)
    with card("cfg"):
        label(f"Run: {run}")
        st.json(cfg, expanded=2)
