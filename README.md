# Ponding Segmentation Studio

A professional desktop application for manual polygon-based segmentation of ponding (standing water) regions in road images. Built with Python and PySide6.

## Features

- **Multi-polygon annotation**: Draw multiple closed polygons per image; all contribute to a single combined mask
- **Real-time previews**: ROI, ROI Background, and Overlay preview panels update instantly as you annotate
- **Magnifier/Loupe**: Toggleable cursor-attached magnifier for precise boundary placement
- **Full undo/redo**: Command-based undo stack covering all annotation actions
- **Persistent project**: Annotations saved as JSON and auto-loaded when you reopen the same folder
- **Three export products** per image: ROI, ROI_Background, Overlaied_ROI
- **Clean dark UI**: Professional dark-themed interface with toolbar, status bar, and annotation list

---

## Installation

### Prerequisites
- Python **3.10+**
- Windows 10/11

### Steps

```bash
# 1. Navigate to the project folder
cd path\to\PondingSegmentor\v2

# 2. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Launch the application
python main.py
```

---

## Usage

### Opening a Folder
On startup, a folder picker dialog appears. Select any folder containing road images (`.jpg`, `.jpeg`, `.png`, `.bmp`, `.tif`, `.tiff`). Annotations from previous sessions load automatically.

### Drawing Polygons
1. **Left-click** on the image to add polygon vertices
2. **Right-click** to close the polygon and create an ROI object
3. Closed polygons are filled semi-transparently; previews update immediately
4. Draw additional polygons for more objects on the same image

### Editing
| Action | Method |
|--------|--------|
| Undo last point | `Ctrl+Z` |
| Redo | `Ctrl+Y` |
| Delete selected object | `Delete` key or toolbar button |
| Delete all objects | Toolbar → "Clear All" |
| Cancel in-progress polygon | `Escape` |
| Edit a vertex | Enable Edit Mode, drag vertex handles |

### Navigation
| Shortcut | Action |
|----------|--------|
| `←` / `→` | Previous / Next image |
| `Space` | Fit image to window |
| `+` / `-` | Zoom in / out |
| `M` | Toggle magnifier |
| `Ctrl+S` | Export current image |
| `Ctrl+Shift+S` | Export all annotated images |

### Export Output Structure

```
your_input_folder/
├── image1.jpg
├── image2.jpg
├── ROI/                    ← ponding region, rest is black
├── ROI_Background/         ← ponding region zeroed, rest original
├── Overlaied_ROI/          ← original with boundary overlay
├── Masks/                  ← binary mask PNGs (optional)
└── annotations/
    └── project.json        ← persistent annotation data
```

Export filenames: `originalname_roi.png`, `originalname_roi_background.png`, `originalname_overlay.png`

---

## Project Structure

```
v2/
├── main.py
├── requirements.txt
├── README.md
└── app/
    ├── utils/
    │   └── config.py           # App settings & user preferences
    ├── models/
    │   ├── annotation.py       # PolygonPoint, AnnotationObject, ImageAnnotation
    │   └── project.py          # Project state, image list
    ├── core/
    │   ├── mask_generator.py   # Polygon → binary mask via cv2.fillPoly
    │   ├── image_processor.py  # ROI, ROI_BG, Overlay computation
    │   └── annotation_manager.py  # Undo/redo command stack
    ├── services/
    │   ├── image_loader.py     # Folder scan, natural sort
    │   ├── persistence_service.py  # Load/save project.json
    │   └── export_service.py   # Write output PNG files
    ├── widgets/
    │   ├── image_canvas.py     # Main drawing surface (QGraphicsView)
    │   ├── magnifier.py        # Loupe overlay widget
    │   ├── preview_panel.py    # Three stacked preview labels
    │   ├── annotation_list.py  # Object list with visibility toggles
    │   ├── toolbar.py          # Main application toolbar
    │   └── status_bar.py       # Coords, zoom, status display
    └── ui/
        ├── main_window.py      # Root window, layout, signal wiring
        ├── dialogs.py          # Folder picker, preferences, stats
        └── styles.py           # Dark-theme QSS stylesheet
```

---

## Implementation Notes

- **Coordinate system**: All polygon points stored in image-pixel coordinates. The `QGraphicsView` scene maps directly to image pixels.
- **Mask generation**: Uses `cv2.fillPoly` on a `uint8` zero canvas; multiple objects merged with bitwise OR.
- **Preview computation**: Runs at full resolution then downscales to fit the panel — accurate even at high zoom.
- **Persistence**: `annotations/project.json` inside the opened folder; reloaded automatically on next open.
- **Undo/Redo**: Command pattern — each mutation is a reversible operation.
