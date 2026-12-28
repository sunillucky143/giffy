#!/usr/bin/env python3
"""Try an art form on every image in the test folder.

    python scripts/test_style.py watercolor

reads all images in   test/                (subfolders included)
and saves results in  test/output/<art-form>/
plus one overview,    test/output/<art-form>/_contact_sheet.png

More:
    python scripts/test_style.py --list                   # art forms you can test
    python scripts/test_style.py all                      # every art form
    python scripts/test_style.py watercolor test/oil      # only this folder or file
    python scripts/test_style.py watercolor --presets     # every --style preset
    python scripts/test_style.py watercolor -- --style loose --seed 3
                                    # options after a lone -- go to the art form

Colour is on by default; add  -- --mono  for the grey version. One bad image
never stops the run. The exit code is 1 if anything failed, so it works in CI.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import sys
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)            # run from anywhere, installed or not

from PIL import Image, ImageDraw    # noqa: E402

from giffy.core import io_image, registry    # noqa: E402

EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff",
        ".heic", ".heif", ".avif")
TEST_DIR = os.path.join(ROOT, "test")


def _parse():
    argv, passthru = sys.argv[1:], []
    if "--" in argv:
        i = argv.index("--")
        argv, passthru = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("style", nargs="?", help="art form name, or 'all'")
    ap.add_argument("input", nargs="?", default=TEST_DIR,
                    help="folder or single image (default: test/)")
    ap.add_argument("--out", default=None,
                    help="output folder (default: test/output/<art-form>/)")
    ap.add_argument("--presets", action="store_true",
                    help="render every --style preset of the art form")
    ap.add_argument("--tile", type=int, default=420,
                    help="picture size in the contact sheet")
    ap.add_argument("--list", action="store_true", help="list art forms and exit")
    args = ap.parse_args(argv)
    if not args.style and not args.list:
        ap.error("which art form? e.g.  python scripts/test_style.py watercolor")
    return args, passthru


def _find_images(path):
    """[(file, flat output name)] for every image, skipping earlier results."""
    if os.path.isfile(path):
        return [(path, os.path.splitext(os.path.basename(path))[0])]
    if not os.path.isdir(path):
        sys.exit(f"No such folder or image: {path}")
    skip = os.path.join(os.path.realpath(TEST_DIR), "output")
    files = []
    for folder, subs, names in os.walk(path):
        subs[:] = sorted(
            d for d in subs if not d.startswith(".") and not d.endswith("_out")
            and os.path.realpath(os.path.join(folder, d)) != skip)
        files += [os.path.join(folder, n) for n in sorted(names)
                  if n.lower().endswith(EXTS) and not n.startswith(".")]

    # test/oil/cat.png -> oil_cat ; same name twice -> keep the extension too
    flat = [os.path.relpath(f, path).replace(os.sep, "_") for f in files]
    stems = [os.path.splitext(n)[0].lower() for n in flat]
    return [(f, n.replace(".", "_") if stems.count(s) > 1 else os.path.splitext(n)[0])
            for f, n, s in zip(files, flat, stems)]


def _style_args(style_cls, passthru):
    """The art form's own defaults, plus the common flags the CLI adds."""
    sp = argparse.ArgumentParser(prog=f"{style_cls.name} options")
    style_cls.add_args(sp)
    sp.add_argument("--color", action="store_true", default="--mono" not in passthru)
    sp.add_argument("--crop", default=None)
    return sp, sp.parse_args(passthru)


def _presets(parser):
    for action in parser._actions:
        if action.dest == "style" and action.choices:
            return list(action.choices)
    return []


def _render(style_cls, path, args):
    img = io_image.open_image(path)
    if args.crop:
        img = io_image.crop_percent(img, args.crop)
    return style_cls.render(img, args)


def run(name, args, passthru):
    """Render everything for one art form. Returns the number of failures."""
    style_cls = registry.get(name)
    parser, style_args = _style_args(style_cls, passthru)
    images = _find_images(args.input)
    if not images:
        sys.exit(f"No images in {args.input}. Drop some photos there first.")

    out = args.out or os.path.join(TEST_DIR, "output", name)
    if args.out and args.style == "all":
        out = os.path.join(args.out, name)
    os.makedirs(out, exist_ok=True)

    if args.presets and any(a.split("=")[0] == "--style" for a in passthru):
        sys.exit("--presets already renders every --style; use one or the other.")
    presets = _presets(parser) if args.presets else []
    if args.presets and not presets:
        print(f"({name} has no presets, using its defaults)")
    variants = presets or [None]

    print(f"\n{name}: {len(images)} image(s) from {os.path.relpath(args.input)}")
    done, failed = [], []
    for path, stem in images:
        for preset in variants:
            label = stem + (f"_{preset}" if preset else "")
            if preset:
                style_args.style = preset
            log, start = io.StringIO(), time.perf_counter()
            try:
                with contextlib.redirect_stderr(log):
                    r = _render(style_cls, path, style_args)
                if r.image is None and not r.text:
                    raise RuntimeError("the art form returned nothing")
                if r.image is not None:
                    r.image.save(os.path.join(out, label + ".png"))
                    thumb = r.image.convert("RGB")
                    thumb.thumbnail((args.tile, args.tile))
                    done.append((label, thumb))
                else:
                    with open(os.path.join(out, label + ".txt"), "w",
                              encoding="utf-8") as f:
                        f.write(r.text + "\n")
                    done.append((label, None))
                print(f"  ok    {label}  ({time.perf_counter() - start:.1f}s)")
            except (Exception, SystemExit) as e:   # the loader exits on bad files
                failed.append(label)
                print(f"  FAIL  {label}: {e.__class__.__name__}: {e}")
                if not isinstance(e, SystemExit):
                    traceback.print_exc()

    thumbs = [d for d in done if d[1] is not None]
    if thumbs:
        sheet = os.path.join(out, "_contact_sheet.png")
        _contact_sheet(thumbs, sheet, args.tile, len(variants) if presets else 4)
        print(f"Overview: {os.path.relpath(sheet)}")
    print(f"{len(done)} ok, {len(failed)} failed -> {os.path.relpath(out)}/")
    if failed:
        print("Failed: " + ", ".join(failed))
    return len(failed)


def _contact_sheet(results, path, tile, cols):
    cols = min(cols, len(results))
    rows = (len(results) + cols - 1) // cols
    pad, label_h = 10, 24
    cell_w, cell_h = tile + pad, tile + label_h + pad
    sheet = Image.new("RGB", (cols * cell_w + pad, rows * cell_h + pad), (18, 18, 22))
    draw = ImageDraw.Draw(sheet)
    for i, (name, thumb) in enumerate(results):
        r, c = divmod(i, cols)
        x, y = pad + c * cell_w, pad + r * cell_h
        sheet.paste(thumb, (x + (tile - thumb.width) // 2,
                            y + label_h + (tile - thumb.height) // 2))
        draw.text((x, y + 6), name[:60], fill=(220, 220, 220))
    sheet.save(path)


def main():
    args, passthru = _parse()
    names = sorted(registry.available())
    if args.list:
        print("\n".join(names))
        return 0
    if args.style != "all":
        if args.style not in names:
            sys.exit(f"Unknown art form '{args.style}'. Choose from: "
                     f"{', '.join(names)}, all")
        names = [args.style]
    return 1 if sum(run(n, args, passthru) for n in names) else 0


if __name__ == "__main__":
    sys.exit(main())
