"""fix_layout.py - removes extra empty space and gives the side menu and the main page their own scroll.

    python src/fix_layout.py          # apply
    python src/fix_layout.py --undo   # go back

On a computer: the side menu scrolls by itself, the main page scrolls by itself, and the whole window
no longer moves. Less empty space at the top, between blocks and in the side menu.
Phones are not changed. Your file is saved first as src/dashboard.py.before_layout.
"""
import ast
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DASH, BACKUP = HERE / "dashboard.py", HERE / "dashboard.py.before_layout"
END = "</style>\n\"\"\"\nst.markdown(CSS, unsafe_allow_html=True)"
MARK = "/* ---------- layout: tight space, separate scroll ---------- */"
LAYOUT_CSS = MARK + """
[data-testid="stVerticalBlock"] { gap: .75rem; }
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: .5rem; }
[data-testid="stSidebarHeader"] { padding: .5rem 1rem 0 !important; min-height: 0 !important; height: auto !important; }
[data-testid="stSidebarUserContent"] { padding-top: .4rem !important; padding-bottom: 1rem !important; }
@media (min-width: 769px) {
  html, body { height: 100%; overflow: hidden !important; }
  .stApp { height: 100vh; overflow: hidden; }
  .block-container { padding-top: 1.1rem !important; padding-bottom: 1.5rem !important; }
  section[data-testid="stSidebar"] { height: 100vh !important; max-height: 100vh !important; }
  section[data-testid="stSidebar"] [data-testid="stSidebarContent"] { height: 100vh !important; max-height: 100vh !important; overflow-y: auto !important; overscroll-behavior: contain; }
  [data-testid="stMain"] { height: 100vh !important; overflow-y: auto !important; overscroll-behavior: contain; }
  [data-testid="stMain"], section[data-testid="stSidebar"] [data-testid="stSidebarContent"] { scrollbar-width: thin; scrollbar-color: rgba(147,197,253,.35) transparent; }
}
"""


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
if MARK in new:
    print("Already done. Nothing to do.")
    sys.exit(0)
if new.count(END) != 1:
    stop("Could not find the place for the layout style.")
new = new.replace(END, LAYOUT_CSS + END)
try:
    ast.parse(new)
except SyntaxError as e:
    stop("The new file would have a mistake (line %s). Your file is safe." % e.lineno)
if not BACKUP.exists():
    shutil.copy2(DASH, BACKUP)
DASH.write_text(new)
print("Done. Less empty space, and the side menu and main page scroll on their own.")
print("Your old file is saved as src/" + BACKUP.name)
