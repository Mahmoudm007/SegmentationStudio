"""
main.py
--------
Entry point for the Ponding Segmentation Studio.

Usage
-----
    python main.py

Requirements: PySide6, opencv-python-headless, numpy, Pillow, natsort
Install:  pip install -r requirements.txt
"""

import sys
import os

# ── Ensure the project root is on sys.path (handles running from any CWD) ───
_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from PySide6.QtWidgets import QApplication
from PySide6.QtCore    import Qt

from app.ui.styles      import DARK_STYLESHEET
from app.ui.main_window import MainWindow


def main() -> int:
    # ── Hi-DPI support ────────────────────────────────────────────────────────
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    app = QApplication(sys.argv)
    app.setApplicationName("Ponding Segmentation Studio")
    app.setOrganizationName("GeoTrans")
    app.setStyleSheet(DARK_STYLESHEET)

    window = MainWindow()
    window.show()

    # Show startup folder picker after the event loop starts
    from PySide6.QtCore import QTimer
    QTimer.singleShot(0, window.show_startup_dialog)

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
