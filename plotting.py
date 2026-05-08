"""Matplotlib canvas embedding and plot management for GC data visualization."""

from __future__ import annotations
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg


class MplCanvas(FigureCanvasQTAgg):
    """Embedded Matplotlib canvas with a single Axes for GC curve display."""

    def __init__(self, parent=None, dpi=100):
        self.figure = Figure(figsize=(8, 6), dpi=dpi, tight_layout=True)
        self.ax = self.figure.add_subplot(111)
        super().__init__(self.figure)
        self.setParent(parent)
        self.setMinimumSize(400, 300)
        self._setup_axes()

    def _setup_axes(self):
        self.ax.set_xlabel("Time (min)")
        self.ax.set_ylabel("Scaled Value")
        self.ax.grid(True, alpha=0.3)


def update_plot(
    canvas: MplCanvas,
    time: np.ndarray,
    smoothed: np.ndarray,
    d1: np.ndarray,
    d2: np.ndarray,
    signal_scale: float = 1.0,
    d1_scale: float = 1.0,
    d2_scale: float = 1.0,
):
    """Redraw the three scaled curves on the canvas.

    All three curves share the same X axis (time in minutes) and Y axis
    ("Scaled Value"). The legend shows the current scale multiplier for
    each curve.

    Args:
        canvas: The MplCanvas to draw on.
        time: Time array in minutes.
        smoothed: Smoothed signal array in mV.
        d1: First derivative in mV/min.
        d2: Second derivative in mV/min².
        signal_scale: Multiplier for the smoothed signal curve.
        d1_scale: Multiplier for the 1st derivative curve.
        d2_scale: Multiplier for the 2nd derivative curve.
    """
    canvas.ax.clear()
    canvas._setup_axes()

    canvas.ax.plot(
        time, smoothed * signal_scale,
        color="#1f77b4", linewidth=0.8,
        label=f"Signal (x{signal_scale:.2f})" if signal_scale != 1.0 else "Signal",
    )
    canvas.ax.plot(
        time, d1 * d1_scale,
        color="#ff7f0e", linewidth=0.8,
        label=f"1st Deriv (x{d1_scale:.2f})" if d1_scale != 1.0 else "1st Deriv",
    )
    canvas.ax.plot(
        time, d2 * d2_scale,
        color="#2ca02c", linewidth=0.8,
        label=f"2nd Deriv (x{d2_scale:.2f})" if d2_scale != 1.0 else "2nd Deriv",
    )

    canvas.ax.relim()
    canvas.ax.autoscale_view()
    canvas.ax.legend(loc="best")
    canvas.draw_idle()


def save_figure(canvas: MplCanvas, filepath: str, dpi: int = 150):
    """Save the current figure as a PNG image.

    Args:
        canvas: The MplCanvas whose figure to save.
        filepath: Output file path.
        dpi: Resolution in dots per inch.
    """
    canvas.figure.savefig(filepath, dpi=dpi, bbox_inches="tight")
