# halftone style

Classic **print halftone**: continuous tone reproduced as a grid of dots whose
**size** varies with darkness, printed through a rotated screen — the look of
newspapers, comics, and offset printing.

- **Monochrome**: one black screen at a chosen angle (default 45°) on white.
- **Colour**: a real **CMYK separation**, each channel screened at its classic
  angle (C 15°, M 75°, Y 0°, K 45°) and composited subtractively on white paper,
  producing the characteristic rosette pattern.

## Options

| Flag | Meaning |
|------|---------|
| `--color` | CMYK colour halftone (otherwise black on white) |
| `--cell N` | dot spacing in px — screen frequency (smaller = finer) |
| `--angle N` | screen angle for monochrome (degrees) |
| `--dot-scale N` | multiplier on maximum dot size (ink weight) |
| `--invert` | light dots on a dark background (mono) |
| `--max-size N` | longest side of the output image (px) |
| `--contrast N` / `--gamma N` | tone adjustments |
| `--exposure N` | shadow/highlight lift for dark photos (0 = off) |
| `--ss N` | supersampling for smooth dots (2–4) |

## Examples

```bash
giffy halftone photo.heic -o print.png            # black-and-white newsprint
giffy halftone photo.heic --color -o print.png    # CMYK colour halftone
giffy halftone photo.heic --color --cell 5 --max-size 1600 -o fine.png
giffy halftone clip.mp4 --color -o print.gif --cell 8 --max-size 500
```

## Output

Produces an **image** (no text form). With no `-o`, a preview PNG is auto-saved.
Exports cleanly to fabrication formats (SVG for laser/vinyl/plotter) since it is
dot-based — on the roadmap.

## Notes

- Finer screens (`--cell 4–5`) look better at larger `--max-size`.
- For video/GIF, use a larger `--cell` and smaller `--max-size` to keep it fast
  (dots are drawn per grid node per channel).
- Dependencies in `requirements.txt`; OpenCV speeds up the blur (Pillow fallback
  exists).
