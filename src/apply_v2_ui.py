"""apply_v2_ui.py - adds the "SRS v2" page to the dashboard (inside the login).

    python src/apply_v2_ui.py          # apply
    python src/apply_v2_ui.py --undo   # go back

Your old file is saved first as src/dashboard.py.before_v2_ui. Nothing else in the dashboard changes.
"""
import ast
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DASH, BACKUP = HERE / "dashboard.py", HERE / "dashboard.py.before_v2_ui"
OLD_PAGES = 'PAGES = ["Overview", "Results", "Forecast", "Monitoring", "3D view", "Retraining", "Settings"]'
NEW_PAGES = 'PAGES = ["Overview", "Results", "Forecast", "Monitoring", "3D view", "Retraining", "Settings", "SRS v2"]'
ANCHOR = "else:\n    st.markdown('<div class=\"ptitle\">Settings</div>"
BRANCH = ('elif page == "SRS v2":\n    from v2_ui import render as _v2_render\n'
          '    _v2_render(card=card, label=label, note=note, style=style, show=show)\n\n')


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
text = DASH.read_text()
if 'page == "SRS v2"' in text:
    print("Already done. Nothing to do.")
    sys.exit(0)
if text.count(OLD_PAGES) != 1 or text.count(ANCHOR) != 1:
    stop("This dashboard.py is different from what I expected (page list or Settings page not found).")
new = text.replace(OLD_PAGES, NEW_PAGES).replace(ANCHOR, BRANCH + ANCHOR)
try:
    ast.parse(new)
except SyntaxError as e:
    stop("The new file would have a mistake (line %s). Your file is safe." % e.lineno)
shutil.copy2(DASH, BACKUP)
DASH.write_text(new)
print('Done. The page "SRS v2" is now in the menu. Old file saved as src/' + BACKUP.name)
