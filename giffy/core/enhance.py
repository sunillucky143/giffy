"""Shared image-enhancement toolbox used by styles before they map to art.

Everything here operates on 8-bit grayscale PIL images. Styles pick the pieces
they need (exposure lift, local contrast, background removal, detail recovery).
OpenCV is used when available for the heavy operations, with Pillow fallbacks.
"""

from __future__ import annotations

import math
from collections import deque

from PIL import Image, ImageOps, ImageEnhance, ImageFilter

try:
    import cv2
    import numpy as np
    CV2_OK = True
except Exception:
    CV2_OK = False


def otsu_threshold(gray):
    """Otsu's optimal black/white split point for a grayscale image."""
    hist = gray.histogram()[:256]
    total = sum(hist) or 1
    sum_all = sum(i * h for i, h in enumerate(hist))
    w_b = sum_b = 0.0
    best_t, best_var = 128, -1.0
    for t in range(256):
        w_b += hist[t]
        if w_b == 0:
            continue
        w_f = total - w_b
        if w_f == 0:
            break
        sum_b += t * hist[t]
        m_b = sum_b / w_b
        m_f = (sum_all - sum_b) / w_f
        var = w_b * w_f * (m_b - m_f) ** 2
        if var > best_var:
            best_var, best_t = var, t
    return best_t


def mean_brightness(gray):
    h = gray.histogram()[:256]
    return sum(i * c for i, c in enumerate(h)) / max(1, sum(h))


def normalize_exposure(gray, strength):
    """Lift shadows / tame highlights with local (CLAHE-style) equalization."""
    if strength <= 0:
        return gray
    if CV2_OK:
        a = np.asarray(gray)
        clahe = cv2.createCLAHE(clipLimit=float(strength), tileGridSize=(8, 8))
        return Image.fromarray(clahe.apply(a))
    # Pillow fallback: normalize by local average.
    r = max(4, max(gray.size) // 16)
    blur = gray.filter(ImageFilter.GaussianBlur(r))
    px, bl = gray.load(), blur.load()
    out = Image.new("L", gray.size)
    po = out.load()
    w, h = gray.size
    k = 0.5 + 0.5 * min(strength, 4) / 4.0
    for y in range(h):
        for x in range(w):
            b = bl[x, y] or 1
            po[x, y] = int((1 - k) * px[x, y] + k * min(255, px[x, y] * 128 / b))
    return ImageOps.autocontrast(out, cutoff=1)


def local_contrast(img, amount, radius):
    """Tone-preserving unsharp mask: amplify local detail, keep overall tone."""
    if amount <= 0:
        return img
    blur = img.filter(ImageFilter.GaussianBlur(radius))
    px, bl = img.load(), blur.load()
    out = Image.new("L", img.size)
    po = out.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            v = px[x, y] + (px[x, y] - bl[x, y]) * amount
            po[x, y] = 0 if v < 0 else 255 if v > 255 else int(v)
    return out


def recover_detail(gray, edge=0.6):
    """Hard mode for dark/obscured subjects: denoise + fine equalize + edges."""
    if CV2_OK:
        a = np.asarray(gray)
        den = cv2.fastNlMeansDenoising(a, h=10, templateWindowSize=7,
                                       searchWindowSize=21)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(16, 16))
        eq = clahe.apply(den)
        if edge > 0:
            e = cv2.dilate(cv2.Canny(den, 25, 70), np.ones((2, 2), np.uint8))
            eq = np.clip(eq.astype(float) * 0.9 + e.astype(float) * edge,
                         0, 255).astype(np.uint8)
        return Image.fromarray(eq)
    base = normalize_exposure(gray, 4.0)
    if edge > 0:
        from PIL import ImageChops
        e = gray.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 40 else 0)
        base = ImageChops.lighter(base, e.point(lambda v: int(v * edge)))
    return base


def remove_background(gray, tol=36):
    """Flood-fill a plain (near-white or near-black) border backdrop to black.

    Returns (new_gray, did_remove, bg_was_light).
    """
    w, h = gray.size
    px = gray.load()
    frame = []
    for x in range(0, w, 2):
        frame += [px[x, 0], px[x, h - 1]]
    for y in range(0, h, 2):
        frame += [px[0, y], px[w - 1, y]]
    frame.sort()
    bg_val = frame[len(frame) // 2]
    match = sum(1 for v in frame if abs(v - bg_val) <= tol) / len(frame)
    extreme = bg_val > 205 or bg_val < 50
    if not (extreme and match > 0.5):
        return gray, False, bg_val > 127

    seen = bytearray(w * h)
    dq = deque()
    for x in range(w):
        for yy in (0, h - 1):
            i = yy * w + x
            if not seen[i] and abs(px[x, yy] - bg_val) <= tol:
                seen[i] = 1; dq.append((x, yy))
    for y in range(h):
        for xx in (0, w - 1):
            i = y * w + xx
            if not seen[i] and abs(px[xx, y] - bg_val) <= tol:
                seen[i] = 1; dq.append((xx, y))
    while dq:
        x, y = dq.popleft()
        for nx, ny in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
            if 0 <= nx < w and 0 <= ny < h:
                i = ny * w + nx
                if not seen[i] and abs(px[nx, ny] - bg_val) <= tol:
                    seen[i] = 1; dq.append((nx, ny))
    out = gray.copy()
    po = out.load()
    for y in range(h):
        base = y * w
        for x in range(w):
            if seen[base + x]:
                po[x, y] = 0
    return out, True, bg_val > 127
