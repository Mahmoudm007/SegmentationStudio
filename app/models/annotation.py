"""
app/models/annotation.py
------------------------
Core data models for polygons, annotation objects, and per-image annotations.
All coordinates are stored in IMAGE-PIXEL space (float).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional, Tuple


# ── Primitive ─────────────────────────────────────────────────────────────────

@dataclass
class PolygonPoint:
    """A single vertex in image-pixel coordinates."""
    x: float
    y: float

    def to_tuple(self) -> Tuple[float, float]:
        return (self.x, self.y)

    def to_int_tuple(self) -> Tuple[int, int]:
        return (int(round(self.x)), int(round(self.y)))

    def to_dict(self) -> dict:
        return {"x": self.x, "y": self.y}

    @staticmethod
    def from_dict(d: dict) -> "PolygonPoint":
        return PolygonPoint(x=float(d["x"]), y=float(d["y"]))


# ── Annotation status ─────────────────────────────────────────────────────────

class AnnotationStatus(str, Enum):
    NOT_ANNOTATED = "not_annotated"
    IN_PROGRESS   = "in_progress"
    ANNOTATED     = "annotated"
    EXPORTED      = "exported"


# ── Single segmented object ───────────────────────────────────────────────────

@dataclass
class AnnotationObject:
    """
    One closed polygon representing a ponding region.
    An image can contain multiple AnnotationObject instances.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    points: List[PolygonPoint] = field(default_factory=list)
    closed: bool = False
    visible: bool = True
    subtractive: bool = False  # if True, this polygon REMOVES from the mask
    color: Tuple[int, int, int] = (0, 200, 255)  # RGB display color
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def __post_init__(self):
        if not self.name:
            self.name = f"Object-{self.id}"

    @property
    def is_valid(self) -> bool:
        """A polygon needs at least 3 points and must be closed."""
        return self.closed and len(self.points) >= 3

    @property
    def area_pixels(self) -> float:
        """Approximate shoelace area in pixels^2 (unsigned)."""
        if len(self.points) < 3:
            return 0.0
        pts = self.points
        n = len(pts)
        area = 0.0
        for i in range(n):
            j = (i + 1) % n
            area += pts[i].x * pts[j].y
            area -= pts[j].x * pts[i].y
        return abs(area) / 2.0

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "points": [p.to_dict() for p in self.points],
            "closed": self.closed,
            "visible": self.visible,
            "subtractive": self.subtractive,
            "color": list(self.color),
            "created_at": self.created_at,
        }

    @staticmethod
    def from_dict(d: dict) -> "AnnotationObject":
        obj = AnnotationObject(
            id=d.get("id", str(uuid.uuid4())[:8]),
            name=d.get("name", ""),
            points=[PolygonPoint.from_dict(p) for p in d.get("points", [])],
            closed=d.get("closed", False),
            visible=d.get("visible", True),
            subtractive=d.get("subtractive", False),
            color=tuple(d.get("color", [0, 200, 255])),
            created_at=d.get("created_at", datetime.utcnow().isoformat()),
        )
        return obj


# ── Per-image container ───────────────────────────────────────────────────────

@dataclass
class ImageAnnotation:
    """
    All annotation data for a single image file.
    """
    image_path: str                               # absolute path string
    objects: List[AnnotationObject] = field(default_factory=list)
    status: AnnotationStatus = AnnotationStatus.NOT_ANNOTATED
    last_modified: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    exported_at: Optional[str] = None

    # ── Object management ─────────────────────────────────────────────────────

    def add_object(self, obj: AnnotationObject) -> None:
        self.objects.append(obj)
        self._refresh_status()

    def remove_object(self, obj_id: str) -> bool:
        before = len(self.objects)
        self.objects = [o for o in self.objects if o.id != obj_id]
        self._refresh_status()
        return len(self.objects) < before

    def get_object(self, obj_id: str) -> Optional[AnnotationObject]:
        for o in self.objects:
            if o.id == obj_id:
                return o
        return None

    def clear_objects(self) -> None:
        self.objects.clear()
        self._refresh_status()

    # ── Status helpers ────────────────────────────────────────────────────────

    def _refresh_status(self) -> None:
        """Recalculate status based on current objects."""
        if self.status == AnnotationStatus.EXPORTED:
            return  # keep exported flag until explicitly cleared
        closed = [o for o in self.objects if o.closed]
        open_  = [o for o in self.objects if not o.closed]
        if closed:
            self.status = AnnotationStatus.ANNOTATED
        elif open_:
            self.status = AnnotationStatus.IN_PROGRESS
        else:
            self.status = AnnotationStatus.NOT_ANNOTATED
        self.last_modified = datetime.utcnow().isoformat()

    @property
    def closed_objects(self) -> List[AnnotationObject]:
        return [o for o in self.objects if o.closed and o.visible]

    @property
    def total_area_pixels(self) -> float:
        return sum(o.area_pixels for o in self.closed_objects)

    # ── Serialization ─────────────────────────────────────────────────────────

    def to_dict(self) -> dict:
        return {
            "image_path": self.image_path,
            "status": self.status.value,
            "last_modified": self.last_modified,
            "exported_at": self.exported_at,
            "objects": [o.to_dict() for o in self.objects],
        }

    @staticmethod
    def from_dict(d: dict) -> "ImageAnnotation":
        ann = ImageAnnotation(
            image_path=d["image_path"],
            objects=[AnnotationObject.from_dict(o) for o in d.get("objects", [])],
            status=AnnotationStatus(d.get("status", AnnotationStatus.NOT_ANNOTATED.value)),
            last_modified=d.get("last_modified", datetime.utcnow().isoformat()),
            exported_at=d.get("exported_at"),
        )
        return ann
