"""Braille dot-matrix art style.

Renders an image as Unicode Braille characters (U+2800-U+28FF): each cell is a
2x4 grid of dots, and brightness controls how many dots light up, so the picture
is drawn entirely out of dots. Supports monochrome or colour, and produces a
text version, a colour terminal (ANSI) version, and a rendered image.
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageOps, ImageEnhance

from giffy.core import enhance
from giffy.core.io_image import to_gray
from giffy.core.registry import register
from giffy.core.types import Rendering

# Bit weight of each dot in the 2x4 cell, indexed [row(0..3)][col(0..1)].
_W = np.array([[0x01, 0x08],
               [0x02, 0x10],
               [0x04, 0x20],
               [0x40, 0x80]], dtype=np.uint8)


@register
class BrailleStyle:
    name = "braille"
    help = "Unicode Braille dot-matrix art (mono or colour)"
    color_switch = True       # reads the shared --color flag

    # -- CLI options specific to this art ---------------------------------
    @staticmethod
    def add_args(p):
        p.add_argument("-w", "--width", type=int, default=None,
                       help="width in cells (default: auto from image size)")
        p.add_argument("--gamma", type=float, default=None,
                       help="gamma (<1 brightens mids; default: auto)")
        p.add_argument("--contrast", type=float, default=1.0,
                       help="global contrast multiplier")
        p.add_argument("--local", type=float, default=1.8,
                       help="local-contrast / feature strength (0 = off)")
        p.add_argument("--exposure", type=float, default=None,
                       help="shadow/highlight lift (default: auto; 0 = off)")
        p.add_argument("--no-dither", action="store_true",
                       help="hard threshold instead of Floyd-Steinberg dithering")
        p.add_argument("--threshold", type=int, default=None,
                       help="0-255 cutoff for --no-dither (default: Otsu)")
        p.add_argument("--invert", dest="invert", action="store_true",
                       default=None, help="force light dots on dark source")
        p.add_argument("--no-invert", dest="invert", action="store_false",
                       help="force no inversion")
        p.add_argument("--bg", choices=["auto", "keep"], default="auto",
                       help="auto: drop a plain backdrop; keep: render it")
        p.add_argument("--recover", action="store_true",
                       help="hard mode: denoise + fine equalize + edges")
        p.add_argument("--edge", type=float, default=0.6,
                       help="edge-overlay strength in --recover (0 = none)")
        p.add_argument("--dot", type=int, default=None,
                       help="dot size px in the rendered image (default: auto)")

    # -- the render --------------------------------------------------------
    @staticmethod
    def render(rgb, p):
        """rgb: PIL RGB image (one frame). p: parsed args. -> Rendering."""
        gray = to_gray(rgb)

        # width
        w0, h0 = gray.size
        cols = p.width if p.width is not None else max(40, min(200, round(w0 / 2)))

        # exposure strength (auto by darkness)
        if p.exposure is not None:
            exposure = p.exposure
        else:
            m = enhance.mean_brightness(ImageOps.autocontrast(gray))
            exposure = 4.0 if m < 60 else 3.0 if m < 100 else 2.0

        invert = p.invert if p.invert is not None else False
        gamma = p.gamma

        # ---- enhancement pipeline ----
        removed = False
        if p.bg != "keep":
            g2, removed, bg_light = enhance.remove_background(gray)
            if removed:
                gray = g2
                if bg_light:
                    invert = False

        if p.recover:
            gray = enhance.recover_detail(gray, edge=p.edge)
        elif exposure > 0:
            gray = enhance.normalize_exposure(gray, exposure)

        gray = ImageOps.autocontrast(gray, cutoff=1)

        # auto gamma if not set
        if gamma is None:
            med = _median(gray)
            gamma = math_safe_gamma(med)

        # resize to the dot grid (cells are ~2x taller than wide)
        rows = max(1, round(cols * (gray.size[1] / gray.size[0]) * 0.5))
        dot_w, dot_h = cols * 2, rows * 4
        small = gray.resize((dot_w, dot_h), Image.LANCZOS)

        if p.local > 0:
            small = enhance.local_contrast(small, p.local, max(2, dot_w // 10))
        small = ImageOps.autocontrast(small, cutoff=1)
        if p.contrast != 1.0:
            small = ImageEnhance.Contrast(small).enhance(p.contrast)
        if gamma != 1.0:
            lut = [min(255, int((i / 255) ** gamma * 255)) for i in range(256)]
            small = small.point(lut)
        if invert:
            small = ImageOps.invert(small)

        # ---- pack to braille bits ----
        if p.no_dither:
            thr = p.threshold if p.threshold is not None else enhance.otsu_threshold(small)
            bw = small.point(lambda v: 255 if v >= thr else 0).convert("1")
        else:
            bw = small.convert("1")
        lit = (np.asarray(bw) > 0).reshape(rows, 4, cols, 2)
        bits = np.zeros((rows, cols), dtype=np.uint16)
        for dy in range(4):
            for dx in range(2):
                bits |= lit[:, dy, :, dx] * _W[dy, dx]

        text = _bits_to_text(bits)

        # per-cell colour (sampled from the source) for colour modes
        colours = None
        if getattr(p, "color", False):
            cimg = np.asarray(rgb.resize((cols, rows), Image.LANCZOS))

            colours = cimg

        dot = p.dot if p.dot is not None else max(2, round(1200 / (rows * 5)))
        image = _render_image(bits, dot=dot, colours=colours)
        ansi = _ansi(bits, colours) if colours is not None else None

        return Rendering(text=text, ansi=ansi, image=image)


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------

def math_safe_gamma(median):
    import math
    median = min(254, max(1, median))
    g = math.log(0.5) / math.log(median / 255.0)
    return round(max(0.8, min(1.25, g)), 2)


def _median(gray):
    h = gray.histogram()[:256]
    total = sum(h) or 1
    acc = 0
    for i, c in enumerate(h):
        acc += c
        if acc >= total / 2:
            return i
    return 128


def _bits_to_text(bits):
    base = 0x2800
    return "\n".join("".join(chr(base + int(v)) for v in row) for row in bits)


def _render_image(bits, dot=3, gap=1, pad=2, fg=(235, 235, 235),
                  bg=(0, 0, 0), colours=None):
    """Draw the dots into an RGB image (numpy). colours: (rows,cols,3) or None."""
    rows, cols = bits.shape
    step = dot + gap
    pitch_x = 2 * step + gap
    pitch_y = 4 * step + gap
    W = pad * 2 + cols * pitch_x
    H = pad * 2 + rows * pitch_y
    out = np.zeros((H, W, 3), dtype=np.uint8)
    out[:, :] = bg

    for dy in range(4):
        for dx in range(2):
            mask = (bits & int(_W[dy, dx])) > 0
            ry, cx = np.nonzero(mask)
            if ry.size == 0:
                continue
            x0 = pad + cx * pitch_x + dx * step
            y0 = pad + ry * pitch_y + dy * step
            col = colours[ry, cx] if colours is not None else np.array(fg, np.uint8)
            for oy in range(dot):
                for ox in range(dot):
                    out[y0 + oy, x0 + ox] = col
    return Image.fromarray(out)


def _ansi(bits, colours):
    """Colour terminal string: each Braille cell printed in its source colour."""
    base = 0x2800
    rows, cols = bits.shape
    lines = []
    for y in range(rows):
        parts = []
        for x in range(cols):
            r, g, b = (int(c) for c in colours[y, x])
            parts.append(f"\033[38;2;{r};{g};{b}m{chr(base + int(bits[y, x]))}")
        lines.append("".join(parts) + "\033[0m")
    return "\n".join(lines)
