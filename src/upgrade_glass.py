"""upgrade_glass.py (version 2) - glass blocks, wires only at the top and bottom, one medium cloud.

    python src/upgrade_glass.py          # apply  (run fix_effects.py and upgrade_look.py first)
    python src/upgrade_glass.py --undo   # go back to before the glass change

Safe to run again: it also repairs the first glass version.
What it does in src/dashboard.py:
  1. Wires only at the TOP and BOTTOM of the screen (none through the middle).
  2. One medium cloud.
  3. Glowing, glass-looking blocks (cards). The SIDEBAR stays exactly as it was: plain, not glassy.
     Glass buttons/dropdowns/tables apply to the main area only.
It saves your file first as src/dashboard.py.before_glass.
"""
import ast
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DASH, BACKUP = HERE / "dashboard.py", HERE / "dashboard.py.before_glass"

START = "/* ---------- glass look"
END = "</style>\n\"\"\"\nst.markdown(CSS, unsafe_allow_html=True)"
GLASS_CSS = """/* ---------- glass look v2 (blocks only; sidebar stays plain) ---------- */
div[class*="st-key-card"] {
  background:
    linear-gradient(135deg, rgba(255,255,255,.15) 0%, rgba(255,255,255,.045) 26%, rgba(255,255,255,0) 52%),
    linear-gradient(165deg, rgba(70,100,170,.28), rgba(16,24,46,.50));
  border: 1px solid rgba(160,200,255,.38);
  box-shadow: 0 10px 34px rgba(0,0,0,.35), 0 0 24px rgba(96,165,250,.20),
              inset 0 1px 0 rgba(255,255,255,.40), inset 0 -1px 0 rgba(255,255,255,.07), inset 0 0 30px rgba(120,170,255,.08);
}
[data-testid="stMain"] .stButton > button, [data-testid="stMain"] .stDownloadButton > button {
  background: linear-gradient(180deg, rgba(255,255,255,.16), rgba(255,255,255,.04));
  border: 1px solid rgba(170,210,255,.40); border-radius: 12px; color: #E6EBF5;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.35), 0 6px 18px rgba(0,0,0,.25);
}
[data-testid="stMain"] .stButton > button:hover, [data-testid="stMain"] .stDownloadButton > button:hover {
  border-color: rgba(190,225,255,.75); box-shadow: inset 0 1px 0 rgba(255,255,255,.5), 0 0 22px rgba(96,165,250,.45);
}
[data-testid="stMain"] [data-baseweb="select"] > div, [data-testid="stMain"] [data-testid="stTextInputRootElement"] {
  background: linear-gradient(180deg, rgba(255,255,255,.10), rgba(255,255,255,.03)) !important;
  border: 1px solid rgba(170,210,255,.35) !important; border-radius: 12px !important;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.22);
}
[data-testid="stMain"] [data-testid="stDataFrame"], [data-testid="stMain"] [data-testid="stTable"] {
  border: 1px solid rgba(170,210,255,.32); border-radius: 12px; overflow: hidden;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.18), 0 0 18px rgba(96,165,250,.12);
}
[data-testid="stMain"] [data-testid="stAlert"] {
  background: linear-gradient(135deg, rgba(255,255,255,.10), rgba(255,255,255,.03));
  border: 1px solid rgba(170,210,255,.30); border-radius: 12px; box-shadow: inset 0 1px 0 rgba(255,255,255,.22);
}
.pill.ok, .pill.warn { background: linear-gradient(180deg, rgba(255,255,255,.14), rgba(255,255,255,.03)); box-shadow: inset 0 1px 0 rgba(255,255,255,.3); }
"""

ORIG3 = ("    wires = [{y0: H * 0.115, y1: H * 0.155, sag: H * 0.05}, {y0: H * 0.20, y1: H * 0.175, sag: H * 0.035},\n"
         "             {y0: H * 0.935, y1: H * 0.905, sag: H * 0.045}];")
EIGHT = ("    wires = [{y0: H * 0.07, y1: H * 0.11, sag: H * 0.05}, {y0: H * 0.16, y1: H * 0.13, sag: H * 0.04},\n"
         "             {y0: H * 0.26, y1: H * 0.30, sag: H * 0.05}, {y0: H * 0.40, y1: H * 0.36, sag: H * 0.045},\n"
         "             {y0: H * 0.54, y1: H * 0.58, sag: H * 0.05}, {y0: H * 0.68, y1: H * 0.64, sag: H * 0.04},\n"
         "             {y0: H * 0.80, y1: H * 0.84, sag: H * 0.05}, {y0: H * 0.935, y1: H * 0.905, sag: H * 0.045}];")
TOPBOTTOM = ("    wires = [{y0: H * 0.07, y1: H * 0.11, sag: H * 0.05}, {y0: H * 0.16, y1: H * 0.13, sag: H * 0.04},\n"
             "             {y0: H * 0.87, y1: H * 0.90, sag: H * 0.04}, {y0: H * 0.935, y1: H * 0.905, sag: H * 0.045}];")

SIMPLE = [  # (name, old text, new text, marker)  - each old may be a list of accepted old versions
    ("one cloud", ["const count = Math.max(7, Math.round(W / 190));"], "const count = 1;                                       // one medium cloud", "const count = 1;"),
    ("cloud height", ["y: far ? rnd(-20, H * 0.30) : rnd(H * 0.05, H * 0.55),"], "y: far ? rnd(H * 0.07, H * 0.2) : rnd(H * 0.05, H * 0.55),", "rnd(H * 0.07, H * 0.2)"),
    ("cloud speed", ["v: far ? rnd(11, 17) : rnd(20, 32), a: far ? 0.7 : 0.95});"], "v: far ? rnd(22, 28) : rnd(20, 32), a: far ? 0.95 : 0.95});", "rnd(22, 28)"),
    ("wires: top and bottom only", [ORIG3, EIGHT], TOPBOTTOM, "{y0: H * 0.87, y1: H * 0.90"),
    ("wire pulses", ["    wires.forEach(w => { w.pulses = [{t: Math.random(), v: rnd(0.05, 0.10)}, {t: Math.random(), v: rnd(0.04, 0.09)}]; });"],
     "    wires.forEach(w => { w.pulses = [{t: Math.random(), v: rnd(0.07, 0.14)}, {t: Math.random(), v: rnd(0.06, 0.12)}, {t: Math.random(), v: rnd(0.05, 0.10)}]; });", "rnd(0.07, 0.14)"),
    ("wire strokes", ["bg.strokeStyle = strand ? 'rgba(130,165,220,0.09)' : 'rgba(130,165,220,0.18)'; bg.lineWidth = strand ? 0.8 : 1.2; bg.stroke();",
                      "bg.strokeStyle = strand ? 'rgba(140,180,240,0.16)' : 'rgba(140,180,240,0.36)'; bg.lineWidth = strand ? 1.0 : 1.6; bg.stroke();"],
     "bg.strokeStyle = strand ? 'rgba(140,180,240,0.12)' : 'rgba(140,180,240,0.28)'; bg.lineWidth = strand ? 0.9 : 1.4; bg.stroke();", "rgba(140,180,240,0.28)"),
]


def stop(msg):
    print("\nSTOPPED, nothing was changed.\n" + msg)
    sys.exit(1)


if "--undo" in sys.argv:
    if not BACKUP.exists():
        stop("There is no backup (" + BACKUP.name + ").")
    shutil.copy2(BACKUP, DASH)
    print("Done. dashboard.py is back to how it was before the glass change.")
    sys.exit(0)

if not DASH.exists():
    stop("Cannot find " + str(DASH))
text = new = DASH.read_text()
if "let ac = null;" not in text:
    stop("Please run this first:  python src/fix_effects.py")
if "rnd(20, 32)" not in text and "rnd(22, 28)" not in text:
    stop("Please run this first:  python src/upgrade_look.py")
todo = []
for name, olds, rep, marker in SIMPLE:
    if marker in new:
        continue
    hit = [o for o in olds if new.count(o) == 1]
    if not hit:
        stop("Could not find one expected line for '%s'.\nThis file is different from what I expected." % name)
    new = new.replace(hit[0], rep)
    todo.append(name)
if "glass look v2" not in new:
    a = new.find(START)
    if a >= 0:                                   # replace the first glass version
        b = new.index(END, a)
        new = new[:a] + GLASS_CSS + new[b:]
    elif new.count(END) == 1:                    # add it
        new = new.replace(END, GLASS_CSS + END)
    else:
        stop("Could not find the place for the glass style.")
    todo.append("glass blocks (sidebar plain)")
if not todo:
    print("Already done. Nothing to do.")
    sys.exit(0)
try:
    ast.parse(new)
except SyntaxError as e:
    stop("The new file would have a mistake (line %s). Your file is safe." % e.lineno)
if not BACKUP.exists():
    shutil.copy2(DASH, BACKUP)
DASH.write_text(new)
print("Done. Changed: " + ", ".join(todo))
print("Your old file is saved as src/" + BACKUP.name)
print("Restart: streamlit run src/dashboard.py   (then press Cmd+Shift+R in the browser)")
