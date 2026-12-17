"""apply_ui_update.py - adds the new animated login and the Final report panel
to your dashboard.py, safely.

    python src/apply_ui_update.py          # apply the update
    python src/apply_ui_update.py --undo   # go back to how it was

What it changes in src/dashboard.py (nothing else):
  1. adds two import lines (login_view, report_ui)
  2. replaces the body of officials_login() with one line that uses the new login
  3. adds report_panel() at the end of the Results page

It saves your old file first as src/dashboard.py.before_ui_update.
If anything looks wrong it stops and changes nothing.
"""
import ast
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DASH = HERE / "dashboard.py"
BACKUP = HERE / "dashboard.py.before_ui_update"
NEEDED = ["login_view.py", "report_ui.py", "report.py", "official_auth.py"]

NEW_LOGIN = '''def officials_login():
    animated_login(check_login)


'''
IMPORTS = "from login_view import animated_login\nfrom report_ui import report_panel\n"


def stop(msg):
    print("\nSTOPPED, nothing was changed.\n" + msg)
    sys.exit(1)


def undo():
    if not BACKUP.exists():
        stop("There is no backup file (" + BACKUP.name + "), so there is nothing to undo.")
    shutil.copy2(BACKUP, DASH)
    print("Done. dashboard.py is back to how it was before the update.")


def apply():
    if not DASH.exists():
        stop("Cannot find " + str(DASH))
    missing = [n for n in NEEDED if not (HERE / n).exists()]
    if missing:
        stop("These files must be inside the src folder first: " + ", ".join(missing))
    try:
        import docx  # noqa: F401
        import reportlab  # noqa: F401
        import matplotlib  # noqa: F401
    except ImportError as e:
        stop("A library is missing (" + str(e) + ").\nRun this first:  pip install python-docx reportlab matplotlib")

    text = DASH.read_text()
    if "animated_login" in text and "report_panel" in text:
        print("Already updated. Nothing to do. (Use --undo to go back.)")
        return
    lines = text.split("\n")

    # 2 + 3. find the login function and the Results page using the real code structure
    tree = ast.parse(text)
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "officials_login"), None)
    if fn is None:
        stop('Could not find "def officials_login():" in dashboard.py.')
    resif = None
    for n in ast.walk(tree):
        t = n.test if isinstance(n, ast.If) else None
        if (isinstance(t, ast.Compare) and isinstance(t.left, ast.Name) and t.left.id == "page"
                and len(t.comparators) == 1 and isinstance(t.comparators[0], ast.Constant)
                and t.comparators[0].value == "Results"):
            resif = n
            break
    if resif is None:
        stop('Could not find the Results page ( elif page == "Results": ) in dashboard.py.')
    indent = " " * resif.body[0].col_offset

    # work from the bottom of the file upwards so line numbers stay correct
    res_end = resif.body[-1].end_lineno            # last line of the Results block (1-based)
    fn_start = fn.lineno - 1                        # 0-based
    fn_end = fn.end_lineno                          # exclusive, 0-based
    if fn_end > res_end - 0 and fn_start < res_end:
        stop("The login function and the Results page overlap; this file is different from what I expected.")
    edits = [(res_end, res_end, ["", indent + "report_panel()"]),
             (fn_start, fn_end, NEW_LOGIN.rstrip("\n").split("\n"))]
    for lo, hi, repl in sorted(edits, key=lambda e: -e[0]):
        lines[lo:hi] = repl
    imp = next((i for i, l in enumerate(lines) if l.strip() == "from official_auth import check_login"), None)
    if imp is None:
        stop('Could not find the line "from official_auth import check_login" in dashboard.py.')
    lines[imp + 1:imp + 1] = IMPORTS.rstrip("\n").split("\n")

    new_text = "\n".join(lines)
    try:
        ast.parse(new_text)
    except SyntaxError as e:
        stop("The new file would have a mistake (line " + str(e.lineno) + "). Your file is safe.")

    if not BACKUP.exists():
        shutil.copy2(DASH, BACKUP)
    DASH.write_text(new_text)
    print("Done.")
    print("  - old file saved as src/" + BACKUP.name)
    print("  - new animated login is on")
    print("  - Results page now has a Final report panel (PDF, Word, Print)")
    print("Restart the dashboard:  streamlit run src/dashboard.py")


if __name__ == "__main__":
    if "--undo" in sys.argv:
        undo()
    else:
        apply()
