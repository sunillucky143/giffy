"""Classic halftone art style.

The traditional print look: continuous tone reproduced as a grid of dots whose
SIZE varies with darkness, printed through a rotated screen. Monochrome uses one
black screen; colour does a real CMYK separation with the four classic screen
angles, producing the characteristic rosette pattern.
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageOps, ImageEnhance

from giffy.core import enhance
from giffy.core.io_image import to_gray
from giffy.core.registry import register
from giffy.core.types import Rendering

try:
    import cv2
    _CV2 = True
except Exception:
    _CV2 = False

# Classic screen angles (degrees) per CMYK channel.
_ANGLES = {"C": 15.0, "M": 75.0, "Y": 0.0, "K": 45.0}


@register
class HalftoneStyle:
    name = "halftone"
    help = "Classic print halftone — variable-size dots (mono or CMYK colour)"
    color_switch = True       # reads the shared --color flag

    @staticmethod
    def add_args(p):
        p.add_argument("--cell", type=int, default=6,
                       help="dot spacing in px (screen frequency; smaller = finer)")
        p.add_argument("--angle", type=float, default=45.0,
                       help="screen angle for monochrome (degrees)")
        p.add_argument("--max-size", type=int, default=1000,
                       help="longest side of the output image in px")
        p.add_argument("--dot-scale", type=float, default=1.0,
                       help="multiplier on maximum dot size")
        p.add_argument("--invert", action="store_true",
                       help="light dots on a dark background (mono)")
        p.add_argument("--contrast", type=float, default=1.0,
                       help="contrast multiplier")
        p.add_argument("--gamma", type=float, default=1.0,
                       help="gamma (<1 brightens mids)")
        p.add_argument("--exposure", type=float, default=0.0,
                       help="shadow/highlight lift strength (0 = off)")
        p.add_argument("--ss", type=int, default=3,
                       help="supersampling factor for smooth dots (2-4)")

    @staticmethod
    def render(rgb, p):
        # fit to output size
        W, H = rgb.size
        scale = min(1.0, p.max_size / max(W, H))
        if scale < 1.0:
            rgb = rgb.resize((max(1, int(W * scale)), max(1, int(H * scale))),
                             Image.LANCZOS)
        W, H = rgb.size
        ss = max(1, min(4, p.ss))

        if getattr(p, "color", False):
            image = _cmyk_halftone(rgb, p, ss)
        else:
            image = _mono_halftone(rgb, p, ss)

        return Rendering(text=None, ansi=None, image=image)


# ---------------------------------------------------------------------------
def _prep_gray(rgb, p):
    g = to_gray(rgb)
    if p.exposure > 0:
        g = enhance.normalize_exposure(g, p.exposure)
    g = ImageOps.autocontrast(g, cutoff=1)
    if p.contrast != 1.0:
        g = ImageEnhance.Contrast(g).enhance(p.contrast)
    if p.gamma != 1.0:
        lut = [min(255, int((i / 255) ** p.gamma * 255)) for i in range(256)]
        g = g.point(lut)
    return g


def _blur(ink, sigma):
    """Gaussian blur of a float ink map (local averaging for each dot)."""
    if _CV2:
        k = max(1, int(sigma) * 2 + 1)
        return cv2.GaussianBlur(ink, (k, k), sigma)
    img = Image.fromarray((ink * 255).astype(np.uint8))
    from PIL import ImageFilter
    img = img.filter(ImageFilter.GaussianBlur(sigma))
    return np.asarray(img).astype(np.float32) / 255.0


def _screen(ink, cell, angle_deg, dot_scale, ss):
    """Render one halftone screen; returns a float coverage map (H,W) in 0..1.

    `ink` is 0..1 where 1 = full ink (darkest). Dots sit on a grid rotated by
    `angle_deg`; each dot's area is proportional to the local ink amount.
    """
    H, W = ink.shape
    ink = _blur(ink, max(1.0, cell / 2.0))
    canvas = Image.new("L", (W * ss, H * ss), 0)
    draw = ImageDraw.Draw(canvas)

    theta = math.radians(angle_deg)
    c, s = math.cos(theta), math.sin(theta)
    cx, cy = W / 2.0, H / 2.0
    max_r = (cell / 2.0) * math.sqrt(2.0) * dot_scale
    reach = int(math.hypot(W, H) / cell) + 2

    for i in range(-reach, reach + 1):
        gx = i * cell
        for j in range(-reach, reach + 1):
            gy = j * cell
            x = cx + gx * c - gy * s
            y = cy + gx * s + gy * c
            if -cell <= x <= W + cell and -cell <= y <= H + cell:
                val = ink[min(H - 1, max(0, int(y))), min(W - 1, max(0, int(x)))]
                if val <= 0.01:
                    continue
                r = math.sqrt(val) * max_r
                if r < 0.25:
                    continue
                draw.ellipse([(x - r) * ss, (y - r) * ss,
                              (x + r) * ss, (y + r) * ss], fill=255)

    cov = canvas.resize((W, H), Image.LANCZOS)
    return np.asarray(cov).astype(np.float32) / 255.0


def _mono_halftone(rgb, p, ss):
    g = _prep_gray(rgb, p)
    gray = np.asarray(g).astype(np.float32) / 255.0
    ink = gray if p.invert else (1.0 - gray)          # dots = dark (or light)
    cov = _screen(ink, p.cell, p.angle, p.dot_scale, ss)

    if p.invert:                                       # light dots on black
        out = (cov[..., None] * np.array([235, 235, 235])).astype(np.uint8)
    else:                                              # black dots on white
        v = ((1.0 - cov) * 255).astype(np.uint8)
        out = np.repeat(v[..., None], 3, axis=2)
    return Image.fromarray(out)


def _cmyk_halftone(rgb, p, ss):
    """True CMYK colour halftone with the four classic screen angles."""
    arr = np.asarray(rgb).astype(np.float32) / 255.0
    R, G, B = arr[..., 0], arr[..., 1], arr[..., 2]
    K = 1.0 - np.maximum(np.maximum(R, G), B)
    denom = np.clip(1.0 - K, 1e-6, 1.0)
    C = (1.0 - R - K) / denom
    M = (1.0 - G - K) / denom
    Y = (1.0 - B - K) / denom
    C, M, Y = (np.clip(x, 0, 1) for x in (C, M, Y))

    covC = _screen(C, p.cell, _ANGLES["C"], p.dot_scale, ss)
    covM = _screen(M, p.cell, _ANGLES["M"], p.dot_scale, ss)
    covY = _screen(Y, p.cell, _ANGLES["Y"], p.dot_scale, ss)
    covK = _screen(K, p.cell, _ANGLES["K"], p.dot_scale, ss)

    # Subtractive compositing on white paper.
    oneK = 1.0 - covK
    out = np.stack([(1 - covC) * oneK, (1 - covM) * oneK, (1 - covY) * oneK], -1)
    return Image.fromarray((out * 255).astype(np.uint8))
