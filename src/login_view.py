"""login_view.py - the animated login screen for ModelWatch.

What you see: a dark 3D scene with a glowing neural network (the ML model),
wires with electric current moving along them, a glowing floor grid, floating
dashboard panels, and sparkles that follow your mouse. No lightning bolt, no sound.

What it does NOT change: how the password is checked. That is still done by
official_auth.check_login(). This file only draws the screen.
"""
import json

import streamlit as st
import streamlit.components.v1 as components

_CSS = """
<style>
html{background:#050a18 !important}
body,.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"],[data-testid="stHeader"],.main{background:transparent !important}
[data-testid="stToolbar"],[data-testid="stDecoration"],footer{display:none !important}
[data-testid="stMainBlockContainer"],.block-container{min-height:100vh;display:flex;flex-direction:column;justify-content:center;padding-top:1rem !important;padding-bottom:1rem !important;max-width:100% !important}
.st-key-login_fx{position:absolute;width:0;height:0;overflow:hidden}

@property --mwl-ang{syntax:'<angle>';initial-value:0deg;inherits:false}
@keyframes mwl-spin{to{--mwl-ang:360deg}}
@keyframes mwl-in{from{opacity:0;transform:translateY(26px) scale(.96)}to{opacity:1;transform:none}}
@keyframes mwl-pulse{0%,100%{opacity:.55;transform:scale(1)}50%{opacity:1;transform:scale(1.25)}}
@keyframes mwl-sheen{0%{transform:translateX(-120%)}60%,100%{transform:translateX(220%)}}

.st-key-login_card{position:relative;width:min(430px,92vw);margin:0 auto;padding:30px 30px 22px;border-radius:22px;
  background:linear-gradient(160deg,rgba(22,42,92,.58),rgba(8,16,38,.72));
  -webkit-backdrop-filter:blur(16px) saturate(140%);backdrop-filter:blur(16px) saturate(140%);
  border:1px solid rgba(125,180,255,.28);
  box-shadow:0 30px 80px rgba(0,0,0,.55),0 0 70px rgba(56,189,248,.16),inset 0 1px 0 rgba(255,255,255,.12);
  transform:perspective(1100px) rotateX(var(--rx,0deg)) rotateY(var(--ry,0deg));
  transition:transform .12s ease-out;will-change:transform;animation:mwl-in .9s cubic-bezier(.2,.8,.2,1) both;z-index:5}
.st-key-login_card::before{content:"";position:absolute;inset:-1px;border-radius:23px;padding:1.6px;pointer-events:none;
  background:conic-gradient(from var(--mwl-ang),transparent 0 62%,rgba(56,189,248,.95) 82%,rgba(251,191,36,.9) 91%,transparent 100%);
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;
  mask:linear-gradient(#000 0 0) content-box exclude,linear-gradient(#000 0 0);mask-composite:exclude;
  animation:mwl-spin 6s linear infinite}
.st-key-login_card::after{content:"";position:absolute;inset:0;border-radius:22px;pointer-events:none;
  background:radial-gradient(260px circle at var(--gx,50%) var(--gy,0%),rgba(150,205,255,.16),transparent 60%)}

.mwl-head{display:flex;align-items:center;gap:14px;margin-bottom:6px}
.mwl-logo{width:46px;height:46px;flex:none;border-radius:13px;background:linear-gradient(145deg,#1d4ed8,#0ea5e9);
  display:flex;align-items:center;justify-content:center;box-shadow:0 0 26px rgba(56,189,248,.55)}
.mwl-logo svg{width:28px;height:28px}
.mwl-logo circle{animation:mwl-pulse 2s ease-in-out infinite;transform-origin:center;transform-box:fill-box}
.mwl-logo circle:nth-of-type(2){animation-delay:.4s}.mwl-logo circle:nth-of-type(3){animation-delay:.8s}
.mwl-brand{font:700 22px/1.1 Inter,system-ui,sans-serif;color:#f1f7ff;letter-spacing:.01em}
.mwl-sub{font:500 12.5px/1.3 Inter,system-ui,sans-serif;color:#8fb2e8;margin-top:3px}
.mwl-line{font:500 13.5px/1.5 Inter,system-ui,sans-serif;color:#b9cdee;margin:12px 0 14px}
.mwl-foot{font:500 11.5px/1.4 Inter,system-ui,sans-serif;color:#6f8bbd;text-align:center;margin-top:10px}

.st-key-login_card [data-testid="stForm"]{border:none !important;padding:0 !important;background:transparent !important}
.st-key-login_card label p,.st-key-login_card [data-testid="stWidgetLabel"] p{color:#a9c3ee !important;font-size:13px !important;font-weight:600 !important}
.st-key-login_card [data-testid="stTextInputRootElement"],.st-key-login_card [data-baseweb="input"],.st-key-login_card [data-baseweb="base-input"]{background:rgba(6,12,30,.78) !important;border-radius:12px !important}
.st-key-login_card [data-testid="stTextInputRootElement"]{border:1px solid rgba(96,165,250,.32) !important;transition:border-color .2s,box-shadow .2s}
.st-key-login_card [data-testid="stTextInputRootElement"] button{color:#9db8e6 !important;background:transparent !important}
.st-key-login_card input[aria-label="Password"],.st-key-login_card input[data-mwl-pw]{-webkit-text-security:disc;text-security:disc}
.st-key-login_card[data-mwl-textpw] [data-testid="stTextInputRootElement"] button{display:none !important}
.st-key-login_card [data-testid="stTextInputRootElement"]:focus-within{border-color:#38bdf8 !important;box-shadow:0 0 0 3px rgba(56,189,248,.18),0 0 26px rgba(56,189,248,.32) !important}
.st-key-login_card input{color:#eaf3ff !important;caret-color:#38bdf8;-webkit-text-fill-color:#eaf3ff}
.st-key-login_card input::placeholder{color:#5f7aa8 !important;-webkit-text-fill-color:#5f7aa8}
.st-key-login_card [data-testid="stFormSubmitButton"] button{position:relative;overflow:hidden;height:46px;border-radius:12px;border:1px solid rgba(147,210,255,.55);
  background:linear-gradient(180deg,#2563eb,#1d4ed8 60%,#0ea5e9 160%);color:#fff;font-weight:700;letter-spacing:.02em;
  box-shadow:0 8px 26px rgba(37,99,235,.5),0 0 24px rgba(56,189,248,.25);transition:transform .15s,box-shadow .2s}
.st-key-login_card [data-testid="stFormSubmitButton"] button::after{content:"";position:absolute;top:0;bottom:0;width:36%;left:0;
  background:linear-gradient(100deg,transparent,rgba(255,255,255,.35),transparent);animation:mwl-sheen 3.4s ease-in-out infinite}
.st-key-login_card [data-testid="stFormSubmitButton"] button:hover{transform:translateY(-2px);box-shadow:0 12px 34px rgba(37,99,235,.65),0 0 36px rgba(56,189,248,.5)}
.st-key-login_card [data-testid="stAlert"]{border-radius:12px;background:rgba(127,29,29,.38) !important;border:1px solid rgba(248,113,113,.5)}
.st-key-login_card [data-testid="stAlert"] *{color:#ffe1e1 !important}
.st-key-login_card:focus-within{--calm:1}
@media (max-width:600px){.st-key-login_card{padding:24px 20px 18px}}
@media (prefers-reduced-motion:reduce){.st-key-login_card,.st-key-login_card::before,.mwl-logo circle,.st-key-login_card [data-testid="stFormSubmitButton"] button::after{animation:none !important}}
</style>
"""

_HEADER = """
<div class="mwl-head">
  <div class="mwl-logo"><svg viewBox="0 0 28 28" fill="none">
    <path d="M6 20 L14 8 L22 20" stroke="#dff1ff" stroke-width="1.6" stroke-linejoin="round" opacity=".85"/>
    <path d="M6 20 H22" stroke="#dff1ff" stroke-width="1.6" opacity=".85"/>
    <circle cx="6" cy="20" r="3" fill="#fff"/><circle cx="14" cy="8" r="3" fill="#fde68a"/><circle cx="22" cy="20" r="3" fill="#fff"/>
  </svg></div>
  <div><div class="mwl-brand">ModelWatch</div><div class="mwl-sub">Officials sign-in</div></div>
</div>
<div class="mwl-line">Watch your forecasting model. Retrain it at the right time.</div>
"""

_PANELS = """
<style>
.mwl-p{position:absolute;width:232px;padding:12px 14px 14px;border-radius:14px;color:#cfe3ff;font:500 11px/1.3 Inter,system-ui,sans-serif;
 background:linear-gradient(160deg,rgba(24,48,104,.55),rgba(9,18,44,.62));border:1px solid rgba(120,175,255,.3);
 box-shadow:0 18px 40px rgba(0,0,0,.45),0 0 28px rgba(56,189,248,.14),inset 0 1px 0 rgba(255,255,255,.1);
 -webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);will-change:transform}
.mwl-p h6{margin:0 0 9px;font-size:10px;letter-spacing:.16em;text-transform:uppercase;color:#7fb0ff;display:flex;justify-content:space-between;align-items:center;font-weight:700}
.mwl-p h6 i{width:7px;height:7px;border-radius:50%;background:#22d3ee;box-shadow:0 0 10px #22d3ee;animation:mwl-b 1.6s infinite}
@keyframes mwl-b{50%{opacity:.25}}
.mwl-pa{left:3.5vw;top:6vh}.mwl-pb{left:3.5vw;bottom:6vh}.mwl-pc{right:3.5vw;top:6vh}.mwl-pd{right:3.5vw;bottom:6vh}
.mwl-p svg{display:block;width:100%}
.mwl-w1{stroke-dasharray:420;stroke-dashoffset:420;animation:mwl-draw 4.5s ease-in-out infinite}
.mwl-w2{stroke-dasharray:7 6;animation:mwl-flow 1.4s linear infinite}
@keyframes mwl-draw{0%{stroke-dashoffset:420}55%,100%{stroke-dashoffset:0}}
@keyframes mwl-flow{to{stroke-dashoffset:-26}}
.mwl-needle{transform-origin:104px 78px;animation:mwl-sweep 5s ease-in-out infinite}
@keyframes mwl-sweep{0%,100%{transform:rotate(-55deg)}45%{transform:rotate(30deg)}70%{transform:rotate(-10deg)}}
.mwl-row{display:flex;align-items:center;gap:8px;margin:7px 0;font-size:10.5px;color:#9db8e6}
.mwl-row span{width:74px}
.mwl-row u{flex:1;height:7px;border-radius:5px;background:rgba(90,130,210,.2);overflow:hidden;text-decoration:none}
.mwl-row u b{display:block;height:100%;border-radius:5px;background:linear-gradient(90deg,#2563eb,#38bdf8);box-shadow:0 0 10px #38bdf8;animation:mwl-bar 4s ease-in-out infinite}
.mwl-row:nth-of-type(2) u b{animation-duration:5.2s;background:linear-gradient(90deg,#0ea5e9,#22d3ee)}
.mwl-row:nth-of-type(3) u b{animation-duration:3.3s;background:linear-gradient(90deg,#f59e0b,#fde68a)}
@keyframes mwl-bar{0%,100%{width:28%}50%{width:88%}}
.mwl-eq{display:flex;align-items:flex-end;gap:4px;height:62px}
.mwl-eq b{flex:1;height:100%;border-radius:3px 3px 0 0;background:linear-gradient(180deg,#fde68a,#f59e0b);box-shadow:0 0 8px rgba(251,191,36,.55);transform-origin:bottom;animation:mwl-eq 1.3s ease-in-out infinite}
@keyframes mwl-eq{0%,100%{transform:scaleY(.2)}50%{transform:scaleY(1)}}
.mwl-cap{margin-top:8px;color:#6f8bbd;font-size:10px}
@media (max-width:1100px),(max-height:720px){.mwl-p{display:none}}
@media (prefers-reduced-motion:reduce){.mwl-p *{animation:none !important}}
</style>
<div class="mwl-p mwl-pa" data-d="0.8" data-s="l"><h6>Forecast <i></i></h6>
 <svg viewBox="0 0 208 70"><path d="M0 18H208M0 36H208M0 54H208" stroke="rgba(120,170,255,.12)"/>
 <path class="mwl-w1" d="M0 48C20 20 40 62 62 36S104 14 124 40S170 62 208 22" fill="none" stroke="#60a5fa" stroke-width="2.2"/>
 <path class="mwl-w2" d="M0 52C20 26 42 60 64 40S106 20 126 44S172 60 208 28" fill="none" stroke="#fbbf24" stroke-width="1.6"/></svg>
 <div class="mwl-cap">Real vs predicted, next 15 minutes</div></div>
<div class="mwl-p mwl-pb" data-d="1.2" data-s="l"><h6>Drift check <i></i></h6>
 <svg viewBox="0 0 208 92"><path d="M26 78A78 78 0 0 1 182 78" fill="none" stroke="rgba(120,170,255,.2)" stroke-width="10" stroke-linecap="round"/>
 <path d="M26 78A78 78 0 0 1 104 0" fill="none" stroke="#22d3ee" stroke-width="10" stroke-linecap="round" opacity=".85"/>
 <path d="M104 0A78 78 0 0 1 150 14" fill="none" stroke="#fbbf24" stroke-width="10" stroke-linecap="round" opacity=".85"/>
 <g class="mwl-needle"><path d="M104 78L104 18" stroke="#eaf3ff" stroke-width="3" stroke-linecap="round"/></g><circle cx="104" cy="78" r="6" fill="#eaf3ff"/></svg>
 <div class="mwl-cap">Has the data changed?</div></div>
<div class="mwl-p mwl-pc" data-d="1.0" data-s="r"><h6>Retrain policy <i></i></h6>
 <div class="mwl-row"><span>Never</span><u><b></b></u></div>
 <div class="mwl-row"><span>Every 7 days</span><u><b></b></u></div>
 <div class="mwl-row"><span>Only on alert</span><u><b></b></u></div>
 <div class="mwl-cap">Three ways to keep the model fresh</div></div>
<div class="mwl-p mwl-pd" data-d="1.4" data-s="r"><h6>Live current <i></i></h6>
 <div class="mwl-eq"><b style="animation-delay:0s"></b><b style="animation-delay:.12s"></b><b style="animation-delay:.3s"></b><b style="animation-delay:.05s"></b><b style="animation-delay:.42s"></b><b style="animation-delay:.2s"></b><b style="animation-delay:.55s"></b><b style="animation-delay:.1s"></b><b style="animation-delay:.36s"></b><b style="animation-delay:.25s"></b><b style="animation-delay:.6s"></b><b style="animation-delay:.16s"></b></div>
 <div class="mwl-cap">Electricity load, every 15 minutes</div></div>
"""

_JS = r"""
(function(){
"use strict";
var W = (document.querySelector('.stApp') || !window.frameElement) ? window : window.parent;
var D = W.document;
if (W.__mwLogin && W.__mwLogin.stop) { try { W.__mwLogin.stop(); } catch (e) {} }
var reduce = !!(W.matchMedia && W.matchMedia('(prefers-reduced-motion: reduce)').matches);
var PANELS = __PANELS__;

function mk(id, z){
  var c = D.createElement('canvas'); c.id = id;
  c.style.cssText = 'position:fixed;left:0;top:0;width:100vw;height:100vh;pointer-events:none;transition:opacity .3s;z-index:' + z;
  D.body.appendChild(c); return c;
}
var cv = mk('mwl-back', -1);
var layer = D.createElement('div'); layer.id = 'mwl-panels';
layer.style.cssText = 'position:fixed;left:0;top:0;width:100vw;height:100vh;z-index:-1;pointer-events:none;overflow:hidden;transition:opacity .3s';
layer.innerHTML = PANELS; D.body.appendChild(layer);
var fv = mk('mwl-front', 50);
var ctx = cv.getContext('2d'), fx = fv.getContext('2d');
var panels = [].slice.call(layer.querySelectorAll('.mwl-p'));

var w = 0, h = 0, dpr = 1, cx = 0, cy = 0, f = 1, bg = null, CAM = 1100;
function resize(){
  dpr = Math.min(W.devicePixelRatio || 1, 2); w = W.innerWidth; h = W.innerHeight;
  [cv, fv].forEach(function(c){ c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); });
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0); fx.setTransform(dpr, 0, 0, dpr, 0, 0);
  cx = w / 2; cy = h * 0.46; f = Math.min(w * 0.78, h * 1.25);
  bg = ctx.createRadialGradient(cx, cy, 0, cx, cy, Math.max(w, h) * 0.85);
  bg.addColorStop(0, '#112655'); bg.addColorStop(0.5, '#0a1634'); bg.addColorStop(1, '#050a18');
}

// ---- glow sprites (drawn once, reused)
var COL = { b: [96,165,250], c: [56,189,248], a: [251,191,36], w: [255,255,255], g: [52,211,153] };
var SP = {};
Object.keys(COL).forEach(function(k){
  var s = D.createElement('canvas'); s.width = s.height = 64; var g = s.getContext('2d'), c = COL[k];
  var r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, 'rgba(255,255,255,1)');
  r.addColorStop(0.16, 'rgba(' + c.join(',') + ',0.85)');
  r.addColorStop(0.5, 'rgba(' + c.join(',') + ',0.22)');
  r.addColorStop(1, 'rgba(' + c.join(',') + ',0)');
  g.fillStyle = r; g.fillRect(0, 0, 64, 64); SP[k] = s;
});
function glow(g, k, x, y, r, a){ g.globalAlpha = a; g.drawImage(SP[k], x - r, y - r, r * 2, r * 2); }

// ---- 3D helpers
var yaw = 0, pitch = 0;
function rot(p){
  var cyw = Math.cos(yaw), syw = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
  var x1 = p[0] * cyw + p[2] * syw, z1 = -p[0] * syw + p[2] * cyw;
  return [x1, p[1] * cp - z1 * sp, p[1] * sp + z1 * cp];
}
function pr(p){
  var r = rot(p), d = CAM + r[2];
  if (d < 140) return null;
  var s = f / d; return [cx + r[0] * s, cy + r[1] * s, s, d];
}
function bez(a, b, c, d, u){
  var m = 1 - u, A = m * m * m, B = 3 * m * m * u, C = 3 * m * u * u, E = u * u * u;
  return [A*a[0]+B*b[0]+C*c[0]+E*d[0], A*a[1]+B*b[1]+C*c[1]+E*d[1], A*a[2]+B*b[2]+C*c[2]+E*d[2]];
}
function rnd(a, b){ return a + Math.random() * (b - a); }
function prox(x, y, rad){ var dx = x - px, dy = y - py; return Math.exp(-(dx*dx + dy*dy) / (2 * rad * rad)); }

// ---- the ML model: 4 layers of glowing nodes
var LAYERS = [5, 7, 7, 3], LX = [-540, -180, 180, 540], SPC = [80, 66, 66, 120];
var nodes = [], lay = [];
LAYERS.forEach(function(n, L){
  lay[L] = [];
  for (var i = 0; i < n; i++){
    var nd = { p: [LX[L], (i - (n - 1) / 2) * SPC[L], 80 * Math.sin(i * 1.7 + L * 1.1)], L: L, i: i, fl: 0, sc: null };
    nodes.push(nd); lay[L].push(nd);
  }
});
var edges = [];
for (var L = 0; L < 3; L++){
  lay[L].forEach(function(a){
    var m = LAYERS[L + 1], c = Math.round(a.i * (m - 1) / Math.max(LAYERS[L] - 1, 1));
    for (var k = c - 1; k <= c + 1; k++){ if (k >= 0 && k < m) edges.push({ a: a, b: lay[L + 1][k], u: Math.random(), sp: rnd(0.14, 0.3) }); }
  });
}

// ---- wires (cables) that feed the model and carry the answer out
var cables = [];
function cable(p0, p1, c1, c2, kind, seed, dim){
  cables.push({ p0: p0, p1: p1, c1: c1, c2: c2, kind: kind, seed: seed, dim: dim || 1, near: 0,
    pulses: [Math.random(), Math.random() * 0.5 + 0.5], sp: rnd(0.14, 0.24) });
}
lay[0].forEach(function(n, i){
  var S = [-1300, n.p[1] * 1.6 + (i % 2 ? 60 : -60), n.p[2] - 260 + i * 40];
  cable(S, n.p, [S[0] + 560, S[1] * 0.8, S[2] * 0.5], [n.p[0] - 320, n.p[1], n.p[2]], 'a', i);
});
lay[3].forEach(function(n, i){
  var E = [1300, n.p[1] * 1.9 + (i - 1) * 40, n.p[2] + 200 - i * 120];
  cable(n.p, E, [n.p[0] + 320, n.p[1], n.p[2]], [E[0] - 560, E[1] * 0.8, E[2] * 0.5], 'g', 10 + i);
});
cable([-1400, -330, 520], [1400, -240, 520], [-500, -560, 520], [500, -40, 520], 'c', 20, 0.55);
cable([1400, 330, 520], [-1400, 250, 520], [500, 570, 520], [-500, 40, 520], 'c', 21, 0.55);
cable([-1400, 130, 760], [1400, 90, 760], [-400, 420, 760], [400, -220, 760], 'b', 22, 0.4);

// ---- mouse + sparkles
var px = W.innerWidth / 2, py = W.innerHeight * 0.4, tpx = px, tpy = py, lx = px, ly = py;
var cmx = 0, cmy = 0, tmx = 0, tmy = 0, moved = false;
var sparks = [], ripples = [];
var KEYS = ['w', 'c', 'a', 'b', 'w'];
function spark(x, y, vx, vy, life, size, k){ if (sparks.length < 260) sparks.push({ x: x, y: y, vx: vx, vy: vy, life: life, max: life, size: size, k: k }); }
function onMove(e){
  var x = e.clientX, y = e.clientY;
  if (x === undefined && e.touches && e.touches[0]) { x = e.touches[0].clientX; y = e.touches[0].clientY; }
  if (x === undefined) return;
  tpx = x; tpy = y; tmx = (x / w - 0.5) * 2; tmy = (y / h - 0.5) * 2; moved = true;
}
function onDown(e){
  var x = e.clientX, y = e.clientY; if (x === undefined) return;
  ripples.push({ x: x, y: y, t: performance.now() });
}
W.addEventListener('pointermove', onMove, { passive: true });
W.addEventListener('pointerdown', onDown, { passive: true });
W.addEventListener('resize', resize);

// ---- one frame
var t0 = performance.now(), last = t0, raf = 0, card = null, absent = 0, alive = true;
function clamp(v, a, b){ return v < a ? a : v > b ? b : v; }
function floorSeg(x0, z0, x1, z1, fy, a0){
  var A = pr([x0, fy, z0]), B = pr([x1, fy, z1]); if (!A || !B) return;
  var mxp = (A[0] + B[0]) / 2, myp = (A[1] + B[1]) / 2, dep = (A[3] + B[3]) / 2;
  var fade = clamp(1.2 - (dep - 500) / 1700, 0, 1); if (fade <= 0.02) return;
  var a = fade * (a0 + 0.55 * prox(mxp, myp, 170));
  ctx.strokeStyle = 'rgba(88,160,255,' + a.toFixed(3) + ')'; ctx.beginPath(); ctx.moveTo(A[0], A[1]); ctx.lineTo(B[0], B[1]); ctx.stroke();
}
function trail(k, pts, a){ var n = pts.length; for (var i = 0; i < n; i++){ var q = pts[i]; if (q){ var fa = 1 - i / n; glow(ctx, k, q[0], q[1], (10 * fa + 3) * q[2] * 1.25 + 2, a * fa * fa + 0.04); } } }

var floorPulses = []; for (var q = 0; q < 7; q++) floorPulses.push({ k: (Math.random() * 15 | 0) - 7, ph: Math.random() * 1850, sp: rnd(120, 220) });

function frame(now){
  if (!alive) return;
  if (!reduce) raf = W.requestAnimationFrame(frame);
  var t = (now - t0) / 1000, dt = Math.min(0.05, (now - last) / 1000); last = now;
  px += (tpx - px) * 0.18; py += (tpy - py) * 0.18; cmx += (tmx - cmx) * 0.05; cmy += (tmy - cmy) * 0.05;
  yaw = Math.sin(t * 0.22) * 0.26 + cmx * 0.34; pitch = -0.1 + cmy * 0.16 + Math.sin(t * 0.17) * 0.035;
  if (reduce) { yaw = 0.15; pitch = -0.1; }

  ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h);

  // floor grid with current running along it
  var FY = 270, zo = (t * 55) % 125; ctx.lineWidth = 1;
  var k, j;
  for (k = -8; k <= 8; k++) for (j = 0; j < 12; j++) floorSeg(k * 125, -750 + j * 154, k * 125, -750 + (j + 1) * 154, FY, 0.09);
  for (j = 0; j <= 14; j++){ var z = -750 + j * 125 + zo; for (k = 0; k < 16; k++) floorSeg(-1000 + k * 125, z, -1000 + (k + 1) * 125, z, FY, 0.09); }
  ctx.globalCompositeOperation = 'lighter';
  floorPulses.forEach(function(p){
    var zz = 1100 - ((p.ph + t * p.sp) % 1850), pts = [];
    for (var i = 0; i < 9; i++) pts.push(pr([p.k * 125, FY, zz + i * 17]));
    trail('c', pts, 0.85);
  });

  // wires
  cables.forEach(function(c){
    var pts = [], near = 0, i, u, P, Q;
    for (i = 0; i <= 44; i++){
      u = i / 44; P = bez(c.p0, c.c1, c.c2, c.p1, u);
      P[1] += 9 * Math.sin(u * 9 + t * 1.5 + c.seed) * Math.sin(u * Math.PI);
      Q = pr(P); pts.push(Q); if (Q && i % 4 === 0) near = Math.max(near, prox(Q[0], Q[1], 170));
    }
    c.near += (near - c.near) * 0.15;
    var s0 = null; for (i = 0; i < pts.length; i++) if (pts[i]) { s0 = pts[i][2]; break; }
    function path(){ ctx.beginPath(); var st = false; for (var n = 0; n < pts.length; n++){ var Z = pts[n]; if (!Z) { st = false; continue; } if (!st) { ctx.moveTo(Z[0], Z[1]); st = true; } else ctx.lineTo(Z[0], Z[1]); } }
    ctx.globalCompositeOperation = 'source-over'; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    var sc = (s0 || 1) * 1.1;
    ctx.globalAlpha = c.dim; ctx.strokeStyle = 'rgba(14,30,70,.9)'; ctx.lineWidth = 7 * sc; path(); ctx.stroke();
    ctx.strokeStyle = 'rgba(70,120,210,' + (0.4 + 0.5 * c.near).toFixed(2) + ')'; ctx.lineWidth = 2.6 * sc; path(); ctx.stroke();
    ctx.strokeStyle = 'rgba(190,225,255,' + (0.12 + 0.35 * c.near).toFixed(2) + ')'; ctx.lineWidth = 0.9 * sc; path(); ctx.stroke();
    ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = 1;
    var key = c.kind === 'a' ? 'a' : c.kind === 'g' ? 'g' : c.kind;
    c.pulses = c.pulses.map(function(pu){
      pu += dt * c.sp; if (pu > 1) pu -= 1;
      var tr = [];
      for (var m = 0; m < 9; m++){
        var uu = pu - m * 0.007; if (uu < 0) { tr.push(null); continue; }
        var PP = bez(c.p0, c.c1, c.c2, c.p1, uu); PP[1] += 9 * Math.sin(uu * 9 + t * 1.5 + c.seed) * Math.sin(uu * Math.PI);
        tr.push(pr(PP));
      }
      trail(key, tr, 0.95 * c.dim); return pu;
    });
  });

  // connections inside the model, with current pulses
  edges.forEach(function(e){
    var A = pr(e.a.p), B = pr(e.b.p); if (!A || !B) return;
    var mxp = (A[0] + B[0]) / 2, myp = (A[1] + B[1]) / 2, pm = prox(mxp, myp, 150);
    ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    ctx.strokeStyle = 'rgba(96,165,250,' + (0.1 + 0.55 * pm).toFixed(3) + ')'; ctx.lineWidth = 1.1 * (A[2] + B[2]) / 2 * 1.1;
    ctx.beginPath(); ctx.moveTo(A[0], A[1]); ctx.lineTo(B[0], B[1]); ctx.stroke();
    ctx.globalCompositeOperation = 'lighter';
    var nu = e.u + dt * e.sp; if (nu > 1) { nu -= 1; e.b.fl = 1; } e.u = nu;
    var tr = []; for (var m = 0; m < 8; m++){ var uu = Math.max(0, nu - m * 0.016); tr.push([A[0] + (B[0] - A[0]) * uu, A[1] + (B[1] - A[1]) * uu, A[2] + (B[2] - A[2]) * uu]); }
    trail(e.a.L === 2 ? 'a' : 'c', tr, 0.9);
  });

  // nodes (sorted far to near)
  nodes.forEach(function(n){ n.sc = pr(n.p); });
  nodes.slice().sort(function(a, b){ return (b.sc ? b.sc[3] : 0) - (a.sc ? a.sc[3] : 0); }).forEach(function(n){
    var S = n.sc; if (!S) return; var pm = prox(S[0], S[1], 150); n.fl = Math.max(0, n.fl - dt * 1.6);
    var r = 8 * S[2] * 1.15 + pm * 3, key = n.L === 0 ? 'b' : n.L === 3 ? 'a' : 'c';
    ctx.globalCompositeOperation = 'lighter'; glow(ctx, key, S[0], S[1], r * 4.4, clamp(0.34 + 0.5 * pm + 0.6 * n.fl, 0, 1));
    ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    ctx.fillStyle = '#0a1738'; ctx.strokeStyle = n.L === 3 ? '#fbbf24' : n.L === 0 ? '#7cc0ff' : '#38bdf8'; ctx.lineWidth = 1.7;
    ctx.beginPath(); ctx.arc(S[0], S[1], r, 0, 6.2832); ctx.fill(); ctx.stroke();
    ctx.fillStyle = 'rgba(220,240,255,' + (0.45 + 0.4 * pm + 0.6 * n.fl).toFixed(2) + ')'; ctx.beginPath(); ctx.arc(S[0], S[1], r * 0.45, 0, 6.2832); ctx.fill();
  });

  // light from the cursor on the scene
  ctx.globalCompositeOperation = 'lighter'; glow(ctx, 'c', px, py, 200, 0.2); glow(ctx, 'b', px, py, 95, 0.22);
  ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';

  // ambient sparkles from the model
  if (!reduce && Math.random() < 0.03){ var nn = nodes[(Math.random() * nodes.length) | 0]; if (nn.sc) spark(nn.sc[0] + rnd(-6, 6), nn.sc[1] + rnd(-6, 6), rnd(-14, 14), rnd(-26, -6), rnd(0.8, 1.6), rnd(2, 5), nn.L === 3 ? 'a' : 'c'); }

  // front layer: sparkles, ripples, small cursor glow
  fx.clearRect(0, 0, w, h); fx.globalCompositeOperation = 'lighter';
  for (var i = sparks.length - 1; i >= 0; i--){
    var s = sparks[i]; s.life -= dt; if (s.life <= 0) { sparks.splice(i, 1); continue; }
    s.x += s.vx * dt; s.y += s.vy * dt; s.vx *= 0.97; s.vy = s.vy * 0.97 + 14 * dt;
    var al = clamp(s.life / s.max, 0, 1), sz = s.size * (0.5 + 0.5 * al);
    glow(fx, s.k, s.x, s.y, sz * 2.2, al * 0.9);
    fx.globalAlpha = al; fx.strokeStyle = 'rgba(255,255,255,.9)'; fx.lineWidth = 1;
    fx.beginPath(); fx.moveTo(s.x - sz * 1.5, s.y); fx.lineTo(s.x + sz * 1.5, s.y); fx.moveTo(s.x, s.y - sz * 1.5); fx.lineTo(s.x, s.y + sz * 1.5); fx.stroke();
  }
  for (i = ripples.length - 1; i >= 0; i--){
    var ag = Math.max(0, (now - ripples[i].t) / 900); if (ag >= 1) { ripples.splice(i, 1); continue; }
    fx.globalAlpha = (1 - ag) * 0.8; fx.strokeStyle = '#7cc8ff'; fx.lineWidth = 2;
    fx.beginPath(); fx.arc(ripples[i].x, ripples[i].y, ag * 190, 0, 6.2832); fx.stroke();
  }
  if (moved){ glow(fx, 'c', px, py, 62, 0.16); }
  fx.globalAlpha = 1;

  // 3D floating dashboard panels
  panels.forEach(function(el, i){
    var d = parseFloat(el.getAttribute('data-d')), side = el.getAttribute('data-s') === 'l' ? 1 : -1;
    el.style.transform = 'perspective(900px) translate3d(' + (-cmx * d * 26).toFixed(1) + 'px,' + (-cmy * d * 16 + Math.sin(t * 0.9 + i * 1.7) * 6).toFixed(1) + 'px,0) rotateY(' + (side * 16 - cmx * 9).toFixed(1) + 'deg) rotateX(' + (-cmy * 7).toFixed(1) + 'deg)';
  });

  // tilt + shine on the login card
  if (card){
    var calm = card.matches(':focus-within') ? 0.3 : 1, r = card.getBoundingClientRect();
    card.style.setProperty('--ry', (cmx * 5 * calm).toFixed(2) + 'deg');
    card.style.setProperty('--rx', (-cmy * 4 * calm).toFixed(2) + 'deg');
    card.style.setProperty('--gx', clamp((px - r.left) / Math.max(r.width, 1) * 100, -20, 120).toFixed(1) + '%');
    card.style.setProperty('--gy', clamp((py - r.top) / Math.max(r.height, 1) * 100, -20, 120).toFixed(1) + '%');
  }
}

function stop(){
  alive = false; try { W.cancelAnimationFrame(raf); } catch (e) {}
  clearInterval(poll);
  pwEv.forEach(function(n){ D.removeEventListener(n, blockPw, true); }); D.removeEventListener('keydown', blockKeys, true);
  W.removeEventListener('pointermove', onMove); W.removeEventListener('pointerdown', onDown); W.removeEventListener('resize', resize);
  [cv, fv, layer].forEach(function(n){ if (n && n.parentNode) n.parentNode.removeChild(n); });
  if (W.__mwLogin && W.__mwLogin.stop === stop) delete W.__mwLogin;
}
// the password box is a plain text box that shows dots (CSS), so the browser's password manager
// (suggest / save / fill) never sees a "password" field. Only very old browsers get a normal one.
var textSec = false; try { textSec = !!(W.CSS && W.CSS.supports && (W.CSS.supports('-webkit-text-security', 'disc') || W.CSS.supports('text-security', 'disc'))); } catch (e) {}
function hidePw(c){
  var inputs = c.querySelectorAll('input');
  for (var i = 0; i < inputs.length; i++){
    var el = inputs[i];
    el.setAttribute('autocomplete', 'off'); el.setAttribute('data-lpignore', 'true'); el.setAttribute('data-1p-ignore', 'true'); el.setAttribute('data-form-type', 'other');
    if ((el.getAttribute('aria-label') || '') === 'Password'){
      el.setAttribute('data-mwl-pw', '1');
      if (!textSec && el.type !== 'password'){ el.type = 'password'; }   // old browsers: normal password box
    }
  }
}
// when the login card disappears (you signed in), hide and then remove the scene
var poll = setInterval(function(){
  card = D.querySelector('.st-key-login_card');
  if (card) hidePw(card);
  if (card){ if (absent){ absent = 0; [cv, fv, layer].forEach(function(n){ n.style.opacity = 1; }); } return; }
  absent += 150;
  if (absent >= 150) [cv, fv, layer].forEach(function(n){ n.style.opacity = 0; });
  if (absent >= 900) stop();
}, 150);
// password box: typing only (no paste, copy, cut, drop or right-click menu)
function isPw(t){ return !!t && t.tagName === 'INPUT' && (t.type === 'password' || t.hasAttribute('data-mwl-pw') || t.getAttribute('aria-label') === 'Password'); }
function blockPw(e){ if (isPw(e.target)){ e.preventDefault(); e.stopPropagation(); } }
var pwEv = ['paste', 'copy', 'cut', 'drop', 'contextmenu', 'dragstart'];
pwEv.forEach(function(n){ D.addEventListener(n, blockPw, true); });
function blockKeys(e){ var t = e.target; if (isPw(t) && (e.ctrlKey || e.metaKey) && 'vcxVCX'.indexOf(e.key) >= 0 && e.key.length === 1){ e.preventDefault(); e.stopPropagation(); } }
D.addEventListener('keydown', blockKeys, true);
W.__mwLogin = { stop: stop };
resize(); card = D.querySelector('.st-key-login_card');
if (reduce){ frame(performance.now()); W.addEventListener('resize', function(){ frame(performance.now()); }); }
else raf = W.requestAnimationFrame(frame);
})();
"""


def _run_scene():
    """Start the animated scene. Works on new and older Streamlit versions."""
    # "<" is written as \u003c inside the script, because Streamlit's safety filter
    # throws away any script that contains "<tag" text.
    script = "<script>" + _JS.replace("__PANELS__", json.dumps(_PANELS).replace("<", "\\u003c")) + "</script>"
    with st.container(key="login_fx"):
        try:
            st.html(script, unsafe_allow_javascript=True)
        except TypeError:
            components.html(script, height=0)


def animated_login(check_login):
    """Draw the login screen. Same rules as before: the password is checked by
    check_login(), and nothing opens until it says yes."""
    try:
        cfg = st.secrets["official_login"]
    except Exception:
        cfg = {}
    st.markdown(_CSS, unsafe_allow_html=True)
    _run_scene()
    with st.container(key="login_card"):
        st.markdown(_HEADER, unsafe_allow_html=True)
        if not cfg:
            st.warning("No login is set up yet. In the terminal run: python src/setup_official_login.py")
        try:
            form = st.form("official_login_form", border=False)
        except TypeError:
            form = st.form("official_login_form")
        with form:
            login_id = st.text_input("Login ID", placeholder="Your ID")
            password = st.text_input("Password", placeholder="Your password")
            try:
                submitted = st.form_submit_button("Sign in securely", type="primary", width="stretch")
            except TypeError:
                submitted = st.form_submit_button("Sign in securely", type="primary", use_container_width=True)
        if submitted:
            if check_login(login_id, password, cfg):
                st.session_state["official_authenticated"] = True
                st.rerun()
            st.error("That ID or password did not match. Please try again.")
        st.markdown('<div class="mwl-foot">Private sign-in for ModelWatch officials</div>', unsafe_allow_html=True)
    st.stop()
