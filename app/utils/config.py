"""
app/utils/config.py
-------------------
Application-wide configuration and user preferences.
Settings are persisted to config.json in the app's data directory.
"""

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Tuple

# ── Directory where config is saved ──────────────────────────────────────────
CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / "PondingSegmentationStudio"
CONFIG_FILE = CONFIG_DIR / "config.json"

# ── Supported image extensions ────────────────────────────────────────────────
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}


@dataclass
class AppConfig:
    """All user-configurable settings with sensible defaults."""

    # ── Folder / project ──────────────────────────────────────────────────────
    last_folder: str = ""
    recursive_scan: bool = False

    # ── Polygon display ───────────────────────────────────────────────────────
    polygon_color: Tuple[int, int, int] = (0, 200, 255)       # RGB
    polygon_fill_alpha: int = 40                               # 0-255
    polygon_line_thickness: int = 2
    vertex_radius: int = 5
    active_polygon_color: Tuple[int, int, int] = (255, 165, 0)

    # ── Overlay export ────────────────────────────────────────────────────────
    overlay_color: Tuple[int, int, int] = (0, 255, 0)
    overlay_thickness: int = 2

    # ── Magnifier ────────────────────────────────────────────────────────────
    magnifier_enabled: bool = False
    magnifier_zoom: float = 4.0      # 2x to 8x
    magnifier_size: int = 160        # pixels, square
    magnifier_crosshair: bool = True

    # ── Autosave ─────────────────────────────────────────────────────────────
    autosave_enabled: bool = True
    autosave_interval_sec: int = 60

    # ── Export ────────────────────────────────────────────────────────────────
    export_mask: bool = True         # also save binary mask
    export_json: bool = True         # also save annotation JSON alongside

    # ── Viewing ───────────────────────────────────────────────────────────────
    brightness: int = 0              # -100 … +100
    contrast: float = 1.0            # 0.1 … 3.0
    show_fill: bool = True
    show_contours: bool = True
    show_vertices: bool = True


# ── Singleton access ──────────────────────────────────────────────────────────

_instance: AppConfig | None = None


def get_config() -> AppConfig:
    """Return the global AppConfig singleton, loading from disk if needed."""
    global _instance
    if _instance is None:
        _instance = _load_config()
    return _instance


def save_config(cfg: AppConfig | None = None) -> None:
    """Persist the given (or global) AppConfig to disk."""
    global _instance
    cfg = cfg or _instance
    if cfg is None:
        return
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as fh:
        json.dump(asdict(cfg), fh, indent=2)


def _load_config() -> AppConfig:
    """Load AppConfig from disk, falling back to defaults on any error."""
    if not CONFIG_FILE.exists():
        return AppConfig()
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        # Convert list → tuple where needed
        for key in ("polygon_color", "active_polygon_color", "overlay_color"):
            if key in data and isinstance(data[key], list):
                data[key] = tuple(data[key])
        return AppConfig(**{k: v for k, v in data.items() if k in AppConfig.__dataclass_fields__})
    except Exception:
        return AppConfig()
