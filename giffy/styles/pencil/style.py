"""Pencil sketch art style (graphite, charcoal or coloured pencil).

The picture is drawn, not filtered: tens of thousands of separate pencil
strokes, each one traced along the form and pressed as hard as the tone still
missing at that spot. The recipe was tuned against 15 real drawings from the
Smithsonian's open-access collection; see README.md for what they taught us.

Stroke direction uses an edge tangent field (Kang, Lee & Chui 2007); building
tone up from strokes until it matches follows Salisbury et al. 1994/1997.
"""

from __future__ import annotations

import sys

import numpy as np
from PIL import Image

from giffy.core.io_image import to_gray
from giffy.core.media import blur, noise, step
from giffy.core.registry import register
from giffy.core.types import Rendering

try:
    import cv2
    _CV2 = True
except Exception:
    _CV2 = False

# A pass is (turn from the form in radians, stroke length, how many strokes,
#            width in px on a 1500 px sheet, only where the tone is above).
_LAYERS = [(0.0, .045, .35, 2, .12), (0.0, .035, .70, 1, 0.0),
           (0.3, .028, .60, 1, .10), (0.0, .030, .50, 2, .42),
           (0.0, .018, 1.0, 1, 0.0), (0.0, .012, .80, 2, .60)]
_HATCH = [(0.0, .060, .45, 2, 0.0), (1.05, .050, .50, 2, .16),
          (0.0, .045, .45, 2, .30), (-0.6, .040, .45, 2, .45),
          (0.0, .020, .40, 2, .60)]
_CHARCOAL = [(0.0, .060, .40, 5, .05), (0.0, .045, .40, 3, 0.0),
             (0.4, .040, .40, 4, .30), (0.0, .025, .70, 2, 0.0),
             (0.0, .020, .60, 4, .55)]

# line:  contour strength          shade: how dark the shading goes
# width: stroke width              smudge: rubbed smooth tone under the strokes
# grain: how much the paper tooth shows      gap: spacing of the strokes
_PRESETS = {
    "graphite": dict(line=1.0, shade=1.0, width=1.0, smudge=0.50, grain=0.55,
                     gap=.0028, layers=_LAYERS, color=False),
    "outline":  dict(line=1.6, shade=0.17, width=1.0, smudge=0.10, grain=0.45,
                     gap=.0032, layers=_LAYERS, color=False),
    "hatch":    dict(line=1.1, shade=1.0, width=1.0, smudge=0.05, grain=0.40,
                     gap=.0050, layers=_HATCH, color=False),
    "charcoal": dict(line=0.9, shade=1.45, width=1.0, smudge=0.80, grain=0.62,
                     gap=.0046, layers=_CHARCOAL, color=False),
    "colored":  dict(line=0.8, shade=0.9, width=1.0, smudge=0.45, grain=0.60,
                     gap=.0028, layers=_LAYERS, color=True),
}
_PAPER = np.array([0.965, 0.955, 0.930], np.float32)
_LEAD = {"graphite": (0.13, 0.13, 0.145), "charcoal": (0.07, 0.065, 0.065)}
_DARKEST = 0.92              # even a hard-pressed pencil lets some paper through
_SHEET = 1500                # px the stroke widths above refer to
_MIN_DRAW = 1100             # draw at least this large, then shrink: fine strokes
_MAX_ENLARGE = 3.0           # small photos are drawn larger, up to this much


@register
class PencilStyle:
    name = "pencil"
    help = "Pencil sketch — drawn stroke by stroke (graphite, charcoal, coloured)"

    @staticmethod
    def add_args(p):
        p.add_argument("--style", default="graphite", choices=list(_PRESETS),
                       help="preset: graphite, outline (mostly line), hatch "
                            "(bold cross-hatching), charcoal, colored")
        p.add_argument("--max-size", type=int, default=_SHEET,
                       help="longest side of the drawing in px; small photos are "
                            "drawn up to 3x larger so strokes stay fine")
        p.add_argument("--line", type=float, default=None,
                       help="outline strength, 0-2 (default: from preset)")
        p.add_argument("--shade", type=float, default=None,
                       help="how dark the shading goes, 0-1.5 (default: from preset)")
        p.add_argument("--stroke", type=float, default=None,
                       help="stroke width, 0.5-4 (default: from preset)")
        p.add_argument("--smudge", type=float, default=None,
                       help="rubbed, smooth shading, 0-1 (default: from preset)")
        p.add_argument("--angle", type=float, default=50,
                       help="hatching direction in calm areas, in degrees")
        p.add_argument("--border", type=float, default=0.4,
                       help="shading thins out towards the paper edge, 0-1")
        p.add_argument("--seed", type=int, default=0, help="changes the strokes")

    @staticmethod
    def render(rgb, p):
        if not _CV2:
            raise SystemExit("pencil needs OpenCV:  pip install opencv-python")

        cfg = dict(_PRESETS[p.style])
        for key, val in (("line", p.line), ("shade", p.shade),
                         ("width", p.stroke), ("smudge", p.smudge)):
            if val is not None:
                cfg[key] = max(0.0, float(val))
        cfg["width"] = float(np.clip(cfg["width"], 0.5, 6))
        cfg["smudge"] = min(1.0, cfg["smudge"])
        cfg["border"] = float(np.clip(p.border, 0, 1))
        cfg["lead"] = _LEAD.get(p.style, _LEAD["graphite"])

        W, H = rgb.size
        target = min(max(1, p.max_size), max(W, H) * _MAX_ENLARGE)
        work = max(target, min(_MIN_DRAW, max(W, H) * _MAX_ENLARGE))
        out = _draw(_fit(rgb, work), cfg, p.angle, p.seed)
        img = _fit(Image.fromarray(out), target, (W, H))
        print(f"pencil: style={p.style} size={img.size[0]}x{img.size[1]} "
              f"line={cfg['line']} shade={cfg['shade']} stroke={cfg['width']}",
              file=sys.stderr)
        return Rendering(text=None, ansi=None, image=img)


def _fit(img, side, shape=None):
    W, H = shape or img.size
    k = side / max(W, H)
    size = (max(1, round(W * k)), max(1, round(H * k)))
    return img if size == img.size else img.resize(size, Image.LANCZOS)


# ---------------------------------------------------------------------------
def _draw(rgb, cfg, angle, seed):
    gray = np.asarray(to_gray(rgb)).astype(np.float32) / 255
    shape = gray.shape
    S = float(max(shape))
    rng = np.random.default_rng(seed)
    clean = gray
    for _ in range(2):                       # drop texture, keep the forms
        clean = cv2.bilateralFilter(clean, 9, 0.085, max(0.5, S * 0.0025))

    bright = _stretch(clean)
    focus = _focus(clean, S)
    sheet = _sheet_mask(shape, S, cfg["border"], seed + 31)
    want = _tone(bright, focus, S, cfg["shade"]) * (0.4 + 0.6 * sheet)
    lead = np.array(cfg["lead"], np.float32)
    if cfg["color"]:
        lead, chroma = _pencil_colors(rgb, S)
        # light but colourful areas still need pencil to show their colour
        want = np.maximum(want, np.clip(chroma / 95, 0, 0.55) * cfg["shade"]
                          * (0.4 + 0.6 * sheet))
    flow = _flow(clean, S, angle, seed)

    # paper tooth: graphite sits on the peaks and skips the valleys
    tooth = (noise(shape, max(2, S / 1.5), 1, seed + 8) * 0.60
             + noise(shape, max(2, S / 4), 1, seed + 9) * 0.35)
    grain = cfg["grain"] * tooth

    # 1. a light rubbed layer, 2. strokes until the tone is there, 3. contours
    rubbed = blur(want, S * 0.0012) * cfg["smudge"] * sheet * (0.35 + 0.65 * focus)
    light = 1 - np.clip(rubbed * (1 + 0.9 * grain), 0, 0.95)
    light = _shade(light, want, sheet, flow, S, cfg, grain, rng)
    line = _contours(bright, flow, S, cfg, rng) * (0.35 + 0.65 * sheet)
    # a dark shape makes its own edge; the hand presses unevenly elsewhere
    line *= 1 - 0.6 * np.clip(want / 0.5, 0, 1)
    line *= np.clip(0.8 + 0.55 * noise(shape, 9, 2, seed + 11), 0.15, 1.2)
    light *= 1 - np.clip(line * np.clip(1 + 0.6 * grain, 0.2, 1.5), 0, 0.93)

    paper = _PAPER * (1 + 0.012 * tooth[..., None])
    out = paper * light[..., None] + lead * (1 - light[..., None])
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


# -- what to draw ------------------------------------------------------------
def _stretch(gray):
    lo, hi = np.percentile(gray, (1, 98.5))
    if hi - lo < 0.06:                       # flat image: keep its own grey
        return gray
    return np.clip((gray - lo) / (hi - lo), 0, 1)


def _focus(gray, S):
    """1 where the photo has sharp detail, 0 in empty or blurred areas."""
    f = blur(np.abs(gray - blur(gray, S * 0.002)), S * 0.05)
    return np.clip(f / (float(np.percentile(f, 97)) + 1e-4), 0, 1) ** 0.6


def _tone(bright, focus, S, shade):
    """How much graphite each spot should carry (0 paper .. 1 darkest).

    Real drawings leave most of the sheet bare. Mid greys are mostly dropped,
    and what is darker than its surroundings (eyes, folds, hair) is stressed.
    """
    if shade <= 0:
        return np.zeros_like(bright)
    dark = 1 - bright
    eye = np.sqrt(bright + 0.01)
    local = sum(_edge_mean(eye, S * r, eps) - eye
                for r, eps in ((0.012, 0.004), (0.05, 0.01)))
    # empty or blurred areas stay mostly paper, unless they are really dark
    floor = 0.10 + 0.28 * step(dark, 0.60, 0.95)
    t = 0.8 * dark ** 1.6 + 0.24 * step(dark, 0.7, 1.0)
    t = t * (floor + (1 - floor) * focus) * (1 + np.clip(local * 5, -0.75, 1.0))
    t += 1.6 * np.clip(local - 0.012, 0, 1) * (0.2 + 0.8 * focus)
    t = shade * np.clip(t - 0.02, 0, 1)
    return _DARKEST * (1 - np.exp(-t / _DARKEST * 1.2))


def _edge_mean(img, r, eps):
    """Local mean that stops at strong edges (guided filter), so no halos."""
    f = max(1, int(r / 6))
    H, W = img.shape
    small = cv2.resize(img, (max(1, W // f), max(1, H // f)),
                       interpolation=cv2.INTER_AREA)
    k = (2 * max(1, int(r / f)) + 1,) * 2
    mean = cv2.blur(small, k)
    var = cv2.blur(small * small, k) - mean * mean
    a = var / (var + eps)
    b = mean - a * mean
    a, b = (cv2.resize(cv2.blur(q, k), (W, H), interpolation=cv2.INTER_LINEAR)
            for q in (a, b))
    return a * img + b


def _sheet_mask(shape, S, amount, seed):
    """Let the shading thin out unevenly before the paper ends."""
    if amount <= 0:
        return np.ones(shape, np.float32)
    H, W = shape
    y = np.minimum(np.arange(H), np.arange(H)[::-1]).astype(np.float32)[:, None]
    x = np.minimum(np.arange(W), np.arange(W)[::-1]).astype(np.float32)[None, :]
    m = min(S * 0.2, min(H, W) * 0.3) * amount
    dist = np.minimum(np.broadcast_to(x, shape), np.broadcast_to(y, shape))
    return step(dist + noise(shape, 5, 2, seed) * m * 0.45, -m * 0.15, m * 1.25)


def _pencil_colors(rgb, S):
    """Each spot's own hue, as the pencil one would pick for it."""
    img = np.asarray(rgb.convert("RGB")).astype(np.float32) / 255
    img = cv2.bilateralFilter(img, 9, 0.12, max(0.5, S * 0.004))
    lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB)
    chroma = blur(np.hypot(lab[..., 1], lab[..., 2]), S * 0.002)
    lab[..., 0] = np.clip(lab[..., 0] * 0.72, 8, 66)       # strokes carry the tone
    lab[..., 1:] *= 1.35
    return np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB), 0, 1), chroma


# -- how the hand moves ------------------------------------------------------
def _flow(gray, S, angle, seed):
    """Stroke direction as (cos 2a, sin 2a): along hair, folds and edges where
    the photo has them, a steady hatching angle where it does not."""
    a = np.deg2rad(-angle) + 0.35 * noise(gray.shape, 2.5, 1, seed + 5)
    c, s = 0.45 * np.cos(2 * a), 0.45 * np.sin(2 * a)
    for fine, wide in ((0.0008, 0.004), (0.002, 0.012)):
        g = blur(gray, S * fine)
        gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
        xx, yy, xy = (blur(q, S * wide) for q in (gx * gx, gy * gy, gx * gy))
        energy, n = xx + yy, np.hypot(xx - yy, 2 * xy) + 1e-9
        sure = (n / (energy + 1e-6)) ** 2 * energy / (energy + 6e-3)
        c -= sure * (xx - yy) / n            # minus: along the edge, not across
        s -= sure * 2 * xy / n
    n = np.hypot(c, s) + 1e-9
    return (c / n).astype(np.float32), (s / n).astype(np.float32)


def _trace(x0, y0, flow, half, stride, turn=0.0):
    """Follow the flow both ways from each start; returns (n, 2*half+1, 2)."""
    c, s = flow
    H, W = c.shape
    sides = []
    for sign in (1, -1):
        x, y, last, pts = x0, y0, None, []
        for _ in range(half):
            ix = np.clip(x, 0, W - 1).astype(np.int32)
            iy = np.clip(y, 0, H - 1).astype(np.int32)
            a = 0.5 * np.arctan2(s[iy, ix], c[iy, ix]) + turn
            d = np.stack([np.cos(a), np.sin(a)])
            if last is None:
                d = d * sign
            else:                            # keep going forward, bend gently
                d = d * np.where((d * last).sum(0) < 0, -1, 1)
                d = 0.55 * d + 0.45 * last
                d = d / (np.hypot(*d) + 1e-9)
            x, y, last = x + d[0] * stride, y + d[1] * stride, d
            pts.append(np.stack([x, y], -1))
        sides.append(pts)
    path = sides[1][::-1] + [np.stack([x0, y0], -1)] + sides[0]
    return np.stack(path, 1).astype(np.float32)


def _reach(ok):
    """Steps a stroke can go both ways from its middle while `ok` holds."""
    mid = ok.shape[1] // 2
    ahead = np.cumprod(ok[:, mid:], axis=1).sum(1)
    back = np.cumprod(ok[:, mid::-1], axis=1).sum(1)
    return np.minimum(ahead, back) / max(1, mid)


def _at(img, path):
    H, W = img.shape
    ix = np.clip(np.rint(path[..., 0]), 0, W - 1).astype(np.int32)
    iy = np.clip(np.rint(path[..., 1]), 0, H - 1).astype(np.int32)
    return img[iy, ix]


def _pull(shape, path, press, length, width):
    """Ink the strokes: lighter at both ends, darker ones on top."""
    img = np.zeros(shape, np.uint8)
    mid = path.shape[1] // 2
    pts = np.rint(path * 16).astype(np.int32)
    ink = np.clip(press, 0, 1) * 255
    for i in np.argsort(press):
        r = max(1, round(float(length[i]) * mid))
        q = pts[i, max(0, mid - r):mid + r + 1]
        v = float(ink[i])
        cv2.polylines(img, [q], False, v * 0.45, width, cv2.LINE_AA, 4)
        if len(q) > 4:
            t = len(q) // 5
            cv2.polylines(img, [q[t:-t]], False, v, width, cv2.LINE_AA, 4)
    return img.astype(np.float32) / 255


def _px(width, S, cfg):
    return max(1, round(width * cfg["width"] * S / _SHEET))


def _shade(light, want, sheet, flow, S, cfg, grain, rng):
    H, W = want.shape
    gap = max(1.0, cfg["gap"] * S * max(1.0, cfg["width"]) ** 0.7)
    nx, ny = max(1, int(W / gap)), max(1, int(H / gap))
    stride = max(1.0, S * 0.0035)
    for turn, reach, amount, width, above in cfg["layers"]:
        # only draw where tone is still missing
        need = np.clip(want - blur(1 - light, S * 0.0025), 0, 1)
        gy, gx = np.mgrid[0:ny, 0:nx]
        x = (gx.ravel() + rng.random(nx * ny)) * W / nx
        y = (gy.ravel() + rng.random(nx * ny)) * H / ny
        start = np.stack([x, y], -1)
        q, tone = _at(need, start), _at(want, start)
        q = np.where((q < 0.025) | (tone < above), 0, q)
        keep = rng.random(len(q)) < np.clip(q * amount * 3.2, 0, 1) * _at(sheet, start)
        if not keep.any():
            continue
        x, y, q, tone = x[keep], y[keep], q[keep], tone[keep]
        path = _trace(x, y, flow, max(2, int(reach * S / stride / 2)), stride, turn)
        # lift the pencil where the shape it is shading ends
        length = np.maximum(_reach(_at(want, path) > 0.33 * tone[:, None]), 0.12)
        length = np.minimum(length, 1) * rng.uniform(0.6, 1, len(q))
        press = np.clip(0.10 + (0.75 if width == 1 else 0.62) * q, 0, 0.85)
        press = press * rng.uniform(0.5, 1.2, len(q))
        ink = _pull(want.shape, path, press, length, _px(width, S, cfg))
        light = light * (1 - np.clip(ink * np.clip(1 + 0.8 * grain, 0.15, 1.6), 0, 0.95))
    return light


def _contours(bright, flow, S, cfg, rng):
    """Outlines as repeated light pulls of the pencil, never one even wire."""
    if cfg["line"] <= 0 or min(bright.shape) < 3:
        return np.zeros_like(bright)
    # the eye sees ratios: brighten first so edges in the shadows count too
    g = np.sqrt(bright + 0.02)
    edge = np.zeros_like(g)
    for size, weight in ((0.0009, 1.0), (0.0022, 0.8)):
        size = max(0.4, S * size)
        edge = np.maximum(edge, weight * (blur(g, size * 1.7) - blur(g, size)))
    edge = np.clip(edge / max(float(np.percentile(edge, 99)), 0.012), 0, 1)

    chance = np.cumsum((edge ** 2).ravel(), dtype=np.float64)
    if chance[-1] <= 0:
        return edge
    n = int(26000 * edge.size / _SHEET ** 2)
    idx = np.unique(np.searchsorted(chance, rng.random(max(1, n)) * chance[-1]))
    y, x = np.divmod(np.minimum(idx, edge.size - 1), edge.shape[1])
    q = edge[y, x]
    stride = max(1.0, S * 0.0035)
    path = _trace(x.astype(np.float32), y.astype(np.float32), flow,
                  max(2, int(0.05 * S / stride / 2)), stride)
    near = cv2.dilate(edge, np.ones((3, 3), np.uint8))
    length = _reach(_at(near, path) > 0.3 * q[:, None])
    good = length >= 0.15                    # a speck is not a contour
    ink = np.zeros_like(edge)
    if good.any():
        path, q, length = path[good], q[good], length[good]
        path += rng.normal(0, S * 0.0008, (len(path), 1, 2)).astype(np.float32)
        press = q * 0.62 * rng.uniform(0.5, 1.1, len(q))
        ink = _pull(edge.shape, path, press, np.minimum(1, length * 1.15),
                    _px(1, S, cfg))
    return np.clip((0.9 * ink + 0.35 * edge) * cfg["line"], 0, 0.93)
