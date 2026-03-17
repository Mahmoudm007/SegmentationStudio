"""
app/services/export_service.py
-------------------------------
Exports the three output images (ROI, ROI_Background, Overlaied_ROI)
plus optional binary mask and JSON for each annotated image.

Export folder structure (all created inside the selected images folder):
  <folder>/ROI/
  <folder>/ROI_Background/
  <folder>/Overlaied_ROI/
  <folder>/Masks/           (optional)
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np

from app.models.annotation import ImageAnnotation, AnnotationStatus
from app.core.mask_generator import MaskGenerator
from app.core.image_processor import ImageProcessor


class ExportService:
    """
    Produces and writes the three output image products for a single image.
    """

    # ── Public API ────────────────────────────────────────────────────────────

    @staticmethod
    def export_image(
        image_path: str,
        annotation: ImageAnnotation,
        output_root: str | Path,
        overlay_color: Tuple[int, int, int] = (0, 255, 0),
        overlay_thickness: int = 2,
        fill_alpha: float = 0.25,
        save_mask: bool = True,
        save_json: bool = True,
    ) -> dict:
        """
        Export all products for a single image.

        Parameters
        ----------
        image_path       : absolute path to the source image
        annotation       : annotation data for this image
        output_root      : parent folder that will contain ROI/, ROI_Background/,
                           Overlaied_ROI/, Masks/ subdirectories
        overlay_color    : BGR tuple used for contour drawing
        overlay_thickness: contour line thickness
        fill_alpha       : fill transparency for overlay (0 = no fill)
        save_mask        : if True, also write the binary mask PNG
        save_json        : if True, also write annotation JSON alongside

        Returns
        -------
        dict with keys: roi, roi_bg, overlay, mask (optional), success, error
        """
        result: dict = {"success": False, "error": None}

        # ── Load source image ─────────────────────────────────────────────────
        img = ExportService._load_image(image_path)
        if img is None:
            result["error"] = f"Cannot read image: {image_path}"
            return result

        h, w = img.shape[:2]

        # ── Generate mask ─────────────────────────────────────────────────────
        mask = MaskGenerator.generate(annotation, (h, w))
        if not mask.any():
            result["error"] = "No closed polygon objects to export."
            return result

        # ── Compute products ──────────────────────────────────────────────────
        roi_img    = ImageProcessor.make_roi(img, mask)
        roi_bg_img = ImageProcessor.make_roi_background(img, mask)
        overlay_img = ImageProcessor.make_overlay(
            img, annotation,
            color=overlay_color,
            thickness=overlay_thickness,
            fill_alpha=fill_alpha,
        )

        # ── Prepare output directories ────────────────────────────────────────
        output_root = Path(output_root)
        stem = Path(image_path).stem
        dirs = {
            "roi":     output_root / "ROI",
            "roi_bg":  output_root / "ROI_Background",
            "overlay": output_root / "Overlaied_ROI",
            "masks":   output_root / "Masks",
        }
        for d in dirs.values():
            d.mkdir(parents=True, exist_ok=True)

        # ── Save products ─────────────────────────────────────────────────────
        paths: dict = {}
        paths["roi"]     = str(dirs["roi"]     / f"{stem}_roi.png")
        paths["roi_bg"]  = str(dirs["roi_bg"]  / f"{stem}_roi_background.png")
        paths["overlay"] = str(dirs["overlay"] / f"{stem}_overlay.png")

        ExportService._write_image(paths["roi"],    roi_img)
        ExportService._write_image(paths["roi_bg"], roi_bg_img)
        ExportService._write_image(paths["overlay"],overlay_img)

        result.update(paths)

        if save_mask:
            paths["mask"] = str(dirs["masks"] / f"{stem}_mask.png")
            ExportService._write_image(paths["mask"], mask)
            result["mask"] = paths["mask"]

        if save_json:
            json_path = dirs["masks"] / f"{stem}_annotation.json"
            with open(json_path, "w", encoding="utf-8") as fh:
                json.dump(annotation.to_dict(), fh, indent=2, ensure_ascii=False)

        # ── Mark annotation as exported ───────────────────────────────────────
        annotation.status = AnnotationStatus.EXPORTED
        annotation.exported_at = datetime.utcnow().isoformat()

        result["success"] = True
        return result

    # ── Batch export ──────────────────────────────────────────────────────────

    @staticmethod
    def export_all(
        image_paths: list[str],
        annotations: dict,
        output_root: str | Path,
        overlay_color: Tuple[int, int, int] = (0, 255, 0),
        overlay_thickness: int = 2,
        fill_alpha: float = 0.25,
        save_mask: bool = True,
        save_json: bool = True,
        progress_callback=None,
    ) -> dict:
        """
        Export all annotated images.

        progress_callback(i, total, path) called before each image.
        Returns {success: int, failed: int, errors: list[str]}.
        """
        total = len(image_paths)
        summary = {"success": 0, "failed": 0, "errors": []}

        annotated = [
            p for p in image_paths
            if p in annotations and annotations[p].closed_objects
        ]

        for i, path in enumerate(annotated):
            if progress_callback:
                progress_callback(i, len(annotated), path)
            res = ExportService.export_image(
                path,
                annotations[path],
                output_root,
                overlay_color=overlay_color,
                overlay_thickness=overlay_thickness,
                fill_alpha=fill_alpha,
                save_mask=save_mask,
                save_json=save_json,
            )
            if res["success"]:
                summary["success"] += 1
            else:
                summary["failed"] += 1
                summary["errors"].append(f"{Path(path).name}: {res['error']}")

        return summary

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _load_image(path: str) -> Optional[np.ndarray]:
        """Load image in BGR (or grayscale) format using OpenCV."""
        img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
        return img

    @staticmethod
    def _write_image(path: str, image: np.ndarray) -> None:
        """Write image as lossless PNG (handles 8-bit and 16-bit)."""
        cv2.imwrite(path, image, [cv2.IMWRITE_PNG_COMPRESSION, 3])

    @staticmethod
    def output_root_for(folder: str | Path) -> Path:
        """
        The output root is the selected images folder itself, so that
        ROI/, ROI_Background/, Overlaied_ROI/ sit inside it.
        """
        return Path(folder)
