# giffy — Art Forms & Styles Catalog

A reference of image/video → art styles that can be generated algorithmically,
and the roadmap for building them as modules in `giffy/styles/`.

**Status key:** ✅ done · 🔜 next · ⬜ planned · 🧪 needs ML models (heavy, optional)
**Fit:** how well it reuses the existing core (IO / enhance / dot grid).

---

## 1. Text & character art

| Style | Status | Notes |
|-------|--------|-------|
| ASCII art | ⬜ | brightness → `  .:-=+*#%@`; port from old `main.py` |
| ANSI / color ASCII | ⬜ | ASCII + per-cell terminal color |
| **Braille dot art** | ✅ | 2×4 Unicode dots; mono + color; PNG/TXT/GIF/terminal |
| Unicode block art | ⬜ | `▀▄█ ░▒▓` half/shade blocks → 2× vertical res |
| ASCII 3D / embossed | ⬜ | normal-mapped lighting; port from old `main-v2.py` |
| Emoji mosaic | ⬜ | each cell = nearest-color emoji |

## 2. Halftone & dithering (dot / pattern tone)

| Style | Status | Notes |
|-------|--------|-------|
| **Classic halftone** | ✅ | variable-size dots, angled screens; mono + CMYK colour; image/GIF |
| Floyd–Steinberg dithering | ⬜ | 1-bit with diffused error (core already has the primitive) |
| Ordered / Bayer dithering | ⬜ | retro-game crosshatch |
| Stippling | ⬜ | scattered points, density = tone; pen-plotter / engrave friendly |
| Crosshatching | ⬜ | line density = tone |
| Newsprint / risograph | ⬜ | coarse dots + limited inks |

## 3. Mosaic & tiling

| Style | Status | Notes |
|-------|--------|-------|
| Pixel art | ⬜ | downsample + palette quantize |
| Photomosaic | ⬜ | built from many small photos (needs a tile library) |
| **Low-poly / triangulation** | ✅ | Delaunay triangles filled with avg color; colour/mono/stained-glass |
| Voronoi / shattered glass | ⬜ | cells around feature points |
| Mosaic tiles | ⬜ | Roman/ceramic tessera |
| Lego / bead / cross-stitch | ⬜ | grid of craft units; physically buildable |

## 4. Line & vector art

| Style | Status | Notes |
|-------|--------|-------|
| Edge / contour line art | ⬜ | Canny / XDoG outlines |
| Single continuous line (TSP) | ⬜ | one unbroken path through stipple points |
| Flow-field / vector-field | ⬜ | strokes follow image gradients |
| Wireframe / blueprint | ⬜ | technical-drawing look |
| Scribble / hatched sketch | ⬜ | overlapping strokes |

## 5. Painterly / non-photorealistic (NPR)

| Style | Status | Notes |
|-------|--------|-------|
| **Oil painting** | ✅ | stroke-based (Hertzmann); impressionist/expressionist/pointillist/colorist; colour/mono |
| **Watercolor** | ✅ | layered washes, bleeds, dark rims, paper grain; classic/loose/detailed/ink; colour/mono |
| Impressionist / pointillism | ⬜ | dabs of pure color (Seurat) |
| **Pencil / graphite sketch** | ✅ | drawn stroke by stroke, tuned against 15 real drawings; graphite/outline/hatch/charcoal/colored |
| Charcoal / ink wash | ⬜ | |
| Cartoon / cel-shaded | ⬜ | flat colors + bold edges |
| Comic / manga | ⬜ | ink + screentones |
| Posterize / cutout | ⬜ | few flat color bands (pop-art) |

## 6. Geometric & abstract

| Style | Status | Notes |
|-------|--------|-------|
| Cubist / fragmented | ⬜ | reassembled planes |
| Glitch / databending | ⬜ | corrupted-data look |
| **Pixel sorting** | ✅ | rows/cols sorted by brightness/hue; threshold/edges/random/full intervals; colour/mono |
| Kaleidoscope / symmetry / mandala | ⬜ | |
| Fractal / recursive | ⬜ | |
| Generative overlays | ⬜ | particles/noise driven by the image |

## 7. Photographic / signal styles

| Style | Status | Notes |
|-------|--------|-------|
| Duotone / tritone / gradient map | ⬜ | simple, fast |
| Color-by-number | ⬜ | palette + numbered regions |
| Vintage / film emulation | ⬜ | |
| VHS / CRT / scanlines / chromatic aberration | ⬜ | |
| Thermal / infrared / x-ray / night-vision | ⬜ | false-color maps |

## 8. Neural / ML-based 🧪 (own module + own requirements.txt)

| Style | Status | Notes |
|-------|--------|-------|
| Neural style transfer | 🧪 | apply a painter's style to a photo |
| Cartoonization (AnimeGAN / CartoonGAN) | 🧪 | |
| Diffusion img2img restyle | 🧪 | heaviest; GPU recommended |
| DeepDream | 🧪 | |
| Auto-colorization / super-res / segmentation restyle | 🧪 | |

## 9. Display-native (dot / pixel hardware)

| Style | Status | Notes |
|-------|--------|-------|
| LED matrix / flip-dot / e-ink | ⬜ | on-off grid; braille output maps almost directly |
| Oscilloscope / vector display / laser | ⬜ | path-based |
| 7-segment / dot-matrix signage | ⬜ | |

## 10. Physical / craft output (fabrication exports)

| Style | Status | Notes |
|-------|--------|-------|
| SVG export (circles/paths) | ⬜ | feeds laser, CNC, vinyl, pen plotter |
| STL / 3MF export (extruded dots + base) | ⬜ | 3D print; tactile Braille relief |
| Lithophane (tone = thickness) | ⬜ | backlit reveal |
| String art / nail-and-thread | ⬜ | |
| Embroidery stitch map | ⬜ | |
| Paper-cut / kirigami | ⬜ | |

---

## Suggested roadmap

**Phase 1 — port what already exists (low risk, closes out the old files)**
1. `ascii_halftone` (from `main.py` / `main-v2.py` 2D)
2. `ascii_3d` (from `main-v2.py`) → then delete `main.py`, `main-v2.py`, `braille-art.py`

**Phase 2 — high wow-factor, pure code, reuse the dot/grid core**
3. ~~Classic halftone~~ ✅ done (mono + CMYK colour)
4. ~~Low-poly / triangulation~~ ✅ done (colour / mono / stained-glass)
5. ~~Pixel sorting / glitch~~ ✅ done (directions, keys, intervals, colour/mono)

**Phase 3 — fabrication exports (unlocks real-world objects)**
6. `--export svg` and `--export stl` on the dot-based styles

**Phase 4 — painterly set** (~~oil~~ ✅, ~~watercolor~~ ✅, ~~pointillism~~ ✅ as an oil preset, ~~sketch~~ ✅)

**Phase 5 — ML styles** (style transfer, cartoonization) as isolated heavy modules

## My recommendation for *next*

Seven styles done: braille ✅, halftone ✅, low-poly ✅, pixel sorting ✅,
oil/painterly ✅, watercolor ✅, pencil ✅. Good next picks: the **fabrication exports** (`--export svg` /
`stl`) to unlock real-world objects, the **smart image analyzer** from
BACKLOG.md so uploads auto-tune per style, or more NPR (cartoon/cel,
comic/manga).
