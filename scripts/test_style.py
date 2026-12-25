#!/usr/bin/env python3
"""Run a giffy style over every image in a folder and build a contact sheet.

The testing pipeline for an art form: point it at test/<artform>/ (synthetic
edge cases and/or downloaded photos), and it renders each one, saves the output,
and assembles a labelled grid so you can eyeball the whole edge-case suite at
once and spot failures.

Usage:
    python scripts/test_style.py pixelsort test/pixelsort
    python scripts/test_style.py pixelsort test/pixelsort --out /tmp/ps_results -- --color
    (anything after a lone --  is passed through to the style, e.g. --color --key hue)
"""

from __future__ import annotations

import argparse
import os
import sys
import traceback

# allow running as `python scripts/test_style.py` from the project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw


def _parse():
    ap = argparse.ArgumentParser()
    ap.add_argument("style")
    ap.add_argument("folder")
    ap.add_argument("--out", default=None, help="output folder (default: <folder>_out)")
    ap.add_argument("--max-size", type=int, default=420, help="tile size in the sheet")
    # everything after '--' goes to the style
    if "--" in sys.argv:
        i = sys.argv.index("--")
        passthru = sys.argv[i + 1:]
        argv = sys.argv[1:i]
    else:
        passthru, argv = [], sys.argv[1:]
    return ap.parse_args(argv), passthru


def main():
    args, passthru = _parse()
    from giffy.core import registry, io_image
    style_cls = registry.get(args.style)

    out = args.out or (args.folder.rstrip("/") + "_out")
    os.makedirs(out, exist_ok=True)

    # build a fake args namespace for the style from its own parser defaults
    import argparse as ap_mod
    sp = ap_mod.ArgumentParser()
    style_cls.add_args(sp)
    # common args the styles read off the namespace
    sp.add_argument("--color", action="store_true")
    sp.add_argument("--crop", default=None)
    style_args = sp.parse_args(passthru)

    exts = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff",
            ".heic", ".heif", ".avif")
    files = sorted(f for f in os.listdir(args.folder) if f.lower().endswith(exts))
    if not files:
        sys.exit(f"No images in {args.folder}")

    results = []
    for name in files:
        path = os.path.join(args.folder, name)
        try:
            img = io_image.open_image(path)
            if getattr(style_args, "crop", None):
                img = io_image.crop_percent(img, style_args.crop)
            r = style_cls.render(img, style_args)
            if r.image is None:
                print(f"  {name}: no image (text style)"); continue
            op = os.path.join(out, os.path.splitext(name)[0] + "_out.png")
            r.image.save(op)
            results.append((name, r.image))
            print(f"  OK   {name}  -> {r.image.size}")
        except Exception as e:
            print(f"  FAIL {name}: {e.__class__.__name__}: {e}")
            traceback.print_exc()

    if results:
        _contact_sheet(results, os.path.join(out, "_contact_sheet.png"), args.max_size)
        print(f"\nContact sheet: {os.path.join(out, '_contact_sheet.png')}")
    print(f"{len(results)}/{len(files)} rendered into {out}/")


def _contact_sheet(results, path, tile):
    cols = 4
    rows = (len(results) + cols - 1) // cols
    pad, label_h = 10, 24
    cell_w = tile + pad
    cell_h = tile + label_h + pad
    W = cols * cell_w + pad
    H = rows * cell_h + pad
    sheet = Image.new("RGB", (W, H), (18, 18, 22))
    draw = ImageDraw.Draw(sheet)
    for i, (name, img) in enumerate(results):
        r, c = divmod(i, cols)
        x = pad + c * cell_w
        y = pad + r * cell_h
        thumb = img.convert("RGB").copy()
        thumb.thumbnail((tile, tile))
        sheet.paste(thumb, (x + (tile - thumb.width) // 2,
                            y + label_h + (tile - thumb.height) // 2))
        draw.text((x, y + 6), name[:36], fill=(220, 220, 220))
    sheet.save(path)


if __name__ == "__main__":
    main()
