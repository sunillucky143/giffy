# giffy — Backlog / Ideas Queue

Things to implement later. Not in priority order unless noted.

---

## ⭐ Smart image analyzer ("auto-director")   — queued by Sunil, 2026-12-24

**Goal:** before stylizing, automatically analyze the uploaded image and output
the best crop + parameters so the result is clear and understandable — so users
don't have to hand-tune `--crop`, `--points`, `--contrast`, etc.

**What it should produce (a "render plan"):**
- **Subject location** → suggested crop box (L,T,R,B).
- **Per-style parameter suggestions** (e.g. braille width, halftone cell,
  lowpoly point count, contrast/exposure lift).
- **Style recommendation** — which art form suits this image best, with a
  confidence/score, and a reason ("busy low-contrast scene → halftone or a
  tight crop; clear portrait → any style").
- Optionally a **"not ideal" warning** when an image is a poor fit for a style
  (small low-contrast subject in a busy background, covered/unlit face, etc.).

**Possible approach (lightweight first, ML later):**
- Cheap/offline signals: edge-density map, brightness histogram, local-contrast
  map, a saliency map (OpenCV `saliency` module), face/person detection
  (OpenCV DNN or mediapipe) → derive subject box + contrast/exposure needs.
- Later: a small model for subject segmentation / aesthetic scoring.

**Why:** across braille, halftone, and lowpoly we confirmed the same truth —
these are stylizations that need a clear, high-contrast subject. The analyzer is
what makes "upload → it just works" real for the app.

**Where it fits:** a new `giffy/core/analyze.py` producing a `RenderPlan`, used
by the CLI/app to pre-fill crop + params (user can still override).

---

## Other queued items

- **Crop / focus step in the app** (manual), plus auto subject-detect from the
  analyzer above.
- **Auto-enhance before stylizing** (contrast/exposure) — and add `--contrast` /
  `--exposure` knobs to `lowpoly` (currently braille & halftone have them).
- **Fabrication exports**: `--export svg` (circles/paths → laser, vinyl, pen
  plotter, CNC) and `--export stl` / `3mf` (extruded dots + base → 3D print,
  tactile Braille relief, lithophane). Core to the "print on objects" vision.
- **MP4 video output** (cv2.VideoWriter) alongside GIF — better for long clips.
- **Presets** bundling good flag combos (`--preset portrait`, `--preset night`,
  `--preset scene`), informed by the analyzer.
- **Inline terminal image preview** for image styles on terminals that support
  it (iTerm2 / kitty / WezTerm protocols) — optional.
- **Finish the migration**: port `main.py` / `main-v2.py` into `ascii_halftone`
  and `ascii_3d` modules, then delete the three legacy files.
- **Oil style — fast Kuwahara mode**: add `--mode kuwahara` (anisotropic
  Kuwahara filter, Kyprianidis 2009) to the oil style — a fast, video-friendly
  painterly look to complement the stroke-based default.
- **More styles** (see `ART_FORMS.md`): stippling, pixel-art / Lego mosaic,
  ANSI color blocks, pencil sketch, cartoon/cel, then ML styles
  (style transfer, cartoonization) as isolated heavy modules.
- **Web/app front end**: upload → live preview → download / share to social.
- **Per-style tests** in CI so new styles can't silently break the core.
