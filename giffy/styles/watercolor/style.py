"""Watercolor art style (transparent pigment on paper).

Works in *pigment density* rather than colour. Paint is transparent, so light
passes through it and bounces off the paper: colour = paper * exp(-density).
Every effect (washes, bleeding, dark rims, granulation) moves pigment around by
changing the density, and unpainted paper is what makes the whites.

Effects follow Curtis 1997 "Computer-Generated Watercolor", Bousseau 2006
"Interactive Watercolor Rendering" and Wang 2014 "Towards Photo
Watercolorization with Artistic Verisimilitude". See README.md.
"""

from __future__ import annotations

import sys

import numpy as np
from PIL import Image

from giffy.core.io_image import to_gray
from giffy.core.media import blur, noise, step, warp
from giffy.core.registry import register
from giffy.core.types import Rendering

try:
    import cv2
    _CV2 = True
except Exception:
    _CV2 = False

# wash:   how strongly tones collapse into flat, layered washes (0..1)
# bleed:  wet-in-wet softness                  edge:  dark pigment rims
# grain:  pigment settling into the paper      vivid: colour strength
# detail: how much fine detail survives        ink:   pen-line strength
_PRESETS = {
    "classic":  dict(wash=0.80, bleed=0.55, edge=1.2, grain=0.5, vivid=1.15,
                     detail=0.45, ink=0.0),
    "loose":    dict(wash=0.90, bleed=1.20, edge=1.5, grain=0.6, vivid=1.30,
                     detail=0.15, ink=0.0),
    "detailed": dict(wash=0.45, bleed=0.20, edge=0.9, grain=0.4, vivid=1.10,
                     detail=0.9, ink=0.0),
    "ink":      dict(wash=0.80, bleed=0.60, edge=0.9, grain=0.5, vivid=1.20,
                     detail=0.25, ink=1.0),
}

_PAPER = np.array([0.985, 0.972, 0.945], np.float32)      # warm cotton white
_INK = np.array([0.13, 0.12, 0.15], np.float32)
_LEVELS = (0.05, 0.22, 0.45, 0.75, 1.15, 1.7)             # wash steps (density)
_MAX_DENSITY = 2.1                                        # paint is never black


@register
class WatercolorStyle:
    name = "watercolor"
    help = "Watercolor — layered washes, bleeds, dark rims, paper grain (colour or mono)"

    @staticmethod
    def add_args(p):
        p.add_argument("--style", default="classic", choices=list(_PRESETS),
                       help="preset: classic, loose (very wet), detailed, "
                            "ink (pen line and wash)")
        p.add_argument("--max-size", type=int, default=1200,
                       help="longest side of the output in px (bigger = slower)")
        p.add_argument("--bleed", type=float, default=None,
                       help="wet-in-wet bleeding, 0-1.5 (default: from preset)")
        p.add_argument("--edge-dark", type=float, default=None,
                       help="dark pigment rims, 0-2 (default: from preset)")
        p.add_argument("--granulation", type=float, default=None,
                       help="pigment grain in the paper, 0-1.5 (default: from preset)")
        p.add_argument("--vivid", type=float, default=None,
                       help="colour strength, 0-2.5 (default: from preset)")
        p.add_argument("--keep-detail", type=float, default=None,
                       help="fine detail kept, 0-1 (default: from preset)")
        p.add_argument("--border", type=float, default=0.5,
                       help="ragged unpainted paper border, 0-1 (0 = none)")
        p.add_argument("--mono", action="store_true",
                       help="single-pigment grey wash")
        p.add_argument("--seed", type=int, default=0,
                       help="changes where the water flows")

    @staticmethod
    def render(rgb, p):
        if not _CV2:
            raise SystemExit("watercolor needs OpenCV:  pip install opencv-python")

        cfg = dict(_PRESETS[p.style])
        for key, val in (("bleed", p.bleed), ("edge", p.edge_dark),
                         ("grain", p.granulation), ("vivid", p.vivid),
                         ("detail", p.keep_detail)):
            if val is not None:
                cfg[key] = max(0.0, float(val))
        cfg["detail"] = min(1.0, cfg["detail"])
        cfg["border"] = float(np.clip(p.border, 0, 1))

        W, H = rgb.size
        scale = min(1.0, max(1, p.max_size) / max(W, H))
        if scale < 1.0:
            rgb = rgb.resize((max(1, round(W * scale)), max(1, round(H * scale))),
                             Image.LANCZOS)
        if p.mono:
            rgb = to_gray(rgb).convert("RGB")
        print(f"watercolor: style={p.style} size={rgb.size[0]}x{rgb.size[1]} "
              f"bleed={cfg['bleed']} edge={cfg['edge']} grain={cfg['grain']}",
              file=sys.stderr)

        out = _paint(np.asarray(rgb), cfg, p.seed, p.mono)
        return Rendering(text=None, ansi=None, image=Image.fromarray(out))


# ---------------------------------------------------------------------------
# stages
def _prepare(rgb8, vivid):
    """Photo -> a painter's palette: full tonal range, lifted shadows, clean colour."""
    lab = cv2.cvtColor(rgb8.astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    L = lab[..., 0]
    lo, hi = np.percentile(L, (1, 99))
    if hi - lo > 15:                       # leave flat images alone
        # whites may open up to bare paper, but darks move only a little:
        # stretching them turns a fair subject on a white backdrop brown
        new_lo = max(lo * 0.3, lo - 5)
        L = np.clip(new_lo + (L - lo) * (100 - new_lo) / (hi - lo), 0, 100)
    # watercolor is high-key: raise the midtones of dark photos
    med = float(np.median(L)) / 100
    if 0.02 < med < 0.55:
        gamma = np.clip(np.log(0.55) / np.log(med), 0.45, 1.0)
        L = 100 * (L / 100) ** gamma
    lab[..., 0] = L
    # boost dull colours more than strong ones, so skin doesn't turn orange
    chroma = np.sqrt((lab[..., 1:] ** 2).sum(axis=2, keepdims=True))
    lab[..., 1:] *= 1 + (vivid - 1) * (np.exp(-chroma / 45) if vivid > 1 else 1)
    return np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB), 0, 1)


def _simplify(img, size, detail):
    """Merge texture into paintable shapes, sparing the areas rich in detail."""
    # a brush can't draw specks and hairlines: drop anything thinner than its tip
    tip = 3 if size < 700 else 5
    fine = cv2.medianBlur(img.astype(np.float32), tip) if size >= 200 else img
    for _ in range(2):
        fine = cv2.bilateralFilter(fine, 0 if size < 200 else 9, 0.10,
                                   max(1.0, size * 0.004))
    img8 = (fine * 255).astype(np.uint8)
    f = max(1.0, size / 500)               # shapes are found on a small copy
    H, W = img.shape[:2]
    small = cv2.resize(img8, (max(1, int(W / f)), max(1, int(H / f))),
                       interpolation=cv2.INTER_AREA)
    if min(small.shape[:2]) >= 16:
        # less detail wanted -> bigger, bolder shapes
        small = cv2.pyrMeanShiftFiltering(small, int(14 - 6 * detail),
                                          int(38 - 24 * detail), maxLevel=1)
    broad = cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC)
    broad = broad.astype(np.float32) / 255

    g = cv2.cvtColor(fine, cv2.COLOR_RGB2GRAY)
    act = np.abs(g - blur(g, size * 0.006))
    act = blur(act, size * 0.012)
    act = act / (np.percentile(act, 97) + 0.02)
    keep = (np.clip(act, 0, 1) * detail)[..., None]
    return broad * (1 - keep) + fine * keep, np.clip(act, 0, 1), fine


def _paint(rgb8, cfg, seed, mono):
    shape = rgb8.shape[:2]
    S = float(max(shape))
    img = _prepare(rgb8, cfg["vivid"])
    flat, activity, fine = _simplify(img, S, cfg["detail"])

    # hand tremor: outlines wander a little
    amp = S * 0.0035
    dx, dy = noise(shape, 14, 3, seed + 1) * amp, noise(shape, 14, 3, seed + 2) * amp
    flat = warp(flat, dx, dy)

    # slightly diluted paint keeps the sheet glowing through
    density = -0.9 * np.log(np.clip(flat / _PAPER, 0.02, 1.0))

    # wet map: big soft patches, kept away from busy (important) areas
    wet = step(noise(shape, 4, 3, seed + 3), -0.6, 0.7)
    wet *= 1 - activity * (0.55 + 0.35 * cfg["detail"])
    wet = np.clip(wet * cfg["bleed"], 0, 1)

    density = _bleed(density, wet, S, cfg["bleed"], seed)
    density = _washes(density, wet, cfg["wash"], seed)
    if cfg["border"] > 0:
        density *= _border_mask(shape, S, cfg["border"], seed)[..., None]
    density = _rims(density, wet, S, cfg["edge"])
    density = _water_flow(density, wet, seed)

    paper = _paper(shape, seed)
    density = _granulate(density, paper, cfg["grain"])

    density = _MAX_DENSITY * (1 - np.exp(-density / _MAX_DENSITY))
    out = _PAPER * np.exp(-density)
    if cfg["ink"] > 0:
        out = _ink_lines(out, fine, dx, dy, S, cfg["ink"], cfg["border"], seed)
    if mono:                                # one cool grey pigment
        out *= np.array([0.985, 0.995, 1.02], np.float32)
    out *= (1 + 0.028 * paper)[..., None]    # light raking over the paper tooth
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def _bleed(density, wet, S, amount, seed):
    """Wet-in-wet: pigment creeps along feathery paths into damp paper."""
    if amount <= 0:
        return density
    shape = density.shape[:2]
    amount = min(1.5, amount)
    # move the paint itself (scaled by wetness) so nothing tears off as a ghost,
    # then soften it; the finer octaves make the feathered fringe
    reach = S * 0.010 * amount * wet
    fx = noise(shape, 16, 4, seed + 4) * reach
    fy = noise(shape, 16, 4, seed + 5) * reach
    moved = warp(density, fx, fy)
    soft = blur(moved, S * 0.007 * amount)
    return moved + (soft - moved) * wet[..., None]


def _washes(density, wet, strength, seed):
    """Rebuild tone from stacked transparent glazes, each with its own outline."""
    shape = density.shape[:2]
    tone = density.mean(axis=2)
    built = np.zeros_like(tone)
    prev = 0.0
    for k, level in enumerate(_LEVELS):
        mid = (prev + level) / 2 if k else 0.03
        wobble = noise(shape, 9, 4, seed + 20 + k) * 0.12 * level
        soft = level * (0.07 + 0.5 * wet)          # crisp when dry, soft when wet
        built += (level - prev) * step(tone + wobble, mid - soft, mid + soft)
        prev = level
    built += np.maximum(tone - _LEVELS[-1], 0)
    ratio = built / np.maximum(tone, 0.03)
    ratio = 1 + (np.clip(ratio, 0, 2) - 1) * min(1.0, strength)
    return density * ratio[..., None]


def _rims(density, wet, S, amount):
    """Pigment carried to the drying edge: darken the inside of each shape."""
    if amount <= 0:
        return density
    out = density.copy()
    for sigma, k in ((S * 0.0016, 0.9), (S * 0.005, 0.45)):
        rim = np.maximum(density - blur(density, max(0.6, sigma)), 0)
        out += rim * (k * amount * (1 - 0.6 * wet))[..., None]
    return out


def _water_flow(density, wet, seed):
    """Uneven water: cloudy washes, plus a few blooms where it pooled."""
    shape = density.shape[:2]
    cloud = noise(shape, 5, 5, seed + 6)
    k = 1 + 0.22 * cloud
    n = noise(shape, 3, 7, seed + 7)
    bloom = np.exp(-(n / 0.035) ** 2) * (n > 0) - 0.35 * step(n, -0.35, 0) * (n <= 0)
    k += 0.25 * bloom * step(wet, 0.35, 0.8)
    return density * np.maximum(k, 0.2)[..., None]


def _paper(shape, seed):
    """Cold-press paper height, about -1 (valley) .. 1 (peak)."""
    return np.clip(0.8 * noise(shape, 330, 2, seed + 8)
                   + 0.2 * noise(shape, 120, 1, seed + 9), -1, 1)


def _granulate(density, paper, amount):
    """Pigment settles in the valleys and skips the peaks of thin washes."""
    if amount <= 0:
        return density
    return density * np.maximum(1 - 0.38 * amount * paper, 0.05)[..., None]


def _border_mask(shape, S, amount, seed):
    """Loose brush edge around the sheet: 1 = painted, 0 = bare paper."""
    H, W = shape
    y = np.minimum(np.arange(H), np.arange(H)[::-1]).astype(np.float32)[:, None]
    x = np.minimum(np.arange(W), np.arange(W)[::-1]).astype(np.float32)[None, :]
    margin = min(S * 0.06, min(H, W) * 0.12) * amount
    dist = np.minimum(np.broadcast_to(y, shape), np.broadcast_to(x, shape))
    # long brush-loads, not a torn zigzag; dry stretches break up on the paper
    # tooth while wet ones fade out
    dist = dist + noise(shape, 5, 3, seed + 10) * margin * 0.7
    dry = step(noise(shape, 6, 2, seed + 12), -0.3, 0.5)
    dist = dist + noise(shape, 200, 2, seed + 8) * margin * 0.32 * dry
    fade = margin * (0.9 - 0.7 * dry) + 1.0
    return step(dist, margin, margin + fade)


def _ink_lines(out, fine, dx, dy, S, amount, border, seed):
    """Waterproof pen drawing over the washes (XDoG lines, slightly offset)."""
    g = cv2.cvtColor(fine.astype(np.float32), cv2.COLOR_RGB2GRAY)
    s = max(0.6, S * 0.0014)
    d = blur(g, s) - 0.98 * blur(g, s * 1.6)
    line = 1 - step(d, -0.004, 0.012)
    # a pen draws strokes, not specks: drop marks too small to be a line
    n, lab, stats, _ = cv2.connectedComponentsWithStats((line > 0.25).astype(np.uint8))
    span = np.maximum(stats[:, cv2.CC_STAT_WIDTH], stats[:, cv2.CC_STAT_HEIGHT])
    line = line * (span >= S * 0.03)[lab]
    line = warp(line, dx * 0.4, dy * 0.4)
    pressure = 0.8 + 0.2 * noise(g.shape, 25, 2, seed + 11)
    a = np.clip(line * pressure * amount, 0, 1)[..., None]
    if border > 0:
        a = a * _border_mask(g.shape, S, border * 0.7, seed)[..., None]
    return out * (1 - a) + _INK * a
