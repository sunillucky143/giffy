"""Drawing-media helpers shared by the hand-made styles (watercolor, pencil).

Sizes are given relative to the picture, not in pixels, so a small web preview
and the full-size render come out with the same pattern.
"""

from __future__ import annotations

import numpy as np

try:
    import cv2
except Exception:          # each style reports the missing dependency itself
    cv2 = None


def noise(shape, cells, octaves, seed):
    """Smooth fractal noise, roughly -1..1, `cells` blobs along the long side.

    The grid depends on proportions, not pixels, so a small preview and the
    full-size render get the same pattern.
    """
    H, W = shape
    L = max(H, W)
    rng = np.random.default_rng(seed)
    out = np.zeros((H, W), np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        n = cells * 2 ** o
        gh, gw = max(2, round(n * H / L) + 1), max(2, round(n * W / L) + 1)
        g = rng.standard_normal((gh, gw)).astype(np.float32)
        interp = cv2.INTER_AREA if n > L else cv2.INTER_CUBIC
        out += amp * cv2.resize(g, (W, H), interpolation=interp)
        total += amp * amp
        amp *= 0.5
    return np.clip(out / (float(np.sqrt(total)) * 1.6), -1.5, 1.5)


def blur(a, sigma):
    """Gaussian blur; wide ones run on a shrunken copy, which looks the same."""
    if sigma < 0.3:
        return a.copy()
    f = int(min(sigma / 3, 8))
    H, W = a.shape[:2]
    if f >= 2 and min(H, W) >= 4 * f:
        s = cv2.resize(a, (W // f, H // f), interpolation=cv2.INTER_AREA)
        s = cv2.GaussianBlur(s, (0, 0), sigma / f)
        return cv2.resize(s, (W, H), interpolation=cv2.INTER_LINEAR)
    return cv2.GaussianBlur(a, (0, 0), sigma)


def warp(a, dx, dy):
    H, W = a.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    return cv2.remap(a.astype(np.float32), (xx + dx).astype(np.float32),
                     (yy + dy).astype(np.float32), cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_REFLECT)


def step(x, lo, hi):
    """Smooth 0..1 ramp from lo to hi."""
    t = np.clip((x - lo) / np.maximum(hi - lo, 1e-6), 0, 1)
    return t * t * (3 - 2 * t)
