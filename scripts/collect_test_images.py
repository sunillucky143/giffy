#!/usr/bin/env python3
"""Collect edge-case test images for one art form into test/<artform>/.

Two sources, both safe:

1. SYNTHETIC (always, no network) — deterministically generated images that
   exercise the algorithmic edge cases (pure black/white, low/high contrast,
   thin stripes, noise, gradients, tiny/huge/odd aspect ratios, grayscale,
   colour bars, transparency).

2. REAL (optional, with --download) — a small curated list of real photos from
   a strict allowlist of TRUSTED hosts only. Every download is:
     - refused unless its host is in TRUSTED_HOSTS,
     - size-capped,
     - decoded AND re-encoded through Pillow (pixels only) — this both proves
       it's a genuine image and strips any appended/hidden payload,
     - never executed; only ever written out as a clean image file.

Usage:
    python scripts/collect_test_images.py pixelsort
    python scripts/collect_test_images.py pixelsort --download
    python scripts/collect_test_images.py pixelsort --out test --download

Output goes to  <out>/<artform>/  (test/ is gitignored, so these stay local).
"""

from __future__ import annotations

import argparse
import io
import os
import sys
import urllib.request

from PIL import Image, ImageDraw
import numpy as np

# ---------------------------------------------------------------------------
# SAFETY: only these hosts may be contacted. Everything else is refused.
# These serve plain photographic image files (no executables).
TRUSTED_HOSTS = {
    "picsum.photos",            # Lorem Picsum — deterministic sample photos
    "fastly.picsum.photos",     # its CDN
    "upload.wikimedia.org",     # Wikimedia Commons media
    "commons.wikimedia.org",    # Commons (Special:FilePath redirects here)
}
MAX_BYTES = 20 * 1024 * 1024    # 20 MB per file cap
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "BMP", "GIF", "TIFF"}


# ---------------------------------------------------------------------------
# Curated REAL images per art form. Keep every URL on a TRUSTED host.
# Lorem Picsum "seed" URLs are deterministic and always valid.
def _picsum(seed, w=1000, h=1000, extra=""):
    return f"https://picsum.photos/seed/{seed}/{w}/{h}{extra}"


REAL_IMAGES = {
    # Pixel sorting wants variety of tone/contrast/colour/texture.
    "pixelsort": [
        ("photo_portrait.jpg",  _picsum("giffyportrait", 800, 1000)),
        ("photo_landscape.jpg", _picsum("giffyland", 1200, 800)),
        ("photo_lowlight.jpg",  _picsum("giffynight", 1000, 1000)),
        ("photo_grayscale.jpg", _picsum("giffygray", 1000, 1000, "?grayscale")),
        ("photo_colorful.jpg",  _picsum("giffycolor", 1000, 1000)),
        ("photo_texture.jpg",   _picsum("giffytexture", 1000, 1000)),
    ],
}

# Default fallback set for any art form not listed above.
DEFAULT_REAL = [
    ("photo_a.jpg", _picsum("giffyA", 1000, 1000)),
    ("photo_b.jpg", _picsum("giffyB", 1200, 800)),
    ("photo_c_gray.jpg", _picsum("giffyC", 1000, 1000, "?grayscale")),
]


# ---------------------------------------------------------------------------
# SYNTHETIC edge-case generators (no network). Return a PIL image.
def _synthetic_suite():
    out = {}
    rng = np.random.default_rng(42)

    out["solid_black.png"] = Image.new("RGB", (600, 600), (0, 0, 0))
    out["solid_white.png"] = Image.new("RGB", (600, 600), (255, 255, 255))
    out["solid_gray.png"] = Image.new("RGB", (600, 600), (128, 128, 128))

    # high contrast: black/white halves + shapes
    hc = Image.new("RGB", (600, 600), (0, 0, 0))
    d = ImageDraw.Draw(hc)
    d.rectangle((300, 0, 600, 600), fill=(255, 255, 255))
    d.ellipse((200, 200, 400, 400), fill=(255, 0, 0))
    out["high_contrast.png"] = hc

    # low contrast: narrow gray band
    lc = (rng.integers(118, 138, (600, 600, 3))).astype(np.uint8)
    out["low_contrast.png"] = Image.fromarray(lc)

    # smooth gradient
    gx = np.linspace(0, 255, 600).astype(np.uint8)
    grad = np.repeat(gx[None, :], 600, axis=0)
    out["gradient.png"] = Image.fromarray(np.repeat(grad[..., None], 3, 2))

    # colour gradient
    r = np.linspace(0, 255, 600).astype(np.uint8)[None, :].repeat(600, 0)
    g = np.linspace(0, 255, 600).astype(np.uint8)[:, None].repeat(600, 1)
    b = (255 - r)
    out["gradient_color.png"] = Image.fromarray(np.stack([r, g, b], -1))

    # thin vertical / horizontal stripes
    vs = np.zeros((600, 600, 3), np.uint8)
    vs[:, ::4] = 255
    out["thin_vstripes.png"] = Image.fromarray(vs)
    hs = np.zeros((600, 600, 3), np.uint8)
    hs[::4, :] = 255
    out["thin_hstripes.png"] = Image.fromarray(hs)

    # random noise
    out["noise.png"] = Image.fromarray(
        rng.integers(0, 256, (600, 600, 3), dtype=np.uint8))

    # colour bars
    bars = np.zeros((600, 600, 3), np.uint8)
    cols = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0),
            (0, 255, 255), (255, 0, 255), (255, 255, 255), (0, 0, 0)]
    w = 600 // len(cols)
    for i, c in enumerate(cols):
        bars[:, i * w:(i + 1) * w] = c
    out["color_bars.png"] = Image.fromarray(bars)

    # odd aspect ratios
    out["wide_strip.png"] = Image.fromarray(
        rng.integers(0, 256, (60, 1200, 3), dtype=np.uint8))
    out["tall_strip.png"] = Image.fromarray(
        rng.integers(0, 256, (1200, 60, 3), dtype=np.uint8))

    # tiny + large
    out["tiny_8x8.png"] = Image.fromarray(
        rng.integers(0, 256, (8, 8, 3), dtype=np.uint8))
    out["large_2000.png"] = Image.fromarray(
        rng.integers(0, 256, (2000, 2000, 3), dtype=np.uint8))

    # grayscale-mode file
    out["grayscale_mode.png"] = Image.fromarray(
        rng.integers(0, 256, (600, 600), dtype=np.uint8), mode="L")

    # transparency (cut-out)
    rgba = Image.new("RGBA", (600, 600), (0, 0, 0, 0))
    dd = ImageDraw.Draw(rgba)
    dd.ellipse((150, 100, 450, 500), fill=(200, 120, 80, 255))
    out["transparent_cutout.png"] = rgba

    # synthetic "portrait": subject on plain background
    p = Image.new("RGB", (600, 720), (240, 240, 245))
    dp = ImageDraw.Draw(p)
    dp.ellipse((180, 120, 420, 440), fill=(205, 170, 140))
    dp.ellipse((235, 250, 270, 285), fill=(40, 40, 40))
    dp.ellipse((330, 250, 365, 285), fill=(40, 40, 40))
    dp.ellipse((270, 350, 330, 385), fill=(120, 60, 60))
    out["synth_portrait.png"] = p

    return out


# ---------------------------------------------------------------------------
def _safe_download(url, dest):
    """Fetch one URL from a trusted host, validate it's an image, re-encode it.

    Returns True on success. Never executes content; re-encoding via Pillow
    strips anything that isn't pixel data.
    """
    from urllib.parse import urlparse
    host = urlparse(url).hostname or ""
    if host not in TRUSTED_HOSTS:
        print(f"  REFUSED (untrusted host {host!r}): {url}")
        return False
    if not url.lower().startswith("https://"):
        print(f"  REFUSED (not https): {url}")
        return False
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "giffy-tests/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            ctype = resp.headers.get("Content-Type", "")
            if not ctype.lower().startswith("image/"):
                print(f"  REFUSED (not image/*: {ctype}): {url}")
                return False
            data = resp.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            print(f"  REFUSED (over {MAX_BYTES} bytes): {url}")
            return False
        # verify it decodes as a known image format, then re-encode (pixels only)
        img = Image.open(io.BytesIO(data))
        img.verify()                       # raises if not a valid image
        img = Image.open(io.BytesIO(data)) # re-open (verify() exhausts it)
        if (img.format or "").upper() not in ALLOWED_FORMATS:
            print(f"  REFUSED (format {img.format}): {url}")
            return False
        img.convert("RGB").save(dest, "PNG")   # clean re-encode
        print(f"  saved {os.path.basename(dest)}  <- {url}")
        return True
    except Exception as e:
        print(f"  FAILED ({e.__class__.__name__}: {e}): {url}")
        return False


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("artform", help="art form name, e.g. pixelsort")
    ap.add_argument("--out", default="test", help="base test folder (default: test)")
    ap.add_argument("--download", action="store_true",
                    help="also fetch curated real images from trusted hosts")
    ap.add_argument("--no-synthetic", action="store_true",
                    help="skip the synthetic edge-case set")
    args = ap.parse_args()

    folder = os.path.join(args.out, args.artform)
    os.makedirs(folder, exist_ok=True)
    print(f"Collecting test images for '{args.artform}' into {folder}/")

    n = 0
    if not args.no_synthetic:
        print("Synthetic edge cases:")
        for name, img in _synthetic_suite().items():
            path = os.path.join(folder, name)
            img.save(path)
            print(f"  wrote {name}")
            n += 1

    if args.download:
        print("Real images (trusted hosts only):")
        for name, url in REAL_IMAGES.get(args.artform, DEFAULT_REAL):
            if _safe_download(url, os.path.join(folder, name)):
                n += 1

    print(f"Done. {n} images in {folder}/")


if __name__ == "__main__":
    main()
