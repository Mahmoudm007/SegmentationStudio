"""
app/ui/dialogs.py
------------------
All dialog boxes used by the Ponding Segmentation Studio:
  - FolderPickerDialog  : startup folder selection
  - JumpToImageDialog   : jump to an image by index
  - PreferencesDialog   : app settings (colors, magnifier, autosave, export)
  - AnnotationStatsDialog : session statistics
  - ExportProgressDialog  : batch export progress
  - AboutDialog
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui  import QIntValidator
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QSpinBox, QDoubleSpinBox, QCheckBox, QGroupBox,
    QFormLayout, QDialogButtonBox, QProgressBar, QTextEdit,
    QSlider, QColorDialog, QLineEdit, QSizePolicy, QGridLayout,
    QFrame,
)

from app.utils.config import AppConfig, get_config, save_config


# ── Folder Picker ─────────────────────────────────────────────────────────────

class FolderPickerDialog(QDialog):
    """
    Shown on startup. Lets the user choose an image folder.
    Also exposes a "recursive scan" checkbox.
    """

    def __init__(self, parent=None, last_folder: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Ponding Segmentation Studio — Open Folder")
        self.setMinimumWidth(520)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        # Title
        title = QLabel("🌊  Ponding Segmentation Studio")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #00c8ff; padding: 8px;")
        layout.addWidget(title)

        subtitle = QLabel("Select a folder containing road images to begin annotation.")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("color: #aaa; font-size: 12px;")
        layout.addWidget(subtitle)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("background: #3a3a3a;")
        layout.addWidget(sep)

        # Folder row
        folder_row = QHBoxLayout()
        self._folder_edit = QLineEdit(last_folder)
        self._folder_edit.setPlaceholderText("Image folder path...")
        self._folder_edit.setReadOnly(True)
        self._folder_edit.setMinimumWidth(300)

        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self._browse)
        folder_row.addWidget(self._folder_edit)
        folder_row.addWidget(browse_btn)
        layout.addLayout(folder_row)

        # Options
        self._recursive_cb = QCheckBox("Scan sub-folders recursively")
        self._recursive_cb.setChecked(get_config().recursive_scan)
        layout.addWidget(self._recursive_cb)

        # Buttons
        btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Open |
            QDialogButtonBox.StandardButton.Cancel)
        btn_box.accepted.connect(self.accept)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

        self._selected_folder = last_folder

    def _browse(self) -> None:
        start = self._folder_edit.text() or str(Path.home())
        folder = QFileDialog.getExistingDirectory(
            self, "Select Image Folder", start)
        if folder:
            self._selected_folder = folder
            self._folder_edit.setText(folder)

    @property
    def selected_folder(self) -> str:
        return self._selected_folder

    @property
    def recursive(self) -> bool:
        return self._recursive_cb.isChecked()


# ── Jump To Image ─────────────────────────────────────────────────────────────

class JumpToImageDialog(QDialog):
    def __init__(self, parent=None, total: int = 1, current: int = 1):
        super().__init__(parent)
        self.setWindowTitle("Jump to Image")
        self.setFixedWidth(280)
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        layout.addWidget(QLabel(f"Enter image index (1 – {total}):"))
        self._spin = QSpinBox()
        self._spin.setRange(1, total)
        self._spin.setValue(current + 1)
        layout.addWidget(self._spin)
        btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel)
        btn_box.accepted.connect(self.accept)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

    @property
    def index(self) -> int:
        """0-based index."""
        return self._spin.value() - 1


# ── Preferences ───────────────────────────────────────────────────────────────

class PreferencesDialog(QDialog):
    """Full preferences dialog that edits a copy of AppConfig."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Preferences")
        self.setMinimumWidth(440)
        self._cfg = get_config()
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # ── Polygon display ───────────────────────────────────────────────────
        poly_grp = QGroupBox("Polygon Display")
        poly_form = QFormLayout(poly_grp)

        self._line_thick = QSpinBox()
        self._line_thick.setRange(1, 10)
        self._line_thick.setValue(self._cfg.polygon_line_thickness)
        poly_form.addRow("Line thickness:", self._line_thick)

        self._fill_alpha = QSpinBox()
        self._fill_alpha.setRange(0, 255)
        self._fill_alpha.setValue(self._cfg.polygon_fill_alpha)
        poly_form.addRow("Fill alpha (0–255):", self._fill_alpha)

        self._vertex_r = QSpinBox()
        self._vertex_r.setRange(2, 20)
        self._vertex_r.setValue(self._cfg.vertex_radius)
        poly_form.addRow("Vertex radius:", self._vertex_r)

        # Color pickers
        self._poly_color_btn = self._color_button(self._cfg.polygon_color, "Polygon colour")
        self._poly_color     = list(self._cfg.polygon_color)
        self._poly_color_btn.clicked.connect(
            lambda: self._pick_color("Polygon Colour", self._poly_color,
                                     self._poly_color_btn))
        poly_form.addRow("Polygon colour:", self._poly_color_btn)

        self._overlay_color_btn = self._color_button(self._cfg.overlay_color, "Overlay colour")
        self._overlay_color     = list(self._cfg.overlay_color)
        self._overlay_color_btn.clicked.connect(
            lambda: self._pick_color("Overlay Colour", self._overlay_color,
                                     self._overlay_color_btn))
        poly_form.addRow("Overlay colour:", self._overlay_color_btn)

        self._overlay_thick = QSpinBox()
        self._overlay_thick.setRange(1, 10)
        self._overlay_thick.setValue(self._cfg.overlay_thickness)
        poly_form.addRow("Overlay thickness:", self._overlay_thick)

        layout.addWidget(poly_grp)

        # ── Magnifier ─────────────────────────────────────────────────────────
        mag_grp = QGroupBox("Magnifier")
        mag_form = QFormLayout(mag_grp)

        self._mag_zoom = QDoubleSpinBox()
        self._mag_zoom.setRange(2.0, 8.0)
        self._mag_zoom.setSingleStep(0.5)
        self._mag_zoom.setValue(self._cfg.magnifier_zoom)
        mag_form.addRow("Zoom factor:", self._mag_zoom)

        self._mag_size = QSpinBox()
        self._mag_size.setRange(80, 320)
        self._mag_size.setSingleStep(16)
        self._mag_size.setValue(self._cfg.magnifier_size)
        mag_form.addRow("Window size (px):", self._mag_size)

        self._mag_cross = QCheckBox()
        self._mag_cross.setChecked(self._cfg.magnifier_crosshair)
        mag_form.addRow("Show crosshair:", self._mag_cross)

        layout.addWidget(mag_grp)

        # ── Autosave ──────────────────────────────────────────────────────────
        auto_grp = QGroupBox("Autosave")
        auto_form = QFormLayout(auto_grp)

        self._autosave_cb = QCheckBox()
        self._autosave_cb.setChecked(self._cfg.autosave_enabled)
        auto_form.addRow("Enable autosave:", self._autosave_cb)

        self._autosave_int = QSpinBox()
        self._autosave_int.setRange(10, 600)
        self._autosave_int.setSuffix(" sec")
        self._autosave_int.setValue(self._cfg.autosave_interval_sec)
        auto_form.addRow("Interval:", self._autosave_int)

        layout.addWidget(auto_grp)

        # ── Export ────────────────────────────────────────────────────────────
        exp_grp = QGroupBox("Export")
        exp_form = QFormLayout(exp_grp)

        self._export_mask = QCheckBox()
        self._export_mask.setChecked(self._cfg.export_mask)
        exp_form.addRow("Save binary mask:", self._export_mask)

        self._export_json = QCheckBox()
        self._export_json.setChecked(self._cfg.export_json)
        exp_form.addRow("Save annotation JSON:", self._export_json)

        layout.addWidget(exp_grp)

        # ── Buttons ───────────────────────────────────────────────────────────
        btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel)
        btn_box.accepted.connect(self._apply_and_accept)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

    def _apply_and_accept(self) -> None:
        cfg = self._cfg
        cfg.polygon_line_thickness  = self._line_thick.value()
        cfg.polygon_fill_alpha      = self._fill_alpha.value()
        cfg.vertex_radius           = self._vertex_r.value()
        cfg.polygon_color           = tuple(self._poly_color)
        cfg.overlay_color           = tuple(self._overlay_color)
        cfg.overlay_thickness       = self._overlay_thick.value()
        cfg.magnifier_zoom          = self._mag_zoom.value()
        cfg.magnifier_size          = self._mag_size.value()
        cfg.magnifier_crosshair     = self._mag_cross.isChecked()
        cfg.autosave_enabled        = self._autosave_cb.isChecked()
        cfg.autosave_interval_sec   = self._autosave_int.value()
        cfg.export_mask             = self._export_mask.isChecked()
        cfg.export_json             = self._export_json.isChecked()
        save_config(cfg)
        self.accept()

    def _pick_color(self, title: str, color_list: list, btn: QPushButton) -> None:
        from PySide6.QtGui import QColor
        initial = QColor(*color_list)
        chosen  = QColorDialog.getColor(initial, self, title)
        if chosen.isValid():
            color_list[0] = chosen.red()
            color_list[1] = chosen.green()
            color_list[2] = chosen.blue()
            btn.setStyleSheet(
                f"background: rgb({chosen.red()},{chosen.green()},{chosen.blue()});")

    @staticmethod
    def _color_button(rgb: tuple, tooltip: str) -> QPushButton:
        r, g, b = rgb
        btn = QPushButton()
        btn.setFixedSize(60, 24)
        btn.setToolTip(tooltip)
        btn.setStyleSheet(f"background: rgb({r},{g},{b}); border-radius: 3px;")
        return btn


# ── Annotation Statistics ─────────────────────────────────────────────────────

class AnnotationStatsDialog(QDialog):
    def __init__(self, parent=None, stats_text: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Annotation Statistics")
        self.setMinimumSize(400, 300)
        layout = QVBoxLayout(self)
        box = QTextEdit()
        box.setReadOnly(True)
        box.setPlainText(stats_text)
        layout.addWidget(box)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)


# ── Export Progress ───────────────────────────────────────────────────────────

class ExportProgressDialog(QDialog):
    def __init__(self, parent=None, total: int = 0):
        super().__init__(parent, Qt.WindowType.WindowModal)
        self.setWindowTitle("Exporting…")
        self.setFixedWidth(380)
        self._total = total

        layout = QVBoxLayout(self)
        self._label = QLabel("Starting export…")
        self._label.setWordWrap(True)
        layout.addWidget(self._label)

        self._bar = QProgressBar()
        self._bar.setRange(0, max(total, 1))
        self._bar.setValue(0)
        layout.addWidget(self._bar)

        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setMaximumHeight(80)
        layout.addWidget(self._log)

        self.setModal(True)
        self.show()

    def update_progress(self, i: int, total: int, path: str) -> None:
        self._bar.setMaximum(total)
        self._bar.setValue(i)
        name = Path(path).name
        self._label.setText(f"Exporting {i + 1}/{total}: {name}")
        self._log.append(f"✓ {name}")
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()

    def finish(self, summary: dict) -> None:
        self._label.setText(
            f"Done. {summary.get('success', 0)} exported, "
            f"{summary.get('failed', 0)} failed.")
        self._bar.setValue(self._total)
        for err in summary.get("errors", []):
            self._log.append(f"✗ {err}")
        self.setWindowTitle("Export Complete")
        ok = QPushButton("OK")
        ok.clicked.connect(self.accept)
        self.layout().addWidget(ok)


# ── About ─────────────────────────────────────────────────────────────────────

class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About")
        self.setFixedSize(360, 200)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        title = QLabel("🌊  Ponding Segmentation Studio")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #00c8ff;")
        layout.addWidget(title)
        desc = QLabel(
            "Professional manual segmentation tool for road ponding annotation.\n\n"
            "Built with Python · PySide6 · OpenCV · NumPy")
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setWordWrap(True)
        layout.addWidget(desc)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)
