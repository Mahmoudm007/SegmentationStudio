"""
app/core/mask_generator.py
--------------------------
Converts ImageAnnotation polygon objects into a single binary uint8 mask
using OpenCV's fillPoly. All polygon coordinates are in image-pixel space.
"""

from __future__ import annotations

import numpy as np
import cv2
from typing import Tuple

from app.models.annotation import ImageAnnotation, AnnotationObject


class MaskGenerator:
    """
    Generates combined binary masks from annotation objects.

    Additive polygons  (subtractive=False) → painted white (255)
    Subtractive polygons (subtractive=True)  → erased to black (0)
    """

    @staticmethod
    def generate(annotation: ImageAnnotation, shape: Tuple[int, int]) -> np.ndarray:
        """
        Build a binary uint8 mask from all closed, visible objects.

        Parameters
        ----------
        annotation : ImageAnnotation
        shape      : (height, width) of the target image

        Returns
        -------
        np.ndarray  dtype=uint8, shape=(H, W), values 0 or 255
        """
        h, w = shape[:2]
        mask = np.zeros((h, w), dtype=np.uint8)

        # First pass: additive polygons
        for obj in annotation.closed_objects:
            if not obj.subtractive:
                pts = MaskGenerator._pts_array(obj)
                if pts is not None:
                    cv2.fillPoly(mask, [pts], color=255)

        # Second pass: subtractive polygons erase from the mask
        for obj in annotation.closed_objects:
            if obj.subtractive:
                pts = MaskGenerator._pts_array(obj)
                if pts is not None:
                    cv2.fillPoly(mask, [pts], color=0)

        return mask

    @staticmethod
    def generate_for_object(obj: AnnotationObject, shape: Tuple[int, int]) -> np.ndarray:
        """Generate a mask for a single annotation object."""
        h, w = shape[:2]
        mask = np.zeros((h, w), dtype=np.uint8)
        if obj.is_valid:
            pts = MaskGenerator._pts_array(obj)
            if pts is not None:
                cv2.fillPoly(mask, [pts], color=255)
        return mask

    @staticmethod
    def _pts_array(obj: AnnotationObject) -> np.ndarray | None:
        """Convert AnnotationObject points to an int32 contour array usable by cv2."""
        if len(obj.points) < 3:
            return None
        return np.array(
            [[int(round(p.x)), int(round(p.y))] for p in obj.points],
            dtype=np.int32,
        ).reshape((-1, 1, 2))

    @staticmethod
    def mask_to_bool(mask: np.ndarray) -> np.ndarray:
        """Convert uint8 mask (0/255) to boolean array."""
        return mask.astype(bool)
