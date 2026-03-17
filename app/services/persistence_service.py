"""
app/services/persistence_service.py
------------------------------------
Load and save the project.json annotation file.
The file lives at <folder>/annotations/project.json.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from app.models.project import Project
from app.models.annotation import ImageAnnotation


class PersistenceService:
    """Handles serialisation of the Project model to/from JSON on disk."""

    @staticmethod
    def project_path(folder: str | Path) -> Path:
        return Path(folder) / "annotations" / "project.json"

    @staticmethod
    def save(project: Project) -> Path:
        """
        Persist the project to disk.
        Creates the annotations/ directory if it does not exist.

        Returns the path of the written file.
        """
        out = project.project_file
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(project.to_dict(), fh, indent=2, ensure_ascii=False)
        project.mark_clean()
        return out

    @staticmethod
    def load(folder: str | Path) -> Optional[Project]:
        """
        Load an existing project from the annotations directory.
        Returns None if no project file exists.
        """
        path = PersistenceService.project_path(folder)
        if not path.exists():
            return None
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            project = Project.from_dict(data)
            project.mark_clean()
            return project
        except Exception as exc:
            print(f"[PersistenceService] Failed to load {path}: {exc}")
            return None

    @staticmethod
    def merge_into(project: Project, folder: str | Path) -> None:
        """
        Load an existing project and merge its annotations into the given
        project object (non-destructive update for new image list).
        """
        existing = PersistenceService.load(folder)
        if existing is None:
            return
        for path, ann in existing.annotations.items():
            if path not in project.annotations:
                project.annotations[path] = ann
