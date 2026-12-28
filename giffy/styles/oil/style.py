"""Oil / painterly art style (stroke-based rendering).

Faithful, simplified implementation of Hertzmann 1998, "Painterly Rendering with
Curved Brush Strokes of Multiple Sizes": paint the image in coarse-to-fine
layers, placing curved brush strokes that follow image contours (perpendicular
to the luminance gradient) only where the canvas still differs from a blurred
reference. Produces real directional brushstrokes, not just a smoothing filter.

Style presets (Impressionist / Expressionist / Pointillist / Colorist Wash) set
the paper's parameters. Colour by default; `--mono` for grayscale.
"""

from __future__ import annotations

import sys

import numpy as np
from PIL import Image

from giffy.core.io_image import to_gray
from giffy.core.registry import register
from giffy.core.types import Rendering

try:
    import cv2
    _CV2 = True
except Exception:
    _CV2 = False

# Presets from the paper: radii, T (error threshold), f_c (curvature),
# f_sigma (blur factor), opacity, min/max stroke length, jitter(value), dots
_PRESETS = {
    "impressionist": dict(radii=(8, 4, 2), T=100, f_c=1.0, f_sigma=0.5,
                          opacity=1.0, min_len=4, max_len=16, vjit=0.0, dots=False),
    "expressionist": dict(radii=(8, 4, 2), T=50, f_c=0.25, f_sigma=0.5,
                          opacity=0.7, min_len=10, max_len=16, vjit=0.5, dots=False),
    "colorist":      dict(radii=(8, 4, 2), T=200, f_c=1.0, f_sigma=0.5,
                          opacity=0.5, min_len=4, max_len=16, vjit=0.0, dots=False),
    "pointillist":   dict(radii=(4, 2), T=100, f_c=1.0, f_sigma=0.5,
                          opacity=1.0, min_len=0, max_len=0, vjit=0.0, dots=True),
}


@register
class OilStyle:
    name = "oil"
    help = "Oil / painterly — stroke-based brush rendering (colour or mono)"

    @staticmethod
    def add_args(p):
        p.add_argument("--style", default="impressionist", choices=list(_PRESETS),
                       help="painterly preset (default: impressionist)")
        p.add_argument("--max-size", type=int, default=800,
                       help="longest side of the output in px (bigger = slower)")
        p.add_argument("--detail", type=float, default=1.0,
                       help="brush scale multiplier; <1 finer, >1 chunkier")
        p.add_argument("--threshold", type=float, default=None,
                       help="override error threshold T (default: from preset)")
        p.add_argument("--mono", action="store_true", help="grayscale output")
        p.add_argument("--seed", type=int, default=0, help="jitter/shuffle seed")

    @staticmethod
    def render(rgb, p):
        if not _CV2:
            raise SystemExit("oil needs OpenCV:  pip install opencv-python")

        W, H = rgb.size
        scale = min(1.0, p.max_size / max(W, H))
        if scale < 1.0:
            rgb = rgb.resize((max(1, int(W * scale)), max(1, int(H * scale))),
                             Image.LANCZOS)
        src = np.asarray(rgb).astype(np.float32)        # H x W x 3 RGB
        if p.mono:
            g = np.asarray(to_gray(rgb)).astype(np.float32)
            src = np.repeat(g[..., None], 3, axis=2)
        H, W = src.shape[:2]

        cfg = dict(_PRESETS[p.style])
        if p.threshold is not None:
            cfg["T"] = p.threshold
        radii = [max(1, int(round(r * p.detail))) for r in cfg["radii"]]
        print(f"oil: style={p.style} radii={radii} T={cfg['T']} "
              f"opacity={cfg['opacity']}", file=sys.stderr)

        rng = np.random.default_rng(p.seed)
        out = _paint(src, radii, cfg, rng)
        return Rendering(text=None, ansi=None,
                         image=Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)))


# ---------------------------------------------------------------------------
def _paint(src, radii, cfg, rng):
    H, W = src.shape[:2]
    # init to the average colour; the first (largest) layer then covers the
    # whole canvas with big strokes, building the painterly base. Finer layers
    # add detail only where the canvas still differs from the reference.
    canvas = np.empty_like(src)
    canvas[:] = src.reshape(-1, 3).mean(axis=0)

    for i, R in enumerate(radii):
        sigma = max(0.5, cfg["f_sigma"] * R)
        ref = cv2.GaussianBlur(src, (0, 0), sigma)
        _paint_layer(canvas, ref, R, cfg, rng, force_all=(i == 0))
    return canvas


def _paint_layer(canvas, ref, R, cfg, rng, force_all=False):
    H, W = ref.shape[:2]
    grid = max(1, int(R))
    T = cfg["T"]

    diff = np.sqrt(((canvas - ref) ** 2).sum(axis=2))    # per-pixel colour dist

    # luminance gradient of the reference (stroke direction source)
    lum = (0.30 * ref[..., 0] + 0.59 * ref[..., 1] + 0.11 * ref[..., 2])
    gx = cv2.Sobel(lum, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(lum, cv2.CV_32F, 0, 1, ksize=3)
    gmag = np.sqrt(gx * gx + gy * gy) + 1e-8

    strokes = []
    for y in range(0, H, grid):
        for x in range(0, W, grid):
            block = diff[y:y + grid, x:x + grid]
            if block.size == 0:
                continue
            if not force_all and float(block.mean()) <= T:
                continue
            # seed at the worst pixel in the block
            by, bx = np.unravel_index(int(block.argmax()), block.shape)
            sy, sx = y + by, x + bx
            strokes.append(_make_stroke(sx, sy, R, ref, canvas, gx, gy, gmag, cfg))

    rng.shuffle(strokes)
    overlay = canvas.copy()
    for pts, color in strokes:
        c = _jitter(color, cfg, rng)
        if cfg["dots"] or len(pts) < 2:
            cv2.circle(overlay, (int(pts[0][0]), int(pts[0][1])), max(1, R),
                       c, -1, cv2.LINE_AA)
        else:
            cv2.polylines(overlay, [np.array(pts, np.int32)], False, c,
                          thickness=max(1, 2 * R), lineType=cv2.LINE_AA)
    a = cfg["opacity"]
    canvas[:] = overlay if a >= 1.0 else cv2.addWeighted(overlay, a, canvas, 1 - a, 0)


def _make_stroke(x, y, R, ref, canvas, gx, gy, gmag, cfg):
    H, W = ref.shape[:2]
    color = ref[y, x].copy()
    pts = [(x, y)]
    if cfg["dots"] or cfg["max_len"] <= 0:
        return pts, color

    dx = dy = 0.0
    fx, fy = float(x), float(y)
    for i in range(1, cfg["max_len"] + 1):
        iy, ix = int(round(fy)), int(round(fx))
        if not (0 <= ix < W and 0 <= iy < H):
            break
        # stopping rule: past min length, stop if the stroke colour fits the
        # reference here worse than the canvas already does.
        if i > cfg["min_len"]:
            d_stroke = np.linalg.norm(ref[iy, ix] - color)
            d_canvas = np.linalg.norm(ref[iy, ix] - canvas[iy, ix])
            if d_stroke > d_canvas:
                break
        g = gmag[iy, ix]
        gxv, gyv = gx[iy, ix], gy[iy, ix]
        if g < 1e-3:
            if i > cfg["min_len"]:
                break
            ndx, ndy = dx, dy            # keep previous direction
        else:
            ndx, ndy = -gyv / g, gxv / g  # perpendicular to gradient
            if dx * ndx + dy * ndy < 0:   # keep the stroke from doubling back
                ndx, ndy = -ndx, -ndy
            fc = cfg["f_c"]
            ndx = fc * ndx + (1 - fc) * dx
            ndy = fc * ndy + (1 - fc) * dy
            n = np.hypot(ndx, ndy) + 1e-8
            ndx, ndy = ndx / n, ndy / n
        dx, dy = ndx, ndy
        fx += R * dx
        fy += R * dy
        pts.append((fx, fy))
    return pts, color


def _jitter(color, cfg, rng):
    c = color.copy()
    if cfg["vjit"] > 0:
        f = 1.0 + (rng.random() - 0.5) * cfg["vjit"]
        c = np.clip(c * f, 0, 255)
    return (float(c[0]), float(c[1]), float(c[2]))
