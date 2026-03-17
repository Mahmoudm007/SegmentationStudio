"""
app/widgets/preview_panel.py
-----------------------------
Three stacked labelled preview panels displayed on the right side of the UI:
  1. ROI               — ponding region only (rest black)
  2. ROI_Background    — ponding region zeroed, rest original
  3. Overlaied_ROI     — original with boundary overlay
Previews update in real time whenever the mask or annotation changes.
"""

from __future__ import annotations

from typing import Optional

import cv2
import numpy as np
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui  import QImage, QPixmap, QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QFrame,
                                QSizePolicy, QScrollArea)


def _numpy_to_pixmap(img: np.ndarray, target_w: int) -> QPixmap:
    """Scale an image array to fit target_w and return a QPixmap."""
    if img is None or img.size == 0:
        return QPixmap()
    h, w = img.shape[:2]
    if w == 0:
        return QPixmap()
    scale = target_w / w
    new_h = max(1, int(h * scale))
    if img.ndim == 2:
        small = cv2.resize(img, (target_w, new_h), interpolation=cv2.INTER_AREA)
        q = QImage(small.data, target_w, new_h, target_w,
                   QImage.Format.Format_Grayscale8)
    elif img.shape[2] == 4:
        small = cv2.resize(img, (target_w, new_h), interpolation=cv2.INTER_AREA)
        rgba  = cv2.cvtColor(small, cv2.COLOR_BGRA2RGBA)
        q = QImage(rgba.data, target_w, new_h, target_w * 4,
                   QImage.Format.Format_RGBA8888)
    else:
        small = cv2.resize(img, (target_w, new_h), interpolation=cv2.INTER_AREA)
        rgb   = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        q = QImage(rgb.data, target_w, new_h, target_w * 3,
                   QImage.Format.Format_RGB888)
    return QPixmap.fromImage(q.copy())


class _PreviewCard(QFrame):
    """One labelled preview card with a title and image label."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setObjectName("previewCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)

        self._title_label = QLabel(title)
        self._title_label.setObjectName("previewTitle")
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self._title_label)

        self._img_label = QLabel()
        self._img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img_label.setMinimumHeight(80)
        self._img_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._img_label.setStyleSheet("background: #111; border-radius: 3px;")
        layout.addWidget(self._img_label)

        self._info_label = QLabel("No annotation")
        self._info_label.setObjectName("previewInfo")
        self._info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._info_label)

    def set_image(self, img: Optional[np.ndarray], info: str = "") -> None:
        if img is None:
            self._img_label.clear()
            self._info_label.setText("No annotation")
            return
        target_w = max(100, self._img_label.width() - 4)
        pm = _numpy_to_pixmap(img, target_w)
        self._img_label.setPixmap(pm)
        self._info_label.setText(info)

    def clear(self) -> None:
        self._img_label.clear()
        self._info_label.setText("No annotation")


class PreviewPanel(QWidget):
    """
    Right-side panel with three stacked preview cards.
    Call update_previews() to refresh all three panels at once.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Scrollable container so previews are accessible even in small windows
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll)

        container = QWidget()
        self._layout = QVBoxLayout(container)
        self._layout.setContentsMargins(4, 4, 4, 4)
        self._layout.setSpacing(6)
        scroll.setWidget(container)

        self._roi_card     = _PreviewCard("① ROI  —  ponding region only")
        self._roi_bg_card  = _PreviewCard("② ROI Background  —  region zeroed")
        self._overlay_card = _PreviewCard("③ Overlaied ROI  —  boundary on original")

        self._layout.addWidget(self._roi_card)
        self._layout.addWidget(self._roi_bg_card)
        self._layout.addWidget(self._overlay_card)
        self._layout.addStretch(1)

    # ── Public API ────────────────────────────────────────────────────────────

    def update_previews(
        self,
        roi:     Optional[np.ndarray],
        roi_bg:  Optional[np.ndarray],
        overlay: Optional[np.ndarray],
        area_px: float = 0.0,
    ) -> None:
        """Update all three panels with fresh images."""
        area_str = f"{int(area_px):,} px²" if area_px else ""
        self._roi_card.set_image(roi, area_str)
        self._roi_bg_card.set_image(roi_bg, area_str)
        self._overlay_card.set_image(overlay, area_str)

    def clear_previews(self) -> None:
        """Clear all panels (e.g. when no annotation exists)."""
        self._roi_card.clear()
        self._roi_bg_card.clear()
        self._overlay_card.clear()
