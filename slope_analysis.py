"""Target point parsing and slope calculation for GC analysis."""

import numpy as np
import pandas as pd

OFFSETS_SEC = [-5, -3, -1, 1, 3, 5]
OFFSET_LABELS = ["minus_5s", "minus_3s", "minus_1s", "plus_1s", "plus_3s", "plus_5s"]


def parse_target_points(text: str) -> list[float]:
    """Parse comma/space/newline separated numeric values from user input.

    Args:
        text: Raw input string containing numbers.

    Returns:
        List of float values.

    Raises:
        ValueError: If the input is empty or contains non-numeric tokens.
    """
    text = text.strip()
    if not text:
        raise ValueError("No target points entered.")

    tokens = []
    for part in text.replace("\n", ",").replace(" ", ",").split(","):
        part = part.strip()
        if part:
            tokens.append(part)

    if not tokens:
        raise ValueError("No target points entered.")

    values = []
    for token in tokens:
        try:
            values.append(float(token))
        except ValueError:
            raise ValueError(f"Invalid numeric value: '{token}'")

    return values


def _find_nearest_index(time: np.ndarray, target: float) -> int:
    """Return the index of the array element closest to target."""
    return int(np.argmin(np.abs(time - target)))


def calculate_all_slopes(
    time: np.ndarray,
    signal: np.ndarray,
    input_values: list[float],
    input_mode: str,
) -> pd.DataFrame:
    """Calculate slopes at specified target points using original signal data.

    For each target point, finds the 6 offset positions (±1s, ±3s, ±5s),
    locates the nearest actual data point, and computes the slope of the
    line connecting the center point to each offset point.

    Args:
        time: Time array in minutes.
        signal: Original (raw) signal array in mV.
        input_values: List of target values (times in min or data indices).
        input_mode: 'time' or 'index'.

    Returns:
        DataFrame with slope results and matched times for each offset.
    """
    n = len(time)
    rows = []

    for val in input_values:
        if input_mode == "index":
            center_idx = int(round(val))
            if center_idx < 0 or center_idx >= n:
                row = _make_empty_row(val, input_mode)
                rows.append(row)
                continue
            center_time = time[center_idx]
        else:
            center_idx = _find_nearest_index(time, val)
            center_time = time[center_idx]

        center_signal = signal[center_idx]

        row = {
            "input_value": val,
            "input_mode": input_mode,
            "center_index": center_idx,
            "center_time_min": center_time,
            "center_signal_mV": center_signal,
        }

        for i, offset_sec in enumerate(OFFSETS_SEC):
            label = OFFSET_LABELS[i]
            offset_min = offset_sec / 60.0
            target_time = center_time + offset_min
            offset_idx = _find_nearest_index(time, target_time)

            row[f"time_{label}_actual"] = time[offset_idx]

            if offset_idx == center_idx:
                row[f"slope_{label}"] = np.nan
            else:
                slope = (signal[offset_idx] - center_signal) / (time[offset_idx] - center_time)
                row[f"slope_{label}"] = slope

        rows.append(row)

    return pd.DataFrame(rows)


def _make_empty_row(val: float, mode: str) -> dict:
    """Create a result row with NaN values for out-of-range targets."""
    row = {
        "input_value": val,
        "input_mode": mode,
        "center_index": -1,
        "center_time_min": np.nan,
        "center_signal_mV": np.nan,
    }
    for i, label in enumerate(OFFSET_LABELS):
        row[f"time_{label}_actual"] = np.nan
        row[f"slope_{label}"] = np.nan
    return row
