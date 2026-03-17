"""
app/ui/styles.py
-----------------
Dark-theme QSS stylesheet for the Ponding Segmentation Studio.
"""

DARK_STYLESHEET = """
/* ── Global ──────────────────────────────────────────────────────────────── */
QWidget {
    background-color: #1e1e1e;
    color: #d4d4d4;
    font-family: "Segoe UI", sans-serif;
    font-size: 12px;
}

QMainWindow {
    background-color: #1a1a1a;
}

/* ── Toolbar ─────────────────────────────────────────────────────────────── */
QToolBar {
    background-color: #252526;
    border-bottom: 1px solid #3a3a3a;
    spacing: 4px;
    padding: 2px 4px;
}

QToolBar QToolButton {
    background: transparent;
    color: #cccccc;
    border: 1px solid transparent;
    border-radius: 4px;
    padding: 4px 8px;
    min-width: 28px;
}

QToolBar QToolButton:hover {
    background: #3a3a3a;
    border-color: #555;
}

QToolBar QToolButton:pressed,
QToolBar QToolButton:checked {
    background: #0e639c;
    border-color: #1177bb;
    color: #ffffff;
}

QToolBar::separator {
    background: #3a3a3a;
    width: 1px;
    margin: 4px 2px;
}

/* ── Menu bar ────────────────────────────────────────────────────────────── */
QMenuBar {
    background: #252526;
    border-bottom: 1px solid #3a3a3a;
}
QMenuBar::item {
    padding: 4px 10px;
    background: transparent;
}
QMenuBar::item:selected {
    background: #37373d;
}
QMenu {
    background: #252526;
    border: 1px solid #3a3a3a;
}
QMenu::item {
    padding: 5px 24px;
}
QMenu::item:selected {
    background: #0e639c;
    color: #fff;
}
QMenu::separator {
    background: #3a3a3a;
    height: 1px;
    margin: 3px 0;
}

/* ── Status bar ──────────────────────────────────────────────────────────── */
QStatusBar {
    background: #007acc;
    color: #fff;
    font-size: 11px;
}
QStatusBar QLabel {
    color: #fff;
    background: transparent;
}

/* ── Splitter ────────────────────────────────────────────────────────────── */
QSplitter::handle {
    background: #3a3a3a;
}
QSplitter::handle:horizontal {
    width: 4px;
}

/* ── Scroll bars ─────────────────────────────────────────────────────────── */
QScrollBar:vertical {
    background: #1e1e1e;
    width: 10px;
    border: none;
}
QScrollBar::handle:vertical {
    background: #424242;
    border-radius: 4px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover {
    background: #686868;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal {
    background: #1e1e1e;
    height: 10px;
    border: none;
}
QScrollBar::handle:horizontal {
    background: #424242;
    border-radius: 4px;
    min-width: 20px;
}
QScrollBar::handle:horizontal:hover { background: #686868; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

/* ── Push buttons ────────────────────────────────────────────────────────── */
QPushButton {
    background: #2d2d2d;
    border: 1px solid #555;
    border-radius: 4px;
    padding: 4px 12px;
    color: #ccc;
}
QPushButton:hover {
    background: #3c3c3c;
    border-color: #777;
}
QPushButton:pressed {
    background: #0e639c;
    color: #fff;
}
QPushButton:disabled {
    color: #555;
    border-color: #3a3a3a;
}

/* ── Annotation list ─────────────────────────────────────────────────────── */
QListWidget#annotationList {
    background: #252526;
    border: 1px solid #3a3a3a;
    border-radius: 4px;
    alternate-background-color: #2a2a2a;
}
QListWidget#annotationList::item:selected {
    background: #0e639c;
    color: #fff;
}
QListWidget#annotationList::item:hover {
    background: #37373d;
}

/* ── Preview cards ───────────────────────────────────────────────────────── */
QFrame#previewCard {
    background: #252526;
    border: 1px solid #3a3a3a;
    border-radius: 6px;
}

QLabel#previewTitle {
    color: #00c8ff;
    font-weight: bold;
    font-size: 11px;
}
QLabel#previewInfo {
    color: #888;
    font-size: 10px;
}

/* ── Panel header ────────────────────────────────────────────────────────── */
QLabel#panelHeader {
    color: #00c8ff;
    font-weight: bold;
    font-size: 12px;
}

/* ── Stats ──────────────────────────────────────────────────────────────── */
QLabel#statsLabel {
    color: #aaa;
    font-size: 10px;
}

/* ── Input fields ───────────────────────────────────────────────────────── */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background: #3c3c3c;
    border: 1px solid #555;
    border-radius: 3px;
    padding: 2px 6px;
    color: #ddd;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border-color: #007acc;
}

QComboBox::drop-down {
    border: none;
}
QComboBox QAbstractItemView {
    background: #2d2d2d;
    border: 1px solid #555;
    selection-background-color: #0e639c;
}

/* ── Dialog boxes ────────────────────────────────────────────────────────── */
QDialog {
    background: #1e1e1e;
}

/* ── Progress bars ───────────────────────────────────────────────────────── */
QProgressBar {
    background: #3c3c3c;
    border: 1px solid #555;
    border-radius: 4px;
    text-align: center;
    color: #fff;
    font-size: 11px;
}
QProgressBar::chunk {
    background: #007acc;
    border-radius: 4px;
}

/* ── Navigation arrows ──────────────────────────────────────────────────── */
QPushButton#navBtn {
    background: #2d2d2d;
    border: 1px solid #444;
    border-radius: 20px;
    min-width: 36px;
    min-height: 36px;
    font-size: 16px;
    padding: 0;
}
QPushButton#navBtn:hover {
    background: #0e639c;
    color: #fff;
}

/* ── Image index label ──────────────────────────────────────────────────── */
QLabel#imageIndexLabel {
    color: #aaa;
    font-size: 13px;
}
QLabel#filenameLabel {
    color: #ddd;
    font-weight: bold;
    font-size: 12px;
}
"""
