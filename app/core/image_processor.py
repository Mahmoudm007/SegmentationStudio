"""
app/core/image_processor.py
---------------------------
Computes the three export image products from a source image and mask:
  1. ROI              — ponding region only; everything else is black
  2. ROI_Background   — ponding region zeroed; rest is original
  3. Overlay          — original image with polygon boundaries drawn on top
"""

from __future__ import annotations

import numpy as np
import cv2
from typing import Tuple

from app.models.annotation import ImageAnnotation


class ImageProcessor:
    """Static helpers for computing the three output images."""

    # ── Product 1: ROI ────────────────────────────────────────────────────────

    @staticmethod
    def make_roi(image: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """
        Keep original pixels inside the mask; zero everything else.

        Parameters
        ----------
        image : np.ndarray  H×W×C or H×W  (any dtype)
        mask  : np.ndarray  H×W  uint8 (0 or 255)

        Returns
        -------
        np.ndarray  same shape and dtype as image
        """
        bool_mask = mask.astype(bool)
        result = np.zeros_like(image)
        if image.ndim == 3:
            result[bool_mask] = image[bool_mask]
        else:
            result[bool_mask] = image[bool_mask]
        return result

    # ── Product 2: ROI Background ─────────────────────────────────────────────

    @staticmethod
    def make_roi_background(image: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """
        Zero the ROI area; keep everything else as the original.
        """
        bool_mask = mask.astype(bool)
        result = image.copy()
        if image.ndim == 3:
            result[bool_mask] = 0
        else:
            result[bool_mask] = 0
        return result

    # ── Product 3: Overlay ────────────────────────────────────────────────────

    @staticmethod
    def make_overlay(
        image: np.ndarray,
        annotation: ImageAnnotation,
        color: Tuple[int, int, int] = (0, 255, 0),
        thickness: int = 2,
        fill_alpha: float = 0.0,
    ) -> np.ndarray:
        """
        Draw polygon contours (and optional fill) on a copy of the image.

        Parameters
        ----------
        image       : source image (BGR or grayscale)
        annotation  : ImageAnnotation with closed objects
        color       : BGR tuple for the boundary
        thickness   : line thickness in pixels
        fill_alpha  : 0 = no fill, >0 = semi-transparent fill (0–1)

        Returns
        -------
        np.ndarray  same shape/dtype as image, with overlay drawn
        """
        # Work in BGR for drawing
        if image.ndim == 2:
            overlay_img = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        else:
            overlay_img = image.copy()

        # Ensure uint8 for drawing
        if overlay_img.dtype != np.uint8:
            # Scale to 8-bit for preview / export
            overlay_img = ImageProcessor._to_uint8(overlay_img)

        result = overlay_img.copy()

        for obj in annotation.closed_objects:
            if len(obj.points) < 3:
                continue
            pts = np.array(
                [[int(round(p.x)), int(round(p.y))] for p in obj.points],
                dtype=np.int32,
            ).reshape((-1, 1, 2))

            # Draw semi-transparent fill
            if fill_alpha > 0:
                fill_layer = result.copy()
                cv2.fillPoly(fill_layer, [pts], color=color)
                cv2.addWeighted(fill_layer, fill_alpha, result, 1 - fill_alpha, 0, result)

            # Draw anti-aliased contour
            cv2.polylines(result, [pts], isClosed=True, color=color,
                          thickness=thickness, lineType=cv2.LINE_AA)

        return result

    # ── Viewing adjustments (non-destructive, for display only) ───────────────

    @staticmethod
    def apply_brightness_contrast(
        image: np.ndarray,
        brightness: int = 0,
        contrast: float = 1.0,
    ) -> np.ndarray:
        """
        Apply brightness/contrast adjustment for viewing.
        brightness : -100 … +100
        contrast   : 0.1 … 3.0
        """
        img = image.astype(np.float32)
        img = img * contrast + brightness
        img = np.clip(img, 0, 255).astype(np.uint8)
        return img

    @staticmethod
    def apply_gamma(image: np.ndarray, gamma: float = 1.0) -> np.ndarray:
        """Apply gamma correction (values < 1 brighten, > 1 darken)."""
        if gamma == 1.0:
            return image
        inv_gamma = 1.0 / max(gamma, 1e-6)
        lut = np.array([((i / 255.0) ** inv_gamma) * 255 for i in range(256)], dtype=np.uint8)
        return cv2.LUT(image, lut)

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _to_uint8(image: np.ndarray) -> np.ndarray:
        """Scale any image to uint8 range."""
        img = image.astype(np.float64)
        mn, mx = img.min(), img.max()
        if mx > mn:
            img = (img - mn) / (mx - mn) * 255
        return img.astype(np.uint8)
