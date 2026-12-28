# watercolor style

Turns a photo into a **watercolor painting**: transparent washes on cotton
paper, with bleeds, dark drying edges and a loose unpainted border.

## Understanding the art form (why it's built this way)

Oil paint sits on the canvas and is opaque. **Watercolor is transparent**: light
goes through the pigment, bounces off the paper and comes back. So white is
usually bare paper, darks are built by stacking washes, and the picture glows.
What makes it look real, and where each part lives in `style.py`:

| In a real painting | Here |
|---|---|
| Transparent pigment; no pure black or white | everything works on pigment *density*: `colour = paper * exp(-density)`, capped |
| Few, simple shapes instead of texture | `_simplify` merges areas, keeping detail only where the photo is busy |
| Washes stacked light to dark, each with its own outline | `_washes` rebuilds the tone in steps |
| Wet-in-wet: paint creeps into damp paper | `_bleed`, in soft patches away from busy areas |
| Pigment collects at the drying edge (dark rims) | `_rims` darkens the inside of each shape |
| Cloudy washes and blooms where water pooled | `_water_flow` |
| Granulation: pigment settles into the paper's hollows | `_granulate` with `_paper` |
| Shaky hand, dry brush at the sheet's edge | outline warp and `_border_mask` |

**Great vs mediocre:** the usual "watercolor filter" is a blur plus a paper
texture. The difference is reserved whites, crisp *and* soft edges in the same
picture, visible wash steps, and restrained detail.

**Why this method.** Curtis et al. 1997 simulate the water itself: beautiful but
slow. Bousseau et al. 2006 and Wang et al. 2014 get close with image operations
on pigment density. This style follows that second route, so it renders in a
second or two and works in the live preview.

- Curtis 1997, [Computer-Generated Watercolor](https://www.cs.princeton.edu/courses/archive/fall00/cs597b/papers/curtis97.pdf)
- Bousseau 2006, [Interactive watercolor rendering with temporal coherence and abstraction](https://hal-univ-tlse3.archives-ouvertes.fr/IMAG/inria-00510223)
- Wang 2014, [Towards Photo Watercolorization with Artistic Verisimilitude](https://nepluno.github.io/watercolor/watercolor_pp.pdf)

## Presets (`--style`)

| Preset | Look |
|---|---|
| `classic` (default) | balanced washes, soft and crisp edges |
| `loose` | very wet: bigger shapes, more bleeding |
| `detailed` | keeps more of the photo |
| `ink` | pen lines with washes underneath |

## Options

| Flag | Meaning |
|---|---|
| `--bleed` 0-1.5 | wet-in-wet softness |
| `--edge-dark` 0-2 | dark pigment rims |
| `--granulation` 0-1.5 | grain of the pigment |
| `--vivid` 0-2.5 | colour strength (1 = as in the photo) |
| `--keep-detail` 0-1 | how much fine detail survives |
| `--border` 0-1 | unpainted paper border, 0 = paint to the edge |
| `--mono` | one grey pigment |
| `--max-size` | longest side in px (default 1200) |
| `--seed` | different water flow and border |

```bash
giffy watercolor photo.heic -o watercolor.png
giffy watercolor photo.heic --style ink -o ink.png
giffy watercolor photo.heic --style loose --border 0 --seed 7 -o loose.png
python scripts/test_style.py watercolor --presets
```

## Notes

- Image output only. Requires OpenCV.
- The water pattern scales with the picture, so the web preview matches the
  full-size download.
- Small faces in a wide shot lose their features, as they would under a real
  brush. Crop closer, or use `detailed` or `ink`.
- Very dark photos are brightened, but detail that isn't in the photo can't be
  painted.
- Video works frame by frame. The paper stays still, but washes can flicker.
