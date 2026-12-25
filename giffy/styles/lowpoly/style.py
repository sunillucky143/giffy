"""Low-poly / triangulation art style.

Scatters points across the image — denser along edges so triangles snap to
features — builds a Delaunay triangulation, and fills each triangle with the
average colour of the pixels under it. The result is a faceted, geometric
"low-poly" rendering. Colour by default; `--mono` for grayscale facets.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

from giffy.core import enhance
from giffy.core.io_image import to_gray
from giffy.core.registry import register
from giffy.core.types import Rendering

try:
    import cv2
    _CV2 = True
except Exception:
    _CV2 = False


@register
class LowPolyStyle:
    name = "lowpoly"
    help = "Low-poly / triangulated facets (colour or mono)"

    @staticmethod
    def add_args(p):
        p.add_argument("--points", type=int, default=None,
                       help="number of points (default: auto from size + detail)")
        p.add_argument("--edge-weight", type=float, default=0.7,
                       help="fraction of points placed on edges (0..1)")
        p.add_argument("--stroke", action="store_true",
                       help="draw triangle outlines (stained-glass look)")
        p.add_argument("--mono", action="store_true",
                       help="grayscale facets instead of colour")
        p.add_argument("--max-size", type=int, default=1200,
                       help="longest side of the output image in px")
        p.add_argument("--seed", type=int, default=0,
                       help="random seed (keep fixed for stable video)")
        p.add_argument("--detail-blur", type=float, default=0.0,
                       help="pre-blur to simplify (0 = off)")

    @staticmethod
    def render(rgb, p):
        if not _CV2:
            raise SystemExit("lowpoly needs OpenCV:  pip install opencv-python")

        W, H = rgb.size
        scale = min(1.0, p.max_size / max(W, H))
        if scale < 1.0:
            rgb = rgb.resize((max(1, int(W * scale)), max(1, int(H * scale))),
                             Image.LANCZOS)
        W, H = rgb.size
        src = np.asarray(rgb).astype(np.uint8)           # RGB

        gray = np.asarray(to_gray(rgb))
        n = p.points if p.points is not None else _auto_points(gray, W, H)
        import sys
        print(f"lowpoly: points={n} edge_weight={p.edge_weight}", file=sys.stderr)
        pts = _points(gray, n, p.edge_weight, p.seed, W, H)

        sample = src
        if p.detail_blur > 0:
            k = max(1, int(p.detail_blur) * 2 + 1)
            sample = cv2.GaussianBlur(src, (k, k), p.detail_blur)
        if p.mono:
            g = cv2.cvtColor(sample, cv2.COLOR_RGB2GRAY)
            sample = cv2.cvtColor(g, cv2.COLOR_GRAY2RGB)

        out = _triangulate(pts, sample, W, H, stroke=p.stroke)
        return Rendering(text=None, ansi=None, image=Image.fromarray(out))


# ---------------------------------------------------------------------------
def _auto_points(gray, W, H):
    """Pick a point count from image size and how busy (edge-dense) it is.

    Big, detailed, texture-heavy scenes (a canyon) get far more points than a
    simple subject on a plain background (a portrait), so busy images don't
    come out 'melted' at the default.
    """
    area = W * H
    edges = cv2.Canny(gray, 50, 150)
    edge_frac = float((edges > 0).mean())          # ~0.03 simple .. ~0.2 busy
    base = area / 400.0
    n = base * (1.0 + edge_frac * 4.0)
    return int(max(1500, min(14000, n)))


def _points(gray, n, edge_weight, seed, W, H):
    rng = np.random.default_rng(seed)
    pts = []

    # border frame so triangles cover the whole image
    step = max(1, min(W, H) // 12)
    for x in range(0, W, step):
        pts += [(x, 0), (x, H - 1)]
    for y in range(0, H, step):
        pts += [(0, y), (W - 1, y)]
    pts += [(W - 1, H - 1)]

    n_edge = int(n * edge_weight)
    n_rand = n - n_edge

    edges = cv2.Canny(gray, 50, 150)
    ys, xs = np.nonzero(edges)
    if len(xs) and n_edge:
        idx = rng.choice(len(xs), size=min(n_edge, len(xs)), replace=False)
        pts += list(zip(xs[idx].tolist(), ys[idx].tolist()))

    if n_rand > 0:
        rx = rng.integers(0, W, n_rand)
        ry = rng.integers(0, H, n_rand)
        pts += list(zip(rx.tolist(), ry.tolist()))

    # dedupe + clamp inside the Subdiv rect
    seen = set()
    clean = []
    for x, y in pts:
        x = min(W - 1, max(0, int(x)))
        y = min(H - 1, max(0, int(y)))
        if (x, y) not in seen:
            seen.add((x, y))
            clean.append((x, y))
    return clean


def _triangulate(points, sample, W, H, stroke=False):
    subdiv = cv2.Subdiv2D((0, 0, W, H))
    for x, y in points:
        subdiv.insert((float(x), float(y)))
    triangles = subdiv.getTriangleList()

    out = np.zeros((H, W, 3), dtype=np.uint8)
    Hc, Wc = H - 1, W - 1
    for t in triangles:
        p1 = (t[0], t[1]); p2 = (t[2], t[3]); p3 = (t[4], t[5])
        if any(x < 0 or x > W or y < 0 or y > H for x, y in (p1, p2, p3)):
            continue
        tri = np.array([p1, p2, p3], dtype=np.int32)
        cx = int((t[0] + t[2] + t[4]) / 3)
        cy = int((t[1] + t[3] + t[5]) / 3)
        # average of centroid + the three vertices for a stable facet colour
        cols = []
        for x, y in ((cx, cy), p1, p2, p3):
            xi = min(Wc, max(0, int(x)))
            yi = min(Hc, max(0, int(y)))
            cols.append(sample[yi, xi])
        color = tuple(int(c) for c in np.mean(cols, axis=0))
        cv2.fillConvexPoly(out, tri, color, lineType=cv2.LINE_AA)
        if stroke:
            cv2.polylines(out, [tri], True, (20, 20, 20), 1, cv2.LINE_AA)
    return out
