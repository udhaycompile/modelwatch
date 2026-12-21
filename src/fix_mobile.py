"""fix_mobile.py - makes the dashboard fit phones and small screens.

    python src/fix_mobile.py          # apply
    python src/fix_mobile.py --undo   # go back

What it does in src/dashboard.py:
  1. The side menu starts closed on a phone (it stays open on a computer).
  2. Smaller side space, blocks stack in one column, and charts and tables never push the page sideways.
Computer screens look exactly the same. Your file is saved first as src/dashboard.py.before_mobile.
"""
import ast
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DASH, BACKUP = HERE / "dashboard.py", HERE / "dashboard.py.before_mobile"
END = "</style>\n\"\"\"\nst.markdown(CSS, unsafe_allow_html=True)"
MARK = "/* ---------- mobile layout ---------- */"
MOBILE_CSS = MARK + """
@media (max-width: 768px) {
  .block-container { padding: 3.4rem .85rem 2.5rem !important; max-width: 100% !important; }
  [data-testid="stMain"] { overflow-x: hidden; }
  [data-testid="stMain"] h1 { font-size: 1.7rem !important; line-height: 1.2 !important; }
  [data-testid="stMain"] h2, [data-testid="stMain"] h3 { font-size: 1.2rem !important; }
  [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; gap: .75rem !important; }
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] { min-width: 100% !important; flex: 1 1 100% !important; width: 100% !important; }
  .pill { white-space: nowrap; font-size: 11px; }
  [data-testid="stPlotlyChart"], [data-testid="stDataFrame"], [data-testid="stTable"], [data-testid="stImage"] { max-width: 100% !important; overflow-x: auto; }
  [data-testid="stMain"] .stButton > button, [data-testid="stMain"] .stDownloadButton > button { width: 100%; min-height: 44px; }
  [data-testid="stMain"] p, [data-testid="stMain"] li { overflow-wrap: anywhere; }
}
"""
EDITS = [("initial_sidebar_state=\"expanded\"", "initial_sidebar_state=\"auto\"", "initial_sidebar_state=\"auto\"")]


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
new = DASH.read_text()
done = []
for old, rep, marker in EDITS:
    if marker in new:
        continue
    if new.count(old) != 1:
        stop("Could not find one expected line:\n" + old)
    new = new.replace(old, rep)
    done.append("side menu closed on phones")
if MARK not in new:
    if new.count(END) != 1:
        stop("Could not find the place for the phone style.")
    new = new.replace(END, MOBILE_CSS + END)
    done.append("phone layout")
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
print("Done. Changed: " + ", ".join(done))
print("Your old file is saved as src/" + BACKUP.name)
