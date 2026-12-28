# oil style

**Oil / painterly rendering** with real brush strokes — a faithful, simplified
implementation of **Hertzmann 1998**, *"Painterly Rendering with Curved Brush
Strokes of Multiple Sizes."* Colour by default; `--mono` for grayscale.

## Understanding the art form (why it's built this way)

A convincing oil painting has **visible directional brushstrokes** that follow
the forms, **multiple stroke sizes** (broad strokes for large areas, small for
detail), **edge preservation**, and hand-made irregularity. A simple blur or
smoothing filter does *not* capture this — you need actual strokes. So this style
is **stroke-based**, not a filter:

1. **Coarse→fine layers.** For each brush radius R (e.g. 8, 4, 2), the source is
   blurred by σ=0.5·R to form that layer's reference.
2. **Full-coverage base.** The largest brush paints the entire canvas first,
   establishing the painterly ground; finer layers then add strokes **only where
   the canvas still differs from the reference** by more than threshold T.
3. **Curved strokes follow contours.** Each stroke steps **perpendicular to the
   luminance gradient** (so it runs along edges of constant colour), smoothed by
   a curvature filter f_c, and stops at min/max length or when its colour stops
   matching the reference.

(The fast filter-based alternative — anisotropic Kuwahara — is noted in
BACKLOG.md as a future `--mode` for video.)

## Presets (from the paper)

| Preset | Character | Key params |
|--------|-----------|-----------|
| `impressionist` (default) | clean directional strokes | T=100, R=(8,4,2), f_c=1 |
| `expressionist` | swirling, turbulent (Van Gogh-ish) | T=50, f_c=0.25, opacity 0.7, value jitter |
| `pointillist` | dots / stippling (Seurat) | R=(4,2), dots |
| `colorist` | soft wash | T=200, opacity 0.5 |

## Options

| Flag | Meaning |
|------|---------|
| `--style` | preset (see above) |
| `--detail F` | brush scale multiplier (<1 finer, >1 chunkier) |
| `--threshold T` | override the error threshold |
| `--mono` | grayscale output |
| `--max-size N` | longest side of output (px); bigger = slower |
| `--seed N` | jitter / stroke-order seed |

## Examples

```bash
giffy oil photo.heic --color -o oil.png
giffy oil photo.heic --color --style expressionist -o vangogh.png
giffy oil photo.heic --color --style pointillist -o seurat.png
giffy oil photo.heic --color --detail 0.7 -o fine.png
```

## Output & notes

- Produces an **image** (no text form); with no `-o` a preview PNG is auto-saved.
- Requires **OpenCV** (gradients, blur, stroke drawing). HEIC via pillow-heif.
- Cost scales with stroke count; keep `--max-size` modest for video. Solid/flat
  images produce a flat painting (no strokes needed) — expected, not a bug.
