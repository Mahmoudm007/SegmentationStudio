"""
app/widgets/status_bar.py
--------------------------
Custom status bar showing cursor coordinates, zoom level,
image dimensions, and annotation status badge.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui  import QColor
from PySide6.QtWidgets import (QStatusBar, QLabel, QWidget, QHBoxLayout,
                                QFrame, QSizePolicy)

from app.models.annotation import AnnotationStatus

# Status badge colors
_STATUS_COLORS = {
    AnnotationStatus.NOT_ANNOTATED: ("#888", "Not Annotated"),
    AnnotationStatus.IN_PROGRESS:  ("#f0a500", "In Progress"),
    AnnotationStatus.ANNOTATED:    ("#3cb371", "Annotated"),
    AnnotationStatus.EXPORTED:     ("#4da6ff", "Exported"),
}


class AppStatusBar(QStatusBar):
    """Application status bar with multiple info segments."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizeGripEnabled(False)
        self.setFixedHeight(28)

        # ── Coords segment ────────────────────────────────────────────────────
        self._coords = QLabel("x: --  y: --")
        self._coords.setMinimumWidth(140)
        self._coords.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        # ── Zoom segment ──────────────────────────────────────────────────────
        self._zoom = QLabel("Zoom: 100%")
        self._zoom.setMinimumWidth(100)
        self._zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # ── Image size segment ────────────────────────────────────────────────
        self._img_size = QLabel("--")
        self._img_size.setMinimumWidth(120)
        self._img_size.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # ── Status badge ──────────────────────────────────────────────────────
        self._status_badge = QLabel("Not Annotated")
        self._status_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_badge.setFixedWidth(120)
        self._status_badge.setStyleSheet(
            "background: #888; color: #fff; border-radius: 4px; padding: 1px 6px;")

        # ── Autosave indicator ────────────────────────────────────────────────
        self._autosave = QLabel("")
        self._autosave.setMinimumWidth(80)
        self._autosave.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        # ── Layout ────────────────────────────────────────────────────────────
        self.addWidget(self._sep())
        self.addWidget(self._coords)
        self.addWidget(self._sep())
        self.addPermanentWidget(self._zoom)
        self.addPermanentWidget(self._sep())
        self.addPermanentWidget(self._img_size)
        self.addPermanentWidget(self._sep())
        self.addPermanentWidget(self._status_badge)
        self.addPermanentWidget(self._sep())
        self.addPermanentWidget(self._autosave)

    # ── Public API ────────────────────────────────────────────────────────────

    def set_cursor_pos(self, x: float, y: float) -> None:
        self._coords.setText(f"x: {int(x)}   y: {int(y)}")

    def set_zoom(self, factor: float) -> None:
        self._zoom.setText(f"Zoom: {int(factor * 100)}%")

    def set_image_size(self, w: int, h: int) -> None:
        self._img_size.setText(f"{w} × {h} px")

    def set_annotation_status(self, status: AnnotationStatus) -> None:
        color, text = _STATUS_COLORS.get(status, ("#888", "Unknown"))
        self._status_badge.setText(text)
        self._status_badge.setStyleSheet(
            f"background: {color}; color: #fff; border-radius: 4px; padding: 1px 6px;")

    def set_autosave_text(self, text: str) -> None:
        self._autosave.setText(text)

    # ── Helper ─────────────────────────────────────────────────────────────────

    @staticmethod
    def _sep() -> QFrame:
        f = QFrame()
        f.setFrameShape(QFrame.Shape.VLine)
        f.setFrameShadow(QFrame.Shadow.Sunken)
        return f
