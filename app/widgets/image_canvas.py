"""
app/widgets/image_canvas.py
---------------------------
Main drawing surface built on QGraphicsView / QGraphicsScene.

Design principles
-----------------
* The QGraphicsScene coordinate system == image-pixel coordinates.
* Zoom / pan never alter the stored polygon point values (image coords only).
* Left-click   → add vertex to the active polygon
* Right-click  → close current polygon
* Middle-drag  → pan
* Wheel        → zoom centred at cursor
* Space        → fit image to window
"""

from __future__ import annotations

import numpy as np
import cv2
from typing import Optional, List

from PySide6.QtCore import (Qt, QPointF, QRectF, Signal, QTimer)
from PySide6.QtGui  import (QPainter, QPen, QBrush, QColor, QPixmap,
                             QCursor, QImage, QPolygonF)
from PySide6.QtWidgets import (QGraphicsView, QGraphicsScene,
                                QGraphicsPixmapItem, QGraphicsEllipseItem,
                                QGraphicsLineItem, QGraphicsPolygonItem,
                                QRubberBand, QSizePolicy)

from app.models.annotation import AnnotationObject, PolygonPoint, ImageAnnotation
from app.utils.config import get_config


# ── Colour helpers ─────────────────────────────────────────────────────────────

def _qcolor(rgb: tuple, alpha: int = 255) -> QColor:
    r, g, b = rgb
    return QColor(r, g, b, alpha)


class ImageCanvas(QGraphicsView):
    """
    Interactive image viewer that supports:
    - Smooth zoom (Ctrl+Wheel or +/- keys) centred at the cursor
    - Pan (middle-mouse drag, or Space+drag)
    - Polygon drawing (left = add point, right = close polygon)
    - Vertex editing when in 'edit' mode
    - Optional magnifier overlay (handled externally via magnifier.py)

    Signals
    -------
    pointAdded(QPointF)       — new vertex added (image coords)
    polygonClosed()           — current polygon closed by right-click
    vertexMoved(str, int, QPointF, QPointF) — (obj_id, vertex_idx, old, new)
    canvasMouseMoved(QPointF) — cursor moved (image coords) for status bar / magnifier
    """

    # ── Signals ───────────────────────────────────────────────────────────────
    pointAdded        = Signal(QPointF)
    polygonClosed     = Signal()
    vertexMoved       = Signal(str, int, object, object)   # obj_id, idx, old_pt, new_pt
    canvasMouseMoved  = Signal(QPointF)
    zoomChanged       = Signal(float)                      # new zoom factor

    # ── Interaction modes ─────────────────────────────────────────────────────
    MODE_DRAW = "draw"
    MODE_EDIT = "edit"
    MODE_PAN  = "pan"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cfg = get_config()

        # Scene
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        # Rendering
        self.setRenderHints(QPainter.RenderHint.Antialiasing |
                            QPainter.RenderHint.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setBackgroundBrush(QBrush(QColor(30, 30, 30)))

        # Image item
        self._pixmap_item: Optional[QGraphicsPixmapItem] = None
        self._raw_image:   Optional[np.ndarray]          = None   # BGR full-res

        # Annotation state
        self._annotation: Optional[ImageAnnotation] = None
        self._active_obj: Optional[AnnotationObject] = None       # being drawn
        self._selected_obj_id: Optional[str] = None

        # Polygon scene items: {obj_id: {'fill': item, 'contour': item, 'verts': [items]}}
        self._poly_items: dict = {}
        # In-progress drawing items
        self._draft_points: List[QPointF] = []  # scene coords of in-progress pts
        self._draft_line_items: list = []
        self._draft_pt_items:   list = []
        self._draft_poly_item:  Optional[QGraphicsPolygonItem] = None
        self._cursor_line_item: Optional[QGraphicsLineItem] = None

        # Mouse state
        self._mode = self.MODE_DRAW
        self._panning = False
        self._pan_start = QPointF()
        self._drag_vertex: Optional[tuple] = None  # (obj_id, vertex_index, orig_pt)
        self._space_held = False

        # Zoom
        self._zoom_factor = 1.0
        self.setMouseTracking(True)

    # ═════════════════════════════════════════════════════════════════════════
    # Public API
    # ═════════════════════════════════════════════════════════════════════════

    def load_image(self, image_bgr: np.ndarray) -> None:
        """Load a new image (BGR numpy array) into the canvas."""
        self._raw_image = image_bgr
        self._scene.clear()
        self._pixmap_item = None
        self._poly_items.clear()
        self._draft_points.clear()
        self._draft_line_items.clear()
        self._draft_pt_items.clear()
        self._draft_poly_item = None
        self._cursor_line_item = None
        self._active_obj = None

        pixmap = self._numpy_to_pixmap(image_bgr)
        self._pixmap_item = QGraphicsPixmapItem(pixmap)
        self._pixmap_item.setZValue(0)
        self._scene.addItem(self._pixmap_item)
        self._scene.setSceneRect(QRectF(pixmap.rect()))

    def set_annotation(self, annotation: Optional[ImageAnnotation]) -> None:
        """Replace the displayed annotation (redraws all polygon items)."""
        self._annotation = annotation
        self._active_obj = None
        self._draft_points.clear()
        self._clear_draft()
        self._rebuild_all_poly_items()

    def set_active_object(self, obj: Optional[AnnotationObject]) -> None:
        """Set which polygon is being actively drawn."""
        self._active_obj = obj
        self._draft_points = [QPointF(p.x, p.y) for p in obj.points] if obj else []
        self._redraw_draft()

    def refresh_object(self, obj_id: str) -> None:
        """Redraw a single object's scene items after it changed."""
        self._remove_poly_items(obj_id)
        if self._annotation:
            obj = self._annotation.get_object(obj_id)
            if obj:
                self._draw_closed_object(obj)
        self._redraw_draft()

    def refresh_all(self) -> None:
        """Full redraw of all closed polygon items."""
        self._rebuild_all_poly_items()
        self._redraw_draft()

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        if mode == self.MODE_PAN:
            self.setCursor(QCursor(Qt.CursorShape.OpenHandCursor))
        elif mode == self.MODE_EDIT:
            self.setCursor(QCursor(Qt.CursorShape.CrossCursor))
        else:
            self.setCursor(QCursor(Qt.CursorShape.CrossCursor))

    def set_selected_object(self, obj_id: Optional[str]) -> None:
        self._selected_obj_id = obj_id
        self._rebuild_all_poly_items()

    def fit_to_window(self) -> None:
        """Scale view so the entire image fits within the viewport."""
        if self._pixmap_item:
            self.fitInView(self._pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)
            self._zoom_factor = self.transform().m11()
            self.zoomChanged.emit(self._zoom_factor)

    def zoom_in(self) -> None:
        self._apply_zoom(1.25)

    def zoom_out(self) -> None:
        self._apply_zoom(0.8)

    def zoom_1_to_1(self) -> None:
        self.resetTransform()
        self._zoom_factor = 1.0
        self.zoomChanged.emit(1.0)

    def get_zoom(self) -> float:
        return self._zoom_factor

    def apply_view_settings(self, brightness: int, contrast: float) -> None:
        """Recompute the displayed pixmap with brightness/contrast applied."""
        if self._raw_image is None or self._pixmap_item is None:
            return
        from app.core.image_processor import ImageProcessor
        adjusted = ImageProcessor.apply_brightness_contrast(
            self._raw_image, brightness, contrast)
        pixmap = self._numpy_to_pixmap(adjusted)
        self._pixmap_item.setPixmap(pixmap)

    def get_image_coords(self, scene_pos: QPointF) -> QPointF:
        """Pass-through — scene IS image coords in this widget."""
        return scene_pos

    def cancel_active_polygon(self) -> None:
        """Discard the in-progress polygon."""
        self._active_obj = None
        self._draft_points.clear()
        self._clear_draft()

    # ═════════════════════════════════════════════════════════════════════════
    # Mouse events
    # ═════════════════════════════════════════════════════════════════════════

    def mousePressEvent(self, event) -> None:
        scene_pos = self.mapToScene(event.position().toPoint())
        img_pos   = scene_pos  # scene coords == image coords

        if event.button() == Qt.MouseButton.MiddleButton or (
                event.button() == Qt.MouseButton.LeftButton and self._space_held):
            self._panning = True
            self._pan_start = event.position()
            self.setCursor(QCursor(Qt.CursorShape.ClosedHandCursor))

        elif event.button() == Qt.MouseButton.LeftButton:
            if self._mode == self.MODE_DRAW:
                self._handle_draw_left_click(img_pos)
            elif self._mode == self.MODE_EDIT:
                self._handle_edit_left_press(img_pos)

        elif event.button() == Qt.MouseButton.RightButton:
            if self._mode == self.MODE_DRAW:
                self.polygonClosed.emit()

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        scene_pos = self.mapToScene(event.position().toPoint())
        self.canvasMouseMoved.emit(scene_pos)

        if self._panning:
            delta = event.position() - self._pan_start
            self._pan_start = event.position()
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - int(delta.x()))
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - int(delta.y()))

        elif self._mode == self.MODE_DRAW and self._draft_points:
            # Update the rubber-band line from last point to cursor
            self._update_cursor_line(self._draft_points[-1], scene_pos)

        elif self._mode == self.MODE_EDIT and self._drag_vertex:
            self._handle_vertex_drag(scene_pos)

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.LeftButton):
            if self._panning:
                self._panning = False
                self.setCursor(QCursor(Qt.CursorShape.CrossCursor))
            if self._drag_vertex:
                obj_id, v_idx, orig_pt = self._drag_vertex
                scene_pos = self.mapToScene(event.position().toPoint())
                new_pt = PolygonPoint(scene_pos.x(), scene_pos.y())
                self.vertexMoved.emit(obj_id, v_idx, orig_pt, new_pt)
                self._drag_vertex = None
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event) -> None:
        delta = event.angleDelta().y()
        factor = 1.15 if delta > 0 else (1 / 1.15)
        self._apply_zoom(factor)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Space:
            self._space_held = True
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Space:
            self._space_held = False
        super().keyReleaseEvent(event)

    # ═════════════════════════════════════════════════════════════════════════
    # Internal drawing handlers
    # ═════════════════════════════════════════════════════════════════════════

    def _handle_draw_left_click(self, img_pos: QPointF) -> None:
        """Add a vertex to the draft polygon."""
        # Only accept clicks inside image bounds
        if self._pixmap_item:
            rect = self._pixmap_item.boundingRect()
            if not rect.contains(img_pos):
                return
        self._draft_points.append(img_pos)
        self.pointAdded.emit(img_pos)
        self._redraw_draft()

    def _handle_edit_left_press(self, img_pos: QPointF) -> None:
        """Start a vertex drag in edit mode."""
        if not self._annotation:
            return
        HIT_RADIUS = 10.0 / self._zoom_factor
        for obj in self._annotation.objects:
            if not obj.visible:
                continue
            for i, pt in enumerate(obj.points):
                dx = img_pos.x() - pt.x
                dy = img_pos.y() - pt.y
                if (dx * dx + dy * dy) ** 0.5 <= HIT_RADIUS:
                    orig = PolygonPoint(pt.x, pt.y)
                    self._drag_vertex = (obj.id, i, orig)
                    return

    def _handle_vertex_drag(self, scene_pos: QPointF) -> None:
        """Move a dragged vertex live."""
        if self._drag_vertex is None or not self._annotation:
            return
        obj_id, v_idx, _ = self._drag_vertex
        obj = self._annotation.get_object(obj_id)
        if obj and 0 <= v_idx < len(obj.points):
            obj.points[v_idx] = PolygonPoint(scene_pos.x(), scene_pos.y())
            self._remove_poly_items(obj_id)
            self._draw_closed_object(obj)

    # ═════════════════════════════════════════════════════════════════════════
    # Draft / in-progress polygon drawing
    # ═════════════════════════════════════════════════════════════════════════

    def _redraw_draft(self) -> None:
        self._clear_draft()
        if not self._draft_points:
            return

        cfg = self._cfg
        pen_color = _qcolor(cfg.active_polygon_color)
        pen = QPen(pen_color, cfg.polygon_line_thickness)
        pen.setCosmetic(True)

        # Draw connecting lines between consecutive points
        for i in range(len(self._draft_points) - 1):
            line = self._scene.addLine(
                self._draft_points[i].x(), self._draft_points[i].y(),
                self._draft_points[i + 1].x(), self._draft_points[i + 1].y(),
                pen)
            line.setZValue(10)
            self._draft_line_items.append(line)

        # Draw vertex circles
        r = cfg.vertex_radius
        brush = QBrush(_qcolor(cfg.active_polygon_color))
        for pt in self._draft_points:
            ellipse = self._scene.addEllipse(
                pt.x() - r, pt.y() - r, 2 * r, 2 * r,
                QPen(Qt.PenStyle.NoPen), brush)
            ellipse.setZValue(11)
            self._draft_pt_items.append(ellipse)

    def _update_cursor_line(self, last_pt: QPointF, cursor_pt: QPointF) -> None:
        if self._cursor_line_item:
            self._scene.removeItem(self._cursor_line_item)
        cfg = self._cfg
        pen = QPen(_qcolor(cfg.active_polygon_color, 120),
                   cfg.polygon_line_thickness)
        pen.setCosmetic(True)
        pen.setStyle(Qt.PenStyle.DashLine)
        self._cursor_line_item = self._scene.addLine(
            last_pt.x(), last_pt.y(), cursor_pt.x(), cursor_pt.y(), pen)
        self._cursor_line_item.setZValue(9)

    def _clear_draft(self) -> None:
        for item in self._draft_line_items + self._draft_pt_items:
            self._scene.removeItem(item)
        self._draft_line_items.clear()
        self._draft_pt_items.clear()
        if self._cursor_line_item:
            self._scene.removeItem(self._cursor_line_item)
            self._cursor_line_item = None

    # ═════════════════════════════════════════════════════════════════════════
    # Closed polygon scene items
    # ═════════════════════════════════════════════════════════════════════════

    def _rebuild_all_poly_items(self) -> None:
        """Remove and redraw all closed polygon items."""
        for obj_id in list(self._poly_items.keys()):
            self._remove_poly_items(obj_id)
        if not self._annotation:
            return
        for obj in self._annotation.objects:
            if obj.closed:
                self._draw_closed_object(obj)

    def _draw_closed_object(self, obj: AnnotationObject) -> None:
        if len(obj.points) < 3:
            return
        cfg = self._cfg
        selected = (obj.id == self._selected_obj_id)
        visible  = obj.visible

        items = {}
        q_poly = QPolygonF([QPointF(p.x, p.y) for p in obj.points])

        # Fill
        if cfg.show_fill and visible:
            alpha = min(cfg.polygon_fill_alpha * (2 if selected else 1), 220)
            fill_color = _qcolor(obj.color, alpha)
            fill_item = self._scene.addPolygon(
                q_poly, QPen(Qt.PenStyle.NoPen), QBrush(fill_color))
            fill_item.setZValue(2)
            items["fill"] = fill_item

        # Contour
        if cfg.show_contours and visible:
            thickness = cfg.polygon_line_thickness + (1 if selected else 0)
            contour_pen = QPen(_qcolor(obj.color), thickness)
            contour_pen.setCosmetic(True)
            contour_item = self._scene.addPolygon(
                q_poly, contour_pen, QBrush(Qt.BrushStyle.NoBrush))
            contour_item.setZValue(3)
            items["contour"] = contour_item

        # Vertex handles
        vert_items = []
        if cfg.show_vertices and visible:
            r = cfg.vertex_radius
            v_pen = QPen(_qcolor(obj.color))
            v_pen.setCosmetic(True)
            v_brush = QBrush(QColor(255, 255, 255, 200))
            for pt in obj.points:
                v = self._scene.addEllipse(pt.x - r, pt.y - r, 2*r, 2*r,
                                           v_pen, v_brush)
                v.setZValue(4)
                vert_items.append(v)
        items["verts"] = vert_items

        self._poly_items[obj.id] = items

    def _remove_poly_items(self, obj_id: str) -> None:
        if obj_id not in self._poly_items:
            return
        items = self._poly_items.pop(obj_id)
        for key in ("fill", "contour"):
            if key in items:
                self._scene.removeItem(items[key])
        for v in items.get("verts", []):
            self._scene.removeItem(v)

    # ═════════════════════════════════════════════════════════════════════════
    # Zoom helpers
    # ═════════════════════════════════════════════════════════════════════════

    def _apply_zoom(self, factor: float) -> None:
        new_zoom = self._zoom_factor * factor
        new_zoom = max(0.02, min(new_zoom, 50.0))
        actual_factor = new_zoom / self._zoom_factor
        self._zoom_factor = new_zoom
        self.scale(actual_factor, actual_factor)
        self.zoomChanged.emit(self._zoom_factor)

    # ═════════════════════════════════════════════════════════════════════════
    # Image conversion
    # ═════════════════════════════════════════════════════════════════════════

    @staticmethod
    def _numpy_to_pixmap(img: np.ndarray) -> QPixmap:
        """Convert a BGR or grayscale uint8 numpy array to QPixmap."""
        if img.ndim == 2:
            h, w = img.shape
            q_img = QImage(img.data, w, h, w, QImage.Format.Format_Grayscale8)
        elif img.shape[2] == 4:
            h, w = img.shape[:2]
            rgb = cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA)
            q_img = QImage(rgb.data, w, h, w * 4, QImage.Format.Format_RGBA8888)
        else:
            h, w = img.shape[:2]
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            q_img = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888)
        return QPixmap.fromImage(q_img.copy())  # .copy() detaches from numpy buffer
