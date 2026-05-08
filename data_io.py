"""CSV reading, header detection, dt estimation, and validation for GC data."""

import numpy as np
import pandas as pd
from pathlib import Path


def auto_detect_header(filepath: str) -> bool:
    """Check if the first row of the CSV is a header (non-numeric)."""
    try:
        with open(filepath, "r", encoding="utf-8-sig") as f:
            first_line = f.readline().strip()
        if not first_line:
            return False
        parts = [x.strip() for x in first_line.split(",") if x.strip()]
        if len(parts) < 2:
            return False
        float(parts[0])
        float(parts[1])
        return False
    except (ValueError, OSError):
        return True


def estimate_dt(time: np.ndarray) -> float:
    """Estimate sampling interval as median of time differences (in minutes)."""
    if len(time) < 2:
        return 0.0
    return float(np.median(np.diff(time)))


def read_gc_csv(filepath: str, skip_header: bool = False) -> dict:
    """Read and validate a 2-column GC CSV file.

    Args:
        filepath: Path to the CSV file.
        skip_header: If True, force-skip the first row. If False, auto-detect
                     whether the first row is a header.

    Returns:
        dict with keys: time, signal, dt, headers, n_points

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the data fails any validation check.
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {filepath}")
    if path.stat().st_size == 0:
        raise ValueError("CSV file is empty.")

    if skip_header:
        skiprows = 1
    elif auto_detect_header(filepath):
        skiprows = 0  # pandas default — first row is header
    else:
        skiprows = None  # no header row

    try:
        if skiprows is None:
            df = pd.read_csv(filepath, encoding="utf-8-sig", header=None)
        else:
            df = pd.read_csv(filepath, encoding="utf-8-sig", skiprows=skiprows)
    except Exception as e:
        raise ValueError(f"Failed to read CSV: {e}")

    if df.shape[1] < 2:
        raise ValueError(f"CSV must have at least 2 columns (found {df.shape[1]}).")

    if df.shape[0] < 2:
        raise ValueError("CSV must have at least 2 data rows.")

    col0 = df.iloc[:, 0]
    col1 = df.iloc[:, 1]

    try:
        time = pd.to_numeric(col0, errors="coerce")
        signal = pd.to_numeric(col1, errors="coerce")
    except Exception as e:
        raise ValueError(f"Failed to convert columns to numeric: {e}")

    nan_in_time = time.isna()
    nan_in_signal = signal.isna()
    if nan_in_time.any():
        first_bad = nan_in_time.idxmax()
        raise ValueError(
            f"Non-numeric value in time column at row {first_bad + 1}: '{col0.iloc[first_bad]}'"
        )
    if nan_in_signal.any():
        first_bad = nan_in_signal.idxmax()
        raise ValueError(
            f"Non-numeric value in signal column at row {first_bad + 1}: '{col1.iloc[first_bad]}'"
        )

    time_arr = time.to_numpy(dtype=np.float64)
    signal_arr = signal.to_numpy(dtype=np.float64)

    diffs = np.diff(time_arr)
    if not np.all(diffs > 0):
        bad_idx = int(np.argmax(diffs <= 0))
        raise ValueError(
            f"Time values must be strictly increasing. "
            f"Issue near row {bad_idx + 1}: {time_arr[bad_idx]:.6g} -> {time_arr[bad_idx + 1]:.6g}"
        )

    dt = estimate_dt(time_arr)
    headers = list(df.columns[:2])

    return {
        "time": time_arr,
        "signal": signal_arr,
        "dt": dt,
        "headers": headers,
        "n_points": len(time_arr),
    }
