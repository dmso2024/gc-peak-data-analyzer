"""GC Data Analyzer — Main GUI application with PySide6 + Matplotlib."""

import matplotlib
matplotlib.use("QtAgg")

import sys
import numpy as np

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QGroupBox, QPushButton, QCheckBox, QLabel,
    QSpinBox, QDoubleSpinBox, QRadioButton, QButtonGroup,
    QLineEdit, QTableWidget, QTableWidgetItem, QFileDialog,
    QMessageBox, QStatusBar, QHeaderView,
)
from PySide6.QtCore import Signal, QThread
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT

from data_io import read_gc_csv
from signal_processing import process_signal, validate_sg_params
from slope_analysis import parse_target_points, calculate_all_slopes
from plotting import MplCanvas, update_plot, save_figure


class ComputeWorker(QThread):
    """Background worker for Savitzky-Golay computation on large datasets."""
    finished = Signal(object)
    error = Signal(str)

    def __init__(self, signal, dt, window_length, polyorder):
        super().__init__()
        self._signal = signal
        self._dt = dt
        self._window_length = window_length
        self._polyorder = polyorder

    def run(self):
        try:
            result = process_signal(
                self._signal, self._dt,
                self._window_length, self._polyorder,
            )
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class GCGuiAnalyzer(QMainWindow):
    """Main window for GC Data Analyzer."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("GC Data Analyzer")
        self.resize(1200, 900)

        self.state = {
            "filepath": None,
            "time": None,
            "signal_raw": None,
            "dt": 0.0,
            "smoothed": None,
            "d1": None,
            "d2": None,
            "slope_results": None,
        }
        self._worker = None

        self._init_ui()
        self._connect_signals()

    # ── UI Construction ──────────────────────────────────────────────

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(8)

        root.addWidget(self._create_file_zone())
        root.addWidget(self._create_param_zone())
        root.addWidget(self._create_plot_zone(), stretch=1)
        root.addWidget(self._create_slope_zone())

        self._create_menu_bar()
        self.setStatusBar(QStatusBar(self))
        self.statusBar().showMessage("Ready")

    def _create_file_zone(self):
        group = QGroupBox("Data Input")
        layout = QGridLayout(group)

        self.label_path = QLineEdit()
        self.label_path.setReadOnly(True)
        self.label_path.setPlaceholderText("No file selected...")

        self.btn_browse = QPushButton("Browse...")

        self.chk_skip_header = QCheckBox("Skip first row (header)")

        self.label_dt = QLabel("dt = -- s")
        self.label_dt.setStyleSheet("font-family: monospace;")

        self.label_points = QLabel("Data points: 0")

        layout.addWidget(self.label_path, 0, 0, 1, 1)
        layout.addWidget(self.btn_browse, 0, 1)
        layout.addWidget(self.chk_skip_header, 1, 0)
        layout.addWidget(self.label_dt, 1, 1)
        layout.addWidget(self.label_points, 2, 0)
        return group

    def _create_param_zone(self):
        group = QGroupBox("Processing Parameters")
        layout = QGridLayout(group)

        layout.addWidget(QLabel("Window Length:"), 0, 0)
        self.spin_window = QSpinBox()
        self.spin_window.setRange(3, 9999)
        self.spin_window.setSingleStep(2)
        self.spin_window.setValue(31)
        self.spin_window.setToolTip("Savitzky-Golay window length (must be odd)")
        layout.addWidget(self.spin_window, 0, 1)

        layout.addWidget(QLabel("Polyorder:"), 0, 2)
        self.spin_polyorder = QSpinBox()
        self.spin_polyorder.setRange(1, 50)
        self.spin_polyorder.setValue(3)
        self.spin_polyorder.setToolTip("Savitzky-Golay polynomial order (< window length)")
        layout.addWidget(self.spin_polyorder, 0, 3)

        layout.addWidget(QLabel("Signal Scale:"), 1, 0)
        self.spin_signal_scale = QDoubleSpinBox()
        self.spin_signal_scale.setRange(0.01, 1000.0)
        self.spin_signal_scale.setSingleStep(0.1)
        self.spin_signal_scale.setValue(1.0)
        self.spin_signal_scale.setDecimals(2)
        layout.addWidget(self.spin_signal_scale, 1, 1)

        layout.addWidget(QLabel("d1 Scale:"), 1, 2)
        self.spin_d1_scale = QDoubleSpinBox()
        self.spin_d1_scale.setRange(0.01, 1000.0)
        self.spin_d1_scale.setSingleStep(0.1)
        self.spin_d1_scale.setValue(1.0)
        self.spin_d1_scale.setDecimals(2)
        layout.addWidget(self.spin_d1_scale, 1, 3)

        layout.addWidget(QLabel("d2 Scale:"), 1, 4)
        self.spin_d2_scale = QDoubleSpinBox()
        self.spin_d2_scale.setRange(0.01, 1000.0)
        self.spin_d2_scale.setSingleStep(0.1)
        self.spin_d2_scale.setValue(1.0)
        self.spin_d2_scale.setDecimals(2)
        layout.addWidget(self.spin_d2_scale, 1, 5)

        self.btn_update_plot = QPushButton("Update Plot")
        self.btn_save_plot = QPushButton("Save Plot...")
        layout.addWidget(self.btn_update_plot, 2, 0, 1, 3)
        layout.addWidget(self.btn_save_plot, 2, 3, 1, 3)
        return group

    def _create_plot_zone(self):
        group = QGroupBox("Plot")
        layout = QVBoxLayout(group)
        layout.setContentsMargins(2, 2, 2, 2)

        self.canvas = MplCanvas(self)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)

        layout.addWidget(self.toolbar)
        layout.addWidget(self.canvas)
        return group

    def _create_slope_zone(self):
        group = QGroupBox("Slope Analysis")
        layout = QVBoxLayout(group)

        top_row = QHBoxLayout()

        self.radio_time = QRadioButton("Time (min)")
        self.radio_index = QRadioButton("Data Point Index")
        self.radio_time.setChecked(True)

        self.btn_group_mode = QButtonGroup(self)
        self.btn_group_mode.addButton(self.radio_time, 0)
        self.btn_group_mode.addButton(self.radio_index, 1)

        top_row.addWidget(self.radio_time)
        top_row.addWidget(self.radio_index)
        top_row.addStretch()
        layout.addLayout(top_row)

        layout.addWidget(QLabel("Target Points (comma, space, or newline separated):"))
        self.edit_targets = QLineEdit()
        self.edit_targets.setPlaceholderText("e.g. 1.25, 2.80, 3.45")
        layout.addWidget(self.edit_targets)

        btn_row = QHBoxLayout()
        self.btn_calc_slopes = QPushButton("Calculate Slopes")
        btn_row.addWidget(self.btn_calc_slopes)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.table_slopes = QTableWidget(0, 17)
        self.table_slopes.setHorizontalHeaderLabels([
            "Input Value", "Mode", "Center Index", "Center Time (min)",
            "Center Signal (mV)",
            "Slope -5s", "Time -5s",
            "Slope -3s", "Time -3s",
            "Slope -1s", "Time -1s",
            "Slope +1s", "Time +1s",
            "Slope +3s", "Time +3s",
            "Slope +5s", "Time +5s",
        ])
        self.table_slopes.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table_slopes.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table_slopes.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table_slopes, stretch=1)

        export_row = QHBoxLayout()
        self.btn_export_csv = QPushButton("Export Slopes to CSV...")
        self.label_result_count = QLabel("")
        export_row.addWidget(self.btn_export_csv)
        export_row.addWidget(self.label_result_count)
        export_row.addStretch()
        layout.addLayout(export_row)

        return group

    def _create_menu_bar(self):
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu("File")
        file_menu.addAction("Open CSV...", self._on_browse, "Ctrl+O")
        file_menu.addAction("Save Plot...", self._on_save_plot, "Ctrl+S")
        file_menu.addSeparator()
        file_menu.addAction("Quit", self.close, "Ctrl+Q")

        help_menu = menu_bar.addMenu("Help")
        help_menu.addAction("About", self._show_about)

    def _show_about(self):
        QMessageBox.about(
            self, "About GC Data Analyzer",
            "GC Data Analyzer v1.0\n\n"
            "GC chromatogram analysis tool.\n"
            "S-G filtering, derivative visualization, and slope analysis.",
        )

    # ── Signal/Slot Connections ──────────────────────────────────────

    def _connect_signals(self):
        self.btn_browse.clicked.connect(self._on_browse)
        self.chk_skip_header.toggled.connect(self._on_header_toggled)
        self.btn_update_plot.clicked.connect(self._on_update_plot)
        self.btn_save_plot.clicked.connect(self._on_save_plot)
        self.btn_calc_slopes.clicked.connect(self._on_calculate_slopes)
        self.btn_export_csv.clicked.connect(self._on_export_slopes)

    # ── Slot Implementations ─────────────────────────────────────────

    def _on_browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open CSV File", "", "CSV Files (*.csv);;All Files (*)"
        )
        if not path:
            return
        self._load_file(path)

    def _load_file(self, filepath):
        try:
            skip = self.chk_skip_header.isChecked()
            data = read_gc_csv(filepath, skip_header=skip)
        except FileNotFoundError as e:
            QMessageBox.critical(self, "File Error", str(e))
            return
        except ValueError as e:
            QMessageBox.critical(self, "Data Error", str(e))
            return

        self.state.update({
            "filepath": filepath,
            "time": data["time"],
            "signal_raw": data["signal"],
            "dt": data["dt"],
            "smoothed": None,
            "d1": None,
            "d2": None,
            "slope_results": None,
        })

        self.label_path.setText(filepath)
        self.label_dt.setText(f"dt = {data['dt']:.6f} min ({data['dt'] * 60:.4f} s)")
        self.label_points.setText(f"Data points: {data['n_points']}")

        self._on_update_plot()

    def _on_header_toggled(self):
        fp = self.state["filepath"]
        if fp:
            self._load_file(fp)

    def _on_update_plot(self):
        if self.state["time"] is None:
            QMessageBox.warning(self, "No Data", "Please load a CSV file first.")
            return

        wl = self.spin_window.value()
        po = self.spin_polyorder.value()
        n = len(self.state["time"])

        try:
            wl, po, warn = validate_sg_params(wl, po, n)
        except ValueError as e:
            QMessageBox.critical(self, "Parameter Error", str(e))
            return

        if warn:
            self.statusBar().showMessage(f"Warning: {warn}", 8000)
            self.spin_window.setValue(wl)
            self.spin_polyorder.setValue(po)

        if len(self.state["time"]) > 50000:
            self._run_async_compute(wl, po)
        else:
            self._run_sync_compute(wl, po)

    def _run_sync_compute(self, window_length, polyorder):
        try:
            result = process_signal(
                self.state["signal_raw"], self.state["dt"],
                window_length, polyorder,
            )
        except Exception as e:
            QMessageBox.critical(self, "Computation Error", str(e))
            return
        self._apply_compute_result(result)

    def _run_async_compute(self, window_length, polyorder):
        self.btn_update_plot.setEnabled(False)
        self.statusBar().showMessage("Processing...")

        if self._worker is not None:
            self._worker.finished.disconnect()
            self._worker.error.disconnect()
            self._worker = None

        self._worker = ComputeWorker(
            self.state["signal_raw"], self.state["dt"],
            window_length, polyorder,
        )
        self._worker.finished.connect(self._on_async_finished)
        self._worker.error.connect(self._on_async_error)
        self._worker.start()

    def _on_async_finished(self, result):
        self.btn_update_plot.setEnabled(True)
        self.statusBar().showMessage("Ready", 2000)
        self._apply_compute_result(result)

    def _on_async_error(self, msg):
        self.btn_update_plot.setEnabled(True)
        self.statusBar().showMessage("Computation failed", 5000)
        QMessageBox.critical(self, "Computation Error", msg)

    def _apply_compute_result(self, result):
        if result.get("warnings"):
            self.statusBar().showMessage(f"Note: {result['warnings']}", 8000)

        self.state.update({
            "smoothed": result["smoothed"],
            "d1": result["d1"],
            "d2": result["d2"],
        })

        update_plot(
            self.canvas,
            self.state["time"],
            self.state["smoothed"],
            self.state["d1"],
            self.state["d2"],
            self.spin_signal_scale.value(),
            self.spin_d1_scale.value(),
            self.spin_d2_scale.value(),
        )

    def _on_save_plot(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Plot", "gc_plot.png", "PNG Images (*.png)"
        )
        if not path:
            return
        try:
            save_figure(self.canvas, path)
            self.statusBar().showMessage(f"Plot saved to {path}", 5000)
        except Exception as e:
            QMessageBox.critical(self, "Export Error", f"Cannot save plot: {e}")

    def _on_calculate_slopes(self):
        if self.state["time"] is None:
            QMessageBox.warning(self, "No Data", "Please load a CSV file first.")
            return

        try:
            values = parse_target_points(self.edit_targets.text())
        except ValueError as e:
            QMessageBox.warning(self, "Input Error", str(e))
            return

        mode = "time" if self.radio_time.isChecked() else "index"

        if mode == "index":
            n = len(self.state["time"])
            for i, v in enumerate(values):
                idx = int(round(v))
                if idx < 0 or idx >= n:
                    QMessageBox.warning(
                        self, "Index Out of Range",
                        f"Index {idx} is out of range [0, {n - 1}] for input value {v}."
                    )
                    return

        try:
            df = calculate_all_slopes(
                self.state["time"], self.state["signal_raw"],
                values, mode,
            )
        except Exception as e:
            QMessageBox.critical(self, "Computation Error", str(e))
            return

        self.state["slope_results"] = df
        self._populate_table(df)
        self.label_result_count.setText(f"{len(df)} result(s)")

    def _populate_table(self, df):
        self.table_slopes.setRowCount(len(df))
        columns = [
            "input_value", "input_mode", "center_index", "center_time_min",
            "center_signal_mV",
            "slope_minus_5s", "time_minus_5s_actual",
            "slope_minus_3s", "time_minus_3s_actual",
            "slope_minus_1s", "time_minus_1s_actual",
            "slope_plus_1s", "time_plus_1s_actual",
            "slope_plus_3s", "time_plus_3s_actual",
            "slope_plus_5s", "time_plus_5s_actual",
        ]

        for r in range(len(df)):
            for c, col in enumerate(columns):
                val = df.iloc[r][col]
                if isinstance(val, float) and np.isnan(val):
                    item = QTableWidgetItem("")
                elif isinstance(val, float):
                    if "time_" in col or "time_min" in col:
                        item = QTableWidgetItem(f"{val:.6f}")
                    elif "slope" in col or "signal" in col:
                        item = QTableWidgetItem(f"{val:.6g}")
                    else:
                        item = QTableWidgetItem(f"{val:.6f}")
                elif isinstance(val, (int, np.integer)):
                    item = QTableWidgetItem(str(val))
                else:
                    item = QTableWidgetItem(str(val))
                self.table_slopes.setItem(r, c, item)

        self.table_slopes.resizeColumnsToContents()

    def _on_export_slopes(self):
        df = self.state["slope_results"]
        if df is None:
            QMessageBox.warning(self, "No Results", "Please calculate slopes first.")
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "Export Slope Results", "gc_slope_results.csv",
            "CSV Files (*.csv)",
        )
        if not path:
            return
        try:
            df.to_csv(path, index=False, encoding="utf-8")
            self.statusBar().showMessage(f"Exported to {path}", 5000)
        except Exception as e:
            QMessageBox.critical(self, "Export Error", f"Cannot write file: {e}")


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("GC Analyzer")
    window = GCGuiAnalyzer()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
