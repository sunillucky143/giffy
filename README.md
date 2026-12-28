# giffy

Convert an image or video into different art styles. Modular: each art style is
a self-contained module under `giffy/styles/`, so adding a new art is just
dropping in a new folder — no core changes.

## Install

```bash
# from the project root (uses the .venv already here, or any venv)
pip install -e ".[full]"      # includes HEIC + OpenCV support
# or minimal:
pip install -e .              # Pillow + numpy only
```

Optional extras:
- `.[heic]` — read HEIC/HEIF/AVIF (iPhone photos)
- `.[cv]`   — video input + better enhancement (CLAHE denoise); there's a
  pure-Pillow fallback if it's missing
- `.[web]`  — the web app (FastAPI + uvicorn)

## Web app (upload → tweak live → download)

```bash
pip install -e ".[web,full]"
giffy-web                     # then open http://127.0.0.1:8000
```

A modern browser UI: drop an image, pick an art form, and adjust its settings
with a **live preview** that updates as you tweak. Controls for each art form are
generated automatically from that style's own options, so new styles get a UI
for free. Click **Download full-res** to save the version you like.

## Use

```bash
giffy --list                              # list available styles
giffy braille photo.heic                  # print to terminal
giffy braille photo.heic -o art.png       # save PNG
giffy braille photo.heic -o art.txt       # save text
giffy braille photo.heic --color -o art.png
giffy braille clip.mp4 -o art.gif         # animated GIF
giffy braille clip.mp4                     # live terminal playback
giffy braille -h                           # options for a style
```

Output format is chosen by the `-o` extension (`.png`, `.txt`, `.gif`); omit
`-o` to print (image) or play (video) in the terminal.

## Architecture

```
giffy/
  cli.py              # entry point: giffy <style> <input> [opts]
  core/
    io_image.py       # load any image (HEIC, EXIF, formats) -> RGB
    io_video.py       # iterate video frames
    enhance.py        # shared toolbox: exposure, local contrast, bg removal, recover
    output.py         # save txt / png / gif, terminal playback
    registry.py       # styles self-register and are auto-discovered
    types.py          # Rendering (text / ansi / image)
  styles/
    braille/          # one art = one module (code + its own requirements + README)
```

A **style** implements `name`, `help`, `add_args(parser)` and
`render(rgb_image, args) -> Rendering`. The core handles everything else
(loading, video, output), so a style only describes its art.

## Adding a new style

1. `giffy/styles/<name>/style.py` with a `@register`ed class.
2. `giffy/styles/<name>/requirements.txt` for its own dependencies.
3. `giffy/styles/<name>/__init__.py` importing the class.

It shows up in `giffy --list` automatically.

## Test an art form

Put photos in `test/` (it is gitignored), then:

```bash
python scripts/test_style.py watercolor     # or any art form, or: all
```

Results land in `test/output/watercolor/`, with everything side by side in
`_contact_sheet.png`. See `python scripts/test_style.py -h` for more.

## Styles

Each has its own README in `giffy/styles/<name>/`.

- **braille** — Unicode Braille dot-matrix art
- **halftone** — print dots, mono or CMYK
- **lowpoly** — triangulated facets
- **pixelsort** — glitch streaks
- **oil** — brush strokes, four painter presets
- **watercolor** — transparent washes on paper, or pen and wash
- **pencil** — drawn stroke by stroke: graphite, charcoal, coloured pencil
