"""Day 12: input checks and visible failures (NFR-03).

- load_series()   reads the processed series and refuses bad files with a clear message
- install_guard() makes any crash print "RUN FAILED" and write a line to results/errors.log
"""
import sys
import traceback
from datetime import datetime
from pathlib import Path

import pandas as pd

LOG = Path("results/errors.log")
STEP = pd.Timedelta(minutes=15)


class DataError(Exception):
    """The input file is not usable. The message says what to fix."""


def log_line(stage, text):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(f"{datetime.now().isoformat(timespec='seconds')} [{stage}] {text}\n")


def check_series(s, min_rows=96 * 7 * 12):
    """Raise DataError if the series cannot be trusted. Returns a list of warnings (not errors)."""
    if len(s) == 0:
        raise DataError("the series is empty")
    if len(s) < min_rows:
        raise DataError(f"the series has only {len(s)} readings, at least {min_rows} are needed")
    if not isinstance(s.index, pd.DatetimeIndex):
        raise DataError("the first column must be timestamps")
    if s.isna().any():
        raise DataError(f"{int(s.isna().sum())} readings are missing (empty or not a number)")
    if s.index.has_duplicates:
        raise DataError(f"{int(s.index.duplicated().sum())} timestamps appear twice")
    if not s.index.is_monotonic_increasing:
        raise DataError("timestamps are not in time order")
    if (s < 0).any():
        raise DataError(f"{int((s < 0).sum())} readings are negative (power cannot be negative)")
    warnings = []
    gaps = int((s.index.to_series().diff().dropna() != STEP).sum())
    if gaps:
        warnings.append(f"{gaps} places where the readings are not exactly 15 minutes apart")
    return warnings


def load_series(path="data/processed/series.csv", column="power_kw"):
    """Read the processed series. Fails with DataError (never silently) when the file is wrong."""
    p = Path(path)
    if not p.exists():
        raise DataError(f"file not found: {p}. Run the earlier day scripts first.")
    try:
        df = pd.read_csv(p, index_col=0, parse_dates=True)
    except pd.errors.EmptyDataError:
        raise DataError(f"{p} is empty")
    except Exception as err:
        raise DataError(f"{p} could not be read: {err}")
    if column not in df.columns:
        raise DataError(f"{p} has no column '{column}' (found: {', '.join(map(str, df.columns))})")
    s = pd.to_numeric(df[column], errors="coerce")
    if s.isna().any() and not df[column].isna().any():
        raise DataError(f"column '{column}' contains text that is not a number")
    for w in check_series(s):
        print("WARNING:", w)
        log_line("data", "warning: " + w)
    return s


def need(*paths):
    """Make sure the files a script needs exist, with a clear message if not."""
    missing = [str(p) for p in paths if not Path(p).exists()]
    if missing:
        raise DataError("missing file(s): " + ", ".join(missing) + ". Run the earlier day scripts first.")


def install_guard(stage):
    """Any crash after this prints a clear message, writes results/errors.log and exits with code 1."""
    def hook(kind, err, tb):
        if issubclass(kind, KeyboardInterrupt):
            sys.__excepthook__(kind, err, tb)
            return
        log_line(stage, f"{kind.__name__}: {err}")
        with LOG.open("a") as f:
            f.write("".join(traceback.format_exception(kind, err, tb)))
        print(f"\nRUN FAILED ({stage}): {kind.__name__}: {err}\nNothing was marked as successful. "
              f"Details are in {LOG}", file=sys.stderr)
    sys.excepthook = hook
