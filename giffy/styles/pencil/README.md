# pencil style

Turns a photo into a **pencil drawing**, one stroke at a time. Graphite by
default; charcoal and coloured pencil as presets.

## Understanding the art form (why it's built this way)

A pencil has one tone. **Every grey is made of strokes**, and the lightest areas
are bare paper. The first version of this style laid one hatch pattern over the
whole photo. Next to real drawings it looked wrong, so it was measured against
15 of them (Smithsonian Open Access, public domain) and rebuilt.

| Median of 15 images | Real drawings | First version | Now |
|---|---|---|---|
| Bare paper | 77% | 45% | 55% |
| Solid dark patches | 0% | 2.3% | 0% |
| Strokes sharing one direction (0-1) | 0.22 | 0.49 | 0.38 |

The real drawings are of different subjects than the test photos, so these are a
guide, not a score to reach exactly.

| In a real drawing | Here |
|---|---|
| Strokes are thin and separate, with lighter ends | `_pull` draws each one |
| They follow hair, folds and form; calm areas get steady hatching | `_flow`, `_trace` |
| The artist keeps adding strokes until the tone is right | `_shade`: each pass only draws where tone is missing |
| Empty and unimportant areas stay paper | `_focus`, `_tone` |
| Eyes, folds and hair are stressed | the local part of `_tone` |
| Outlines are repeated light pulls, and vanish beside a dark shape | `_contours` |
| Darks are wider, firmer strokes | the later `_LAYERS` passes |
| Shading thins out before the paper ends | `_sheet_mask` |

Reference drawings: J. Kayler, P. von Hess, E. Johnson, A. Dauchez, E. Friant,
C. Leandre, L. Bonnat, A. H. Thayer, J. H. Carmiencke, G. Ault, R. Peale,
H. Farrer, W. R. Locke (two), and a portrait of Anders Zorn (artist unknown).

- Kang, Lee & Chui 2007, *Coherent Line Drawing*: the edge tangent field
- Salisbury et al. 1994, *Interactive Pen-and-Ink Illustration*, and 1997,
  *Orientable Textures for Image-Based Pen-and-Ink Illustration*: strokes added
  until they match a tone

## Presets (`--style`)

| Preset | Look |
|---|---|
| `graphite` (default) | balanced line and shading |
| `outline` | mostly line, a hint of shading |
| `hatch` | bold cross-hatching |
| `charcoal` | dark, wide, rubbed strokes, coarse paper |
| `colored` | coloured pencils |

## Options

| Flag | Meaning |
|---|---|
| `--line` 0-2 | outline strength |
| `--shade` 0-1.5 | how dark the shading goes |
| `--stroke` 0.5-4 | stroke width |
| `--smudge` 0-1 | rubbed, smooth shading |
| `--angle` | hatching direction in degrees |
| `--border` 0-1 | loose fade at the paper's edge, 0 = none |
| `--max-size` | longest side in px (default 1500); small photos are drawn up to 3x larger |
| `--seed` | different strokes |

```bash
giffy pencil photo.heic -o sketch.png
giffy pencil photo.heic --style colored -o colored.png
giffy pencil photo.heic --style outline --line 1.6 -o lines.png
python scripts/test_style.py pencil --presets
```

## Notes

- Image output only. Requires OpenCV.
- Shapes separated by colour alone merge, because graphite has no colour. Try
  `colored`.
- Dark, low-contrast photos can lose a figure against the background. Brighten
  the photo first, or crop closer.
- Small faces in wide shots lose their features. Crop closer.
- On video the strokes stay still while the picture moves under them.
