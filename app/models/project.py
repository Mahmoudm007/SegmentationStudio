"""
app/models/project.py
---------------------
Project-level state: the image list and all per-image annotations,
plus dirty-tracking and session state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from app.models.annotation import ImageAnnotation, AnnotationStatus


@dataclass
class SessionState:
    """Lightweight UI state saved alongside the project."""
    current_index: int = 0
    zoom: float = 1.0
    pan_x: float = 0.0
    pan_y: float = 0.0
    filter_mode: str = "all"   # "all" | "annotated" | "unannotated"


@dataclass
class Project:
    """
    Holds all annotation data for a single opened folder.

    image_paths — naturally-sorted list of absolute path strings
    annotations  — {image_path: ImageAnnotation} mapping
    """
    folder: str = ""
    image_paths: List[str] = field(default_factory=list)
    annotations: Dict[str, ImageAnnotation] = field(default_factory=dict)
    session: SessionState = field(default_factory=SessionState)
    _dirty: bool = field(default=False, repr=False, compare=False)

    # ── Dirty flag ────────────────────────────────────────────────────────────

    @property
    def dirty(self) -> bool:
        return self._dirty

    def mark_dirty(self) -> None:
        self._dirty = True

    def mark_clean(self) -> None:
        self._dirty = False

    # ── Image access ─────────────────────────────────────────────────────────

    @property
    def image_count(self) -> int:
        return len(self.image_paths)

    def get_image_path(self, index: int) -> Optional[str]:
        if 0 <= index < len(self.image_paths):
            return self.image_paths[index]
        return None

    def index_of(self, path: str) -> int:
        try:
            return self.image_paths.index(path)
        except ValueError:
            return -1

    # ── Annotation access ─────────────────────────────────────────────────────

    def get_annotation(self, image_path: str) -> ImageAnnotation:
        """Return existing annotation or create an empty one."""
        if image_path not in self.annotations:
            self.annotations[image_path] = ImageAnnotation(image_path=image_path)
        return self.annotations[image_path]

    def set_annotation(self, ann: ImageAnnotation) -> None:
        self.annotations[ann.image_path] = ann
        self.mark_dirty()

    # ── Statistics ────────────────────────────────────────────────────────────

    @property
    def annotated_count(self) -> int:
        return sum(
            1 for p in self.image_paths
            if self.annotations.get(p, ImageAnnotation(p)).status
               in (AnnotationStatus.ANNOTATED, AnnotationStatus.EXPORTED)
        )

    @property
    def exported_count(self) -> int:
        return sum(
            1 for p in self.image_paths
            if self.annotations.get(p, ImageAnnotation(p)).status == AnnotationStatus.EXPORTED
        )

    # ── Filtered view ─────────────────────────────────────────────────────────

    def filtered_indices(self, mode: str) -> List[int]:
        """Return image indices matching the given filter mode."""
        if mode == "annotated":
            return [
                i for i, p in enumerate(self.image_paths)
                if self.annotations.get(p, ImageAnnotation(p)).status
                   in (AnnotationStatus.ANNOTATED, AnnotationStatus.EXPORTED)
            ]
        if mode == "unannotated":
            return [
                i for i, p in enumerate(self.image_paths)
                if self.annotations.get(p, ImageAnnotation(p)).status
                   == AnnotationStatus.NOT_ANNOTATED
            ]
        return list(range(len(self.image_paths)))

    # ── Serialization ─────────────────────────────────────────────────────────

    def to_dict(self) -> dict:
        return {
            "folder": self.folder,
            "image_paths": self.image_paths,
            "annotations": {k: v.to_dict() for k, v in self.annotations.items()},
            "session": {
                "current_index": self.session.current_index,
                "zoom": self.session.zoom,
                "pan_x": self.session.pan_x,
                "pan_y": self.session.pan_y,
                "filter_mode": self.session.filter_mode,
            },
        }

    @staticmethod
    def from_dict(d: dict) -> "Project":
        session_data = d.get("session", {})
        p = Project(
            folder=d.get("folder", ""),
            image_paths=d.get("image_paths", []),
            session=SessionState(
                current_index=session_data.get("current_index", 0),
                zoom=session_data.get("zoom", 1.0),
                pan_x=session_data.get("pan_x", 0.0),
                pan_y=session_data.get("pan_y", 0.0),
                filter_mode=session_data.get("filter_mode", "all"),
            ),
        )
        for k, v in d.get("annotations", {}).items():
            p.annotations[k] = ImageAnnotation.from_dict(v)
        return p

    # ── Annotation project file path ──────────────────────────────────────────

    @property
    def project_file(self) -> Path:
        return Path(self.folder) / "annotations" / "project.json"
