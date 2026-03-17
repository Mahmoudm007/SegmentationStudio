"""
app/widgets/magnifier.py
------------------------
A floating magnifier/loupe overlay that follows the cursor over the ImageCanvas.
Shows a zoomed patch of the underlying image around the mouse position.
"""

from __future__ import annotations

from typing import Optional

import cv2
import numpy as np
from PySide6.QtCore import Qt, QPoint, QRect, QTimer
from PySide6.QtGui  import QImage, QPixmap, QPainter, QPen, QColor
from PySide6.QtWidgets import QWidget, QApplication

from app.utils.config import get_config


class MagnifierOverlay(QWidget):
    """
    Top-level frameless widget that renders a zoomed crop of the source image
    centred at the current cursor position.

    Usage
    -----
    1. Create one instance and store it.
    2. Call set_source_image(bgr_array) whenever the canvas image changes.
    3. Call update_position(canvas_widget, image_x, image_y) on every
       canvasMouseMoved signal to move & refresh the loupe.
    4. Call set_enabled(True/False) to toggle visibility.
    """

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.ToolTip |
                                  Qt.WindowType.FramelessWindowHint |
                                  Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowOpacity(0.92)

        self._cfg = get_config()
        self._source: Optional[np.ndarray] = None   # full-res BGR image
        self._enabled: bool = False
        self._size = self._cfg.magnifier_size          # square widget size in px
        self.setFixedSize(self._size, self._size)
        self.hide()

    # ── Public API ────────────────────────────────────────────────────────────

    def set_source_image(self, image_bgr: Optional[np.ndarray]) -> None:
        self._source = image_bgr

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        if not enabled:
            self.hide()

    @property
    def is_enabled(self) -> bool:
        return self._enabled

    def update_position(self, reference_widget: QWidget,
                        img_x: float, img_y: float) -> None:
        """
        Move and repaint the magnifier.

        reference_widget : the ImageCanvas widget (used for global pos)
        img_x, img_y     : cursor position in image-pixel coordinates
        """
        if not self._enabled or self._source is None:
            self.hide()
            return

        # Position the loupe widget so it doesn't overlap the cursor
        cfg = self._cfg
        size = cfg.magnifier_size
        if self.size().width() != size:
            self.setFixedSize(size, size)

        # Place loupe offset from cursor in global screen coords
        global_cursor = reference_widget.mapToGlobal(
            reference_widget.mapFromScene(img_x, img_y)
            if hasattr(reference_widget, "mapFromScene")
            else QPoint(0, 0)
        )
        offset = 20
        gx = global_cursor.x() + offset
        gy = global_cursor.y() - size - offset

        # Keep on screen
        screen = QApplication.primaryScreen().availableGeometry()
        if gx + size > screen.right():
            gx = global_cursor.x() - size - offset
        if gy < screen.top():
            gy = global_cursor.y() + offset

        self.move(gx, gy)

        # Build the zoomed patch
        self._img_x = img_x
        self._img_y = img_y
        self.update()
        self.show()

    # ── Paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, event) -> None:
        if self._source is None:
            return

        cfg = self._cfg
        zoom  = cfg.magnifier_zoom
        size  = cfg.magnifier_size
        img_x = getattr(self, "_img_x", 0)
        img_y = getattr(self, "_img_y", 0)

        ih, iw = self._source.shape[:2]

        # Half-size of the source crop (in image pixels)
        half_crop = size / (2.0 * zoom)

        x1 = max(0, img_x - half_crop)
        y1 = max(0, img_y - half_crop)
        x2 = min(iw, img_x + half_crop)
        y2 = min(ih, img_y + half_crop)

        crop = self._source[int(y1):int(y2), int(x1):int(x2)]
        if crop.size == 0:
            return

        # Scale crop to widget size
        scaled = cv2.resize(crop, (size, size), interpolation=cv2.INTER_LINEAR)

        # Convert to QPixmap
        if scaled.ndim == 2:
            pixmap = QPixmap.fromImage(
                QImage(scaled.data, size, size, size, QImage.Format.Format_Grayscale8).copy())
        else:
            rgb = cv2.cvtColor(scaled, cv2.COLOR_BGR2RGB)
            pixmap = QPixmap.fromImage(
                QImage(rgb.data, size, size, size*3, QImage.Format.Format_RGB888).copy())

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Draw image
        painter.drawPixmap(0, 0, pixmap)

        # Border
        painter.setPen(QPen(QColor(0, 200, 255), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(1, 1, size - 2, size - 2)

        # Crosshair
        if cfg.magnifier_crosshair:
            cx = size // 2
            cy = size // 2
            hair_pen = QPen(QColor(255, 80, 80, 200), 1)
            painter.setPen(hair_pen)
            painter.drawLine(cx - 10, cy, cx + 10, cy)
            painter.drawLine(cx, cy - 10, cx, cy + 10)

        # Clip to circle
        painter.end()

    def resizeEvent(self, event) -> None:
        # Make widget circular using a mask
        from PySide6.QtGui import QRegion
        self.setMask(QRegion(0, 0, self.width(), self.height(),
                             QRegion.RegionType.Ellipse))
