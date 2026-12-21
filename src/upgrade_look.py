"""upgrade_look.py - stronger 3D tilt, steady (non-blinking) alerts, clouds you can see.

    python src/upgrade_look.py          # apply  (run src/fix_effects.py first)
    python src/upgrade_look.py --undo   # go back to before this change

What it changes in src/dashboard.py:
  1. Cards tilt more in 3D when you move the mouse over them, lift higher, and their shadow
     slides the opposite way (charts tilt only a little so hovering them stays exact).
  2. Alerts no longer blink: the ALERT badge and the red text stay steady (still red + glowing).
  3. Clouds are brighter, bigger in number, faster, spread lower on the screen, and the cards
     are a little more see-through so you can watch the clouds pass behind them.
It saves your file first as src/dashboard.py.before_look.
"""
import ast
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DASH, BACKUP = HERE / "dashboard.py", HERE / "dashboard.py.before_look"

EDITS = [
    ("tilt strength",
     "const k = (r.width > 900 ? 0.5 : 1) * (chart ? 0.2 : 1) * ((gl || e.buttons) ? 0 : 1);",
     "const k = (r.width > 900 ? 0.75 : 1.7) * (chart ? 0.4 : 1) * ((gl || e.buttons) ? 0 : 1);", "(r.width > 900 ? 0.75 : 1.7)"),
    ("tilt angles", "' rotateX(' + (-ny * 6 * k) + 'deg) rotateY(' + (nx * 7 * k) + 'deg)';",
     "' rotateX(' + (-ny * 12 * k) + 'deg) rotateY(' + (nx * 14 * k) + 'deg)';", "(-ny * 12 * k)"),
    ("lift", "'perspective(1000px) translateY(-5px)' + (chart ? '' : ' translateZ(14px)') +",
     "'perspective(900px) translateY(-8px)' + (chart ? '' : ' translateZ(36px)') +", "translateZ(36px)"),
    ("moving shadow", "c.style.setProperty('--my', ((ny + 0.5) * 100) + '%');",
     "c.style.setProperty('--my', ((ny + 0.5) * 100) + '%'); c.style.setProperty('--shx', (-nx * 40).toFixed(1) + 'px');", "'--shx'"),
    ("shadow depth", "box-shadow: 0 22px 46px rgba(0,0,0,.45), 0 0 34px rgba(96,165,250,.32)",
     "box-shadow: var(--shx, 0px) 28px 50px rgba(0,0,0,.5), 0 0 34px rgba(96,165,250,.32)", "var(--shx, 0px) 28px 50px"),
    ("steady ALERT badge", ".pill.bad { animation: mwblink 1s ease-in-out infinite; }",
     ".pill.bad { animation: none; box-shadow: 0 0 14px 2px rgba(248,113,113,.55); }", "box-shadow: 0 0 14px 2px rgba(248,113,113,.55); }"),
    ("steady red text", "text-shadow: 0 0 16px rgba(248,113,113,.7); animation: mwtext 1s ease-in-out infinite; }",
     "text-shadow: 0 0 16px rgba(248,113,113,.7); }", None),
    ("brighter clouds", "g.addColorStop(0, 'rgba(52,68,104,0.60)'); g.addColorStop(0.55, 'rgba(34,47,78,0.30)'); g.addColorStop(1, 'rgba(24,34,60,0)');",
     "g.addColorStop(0, 'rgba(96,128,186,0.78)'); g.addColorStop(0.55, 'rgba(66,92,144,0.42)'); g.addColorStop(1, 'rgba(40,58,100,0)');", "rgba(96,128,186,0.78)"),
    ("cloud rim light", "rim.addColorStop(0, 'rgba(130,175,255,0.22)');", "rim.addColorStop(0, 'rgba(150,195,255,0.40)');", "rgba(150,195,255,0.40)"),
    ("more clouds", "const count = Math.max(5, Math.round(W / 260));", "const count = Math.max(7, Math.round(W / 190));", "Math.max(7, Math.round(W / 190))"),
    ("cloud height", "y: far ? rnd(-20, H * 0.12) : rnd(H * 0.03, H * 0.22),", "y: far ? rnd(-20, H * 0.30) : rnd(H * 0.05, H * 0.55),", "rnd(H * 0.05, H * 0.55)"),
    ("cloud speed", "v: far ? rnd(5, 9) : rnd(10, 17), a: far ? 0.55 : 0.85});", "v: far ? rnd(11, 17) : rnd(20, 32), a: far ? 0.7 : 0.95});", "rnd(20, 32)"),
    ("see-through cards", "background: rgba(24,32,54,.62);", "background: rgba(24,32,54,.5);", "rgba(24,32,54,.5)"),
]


def stop(msg):
    print("\nSTOPPED, nothing was changed.\n" + msg)
    sys.exit(1)


if "--undo" in sys.argv:
    if not BACKUP.exists():
        stop("There is no backup (" + BACKUP.name + ").")
    shutil.copy2(BACKUP, DASH)
    print("Done. dashboard.py is back to how it was before this change.")
    sys.exit(0)

if not DASH.exists():
    stop("Cannot find " + str(DASH))
text = new = DASH.read_text()
if "let ac = null;" not in text:
    stop("Please run this first:  python src/fix_effects.py")
todo = []
for name, old, rep, marker in EDITS:
    applied = (marker in new) if marker else (old not in new and rep in new)
    if applied:
        continue
    if new.count(old) != 1:
        stop("Could not find one expected line for '%s' (found %d times).\nThis file is different from what I expected." % (name, new.count(old)))
    new = new.replace(old, rep)
    todo.append(name)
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
