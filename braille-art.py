#!/usr/bin/env python3
"""
braille_art.py — turn any image into Braille dot-matrix art (dots only).

Each output cell is one Unicode Braille character (U+2800-U+28FF), which is
a 2x4 grid of dots. Brightness of the source image controls how many dots
are lit, so the picture is drawn entirely out of dots.

Usage:
    python3 braille_art.py INPUT [options]

Examples:
    python3 braille_art.py face.jpg
    python3 braille_art.py face.jpg -w 80 --invert -o out
    python3 braille_art.py face.jpg --no-dither --contrast 1.3 --threshold 120
"""

import argparse
import sys

try:
    from PIL import Image, ImageOps, ImageEnhance, ImageDraw, ImageFilter
except ImportError:
    sys.exit("This program needs Pillow:  pip install pillow")

# Optional: enable HEIC/HEIF and AVIF (iPhone photos, etc.) if the plugin is
# present. Without it, those formats raise a clear message when opened.
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    try:
        pillow_heif.register_avif_opener()
    except Exception:
        pass
    _HEIF = True
except Exception:
    _HEIF = False


def load_grayscale(path):
    """Open any supported image and return a clean 8-bit grayscale copy.

    Handles JPEG/PNG/BMP/GIF/TIFF/WEBP natively, plus HEIC/HEIF/AVIF when the
    pillow-heif plugin is installed. Normalizes every mode -- colour, palette,
    CMYK, 16-bit, and already-grayscale or 1-bit black & white -- and flattens
    transparency onto white so a cut-out's empty area is treated as backdrop.
    """
    try:
        img = Image.open(path)
    except FileNotFoundError:
        sys.exit(f"File not found: {path}")
    except Image.UnidentifiedImageError:
        ext = path.rsplit(".", 1)[-1].lower() if "." in path else "?"
        if ext in ("heic", "heif", "avif") and not _HEIF:
            sys.exit(f"Can't open .{ext} files without the plugin. Install it:\n"
                     f"    pip install pillow-heif")
        sys.exit(f"Unrecognized or unsupported image format: {path}")

    img = ImageOps.exif_transpose(img)        # honour camera rotation

    # Flatten transparency onto white (empty areas become backdrop, then dropped).
    if img.mode in ("RGBA", "LA", "PA") or (
            img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        img = Image.alpha_composite(bg, rgba)

    if img.mode == "I":                        # 16-bit: scale down to 8-bit
        img = img.point(lambda v: v * (1.0 / 256)).convert("L")
    return img.convert("L")                    # covers RGB, CMYK, P, 1, L, ...


# Bit value of each dot in the 2x4 Braille cell, by (col, row).
# Columns: 0=left, 1=right.  Rows: 0=top .. 3=bottom.
DOT_BITS = {
    (0, 0): 0x01, (1, 0): 0x08,
    (0, 1): 0x02, (1, 1): 0x10,
    (0, 2): 0x04, (1, 2): 0x20,
    (0, 3): 0x40, (1, 3): 0x80,
}


def otsu_threshold(gray):
    """Classic Otsu: the cutoff that best splits the histogram into two groups."""
    hist = gray.histogram()[:256]
    total = sum(hist) or 1
    sum_all = sum(i * h for i, h in enumerate(hist))
    w_b = 0.0
    sum_b = 0.0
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


def auto_params(gray):
    """Inspect the image and return sensible (cols, gamma, invert, threshold).

    - cols:      match the dot grid to the source so we neither blur nor bloat it
    - invert:    default off. Direct mapping (bright -> dots) is the natural
                 photographic reading and works for scenes and dark-background
                 portraits alike; plain-background portraits are handled by
                 background removal instead. Use --invert for the negative look.
    - gamma:     nudge the median tone toward mid-grey so ~half the dots light up
    - threshold: Otsu's optimal black/white split (used only with --no-dither)
    """
    import math
    w, h = gray.size

    # Width: one dot per source pixel, clamped to a readable 40..200 cells.
    cols = max(40, min(200, round(w / 2)))

    invert = False

    # Gamma: pull the median toward 128 so the dot coverage is balanced.
    hist = gray.histogram()[:256]
    total = sum(hist) or 1
    acc, median = 0, 128
    for i, c in enumerate(hist):
        acc += c
        if acc >= total / 2:
            median = i
            break
    median = min(254, max(1, median))
    gamma = math.log(0.5) / math.log(median / 255.0)
    gamma = max(0.8, min(1.25, gamma))  # gentle: local contrast does the real work

    return cols, round(gamma, 2), invert, otsu_threshold(gray)


def normalize_exposure(gray, strength):
    """Lift shadow detail and tame highlights (adaptive exposure).

    Very dark photos hide the subject in near-black shadow and very bright ones
    wash it out; a flat global stretch can't fix either. This equalizes contrast
    *locally* so hidden detail emerges in both. Uses OpenCV's CLAHE when present,
    otherwise a pure-Pillow 'divide-by-local-average' approximation.
    """
    if strength <= 0:
        return gray
    try:
        import cv2
        import numpy as np
        a = np.asarray(gray)
        clahe = cv2.createCLAHE(clipLimit=float(strength), tileGridSize=(8, 8))
        return Image.fromarray(clahe.apply(a))
    except Exception:
        # Fallback: normalize each pixel by its local average, then restore range.
        from PIL import ImageChops
        r = max(4, max(gray.size) // 16)
        blur = gray.filter(ImageFilter.GaussianBlur(r))
        px, bl = gray.load(), blur.load()
        out = Image.new("L", gray.size)
        po = out.load()
        w, h = gray.size
        k = 0.5 + 0.5 * min(strength, 4) / 4.0   # blend toward normalized
        for y in range(h):
            for x in range(w):
                b = bl[x, y] or 1
                norm = min(255, int(px[x, y] * 128 / b))
                po[x, y] = int((1 - k) * px[x, y] + k * norm)
        return ImageOps.autocontrast(out, cutoff=1)


def recover_detail(gray, edge=0.6):
    """Aggressively recover structure from dark / low-contrast / obscured images.

    Out-of-the-box approach for photos where the subject is buried in shadow (and
    a plain brightness map yields a black void): denoise the shadows, equalize
    contrast on a FINE local grid so micro-detail (a logo, glasses, a mask edge)
    pops, and overlay detected EDGES so the structure's outlines are drawn even
    where there's almost no tonal separation. Falls back to Pillow if no OpenCV.
    """
    try:
        import cv2
        import numpy as np
        a = np.asarray(gray)
        den = cv2.fastNlMeansDenoising(a, h=10, templateWindowSize=7,
                                       searchWindowSize=21)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(16, 16))
        eq = clahe.apply(den)
        if edge > 0:
            e = cv2.Canny(den, 25, 70)
            e = cv2.dilate(e, np.ones((2, 2), np.uint8))
            eq = np.clip(eq.astype(float) * 0.9 + e.astype(float) * edge,
                         0, 255).astype(np.uint8)
        return Image.fromarray(eq)
    except Exception:
        # Pillow fallback: local normalize + edge overlay.
        base = normalize_exposure(gray, 4.0)
        if edge > 0:
            e = gray.filter(ImageFilter.FIND_EDGES).point(
                lambda v: 255 if v > 40 else 0)
            from PIL import ImageChops
            base = ImageChops.lighter(base, e.point(lambda v: int(v * edge)))
        return base


def local_contrast(img, amount, radius):
    """Boost LOCAL contrast so subtle features survive halftoning.

    Flattens the large-scale lighting (so a uniformly bright subject stops
    reading as one solid mass) while amplifying small tone differences — the
    eyes, nose and mouth. Implemented as a wide-radius unsharp mask.
    """
    if amount <= 0:
        return img
    # Tone-preserving unsharp mask:  out = img + amount*(img - blur)
    # A flat region (img == blur) is left unchanged, so a dark background stays
    # dark and a bright one stays bright; only local differences get amplified.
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


def remove_background(gray, tol=36):
    """Flood-fill the plain border background and blacken it.

    Portraits on a solid backdrop (white passport photos, etc.) otherwise force
    us to invert the whole image, which flips the face into a negative. Instead
    we find the backdrop (connected to the border, near the border's colour) and
    set it to 0 so it draws no dots, leaving the subject's true tones intact.
    Returns (new_gray, did_remove, bg_was_light).
    """
    from collections import deque
    w, h = gray.size
    px = gray.load()

    # Dominant border tone = median of the frame pixels.
    frame = []
    for x in range(0, w, 2):
        frame.append(px[x, 0]); frame.append(px[x, h - 1])
    for y in range(0, h, 2):
        frame.append(px[0, y]); frame.append(px[w - 1, y])
    frame.sort()
    bg_val = frame[len(frame) // 2]

    # Treat as a removable backdrop only when the border is dominated by one
    # extreme tone (a near-white or near-black studio background). The subject
    # may touch an edge (shoulders in a corner), so judge by how much of the
    # border matches that tone, not by the full spread.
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


def prepare(img, cols, contrast, gamma, invert, local, bg, exposure,
            recover=False, edge=0.6):
    """Drop a plain backdrop, normalize exposure, enhance detail, map to dots.

    `img` is already clean 8-bit grayscale from load_grayscale().
    """
    removed = False
    if bg != "keep":
        img2, removed, bg_light = remove_background(img)
        if removed:
            img = img2
            if bg_light:
                invert = False   # bright skin -> dots, dark features -> gaps

    # Detail recovery (dark/obscured subjects) or plain adaptive exposure.
    if recover:
        img = recover_detail(img, edge=edge)
    elif exposure > 0:
        img = normalize_exposure(img, exposure)

    # Stretch tones over the whole 0..255 range (background already 0 if removed).
    img = ImageOps.autocontrast(img, cutoff=1)

    # Braille cells are 2 dots wide and 4 dots tall. A cell is ~2x taller than
    # wide on screen, so keep the face's proportions by halving the row count.
    w, h = img.size
    rows = max(1, round(cols * (h / w) * 0.5))
    dot_w, dot_h = cols * 2, rows * 4
    img = img.resize((dot_w, dot_h), Image.LANCZOS)

    # Local-contrast pass on the small grid image (what the dots actually sample).
    if local > 0:
        img = local_contrast(img, local, radius=max(2, dot_w // 10))

    img = ImageOps.autocontrast(img, cutoff=1)
    if contrast != 1.0:
        img = ImageEnhance.Contrast(img).enhance(contrast)
    if gamma != 1.0:
        lut = [min(255, int((i / 255) ** gamma * 255)) for i in range(256)]
        img = img.point(lut)
    if invert:
        img = ImageOps.invert(img)
    return img, cols, rows, removed, invert


def to_braille(img, cols, rows, threshold, dither):
    """Return the Braille text grid. A dot is lit where the source is bright."""
    if dither:
        bw = img.convert("1")                      # Floyd-Steinberg dithering
    else:
        bw = img.point(lambda p: 255 if p >= threshold else 0).convert("1")
    px = bw.load()

    lines = []
    for cy in range(rows):
        row_chars = []
        for cx in range(cols):
            bits = 0
            for dy in range(4):
                for dx in range(2):
                    if px[cx * 2 + dx, cy * 4 + dy]:   # non-zero => lit dot
                        bits |= DOT_BITS[(dx, dy)]
            row_chars.append(chr(0x2800 + bits))
        lines.append("".join(row_chars))
    return "\n".join(lines)


def render_png(text, path, dot=4, gap=1, pad=2, fg=(235, 235, 235), bg=(0, 0, 0)):
    """Draw the dots geometrically from each Braille cell's bit pattern.

    This needs no Braille font: we decode every character back to its 2x4 dots
    and paint a small filled square for each lit dot, white on black.
    """
    lines = text.split("\n")
    cols = max((len(l) for l in lines), default=1)
    rows = len(lines)

    step = dot + gap                 # spacing between dots within a cell
    cell_w = 2 * step                # 2 dot columns
    cell_h = 4 * step                # 4 dot rows
    gutter = step                    # blank column/row between cells

    W = pad * 2 + cols * cell_w + (cols - 1) * (gutter - gap)
    H = pad * 2 + rows * cell_h + (rows - 1) * (gutter - gap)
    img = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(img)

    # (col, row) -> bit, to decode a character back into dots
    bit_pos = {v: k for k, v in DOT_BITS.items()}

    for ry, line in enumerate(lines):
        for cx, ch in enumerate(line):
            bits = ord(ch) - 0x2800
            if bits <= 0:
                continue
            ox = pad + cx * (cell_w + gutter - gap)
            oy = pad + ry * (cell_h + gutter - gap)
            for mask, (dx, dy) in bit_pos.items():
                if bits & mask:
                    x0 = ox + dx * step
                    y0 = oy + dy * step
                    draw.rectangle((x0, y0, x0 + dot - 1, y0 + dot - 1), fill=fg)
    img.save(path)
    return img.size


def main():
    ap = argparse.ArgumentParser(description="Turn an image into Braille dot-matrix art.")
    ap.add_argument("input", help="path to the source image")
    ap.add_argument("-w", "--width", type=int, default=None,
                    help="output width in cells (default: auto from image size)")
    ap.add_argument("-o", "--output", default=None,
                    help="basename to SAVE a .txt copy (default: print only, save nothing)")
    ap.add_argument("--contrast", type=float, default=1.0, help="global contrast multiplier")
    ap.add_argument("--local", type=float, default=1.8,
                    help="local-contrast strength; brings out features (0 = off)")
    ap.add_argument("--bg", choices=["auto", "keep"], default="auto",
                    help="auto: drop a plain backdrop; keep: render it too")
    ap.add_argument("--exposure", type=float, default=None,
                    help="shadow/highlight lift strength (default: auto; 0 = off)")
    ap.add_argument("--crop", default=None,
                    help="focus on a region before rendering, as L,T,R,B in "
                         "percent (e.g. 30,33,60,58). Lets a small/distant "
                         "subject be rendered at full detail.")
    ap.add_argument("--recover", action="store_true",
                    help="hard mode for dark/obscured subjects: denoise + fine "
                         "local equalization + edge overlay")
    ap.add_argument("--edge", type=float, default=0.6,
                    help="edge-overlay strength in --recover mode (0 = none)")
    ap.add_argument("--gamma", type=float, default=None,
                    help="gamma (<1 brightens mids, >1 darkens; default: auto)")
    ap.add_argument("--threshold", type=int, default=None,
                    help="0-255 cutoff for --no-dither (default: auto / Otsu)")
    ap.add_argument("--no-dither", action="store_true",
                    help="hard threshold instead of Floyd-Steinberg dithering")
    ap.add_argument("--invert", dest="invert", action="store_true", default=None,
                    help="force: light dots on dark source")
    ap.add_argument("--no-invert", dest="invert", action="store_false",
                    help="force: do not invert (overrides auto)")
    ap.add_argument("--dot", type=int, default=None,
                    help="dot size in px for the PNG (default: auto for ~1200px tall)")
    ap.add_argument("--no-auto", action="store_true",
                    help="disable auto-tuning; use plain defaults instead")
    ap.add_argument("--save-png", action="store_true",
                    help="with -o, also save a rendered .png (off by default)")
    args = ap.parse_args()

    src = load_grayscale(args.input)

    if args.crop:
        try:
            l, t, r, b = (float(x) for x in args.crop.split(","))
            w, h = src.size
            box = (int(l / 100 * w), int(t / 100 * h),
                   int(r / 100 * w), int(b / 100 * h))
            if box[2] <= box[0] or box[3] <= box[1]:
                raise ValueError
            src = src.crop(box)
        except ValueError:
            sys.exit("--crop must be L,T,R,B in percent, e.g. 30,33,60,58")

    # Decide the knobs: auto-compute from the image, unless the user set them.
    base_gray = ImageOps.autocontrast(src)
    if args.no_auto:
        a_cols, a_gamma, a_invert, a_thresh = 100, 1.0, False, 128
    else:
        a_cols, a_gamma, a_invert, a_thresh = auto_params(base_gray)

    width = args.width if args.width is not None else a_cols
    gamma = args.gamma if args.gamma is not None else a_gamma
    invert = args.invert if args.invert is not None else a_invert
    threshold = args.threshold if args.threshold is not None else a_thresh

    # Auto exposure strength: darker (or very bright) images get a stronger lift.
    if args.exposure is not None:
        exposure = args.exposure
    elif args.no_auto:
        exposure = 0.0
    else:
        import statistics
        mean = sum(base_gray.histogram()[i] * i for i in range(256)) / \
            max(1, sum(base_gray.histogram()))
        exposure = 4.0 if mean < 60 else 3.0 if mean < 100 else 2.0

    img, cols, rows, removed, invert = prepare(src, width, args.contrast, gamma,
                                               invert, args.local, args.bg, exposure,
                                               args.recover, args.edge)
    art = to_braille(img, cols, rows, threshold, not args.no_dither)

    # Auto dot size: target a PNG roughly 1200 px tall unless --dot was given.
    dot = args.dot if args.dot is not None else max(2, round(1200 / (rows * 5)))

    mode = f"recover(edge={args.edge})" if args.recover else f"exposure={round(exposure,1)}"
    print(f"settings: width={width} gamma={gamma} invert={invert} "
          f"bg_removed={removed} {mode} local={args.local} dot={dot}",
          file=sys.stderr)

    # Default: just show the dot art. Nothing is saved unless asked.
    print(art)

    if args.output is not None:
        stem = args.output
        with open(f"{stem}.txt", "w", encoding="utf-8") as f:
            f.write(art + "\n")
        print(f"\nwrote {stem}.txt  ({cols} x {rows} cells)", file=sys.stderr)
        if args.save_png:
            size = render_png(art, f"{stem}.png", dot=dot)
            print(f"wrote {stem}.png  ({size[0]} x {size[1]} px)", file=sys.stderr)


if __name__ == "__main__":
    main()
