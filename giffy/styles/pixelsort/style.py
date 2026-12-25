"""Pixel sorting / glitch art style.

Within each row (or column), contiguous runs of pixels are re-ordered by a key
(brightness, hue, ...). Which pixels belong to a run is decided by an interval
function — a brightness threshold band by default — producing the signature
"melting / streaking" glitch look. Colour by default; `--mono` for grayscale.
"""

from __future__ import annotations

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


@register
class PixelSortStyle:
    name = "pixelsort"
    help = "Pixel sorting / glitch — sort pixel runs by brightness/hue (colour or mono)"

    @staticmethod
    def add_args(p):
        p.add_argument("--direction", choices=["horizontal", "vertical", "both"],
                       default="horizontal", help="sort along rows, columns, or both")
        p.add_argument("--key", default="brightness",
                       choices=["brightness", "value", "hue", "saturation",
                                "red", "green", "blue"],
                       help="what to sort each run by")
        p.add_argument("--order", choices=["asc", "desc"], default="asc",
                       help="ascending or descending sort")
        p.add_argument("--interval", default="threshold",
                       choices=["threshold", "edges", "random", "full"],
                       help="how runs are chosen within a line")
        p.add_argument("--low", type=float, default=None,
                       help="low brightness bound 0..1 (default: auto)")
        p.add_argument("--high", type=float, default=None,
                       help="high brightness bound 0..1 (default: auto)")
        p.add_argument("--invert-mask", action="store_true",
                       help="sort the pixels OUTSIDE the threshold band instead")
        p.add_argument("--rand-max", type=int, default=60,
                       help="max run length for --interval random (px)")
        p.add_argument("--mono", action="store_true", help="grayscale output")
        p.add_argument("--max-size", type=int, default=1200,
                       help="longest side of the output image in px")
        p.add_argument("--seed", type=int, default=0, help="seed for random interval")

    @staticmethod
    def render(rgb, p):
        import sys

        W, H = rgb.size
        scale = min(1.0, p.max_size / max(W, H))
        if scale < 1.0:
            rgb = rgb.resize((max(1, int(W * scale)), max(1, int(H * scale))),
                             Image.LANCZOS)
        arr = np.asarray(rgb).astype(np.uint8).copy()      # H x W x 3, RGB
        if p.mono:
            g = np.asarray(to_gray(rgb))
            arr = np.repeat(g[..., None], 3, axis=2)
        H, W = arr.shape[:2]

        luma = (0.299 * arr[..., 0] + 0.587 * arr[..., 1]
                + 0.114 * arr[..., 2]) / 255.0              # 0..1
        key = _key_map(arr, p.key, luma)

        lo, hi = _auto_bounds(luma, p.low, p.high)
        print(f"pixelsort: dir={p.direction} key={p.key} interval={p.interval} "
              f"low={lo:.2f} high={hi:.2f} order={p.order}", file=sys.stderr)

        desc = (p.order == "desc")
        rng = np.random.default_rng(p.seed)

        if p.direction in ("horizontal", "both"):
            _sort_lines(arr, key, luma, lo, hi, p, desc, rng, axis=0)
        if p.direction in ("vertical", "both"):
            # transpose to reuse the row sorter, then transpose back
            arr_t = np.ascontiguousarray(arr.transpose(1, 0, 2))
            key_t = np.ascontiguousarray(key.T)
            luma_t = np.ascontiguousarray(luma.T)
            _sort_lines(arr_t, key_t, luma_t, lo, hi, p, desc, rng, axis=0)
            arr[:] = arr_t.transpose(1, 0, 2)

        return Rendering(text=None, ansi=None, image=Image.fromarray(arr))


# ---------------------------------------------------------------------------
def _key_map(arr, key, luma):
    if key in ("brightness",):
        return luma
    if key == "red":
        return arr[..., 0].astype(np.float32)
    if key == "green":
        return arr[..., 1].astype(np.float32)
    if key == "blue":
        return arr[..., 2].astype(np.float32)
    if key in ("hue", "saturation", "value"):
        if _CV2:
            hsv = cv2.cvtColor(arr, cv2.COLOR_RGB2HSV)
            idx = {"hue": 0, "saturation": 1, "value": 2}[key]
            return hsv[..., idx].astype(np.float32)
        # fallback without cv2
        mx = arr.max(axis=2).astype(np.float32)
        if key == "value":
            return mx
        mn = arr.min(axis=2).astype(np.float32)
        if key == "saturation":
            return np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0) * 255
        return luma * 255
    return luma


def _auto_bounds(luma, low, high):
    """Default to a WIDE band: sort everything except near-black / near-white.

    This is the classic pixel-sort behaviour and stays visible even when one
    tone dominates the image (a plain background), where narrow percentile
    bands collapse and nothing would sort.
    """
    lo = 0.10 if low is None else float(low)
    hi = 0.90 if high is None else float(high)
    if hi <= lo:
        lo, hi = max(0.0, lo - 0.05), min(1.0, hi + 0.05)
    return lo, hi


def _row_mask(luma_row, lo, hi, p, rng, width):
    """Boolean mask of which pixels in a line are part of a sortable run."""
    if p.interval == "full":
        m = np.ones(width, dtype=bool)
    elif p.interval == "random":
        m = np.ones(width, dtype=bool)             # runs come from random splits
    else:                                          # threshold (edges handled in caller)
        m = (luma_row >= lo) & (luma_row <= hi)
    if p.invert_mask and p.interval in ("threshold",):
        m = ~m
    return m


def _runs_from_mask(mask):
    """Yield (start, end) of contiguous True runs in a boolean array."""
    if not mask.any():
        return
    idx = np.flatnonzero(np.diff(np.concatenate(([0], mask.view(np.int8), [0]))))
    for a, b in zip(idx[0::2], idx[1::2]):
        yield int(a), int(b)


def _sort_lines(arr, key, luma, lo, hi, p, desc, rng, axis=0):
    H, W = arr.shape[:2]

    edges = None
    if p.interval == "edges":
        gray = (luma * 255).astype(np.uint8)
        edges = cv2.Canny(gray, 60, 160) > 0 if _CV2 else None

    for y in range(H):
        if p.interval == "random":
            # split the row into random-length segments and sort each
            x = 0
            while x < W:
                seg = min(W - x, int(rng.integers(8, p.rand_max + 1)))
                _sort_run(arr, key, y, x, x + seg, desc)
                x += seg
            continue

        mask = _row_mask(luma[y], lo, hi, p, rng, W)
        if p.interval == "edges" and edges is not None:
            mask = mask & ~edges[y]                # break runs at edges

        for a, b in _runs_from_mask(mask):
            if b - a > 1:
                _sort_run(arr, key, y, a, b, desc)


def _sort_run(arr, key, y, a, b, desc):
    order = np.argsort(key[y, a:b], kind="stable")
    if desc:
        order = order[::-1]
    arr[y, a:b] = arr[y, a:b][order]
