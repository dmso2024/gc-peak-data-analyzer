"""Savitzky-Golay filtering and derivative computation for GC signals."""

import numpy as np
from scipy.signal import savgol_filter


def validate_sg_params(window_length: int, polyorder: int, n_points: int) -> tuple[int, int, str]:
    """Validate and optionally adjust Savitzky-Golay parameters.

    Args:
        window_length: Desired window length (will be made odd if even).
        polyorder: Polynomial order for the fit.
        n_points: Number of data points available.

    Returns:
        (adjusted_window_length, adjusted_polyorder, warning_message).
        warning_message is empty string if no adjustments were needed.

    Raises:
        ValueError: If polyorder >= window_length and cannot be resolved.
    """
    warnings = []
    wl = window_length
    po = polyorder

    if wl % 2 == 0:
        wl += 1
        warnings.append(f"Window length must be odd; auto-adjusted to {wl}.")

    if po >= wl:
        po = wl - 1
        warnings.append(f"Polyorder must be less than window length; auto-adjusted to {po}.")

    if wl > n_points:
        wl = n_points if n_points % 2 == 1 else n_points - 1
        if wl < 3:
            wl = 3
        warnings.append(f"Window length exceeds data points; auto-adjusted to {wl}.")

    if po >= wl:
        po = wl - 1
        if po < 1:
            raise ValueError(
                f"Cannot resolve SG parameters: polyorder ({polyorder}) must be less "
                f"than window_length ({wl}) for {n_points} data points."
            )
        warnings.append(f"Polyorder re-adjusted to {po} after window length change.")

    return wl, po, "; ".join(warnings)


def process_signal(
    signal: np.ndarray,
    dt: float,
    window_length: int = 31,
    polyorder: int = 3,
) -> dict:
    """Apply Savitzky-Golay filter to compute smoothed signal and derivatives.

    Args:
        signal: Raw signal array in mV.
        dt: Sampling interval in minutes.
        window_length: SG window length (must be odd, > polyorder).
        polyorder: SG polynomial order.

    Returns:
        dict with keys: smoothed, d1, d2, window_length, polyorder, warnings.
        Units: smoothed in mV, d1 in mV/min, d2 in mV/min².
    """
    wl, po, warnings = validate_sg_params(window_length, polyorder, len(signal))

    if dt <= 0:
        smoothed = savgol_filter(signal, wl, po, deriv=0, mode="interp")
        d1 = np.zeros_like(signal)
        d2 = np.zeros_like(signal)
    else:
        smoothed = savgol_filter(signal, wl, po, deriv=0, delta=dt, mode="interp")
        d1 = savgol_filter(signal, wl, po, deriv=1, delta=dt, mode="interp")
        d2 = savgol_filter(signal, wl, po, deriv=2, delta=dt, mode="interp")

    return {
        "smoothed": smoothed,
        "d1": d1,
        "d2": d2,
        "window_length": wl,
        "polyorder": po,
        "warnings": warnings,
    }
