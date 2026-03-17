"""
app/services/image_loader.py
----------------------------
Scans a folder for supported image files, returns a naturally sorted list.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import List

from natsort import natsorted

from app.utils.config import SUPPORTED_EXTENSIONS


class ImageLoader:
    """Discovers image files in a directory."""

    @staticmethod
    def scan(folder: str | Path, recursive: bool = False) -> List[str]:
        """
        Return a naturally-sorted list of absolute image path strings.

        Parameters
        ----------
        folder    : directory to search
        recursive : if True, walk subdirectories as well

        Raises
        ------
        ValueError  if folder doesn't exist or contains no valid images
        """
        folder = Path(folder)
        if not folder.is_dir():
            raise ValueError(f"Not a directory: {folder}")

        paths: List[Path] = []
        if recursive:
            for root, _, files in os.walk(folder):
                for f in files:
                    p = Path(root) / f
                    if p.suffix.lower() in SUPPORTED_EXTENSIONS:
                        paths.append(p)
        else:
            for p in folder.iterdir():
                if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS:
                    paths.append(p)

        # Natural sort (e.g. img9 < img10)
        sorted_paths = natsorted(paths, key=lambda p: p.name)
        return [str(p.resolve()) for p in sorted_paths]
