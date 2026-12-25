# pixelsort style

**Pixel sorting / glitch art.** Within each row (or column), contiguous runs of
pixels are re-ordered by a key (brightness, hue, …). Which pixels form a run is
decided by an *interval* function — a brightness threshold band by default —
giving the signature melting / streaking glitch look. Colour by default;
`--mono` for grayscale.

## Options

| Flag | Meaning |
|------|---------|
| `--direction` | `horizontal` (default), `vertical`, or `both` |
| `--key` | sort key: `brightness` (default), `value`, `hue`, `saturation`, `red`, `green`, `blue` |
| `--order` | `asc` (default) or `desc` |
| `--interval` | how runs are chosen: `threshold` (default), `edges`, `random`, `full` |
| `--low` / `--high` | brightness band 0..1 for `threshold` (default: wide band 0.10–0.90) |
| `--invert-mask` | sort the pixels *outside* the band instead |
| `--rand-max` | max run length for `--interval random` (px) |
| `--mono` | grayscale output |
| `--max-size` | longest side of the output (px) |
| `--seed` | seed for `--interval random` |

## Intervals explained

- **threshold** — sort runs whose brightness is inside `[low, high]`. The wide
  default sorts everything except near-black/near-white, so it stays visible
  even on images dominated by one tone (plain backgrounds).
- **edges** — runs are broken at detected edges (keeps structure, sorts within
  smooth regions).
- **random** — split each line into random-length segments and sort each.
- **full** — sort the entire line as one run (maximum smear).

## Examples

```bash
giffy pixelsort photo.heic --color -o glitch.png
giffy pixelsort photo.heic --color --direction vertical -o drips.png
giffy pixelsort photo.heic --color --key hue --order desc -o hue.png
giffy pixelsort photo.heic --color --interval edges -o edges.png
giffy pixelsort clip.mp4 --color -o glitch.gif --seed 1
```

## Output

Produces an **image** (no text form); with no `-o` a preview PNG is auto-saved.

## Notes

- Sorting an already-monotonic line (a pure gradient) is a no-op by definition —
  those appear unchanged; that's expected, not a bug.
- OpenCV enables HSV keys and the `edges` interval (there are fallbacks without
  it). HEIC via pillow-heif.
- For video, use a fixed `--seed` with `--interval random` so segments don't
  jitter frame to frame.
