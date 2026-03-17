"""
app/core/annotation_manager.py
-------------------------------
Undo/redo command stack for all annotation mutations.
Uses the Command pattern: each operation is a reversible Command object.
"""

from __future__ import annotations

from typing import List, Optional, Callable
from app.models.annotation import AnnotationObject, ImageAnnotation, PolygonPoint


# ── Base command ──────────────────────────────────────────────────────────────

class Command:
    """Abstract base for reversible annotation commands."""

    def execute(self) -> None:
        raise NotImplementedError

    def undo(self) -> None:
        raise NotImplementedError

    @property
    def description(self) -> str:
        return self.__class__.__name__


# ── Concrete commands ─────────────────────────────────────────────────────────

class AddPointCommand(Command):
    def __init__(self, obj: AnnotationObject, point: PolygonPoint):
        self._obj = obj
        self._point = point

    def execute(self) -> None:
        self._obj.points.append(self._point)

    def undo(self) -> None:
        if self._obj.points and self._obj.points[-1] is self._point:
            self._obj.points.pop()

    @property
    def description(self) -> str:
        return "Add Point"


class ClosePolygonCommand(Command):
    def __init__(self, obj: AnnotationObject):
        self._obj = obj
        self._was_closed = obj.closed

    def execute(self) -> None:
        self._obj.closed = True

    def undo(self) -> None:
        self._obj.closed = self._was_closed

    @property
    def description(self) -> str:
        return "Close Polygon"


class AddObjectCommand(Command):
    def __init__(self, annotation: ImageAnnotation, obj: AnnotationObject):
        self._annotation = annotation
        self._obj = obj

    def execute(self) -> None:
        self._annotation.add_object(self._obj)

    def undo(self) -> None:
        self._annotation.remove_object(self._obj.id)

    @property
    def description(self) -> str:
        return "Add Object"


class DeleteObjectCommand(Command):
    def __init__(self, annotation: ImageAnnotation, obj_id: str):
        self._annotation = annotation
        self._obj_id = obj_id
        self._removed: Optional[AnnotationObject] = None
        self._index: int = -1

    def execute(self) -> None:
        for i, o in enumerate(self._annotation.objects):
            if o.id == self._obj_id:
                self._removed = o
                self._index = i
                break
        self._annotation.remove_object(self._obj_id)

    def undo(self) -> None:
        if self._removed is not None:
            if 0 <= self._index <= len(self._annotation.objects):
                self._annotation.objects.insert(self._index, self._removed)
            else:
                self._annotation.objects.append(self._removed)
            self._annotation._refresh_status()

    @property
    def description(self) -> str:
        return "Delete Object"


class MoveVertexCommand(Command):
    def __init__(self, obj: AnnotationObject, vertex_index: int,
                 old_pos: PolygonPoint, new_pos: PolygonPoint):
        self._obj = obj
        self._idx = vertex_index
        self._old = old_pos
        self._new = new_pos

    def execute(self) -> None:
        self._obj.points[self._idx] = self._new

    def undo(self) -> None:
        self._obj.points[self._idx] = self._old

    @property
    def description(self) -> str:
        return "Move Vertex"


class InsertVertexCommand(Command):
    def __init__(self, obj: AnnotationObject, index: int, point: PolygonPoint):
        self._obj = obj
        self._index = index
        self._point = point

    def execute(self) -> None:
        self._obj.points.insert(self._index, self._point)

    def undo(self) -> None:
        if 0 <= self._index < len(self._obj.points):
            self._obj.points.pop(self._index)

    @property
    def description(self) -> str:
        return "Insert Vertex"


class RemoveVertexCommand(Command):
    def __init__(self, obj: AnnotationObject, index: int):
        self._obj = obj
        self._index = index
        self._removed: Optional[PolygonPoint] = None

    def execute(self) -> None:
        if 0 <= self._index < len(self._obj.points):
            self._removed = self._obj.points.pop(self._index)

    def undo(self) -> None:
        if self._removed is not None:
            self._obj.points.insert(self._index, self._removed)

    @property
    def description(self) -> str:
        return "Remove Vertex"


class ClearAllObjectsCommand(Command):
    def __init__(self, annotation: ImageAnnotation):
        self._annotation = annotation
        self._snapshot: List[AnnotationObject] = []

    def execute(self) -> None:
        self._snapshot = list(self._annotation.objects)
        self._annotation.clear_objects()

    def undo(self) -> None:
        self._annotation.objects = list(self._snapshot)
        self._annotation._refresh_status()

    @property
    def description(self) -> str:
        return "Clear All"


# ── Manager ───────────────────────────────────────────────────────────────────

class AnnotationManager:
    """
    Manages the undo/redo stack and dispatches annotation commands.

    The manager is per-session (shared across all images). When the current
    image changes, call reset() to discard the old stack.
    """

    MAX_STACK = 200

    def __init__(self, on_change: Optional[Callable] = None):
        """
        on_change : callable invoked after every execute()/undo()/redo().
        """
        self._undo_stack: List[Command] = []
        self._redo_stack: List[Command] = []
        self._on_change = on_change

    # ── Execution ─────────────────────────────────────────────────────────────

    def execute(self, cmd: Command) -> None:
        """Execute a command and push it onto the undo stack."""
        cmd.execute()
        self._undo_stack.append(cmd)
        self._redo_stack.clear()
        # Trim if too long
        if len(self._undo_stack) > self.MAX_STACK:
            self._undo_stack.pop(0)
        self._notify()

    # ── Undo / Redo ───────────────────────────────────────────────────────────

    def undo(self) -> bool:
        """Undo the last command. Returns True if something was undone."""
        if not self._undo_stack:
            return False
        cmd = self._undo_stack.pop()
        cmd.undo()
        self._redo_stack.append(cmd)
        self._notify()
        return True

    def redo(self) -> bool:
        """Redo the last undone command. Returns True if something was redone."""
        if not self._redo_stack:
            return False
        cmd = self._redo_stack.pop()
        cmd.execute()
        self._undo_stack.append(cmd)
        self._notify()
        return True

    @property
    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo_stack)

    @property
    def undo_description(self) -> str:
        return self._undo_stack[-1].description if self._undo_stack else ""

    @property
    def redo_description(self) -> str:
        return self._redo_stack[-1].description if self._redo_stack else ""

    # ── Stack management ──────────────────────────────────────────────────────

    def reset(self) -> None:
        """Clear both stacks (call when switching images)."""
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._notify()

    def set_on_change(self, callback: Callable) -> None:
        self._on_change = callback

    def _notify(self) -> None:
        if self._on_change:
            self._on_change()
