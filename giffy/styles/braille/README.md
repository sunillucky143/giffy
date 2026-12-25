# braille style

Renders an image as **Unicode Braille characters** (U+2800–U+28FF). Each cell is
a 2×4 grid of dots; brightness controls how many dots light up, so the picture is
drawn entirely out of dots. Works in monochrome or colour.

## How it works

1. **Load & normalize** (shared core): any format incl. HEIC, upright via EXIF.
2. **Background removal** — a plain near-white/black backdrop is flood-filled and
   dropped, so a studio/passport photo maps directly (bright subject → dots)
   instead of being inverted into a negative.
3. **Exposure** — adaptive shadow/highlight lift (CLAHE) pulls detail out of dark
   photos; strength auto-scales with image brightness.
4. **Local contrast** — a tone-preserving unsharp pass so features survive.
5. **Map to dots** — resize to the cell grid, dither (Floyd–Steinberg) or
   threshold (Otsu), then pack each 2×4 block into one Braille codepoint.
6. **Render** — text, colour terminal (ANSI), and a dot image (mono or colour).

## Options

| Flag | Meaning |
|------|---------|
| `-w, --width` | width in cells (auto from image size) |
| `--color` | colour output (ANSI terminal + colour image) |
| `--exposure N` | shadow/highlight lift (auto by darkness; 0 = off) |
| `--recover` | hard mode for dark/obscured subjects: denoise + fine equalize + edges |
| `--edge N` | edge-overlay strength in `--recover` |
| `--local N` | local-contrast / feature strength (0 = off) |
| `--gamma N` | gamma (<1 brightens mids; auto by default) |
| `--contrast N` | global contrast multiplier |
| `--bg auto\|keep` | drop a plain backdrop, or keep it |
| `--invert / --no-invert` | force light-on-dark (negative) or direct mapping |
| `--no-dither --threshold N` | hard black/white instead of dithering |
| `--dot N` | dot size (px) in the rendered image |
| `--crop L,T,R,B` | focus on a region in percent (great for small/distant subjects) |

## Notes on hard cases

- **Portrait on plain background** — works out of the box (bg removal + direct map).
- **Bright complex scene** — use more width (`-w 220`) and lower `--local`.
- **Very dark / night** — `--recover` lifts the subject out of shadow.
- **Small/distant subject** — `--crop` to it so it's drawn at full detail.
- A pure on/off dot medium can only draw detail that exists in the pixels; a
  face that is unlit or physically covered can't be recovered.

## Dependencies

See `requirements.txt`. Pillow + numpy are required; pillow-heif enables HEIC;
OpenCV improves exposure/denoise (a Pillow fallback is used without it).
