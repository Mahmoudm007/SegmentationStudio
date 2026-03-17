"""
app/widgets/annotation_list.py
--------------------------------
Side-panel widget showing all AnnotationObjects for the current image.
Supports selection, visibility toggle, rename, and delete.
"""

from __future__ import annotations

from typing import Optional, Callable

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui  import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QListWidget,
                                QListWidgetItem, QPushButton, QLabel,
                                QInputDialog, QSizePolicy, QFrame)

from app.models.annotation import AnnotationObject, ImageAnnotation, AnnotationStatus


def _make_color_icon(color: tuple) -> QIcon:
    """Small colored square icon for the object list."""
    px = QPixmap(14, 14)
    px.fill(QColor(*color))
    return QIcon(px)


class AnnotationListWidget(QWidget):
    """
    Displays annotation objects for one image.

    Signals
    -------
    objectSelected(str)    — obj_id of the selected object ('' if none)
    objectVisibilityChanged(str, bool)
    objectDeleteRequested(str)
    objectRenamed(str, str) — (obj_id, new_name)
    """

    objectSelected           = Signal(str)
    objectVisibilityChanged  = Signal(str, bool)
    objectDeleteRequested    = Signal(str)
    objectRenamed            = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)

        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(4)

        # Header
        hdr = QHBoxLayout()
        lbl = QLabel("Annotation Objects")
        lbl.setObjectName("panelHeader")
        hdr.addWidget(lbl)
        hdr.addStretch()
        root.addLayout(hdr)

        # List
        self._list = QListWidget()
        self._list.setObjectName("annotationList")
        self._list.setAlternatingRowColors(True)
        self._list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self._list.itemSelectionChanged.connect(self._on_selection_changed)
        self._list.itemDoubleClicked.connect(self._on_item_double_clicked)
        root.addWidget(self._list)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(4)

        self._btn_vis    = QPushButton("👁")
        self._btn_vis.setToolTip("Toggle visibility of selected object")
        self._btn_vis.setFixedWidth(36)
        self._btn_vis.clicked.connect(self._toggle_visibility)

        self._btn_rename = QPushButton("✏")
        self._btn_rename.setToolTip("Rename selected object")
        self._btn_rename.setFixedWidth(36)
        self._btn_rename.clicked.connect(self._rename_selected)

        self._btn_delete = QPushButton("🗑")
        self._btn_delete.setToolTip("Delete selected object")
        self._btn_delete.setFixedWidth(36)
        self._btn_delete.clicked.connect(self._delete_selected)

        btn_row.addWidget(self._btn_vis)
        btn_row.addWidget(self._btn_rename)
        btn_row.addWidget(self._btn_delete)
        btn_row.addStretch()
        root.addLayout(btn_row)

        # Stats label
        self._stats_label = QLabel("")
        self._stats_label.setObjectName("statsLabel")
        self._stats_label.setWordWrap(True)
        root.addWidget(self._stats_label)

        # Internal mapping: row → obj_id
        self._id_map: dict[int, str] = {}
        self._annotation: Optional[ImageAnnotation] = None

    # ── Public API ────────────────────────────────────────────────────────────

    def load_annotation(self, annotation: Optional[ImageAnnotation]) -> None:
        """Populate the list from an ImageAnnotation."""
        self._annotation = annotation
        self._list.blockSignals(True)
        self._list.clear()
        self._id_map.clear()

        if annotation:
            for i, obj in enumerate(annotation.objects):
                self._add_item(i, obj)
            area = annotation.total_area_pixels
            n    = len(annotation.closed_objects)
            self._stats_label.setText(
                f"{len(annotation.objects)} object(s) | {n} closed | "
                f"Total area: {int(area):,} px²")
        else:
            self._stats_label.setText("")

        self._list.blockSignals(False)

    def select_object(self, obj_id: str) -> None:
        """Programmatically select an item by object ID."""
        for row, oid in self._id_map.items():
            if oid == obj_id:
                self._list.setCurrentRow(row)
                return

    def refresh_item(self, obj_id: str) -> None:
        """Update a single item's display (e.g. after name/visibility change)."""
        if not self._annotation:
            return
        obj = self._annotation.get_object(obj_id)
        if obj is None:
            return
        for row, oid in self._id_map.items():
            if oid == obj_id:
                item = self._list.item(row)
                if item:
                    self._configure_item(item, obj)
                break

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _add_item(self, index: int, obj: AnnotationObject) -> None:
        item = QListWidgetItem()
        self._configure_item(item, obj)
        self._list.addItem(item)
        self._id_map[index] = obj.id

    def _configure_item(self, item: QListWidgetItem, obj: AnnotationObject) -> None:
        state   = "✓" if obj.closed else "…"
        visible = "" if obj.visible else " 🚫"
        sub_tag = " [hole]" if obj.subtractive else ""
        area    = int(obj.area_pixels)
        item.setText(f"  {state}  {obj.name}{visible}{sub_tag}  ({area:,} px²)")
        item.setIcon(_make_color_icon(obj.color))
        item.setData(Qt.ItemDataRole.UserRole, obj.id)
        if not obj.visible:
            item.setForeground(QColor(120, 120, 120))
        else:
            item.setForeground(QColor(220, 220, 220))

    def _selected_obj_id(self) -> Optional[str]:
        items = self._list.selectedItems()
        if not items:
            return None
        return items[0].data(Qt.ItemDataRole.UserRole)

    def _on_selection_changed(self) -> None:
        obj_id = self._selected_obj_id()
        self.objectSelected.emit(obj_id or "")

    def _on_item_double_clicked(self, item: QListWidgetItem) -> None:
        self._rename_selected()

    def _toggle_visibility(self) -> None:
        obj_id = self._selected_obj_id()
        if obj_id is None or not self._annotation:
            return
        obj = self._annotation.get_object(obj_id)
        if obj:
            obj.visible = not obj.visible
            self.refresh_item(obj_id)
            self.objectVisibilityChanged.emit(obj_id, obj.visible)

    def _rename_selected(self) -> None:
        obj_id = self._selected_obj_id()
        if obj_id is None or not self._annotation:
            return
        obj = self._annotation.get_object(obj_id)
        if obj is None:
            return
        new_name, ok = QInputDialog.getText(
            self, "Rename Object", "New name:", text=obj.name)
        if ok and new_name.strip():
            obj.name = new_name.strip()
            self.refresh_item(obj_id)
            self.objectRenamed.emit(obj_id, new_name.strip())

    def _delete_selected(self) -> None:
        obj_id = self._selected_obj_id()
        if obj_id:
            self.objectDeleteRequested.emit(obj_id)
