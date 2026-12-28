"""Shared image loading — handles every format once, for all styles.

cv2.imread() can't read HEIC and ignores EXIF rotation; this module uses Pillow
(+ pillow-heif when present) so HEIC/HEIF/AVIF, transparency, palette, CMYK and
16-bit images all come in correctly and upright.
"""

from __future__ import annotations

import sys

from PIL import Image, ImageOps

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    try:
        pillow_heif.register_avif_opener()
    except Exception:
        pass
    HEIF_OK = True
except Exception:
    HEIF_OK = False


def open_image(path):
    """Open any supported still image, upright, as an RGB PIL image.

    Transparency is flattened onto white so a cut-out's empty area reads as a
    plain backdrop that later stages can drop.
    """
    try:
        img = Image.open(path)
    except FileNotFoundError:
        raise SystemExit(f"File not found: {path}")
    except Image.UnidentifiedImageError:
        ext = path.rsplit(".", 1)[-1].lower() if "." in path else "?"
        if ext in ("heic", "heif", "avif") and not HEIF_OK:
            raise SystemExit(
                f"Can't open .{ext} without the plugin:  pip install pillow-heif")
        raise SystemExit(f"Unsupported or corrupt image: {path}")

    return to_rgb(ImageOps.exif_transpose(img))


def to_rgb(img):
    """Any PIL image -> 8-bit RGB, transparency flattened onto white."""
    if img.mode in ("RGBA", "LA", "PA") or (
            img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        img = Image.alpha_composite(bg, rgba)

    if img.mode == "I" or img.mode.startswith("I;16"):   # 16-bit grey
        img = img.convert("I").point(lambda v: v * (1.0 / 256))

    return img.convert("RGB")


def to_gray(img):
    """RGB (or any) PIL image -> 8-bit grayscale."""
    return img.convert("L")


def crop_percent(img, spec):
    """Crop an image to L,T,R,B given in percent (e.g. '30,33,60,58')."""
    try:
        l, t, r, b = (float(x) for x in spec.split(","))
    except ValueError:
        raise SystemExit("--crop must be L,T,R,B in percent, e.g. 30,33,60,58")
    w, h = img.size
    box = (int(l / 100 * w), int(t / 100 * h), int(r / 100 * w), int(b / 100 * h))
    if box[2] <= box[0] or box[3] <= box[1]:
        raise SystemExit("--crop region is empty; check the L,T,R,B order")
    return img.crop(box)
