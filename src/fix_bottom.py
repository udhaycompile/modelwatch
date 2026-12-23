"""fix_bottom.py - makes the last line of every page fully visible (adds space at the bottom).

    python src/fix_bottom.py          # apply
    python src/fix_bottom.py --undo   # go back
Your file is saved first as src/dashboard.py.before_bottom.
"""
import ast
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DASH, BACKUP = HERE / "dashboard.py", HERE / "dashboard.py.before_bottom"
OLD = ".block-container { padding-top: 1.1rem !important; padding-bottom: 1.5rem !important; }"
NEW = ".block-container { padding-top: 1.1rem !important; padding-bottom: 6rem !important; }"


def stop(msg):
    print("\nSTOPPED, nothing was changed.\n" + msg)
    sys.exit(1)


if "--undo" in sys.argv:
    if not BACKUP.exists():
        stop("No backup found.")
    shutil.copy2(BACKUP, DASH)
    print("Undone. Old dashboard.py is back.")
    sys.exit(0)

text = DASH.read_text()
if NEW in text:
    print("Already applied. Nothing to do.")
    sys.exit(0)
if text.count(OLD) != 1:
    stop("Could not find the layout line. Run src/fix_layout.py first.")
new = text.replace(OLD, NEW)
try:
    ast.parse(new)
except SyntaxError as e:
    stop(f"Result would not run: {e}")
shutil.copy2(DASH, BACKUP)
DASH.write_text(new)
print("Done. Last line of every page now has space below it.")
