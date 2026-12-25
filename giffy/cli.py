"""giffy command-line entry point.

    giffy <style> <input> [options]

Examples:
    giffy braille photo.heic                 # print to terminal
    giffy braille photo.heic -o art.png      # save PNG
    giffy braille photo.heic -o art.txt      # save text
    giffy braille photo.heic --color -o art.png
    giffy braille clip.mp4 -o art.gif        # animated GIF
    giffy braille clip.mp4                    # live terminal playback
    giffy --list                             # show available styles
"""

from __future__ import annotations

import argparse
import sys

from giffy.core import io_image, io_video, output, registry


def _build_parser(style_cls):
    p = argparse.ArgumentParser(
        prog=f"giffy {style_cls.name}", description=style_cls.help)
    p.add_argument("input", help="image or video file")
    p.add_argument("-o", "--out",
                   help="output file; extension picks format "
                        "(.png .txt .gif). Omit to print/play in the terminal.")
    p.add_argument("--color", action="store_true",
                   help="render in colour (terminal ANSI + colour image)")
    p.add_argument("--crop", help="focus region L,T,R,B in percent, e.g. 30,33,60,58")
    p.add_argument("--fps", type=float, default=12.0,
                   help="frames per second for GIF / terminal playback")
    p.add_argument("--max-frames", type=int, default=None,
                   help="limit number of video frames processed")
    p.add_argument("--stride", type=int, default=1,
                   help="process every Nth video frame (speeds up GIFs)")
    style_cls.add_args(p)
    return p


def _render_still(style_cls, args):
    img = io_image.open_image(args.input)
    if args.crop:
        img = io_image.crop_percent(img, args.crop)
    r = style_cls.render(img, args)

    out = args.out
    if not out:
        if r.terminal.strip():
            output.print_rendering(r)
        elif r.image is not None:          # image-only style: auto-save a preview
            stem = args.input.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            out = f"{stem}_{style_cls.name}.png"
            output.save_image(r, out)
            print(f"wrote {out}", file=sys.stderr)
    elif out.lower().endswith(".txt"):
        output.save_text(r, out)
        print(f"wrote {out}", file=sys.stderr)
    elif out.lower().endswith(".gif"):
        output.save_gif([r.image], out, fps=args.fps)
        print(f"wrote {out}", file=sys.stderr)
    else:
        output.save_image(r, out)
        print(f"wrote {out}", file=sys.stderr)


def _render_video(style_cls, args):
    out = args.out

    def renders():
        for _, frame in io_video.frames(args.input, args.max_frames, args.stride):
            if args.crop:
                frame = io_image.crop_percent(frame, args.crop)
            yield style_cls.render(frame, args)

    if not out:                                   # live terminal playback
        import itertools
        gen = renders()
        first = next(gen, None)
        if first is None:
            return
        if first.terminal.strip():
            output.play_terminal(itertools.chain([first], gen), fps=args.fps)
        else:
            raise SystemExit(
                "This style renders images, not text — use -o out.gif for video.")
    elif out.lower().endswith(".gif"):
        images = [r.image for r in renders()]
        output.save_gif(images, out, fps=args.fps)
        print(f"wrote {out}  ({len(images)} frames)", file=sys.stderr)
    elif out.lower().endswith(".txt"):
        first = next(renders())
        output.save_text(first, out)
        print(f"wrote {out}  (first frame)", file=sys.stderr)
    else:                                         # single still from first frame
        first = next(renders())
        output.save_image(first, out)
        print(f"wrote {out}  (first frame)", file=sys.stderr)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)

    if not argv or argv[0] in ("-h", "--help", "--list"):
        styles = registry.available()
        print("giffy — image/video to art\n\nUsage: giffy <style> <input> [options]\n")
        print("Available styles:")
        for name, cls in sorted(styles.items()):
            print(f"  {name:<14} {getattr(cls, 'help', '')}")
        print("\nRun 'giffy <style> -h' for that style's options.")
        return 0

    style_name = argv[0]
    try:
        style_cls = registry.get(style_name)
    except KeyError as e:
        print(e, file=sys.stderr)
        return 2

    args = _build_parser(style_cls).parse_args(argv[1:])

    if io_video.is_video(args.input):
        _render_video(style_cls, args)
    else:
        _render_still(style_cls, args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
