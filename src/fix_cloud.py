"""fix_cloud.py - makes the dashboard effects (clouds, wires, lightning, sound) work on Streamlit Cloud.

    python src/fix_cloud.py          # apply
    python src/fix_cloud.py --undo   # go back

Why: on Streamlit Cloud the app lives inside another page. The effects code was drawing on that outer
page, so you could not see it. Now it draws on the app page itself. Nothing else changes.
Your file is saved first as src/dashboard.py.before_cloud_fix.
"""
import ast
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DASH, BACKUP = HERE / "dashboard.py", HERE / "dashboard.py.before_cloud_fix"
HOST = "(document.querySelector('.stApp') || !window.frameElement) ? window : window.parent"
EDITS = [
    ("  const P=window.parent, D=P.document;", "  const P=" + HOST + ", D=P.document;"),
    ("  const P = window.parent, D = P.document;", "  const P = " + HOST + ", D = P.document;"),
]


def stop(msg):
    print("\nSTOPPED, nothing was changed.\n" + msg)
    sys.exit(1)


if "--undo" in sys.argv:
    if not BACKUP.exists():
        stop("There is no backup.")
    shutil.copy2(BACKUP, DASH)
    print("Done. dashboard.py is back to how it was.")
    sys.exit(0)
if not DASH.exists():
    stop("Cannot find " + str(DASH))
text = new = DASH.read_text()
done = []
for old, rep in EDITS:
    if rep in new:
        continue
    if new.count(old) != 1:
        stop("Could not find one expected line:\n" + old)
    new = new.replace(old, rep)
    done.append(old.strip()[:30])
if not done:
    print("Already done. Nothing to do.")
    sys.exit(0)
try:
    ast.parse(new)
except SyntaxError as e:
    stop("The new file would have a mistake (line %s). Your file is safe." % e.lineno)
if not BACKUP.exists():
    shutil.copy2(DASH, BACKUP)
DASH.write_text(new)
print("Done. Fixed %d place(s). Old file saved as src/%s" % (len(done), BACKUP.name))
