"""
app/ui/main_window.py
-----------------------
Root window of the Ponding Segmentation Studio.

Layout
------
  ┌─ QMainWindow ─────────────────────────────────────────────────────────┐
  │  QMenuBar                                                              │
  │  QToolBar                                                              │
  │  ┌── QSplitter(H) ──────────────────────────────────────────────────┐ │
  │  │  ┌── left panel (QWidget) ──────────────────────────────────────┐│ │
  │  │  │  filename label + status badge                                ││ │
  │  │  │  ImageCanvas                                                  ││ │
  │  │  │  nav arrows + image index label + filter combo                ││ │
  │  │  └─────────────────────────────────────────────────────────────┘│ │
  │  │  ┌── right panel (QSplitter V) ─────────────────────────────────┐│ │
  │  │  │  AnnotationListWidget                                         ││ │
  │  │  │  PreviewPanel                                                 ││ │
  │  │  └─────────────────────────────────────────────────────────────┘│ │
  │  └──────────────────────────────────────────────────────────────────┘ │
  │  AppStatusBar                                                          │
  └───────────────────────────────────────────────────────────────────────┘
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from PySide6.QtCore  import Qt, QTimer, QPointF, Signal, Slot
from PySide6.QtGui   import (QAction, QKeySequence, QShortcut, QColor,
                              QCloseEvent)
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QPushButton, QLabel, QComboBox, QMessageBox, QToolBar, QSizePolicy,
    QApplication, QProgressDialog, QFrame,
)

from app.utils.config      import get_config, save_config
from app.models.annotation import (AnnotationObject, AnnotationStatus,
                                    ImageAnnotation, PolygonPoint)
from app.models.project    import Project
from app.core.mask_generator    import MaskGenerator
from app.core.image_processor   import ImageProcessor
from app.core.annotation_manager import (
    AnnotationManager, AddPointCommand, ClosePolygonCommand,
    AddObjectCommand, DeleteObjectCommand, MoveVertexCommand,
    ClearAllObjectsCommand,
)
from app.services.image_loader      import ImageLoader
from app.services.persistence_service import PersistenceService
from app.services.export_service    import ExportService

from app.widgets.image_canvas    import ImageCanvas
from app.widgets.preview_panel   import PreviewPanel
from app.widgets.annotation_list import AnnotationListWidget
from app.widgets.status_bar      import AppStatusBar
from app.widgets.magnifier       import MagnifierOverlay

from app.ui.dialogs import (
    FolderPickerDialog, JumpToImageDialog, PreferencesDialog,
    AnnotationStatsDialog, ExportProgressDialog, AboutDialog,
)


class MainWindow(QMainWindow):
    """Root application window."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ponding Segmentation Studio")
        self.setMinimumSize(1200, 720)
        self._cfg = get_config()

        # Application state
        self._project:         Optional[Project]             = None
        self._current_index:   int                           = 0
        self._current_image:   Optional[np.ndarray]          = None   # BGR
        self._current_ann:     Optional[ImageAnnotation]     = None
        self._active_obj:      Optional[AnnotationObject]    = None   # polygon being drawn
        self._ann_mgr          = AnnotationManager(on_change=self._on_ann_changed)

        # Build UI
        self._build_ui()
        self._build_menu()
        self._build_shortcuts()

        # Autosave timer
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setInterval(self._cfg.autosave_interval_sec * 1000)
        self._autosave_timer.timeout.connect(self._autosave)
        if self._cfg.autosave_enabled:
            self._autosave_timer.start()

        # Status update timer (for dynamic autosave label)
        self._status_timer = QTimer(self)
        self._status_timer.setInterval(5000)
        self._status_timer.timeout.connect(lambda: self._status_bar.set_autosave_text(""))
        self._status_timer.start()

    # ═════════════════════════════════════════════════════════════════════════
    # UI construction
    # ═════════════════════════════════════════════════════════════════════════

    def _build_ui(self) -> None:
        # ── Status bar ────────────────────────────────────────────────────────
        self._status_bar = AppStatusBar()
        self.setStatusBar(self._status_bar)

        # ── Magnifier overlay ─────────────────────────────────────────────────
        self._magnifier = MagnifierOverlay()

        # ── Canvas ────────────────────────────────────────────────────────────
        self._canvas = ImageCanvas()
        self._canvas.pointAdded.connect(self._on_point_added)
        self._canvas.polygonClosed.connect(self._on_polygon_closed)
        self._canvas.vertexMoved.connect(self._on_vertex_moved)
        self._canvas.canvasMouseMoved.connect(self._on_canvas_mouse_moved)
        self._canvas.zoomChanged.connect(self._on_zoom_changed)

        # ── Left panel ────────────────────────────────────────────────────────
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(4)

        # Top info bar
        info_bar = QHBoxLayout()
        info_bar.setContentsMargins(6, 2, 6, 2)
        self._filename_label = QLabel("No image loaded")
        self._filename_label.setObjectName("filenameLabel")
        self._filename_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._status_badge_label = QLabel("")
        self._status_badge_label.setFixedWidth(110)
        self._status_badge_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_badge_label.setStyleSheet(
            "background: #555; color: #fff; border-radius: 4px; padding: 2px 6px;")
        info_bar.addWidget(self._filename_label)
        info_bar.addWidget(self._status_badge_label)
        left_layout.addLayout(info_bar)

        left_layout.addWidget(self._canvas, stretch=1)

        # Navigation bar
        nav_bar = QHBoxLayout()
        nav_bar.setContentsMargins(6, 2, 6, 4)
        nav_bar.setSpacing(8)

        self._prev_btn = QPushButton("◀")
        self._prev_btn.setObjectName("navBtn")
        self._prev_btn.setToolTip("Previous image  (←)")
        self._prev_btn.clicked.connect(self._go_prev)

        self._img_index_label = QLabel("–")
        self._img_index_label.setObjectName("imageIndexLabel")
        self._img_index_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img_index_label.setMinimumWidth(100)

        self._next_btn = QPushButton("▶")
        self._next_btn.setObjectName("navBtn")
        self._next_btn.setToolTip("Next image  (→)")
        self._next_btn.clicked.connect(self._go_next)

        self._filter_combo = QComboBox()
        self._filter_combo.addItems(["All images", "Annotated", "Unannotated"])
        self._filter_combo.setFixedWidth(130)
        self._filter_combo.currentIndexChanged.connect(self._on_filter_changed)

        self._jump_btn = QPushButton("Jump…")
        self._jump_btn.setToolTip("Jump to image by index")
        self._jump_btn.clicked.connect(self._jump_to_image)

        nav_bar.addWidget(self._prev_btn)
        nav_bar.addWidget(self._img_index_label)
        nav_bar.addWidget(self._next_btn)
        nav_bar.addStretch()
        nav_bar.addWidget(QLabel("Filter:"))
        nav_bar.addWidget(self._filter_combo)
        nav_bar.addWidget(self._jump_btn)
        left_layout.addLayout(nav_bar)

        # ── Right panel ───────────────────────────────────────────────────────
        right_splitter = QSplitter(Qt.Orientation.Vertical)

        self._ann_list = AnnotationListWidget()
        self._ann_list.setMinimumHeight(140)
        self._ann_list.objectSelected.connect(self._on_object_selected)
        self._ann_list.objectVisibilityChanged.connect(self._on_object_visibility)
        self._ann_list.objectDeleteRequested.connect(self._delete_object)
        self._ann_list.objectRenamed.connect(self._on_object_renamed)

        self._preview = PreviewPanel()

        right_splitter.addWidget(self._ann_list)
        right_splitter.addWidget(self._preview)
        right_splitter.setSizes([180, 600])

        right_container = QWidget()
        right_container.setMinimumWidth(280)
        right_container.setMaximumWidth(380)
        rl = QVBoxLayout(right_container)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(right_splitter)

        # ── Main splitter ─────────────────────────────────────────────────────
        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        main_splitter.addWidget(left)
        main_splitter.addWidget(right_container)
        main_splitter.setSizes([1000, 320])
        main_splitter.setCollapsible(0, False)
        main_splitter.setCollapsible(1, False)

        self.setCentralWidget(main_splitter)

        # ── Toolbar ───────────────────────────────────────────────────────────
        self._toolbar = QToolBar("Main Toolbar")
        self._toolbar.setMovable(False)
        self._toolbar.setObjectName("mainToolbar")
        self.addToolBar(self._toolbar)
        self._build_toolbar()

    def _build_toolbar(self) -> None:
        tb = self._toolbar

        self._act_open   = tb.addAction("📂 Open Folder")
        self._act_open.setToolTip("Open image folder  (Ctrl+O)")
        self._act_open.triggered.connect(self._open_folder)

        self._act_save   = tb.addAction("💾 Save")
        self._act_save.setToolTip("Export current image  (Ctrl+S)")
        self._act_save.triggered.connect(self._export_current)

        self._act_save_all = tb.addAction("💾 All")
        self._act_save_all.setToolTip("Export all annotated images  (Ctrl+Shift+S)")
        self._act_save_all.triggered.connect(self._export_all)

        tb.addSeparator()

        self._act_undo = tb.addAction("↩ Undo")
        self._act_undo.setToolTip("Undo  (Ctrl+Z)")
        self._act_undo.triggered.connect(self._undo)

        self._act_redo = tb.addAction("↪ Redo")
        self._act_redo.setToolTip("Redo  (Ctrl+Y)")
        self._act_redo.triggered.connect(self._redo)

        tb.addSeparator()

        self._act_new_obj = tb.addAction("✚ New Object")
        self._act_new_obj.setToolTip("Start a new polygon object")
        self._act_new_obj.triggered.connect(self._start_new_object)

        self._act_cancel = tb.addAction("✖ Cancel")
        self._act_cancel.setToolTip("Cancel in-progress polygon  (Escape)")
        self._act_cancel.triggered.connect(self._cancel_active)

        self._act_del = tb.addAction("🗑 Delete")
        self._act_del.setToolTip("Delete selected object  (Del)")
        self._act_del.triggered.connect(
            lambda: self._delete_object(self._canvas._selected_obj_id or ""))

        self._act_clear = tb.addAction("🗑 Clear All")
        self._act_clear.setToolTip("Delete ALL objects on current image")
        self._act_clear.triggered.connect(self._clear_all_objects)

        tb.addSeparator()

        self._act_mode_draw = tb.addAction("✏ Draw")
        self._act_mode_draw.setCheckable(True)
        self._act_mode_draw.setChecked(True)
        self._act_mode_draw.setToolTip("Draw mode (polygon vertices)")
        self._act_mode_draw.triggered.connect(lambda: self._set_mode("draw"))

        self._act_mode_edit = tb.addAction("⬤ Edit")
        self._act_mode_edit.setCheckable(True)
        self._act_mode_edit.setToolTip("Edit mode (drag vertices)")
        self._act_mode_edit.triggered.connect(lambda: self._set_mode("edit"))

        tb.addSeparator()

        self._act_magnifier = tb.addAction("🔍 Magnifier")
        self._act_magnifier.setCheckable(True)
        self._act_magnifier.setChecked(self._cfg.magnifier_enabled)
        self._act_magnifier.setToolTip("Toggle magnifier  (M)")
        self._act_magnifier.triggered.connect(self._toggle_magnifier)

        self._act_fit = tb.addAction("⊞ Fit")
        self._act_fit.setToolTip("Fit image to window  (Space)")
        self._act_fit.triggered.connect(self._canvas.fit_to_window)

        self._act_zoom1 = tb.addAction("1:1")
        self._act_zoom1.setToolTip("Actual size  (1)")
        self._act_zoom1.triggered.connect(self._canvas.zoom_1_to_1)

        tb.addSeparator()

        self._act_prefs = tb.addAction("⚙ Settings")
        self._act_prefs.setToolTip("Preferences")
        self._act_prefs.triggered.connect(self._open_preferences)

    def _build_menu(self) -> None:
        mb = self.menuBar()

        # File menu
        file_menu = mb.addMenu("&File")
        file_menu.addAction("Open Folder…", self._open_folder, QKeySequence("Ctrl+O"))
        file_menu.addSeparator()
        file_menu.addAction("Export Current Image", self._export_current, QKeySequence("Ctrl+S"))
        file_menu.addAction("Export All Annotated", self._export_all,
                            QKeySequence("Ctrl+Shift+S"))
        file_menu.addSeparator()
        file_menu.addAction("Save Annotations", self._save_project, QKeySequence("Ctrl+Shift+Z"))
        file_menu.addSeparator()
        file_menu.addAction("Preferences…", self._open_preferences)
        file_menu.addSeparator()
        file_menu.addAction("Exit", self.close)

        # View menu
        view_menu = mb.addMenu("&View")
        view_menu.addAction("Fit to Window", self._canvas.fit_to_window, QKeySequence("Space"))
        view_menu.addAction("1:1 Zoom",      self._canvas.zoom_1_to_1,  QKeySequence("1"))
        view_menu.addAction("Zoom In",       self._canvas.zoom_in,      QKeySequence("+"))
        view_menu.addAction("Zoom Out",      self._canvas.zoom_out,     QKeySequence("-"))

        # Annotation menu
        ann_menu = mb.addMenu("&Annotation")
        ann_menu.addAction("New Object",      self._start_new_object, QKeySequence("N"))
        ann_menu.addAction("Cancel Drawing",  self._cancel_active,   QKeySequence("Escape"))
        ann_menu.addAction("Delete Selected", lambda: self._delete_object(""), QKeySequence("Delete"))
        ann_menu.addAction("Clear All",       self._clear_all_objects)
        ann_menu.addSeparator()
        ann_menu.addAction("Statistics…",     self._show_stats)

        # Help menu
        help_menu = mb.addMenu("&Help")
        help_menu.addAction("About…", self._show_about)

    def _build_shortcuts(self) -> None:
        def sh(keys, fn):
            s = QShortcut(QKeySequence(keys), self)
            s.activated.connect(fn)

        sh("Ctrl+Z",    self._undo)
        sh("Ctrl+Y",    self._redo)
        sh("Left",      self._go_prev)
        sh("Right",     self._go_next)
        sh("Space",     self._canvas.fit_to_window)
        sh("+",         self._canvas.zoom_in)
        sh("-",         self._canvas.zoom_out)
        sh("1",         self._canvas.zoom_1_to_1)
        sh("M",         self._toggle_magnifier)
        sh("N",         self._start_new_object)
        sh("Escape",    self._cancel_active)
        sh("Delete",    self._delete_selected_via_shortcut)
        sh("Ctrl+S",    self._export_current)
        sh("Ctrl+Shift+S", self._export_all)

    # ═════════════════════════════════════════════════════════════════════════
    # Folder & project loading
    # ═════════════════════════════════════════════════════════════════════════

    def _open_folder(self) -> None:
        dlg = FolderPickerDialog(self, last_folder=self._cfg.last_folder)
        if dlg.exec() != FolderPickerDialog.DialogCode.Accepted:
            return
        folder = dlg.selected_folder
        if not folder:
            return
        self._cfg.recursive_scan = dlg.recursive
        self._load_folder(folder)

    def _load_folder(self, folder: str) -> None:
        try:
            paths = ImageLoader.scan(folder, self._cfg.recursive_scan)
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return

        if not paths:
            QMessageBox.warning(
                self, "No Images Found",
                f"No supported images found in:\n{folder}\n\n"
                "Supported: .jpg .jpeg .png .bmp .tif .tiff")
            return

        # Check for existing project
        project = PersistenceService.load(folder)
        if project is None:
            project = Project(folder=folder, image_paths=paths)
        else:
            # Merge: update image list (user may have added/removed images)
            project.image_paths = paths
            project.mark_clean()

        self._project = project
        self._current_index = max(
            0, min(project.session.current_index, len(paths) - 1))
        self._cfg.last_folder = folder
        save_config()
        self._ann_mgr.reset()

        self._update_nav_ui()
        self._load_current_image()

        self.setWindowTitle(f"Ponding Segmentation Studio — {Path(folder).name}")

    # ═════════════════════════════════════════════════════════════════════════
    # Image navigation
    # ═════════════════════════════════════════════════════════════════════════

    def _go_prev(self) -> None:
        self._navigate(-1)

    def _go_next(self) -> None:
        self._navigate(1)

    def _navigate(self, delta: int) -> None:
        if not self._project:
            return
        mode = ["all", "annotated", "unannotated"][self._filter_combo.currentIndex()]
        indices = self._project.filtered_indices(mode)
        if not indices:
            return
        try:
            pos = indices.index(self._current_index)
        except ValueError:
            pos = 0
        new_pos = (pos + delta) % len(indices)
        target = indices[new_pos]
        if target == self._current_index:
            return
        self._save_session_state()
        self._current_index = target
        self._ann_mgr.reset()
        self._load_current_image()

    def _jump_to_image(self) -> None:
        if not self._project:
            return
        dlg = JumpToImageDialog(self, total=self._project.image_count,
                                current=self._current_index)
        if dlg.exec() == JumpToImageDialog.DialogCode.Accepted:
            self._current_index = min(dlg.index, self._project.image_count - 1)
            self._ann_mgr.reset()
            self._load_current_image()

    def _on_filter_changed(self) -> None:
        if not self._project:
            return
        mode = ["all", "annotated", "unannotated"][self._filter_combo.currentIndex()]
        filtered = self._project.filtered_indices(mode)
        if filtered and self._current_index not in filtered:
            self._current_index = filtered[0]
            self._load_current_image()
        self._update_nav_ui()

    # ═════════════════════════════════════════════════════════════════════════
    # Image loading
    # ═════════════════════════════════════════════════════════════════════════

    def _load_current_image(self) -> None:
        if not self._project:
            return
        path = self._project.get_image_path(self._current_index)
        if not path:
            return

        img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
        if img is None:
            QMessageBox.warning(self, "Load Error", f"Cannot read:\n{path}")
            return

        # Normalize to uint8 BGR for display
        if img.dtype != np.uint8:
            img = ImageProcessor._to_uint8(img)
        if img.ndim == 2:
            img_bgr = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        elif img.shape[2] == 4:
            img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        else:
            img_bgr = img

        self._current_image = img_bgr
        self._magnifier.set_source_image(img_bgr)
        self._canvas.load_image(img_bgr)

        # Load / create annotation
        self._current_ann = self._project.get_annotation(path)
        self._active_obj = None
        self._canvas.set_annotation(self._current_ann)
        self._canvas.fit_to_window()

        # Update status bar
        h, w = img_bgr.shape[:2]
        self._status_bar.set_image_size(w, h)

        self._update_nav_ui()
        self._update_right_panel()

    # ═════════════════════════════════════════════════════════════════════════
    # Annotation drawing callbacks
    # ═════════════════════════════════════════════════════════════════════════

    def _on_point_added(self, scene_pt: QPointF) -> None:
        """Called when a vertex is added in the canvas."""
        if self._current_ann is None:
            return
        # Lazily create a new active object if none exists
        if self._active_obj is None:
            self._start_new_object_internal()
        pt = PolygonPoint(scene_pt.x(), scene_pt.y())
        cmd = AddPointCommand(self._active_obj, pt)
        self._ann_mgr.execute(cmd)
        self._canvas.set_active_object(self._active_obj)
        self._update_ann_status()

    def _on_polygon_closed(self) -> None:
        """Called when user right-clicks to close the current polygon."""
        if self._active_obj is None or len(self._active_obj.points) < 3:
            return
        cmd = ClosePolygonCommand(self._active_obj)
        self._ann_mgr.execute(cmd)
        self._canvas.refresh_object(self._active_obj.id)
        self._canvas.cancel_active_polygon()
        self._active_obj = None
        self._update_right_panel()
        self._update_ann_status()
        self._project.mark_dirty() if self._project else None

    def _on_vertex_moved(self, obj_id: str, v_idx: int,
                          old_pt: PolygonPoint, new_pt: PolygonPoint) -> None:
        """Called when a vertex drag ends in edit mode."""
        if self._current_ann is None:
            return
        obj = self._current_ann.get_object(obj_id)
        if obj is None:
            return
        # Revert the live drag and re-apply via command (for undo)
        obj.points[v_idx] = old_pt
        cmd = MoveVertexCommand(obj, v_idx, old_pt, new_pt)
        self._ann_mgr.execute(cmd)
        self._canvas.refresh_object(obj_id)
        self._update_previews()

    def _on_ann_changed(self) -> None:
        """Called by AnnotationManager after every stack operation."""
        self._act_undo.setEnabled(self._ann_mgr.can_undo)
        self._act_redo.setEnabled(self._ann_mgr.can_redo)
        if self._project:
            self._project.mark_dirty()

    # ═════════════════════════════════════════════════════════════════════════
    # Object management
    # ═════════════════════════════════════════════════════════════════════════

    def _start_new_object(self) -> None:
        """Toolbar / shortcut: cancel current and prepare a new blank object."""
        if self._current_ann is None:
            return
        if self._active_obj and self._active_obj.points:
            self._cancel_active()
        self._start_new_object_internal()

    def _start_new_object_internal(self) -> None:
        cfg = self._cfg
        obj = AnnotationObject(color=cfg.polygon_color)
        cmd = AddObjectCommand(self._current_ann, obj)
        self._ann_mgr.execute(cmd)
        self._active_obj = obj
        self._canvas.set_active_object(obj)

    def _cancel_active(self) -> None:
        if self._active_obj is not None and self._current_ann is not None:
            # Remove the incomplete object
            self._current_ann.remove_object(self._active_obj.id)
            self._ann_mgr.reset()  # discard undo stack for partial polygon
        self._active_obj = None
        self._canvas.cancel_active_polygon()
        self._update_right_panel()

    def _delete_object(self, obj_id: str) -> None:
        if not obj_id or self._current_ann is None:
            return
        reply = QMessageBox.question(
            self, "Delete Object", "Delete selected annotation object?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        cmd = DeleteObjectCommand(self._current_ann, obj_id)
        self._ann_mgr.execute(cmd)
        if self._active_obj and self._active_obj.id == obj_id:
            self._active_obj = None
        self._canvas.refresh_all()
        self._update_right_panel()
        self._update_ann_status()

    def _delete_selected_via_shortcut(self) -> None:
        obj_id = self._canvas._selected_obj_id or ""
        if obj_id:
            self._delete_object(obj_id)

    def _clear_all_objects(self) -> None:
        if self._current_ann is None:
            return
        reply = QMessageBox.question(
            self, "Clear All", "Delete ALL annotation objects on this image?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        cmd = ClearAllObjectsCommand(self._current_ann)
        self._ann_mgr.execute(cmd)
        self._active_obj = None
        self._canvas.cancel_active_polygon()
        self._canvas.refresh_all()
        self._update_right_panel()
        self._update_ann_status()

    def _on_object_selected(self, obj_id: str) -> None:
        self._canvas.set_selected_object(obj_id or None)

    def _on_object_visibility(self, obj_id: str, visible: bool) -> None:
        self._canvas.refresh_object(obj_id)
        self._update_previews()

    def _on_object_renamed(self, obj_id: str, new_name: str) -> None:
        pass  # name is already updated on the model; nothing else needed

    # ═════════════════════════════════════════════════════════════════════════
    # Undo / Redo
    # ═════════════════════════════════════════════════════════════════════════

    def _undo(self) -> None:
        if self._ann_mgr.undo():
            # If active polygon undo: sync draft points
            if self._active_obj:
                self._canvas.set_active_object(self._active_obj)
            self._canvas.refresh_all()
            self._update_right_panel()
            self._update_ann_status()

    def _redo(self) -> None:
        if self._ann_mgr.redo():
            if self._active_obj:
                self._canvas.set_active_object(self._active_obj)
            self._canvas.refresh_all()
            self._update_right_panel()
            self._update_ann_status()

    # ═════════════════════════════════════════════════════════════════════════
    # Previews
    # ═════════════════════════════════════════════════════════════════════════

    def _update_previews(self) -> None:
        if self._current_image is None or self._current_ann is None:
            self._preview.clear_previews()
            return
        if not self._current_ann.closed_objects:
            self._preview.clear_previews()
            return
        h, w = self._current_image.shape[:2]
        mask    = MaskGenerator.generate(self._current_ann, (h, w))
        roi     = ImageProcessor.make_roi(self._current_image, mask)
        roi_bg  = ImageProcessor.make_roi_background(self._current_image, mask)
        overlay = ImageProcessor.make_overlay(
            self._current_image, self._current_ann,
            color=self._cfg.overlay_color,
            thickness=self._cfg.overlay_thickness,
            fill_alpha=0.2,
        )
        area = self._current_ann.total_area_pixels
        self._preview.update_previews(roi, roi_bg, overlay, area)

    # ═════════════════════════════════════════════════════════════════════════
    # Export
    # ═════════════════════════════════════════════════════════════════════════

    def _export_current(self) -> None:
        if self._current_ann is None or self._project is None:
            return
        if not self._current_ann.closed_objects:
            QMessageBox.information(
                self, "Nothing to Export",
                "Draw and close at least one polygon before exporting.")
            return
        path    = self._project.get_image_path(self._current_index)
        out_root = ExportService.output_root_for(self._project.folder)
        result = ExportService.export_image(
            path, self._current_ann, out_root,
            overlay_color=self._cfg.overlay_color,
            overlay_thickness=self._cfg.overlay_thickness,
            fill_alpha=0.2,
            save_mask=self._cfg.export_mask,
            save_json=self._cfg.export_json,
        )
        if result["success"]:
            self._update_ann_status()
            self._save_project()
            QMessageBox.information(
                self, "Export Complete",
                f"Exported to:\n{out_root}")
        else:
            QMessageBox.critical(self, "Export Failed", result.get("error", "Unknown error"))

    def _export_all(self) -> None:
        if self._project is None:
            return
        out_root  = ExportService.output_root_for(self._project.folder)
        annotated = [
            p for p in self._project.image_paths
            if self._project.annotations.get(p) and
               self._project.annotations[p].closed_objects
        ]
        if not annotated:
            QMessageBox.information(self, "Nothing to Export",
                "No annotated images with closed polygons found.")
            return

        dlg = ExportProgressDialog(self, total=len(annotated))

        def progress_cb(i, total, path):
            dlg.update_progress(i, total, path)

        summary = ExportService.export_all(
            self._project.image_paths,
            self._project.annotations,
            out_root,
            overlay_color=self._cfg.overlay_color,
            overlay_thickness=self._cfg.overlay_thickness,
            fill_alpha=0.2,
            save_mask=self._cfg.export_mask,
            save_json=self._cfg.export_json,
            progress_callback=progress_cb,
        )
        dlg.finish(summary)
        self._save_project()
        self._update_ann_status()

    # ═════════════════════════════════════════════════════════════════════════
    # Persistence
    # ═════════════════════════════════════════════════════════════════════════

    def _save_project(self) -> None:
        if self._project is None:
            return
        self._save_session_state()
        try:
            PersistenceService.save(self._project)
            self._status_bar.set_autosave_text("✓ Saved")
        except Exception as exc:
            self._status_bar.set_autosave_text("✗ Save error")
            print(f"[Save] {exc}")

    def _autosave(self) -> None:
        if self._project and self._project.dirty:
            self._save_project()
            self._status_bar.set_autosave_text("✓ Autosaved")

    def _save_session_state(self) -> None:
        if self._project:
            self._project.session.current_index = self._current_index
            self._project.session.zoom          = self._canvas.get_zoom()

    # ═════════════════════════════════════════════════════════════════════════
    # UI helpers
    # ═════════════════════════════════════════════════════════════════════════

    def _update_nav_ui(self) -> None:
        if not self._project:
            self._img_index_label.setText("–")
            self._prev_btn.setEnabled(False)
            self._next_btn.setEnabled(False)
            return
        n = self._project.image_count
        self._img_index_label.setText(f"{self._current_index + 1} / {n}")
        self._prev_btn.setEnabled(n > 0)
        self._next_btn.setEnabled(n > 0)

        path = self._project.get_image_path(self._current_index)
        self._filename_label.setText(Path(path).name if path else "–")

    def _update_right_panel(self) -> None:
        self._ann_list.load_annotation(self._current_ann)
        self._update_previews()

    def _update_ann_status(self) -> None:
        if self._current_ann is None:
            return
        self._current_ann._refresh_status()
        status = self._current_ann.status
        self._status_bar.set_annotation_status(status)
        colors = {
            AnnotationStatus.NOT_ANNOTATED: ("#888", "Not Annotated"),
            AnnotationStatus.IN_PROGRESS:   ("#f0a500", "In Progress"),
            AnnotationStatus.ANNOTATED:     ("#3cb371", "Annotated"),
            AnnotationStatus.EXPORTED:      ("#4da6ff", "Exported"),
        }
        color, text = colors.get(status, ("#555", "–"))
        self._status_badge_label.setText(text)
        self._status_badge_label.setStyleSheet(
            f"background: {color}; color: #fff; border-radius: 4px; padding: 2px 6px;")
        self._ann_list.load_annotation(self._current_ann)

    def _set_mode(self, mode: str) -> None:
        self._canvas.set_mode(mode)
        self._act_mode_draw.setChecked(mode == "draw")
        self._act_mode_edit.setChecked(mode == "edit")

    def _toggle_magnifier(self) -> None:
        self._cfg.magnifier_enabled = not self._cfg.magnifier_enabled
        self._act_magnifier.setChecked(self._cfg.magnifier_enabled)
        self._magnifier.set_enabled(self._cfg.magnifier_enabled)

    # ═════════════════════════════════════════════════════════════════════════
    # Canvas signals
    # ═════════════════════════════════════════════════════════════════════════

    def _on_canvas_mouse_moved(self, scene_pt: QPointF) -> None:
        self._status_bar.set_cursor_pos(scene_pt.x(), scene_pt.y())
        if self._cfg.magnifier_enabled and self._current_image is not None:
            # Map QGraphicsView scene pos back to screen-space widget pos
            widget_pt = self._canvas.mapFromScene(scene_pt)
            self._magnifier.set_source_image(self._current_image)
            self._magnifier.update_position(self._canvas,
                                            scene_pt.x(), scene_pt.y())
            # Compute screen-space position manually for magnifier placement
            global_pt = self._canvas.mapToGlobal(widget_pt)
            self._magnifier.move(global_pt.x() + 20, global_pt.y() - 180)

    def _on_zoom_changed(self, factor: float) -> None:
        self._status_bar.set_zoom(factor)

    # ═════════════════════════════════════════════════════════════════════════
    # Preferences & dialogs
    # ═════════════════════════════════════════════════════════════════════════

    def _open_preferences(self) -> None:
        dlg = PreferencesDialog(self)
        if dlg.exec() == PreferencesDialog.DialogCode.Accepted:
            # Reload config and refresh autosave timer
            self._cfg = get_config()
            self._autosave_timer.setInterval(self._cfg.autosave_interval_sec * 1000)
            if self._cfg.autosave_enabled:
                self._autosave_timer.start()
            else:
                self._autosave_timer.stop()
            self._canvas.refresh_all()  # redraws with new colors/thickness
            self._update_previews()

    def _show_stats(self) -> None:
        if not self._project:
            return
        n_total = self._project.image_count
        n_ann   = self._project.annotated_count
        n_exp   = self._project.exported_count
        lines = [
            f"Folder: {self._project.folder}",
            f"Total images:      {n_total}",
            f"Annotated:         {n_ann}",
            f"Exported:          {n_exp}",
            f"Unannotated:       {n_total - n_ann}",
            "",
            "── Current image ──",
        ]
        if self._current_ann:
            for obj in self._current_ann.objects:
                lines.append(
                    f"  {obj.name}: {len(obj.points)} pts, "
                    f"closed={obj.closed}, area={int(obj.area_pixels)} px²")
            lines.append(f"  Total area: {int(self._current_ann.total_area_pixels)} px²")
        AnnotationStatsDialog(self, "\n".join(lines)).exec()

    def _show_about(self) -> None:
        AboutDialog(self).exec()

    # ═════════════════════════════════════════════════════════════════════════
    # Close event
    # ═════════════════════════════════════════════════════════════════════════

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._project and self._project.dirty:
            reply = QMessageBox.question(
                self, "Unsaved Changes",
                "You have unsaved annotations. Save before closing?",
                QMessageBox.StandardButton.Save |
                QMessageBox.StandardButton.Discard |
                QMessageBox.StandardButton.Cancel,
            )
            if reply == QMessageBox.StandardButton.Save:
                self._save_project()
                event.accept()
            elif reply == QMessageBox.StandardButton.Discard:
                event.accept()
            else:
                event.ignore()
                return
        save_config()
        event.accept()

    # ── Startup: prompt for folder ─────────────────────────────────────────

    def show_startup_dialog(self) -> None:
        """Open folder picker on first launch."""
        dlg = FolderPickerDialog(self, last_folder=self._cfg.last_folder)
        if dlg.exec() == FolderPickerDialog.DialogCode.Accepted and dlg.selected_folder:
            self._cfg.recursive_scan = dlg.recursive
            self._load_folder(dlg.selected_folder)
