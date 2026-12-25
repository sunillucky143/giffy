"""Output layer — turn Rendering(s) into files or terminal display."""

from __future__ import annotations

import sys
import time


def save_text(rendering, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write((rendering.text or "") + "\n")


def save_image(rendering, path):
    if rendering.image is None:
        raise SystemExit("This style produced no image to save.")
    rendering.image.save(path)


def save_gif(images, path, fps=12, loop=0):
    """Save a list of PIL images as an animated GIF."""
    if not images:
        raise SystemExit("No frames to write.")
    duration = max(20, int(1000 / max(1, fps)))
    frames = [im.convert("P", palette=1) if im.mode == "RGB" else im
              for im in images]
    frames[0].save(path, save_all=True, append_images=frames[1:],
                   duration=duration, loop=loop, optimize=True)


def print_rendering(rendering):
    """Print one rendering to the terminal (colour if available)."""
    sys.stdout.write(rendering.terminal + "\n")
    sys.stdout.flush()


def play_terminal(render_iter, fps=12):
    """Play a sequence of renderings in place in the terminal."""
    delay = 1.0 / max(1, fps)
    sys.stdout.write("\033[2J\033[?25l")        # clear + hide cursor
    try:
        for r in render_iter:
            start = time.perf_counter()
            sys.stdout.write("\033[H" + r.terminal)
            sys.stdout.flush()
            elapsed = time.perf_counter() - start
            time.sleep(max(0, delay - elapsed))
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\033[?25h\033[0m\n")  # restore cursor
        sys.stdout.flush()
