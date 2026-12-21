"""fix_effects.py - repairs the storm background and makes scrolling smooth. Safe to run twice.

    python src/fix_effects.py          # apply
    python src/fix_effects.py --undo   # go back to before ANY fix from this file

What it fixes in src/dashboard.py:
  1. Clouds, wires and sparkles were hidden behind the page's own background. Now visible again.
  2. The storm used a variable "ac" that no longer exists. It crashed on the first lightning
     strike and the storm stopped. Now the thunder rumble (engine-like sound) works again after
     your first click, and the lightning keeps coming.
  3. Parts of the page could look blank while scrolling. The cause was heavy drawing:
     a blur on every glass card and a big glowing shadow animating on the red alert cards.
     The cards now use a light glass colour and a steady red glow (the ALERT badge still blinks).
It saves your file first as src/dashboard.py.before_fx_fix.
"""
import ast
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DASH, BACKUP = HERE / "dashboard.py", HERE / "dashboard.py.before_fx_fix"

# (name, old text, new text, marker that only exists after the edit, or None)
EDITS = [
    ("storm variable", "  let boltAudio = null;\n",
     "  let boltAudio = null;\n  let ac = null;                                         // audio engine for the thunder rumble (made on first click)\n",
     "let ac = null;"),
    ("lighter cards (blur)", "border-radius: 14px; padding: 18px 20px; backdrop-filter: blur(14px);",
     "border-radius: 14px; padding: 18px 20px;", None),
    ("lighter cards (colour)", "  background: rgba(255,255,255,.045); border: 1px solid rgba(255,255,255,.09);",
     "  background: rgba(24,32,54,.62); border: 1px solid rgba(255,255,255,.09);", "rgba(24,32,54,.62)"),
    ("background canvas density", "S = Math.min(P.devicePixelRatio || 1, 1.5); W = P.innerWidth;",
     "S = 1; W = P.innerWidth;", "S = 1; W = P.innerWidth;"),
    ("show clouds and wires", 'header[data-testid="stHeader"] { background: transparent; }',
     'header[data-testid="stHeader"] { background: transparent; }\nbody { background: transparent !important; }',
     "body { background: transparent !important; }"),
    ("steady alert glow",
     "div[class*=\"st-key-card\"].mw-danger { border-color: rgba(248,113,113,.7); animation: mwrise .55s ease backwards, mwdanger 1.2s ease-in-out infinite; }",
     "div[class*=\"st-key-card\"].mw-danger { border-color: rgba(248,113,113,.7); animation: mwrise .55s ease backwards; box-shadow: 0 8px 30px rgba(0,0,0,.25), 0 0 28px 2px rgba(248,113,113,.38); }",
     "0 0 28px 2px rgba(248,113,113,.38)"),
    ("turn on audio at first click",
     "D.addEventListener('pointerdown', function (e) { shock(e.clientX, e.clientY, e.target); }, true);",
     "D.addEventListener('pointerdown', function (e) {\n    try { if (!ac) ac = new (P.AudioContext || P.webkitAudioContext)(); if (ac.state === 'suspended') ac.resume(); } catch (err) {}\n    shock(e.clientX, e.clientY, e.target);\n  }, true);",
     "if (!ac) ac = new"),
    ("rumble on click", "    zap();\n  }\n  function spark()",
     "    zap();\n    thunder(0.25);\n  }\n  function spark()", "thunder(0.25);"),
]


def stop(msg):
    print("\nSTOPPED, nothing was changed.\n" + msg)
    sys.exit(1)


if "--undo" in sys.argv:
    if not BACKUP.exists():
        stop("There is no backup (" + BACKUP.name + ").")
    shutil.copy2(BACKUP, DASH)
    print("Done. dashboard.py is back to how it was before these fixes.")
    sys.exit(0)

if not DASH.exists():
    stop("Cannot find " + str(DASH))
text = new = DASH.read_text()
done, todo = [], []
for name, old, rep, marker in EDITS:
    applied = (marker in new) if marker else (old not in new and rep in new)
    if applied:
        done.append(name)
        continue
    if new.count(old) != 1:
        stop("Could not find one expected line for '%s' (found %d times).\nThis file is different from what I expected." % (name, new.count(old)))
    new = new.replace(old, rep)
    todo.append(name)
if not todo:
    print("Already fixed. Nothing to do.")
    sys.exit(0)
try:
    ast.parse(new)
except SyntaxError as e:
    stop("The new file would have a mistake (line %s). Your file is safe." % e.lineno)
if not BACKUP.exists():
    shutil.copy2(DASH, BACKUP)
DASH.write_text(new)
print("Done. Fixed: " + ", ".join(todo))
print("Your old file is saved as src/" + BACKUP.name)
print("Restart: streamlit run src/dashboard.py   (then press Cmd+Shift+R in the browser)")
