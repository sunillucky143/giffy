# lowpoly style

**Low-poly / triangulation** art. Points are scattered across the image — denser
along edges so triangles snap to features — then a Delaunay triangulation is
built and each triangle is filled with the average colour under it, giving a
faceted, geometric look. Colour by default; `--mono` for grayscale facets.

## Options

| Flag | Meaning |
|------|---------|
| `--points N` | number of points — more = finer facets (default: **auto** from image size + busyness) |
| `--edge-weight F` | fraction of points placed on edges, 0..1 (default 0.7) |
| `--stroke` | draw triangle outlines (stained-glass look) |
| `--mono` | grayscale facets instead of colour |
| `--max-size N` | longest side of the output image (px) |
| `--seed N` | random seed — keep fixed for stable video |
| `--detail-blur F` | pre-blur to simplify facets (0 = off) |

## Examples

```bash
giffy lowpoly photo.heic -o poly.png                      # colour facets
giffy lowpoly photo.heic --points 3000 -o fine.png        # finer
giffy lowpoly photo.heic --stroke --points 900 -o glass.png
giffy lowpoly photo.heic --mono -o poly_bw.png
giffy lowpoly clip.mp4 -o poly.gif --points 900 --seed 1  # fixed seed = stable
```

## Output

Produces an **image** (no text form); with no `-o` a preview PNG is auto-saved.

## Notes

- Requires **OpenCV** (Delaunay via `cv2.Subdiv2D`, edge detection).
- **Point count is automatic** by default — it scales with image size and
  edge-density, so a busy, detailed scene (e.g. a canyon) gets many more points
  than a simple portrait and doesn't come out "melted." Override with `--points`
  for finer/coarser results.
- More points → more detail but slower; for video use fewer points + a fixed
  `--seed` so the mesh doesn't jitter between frames.
- `--edge-weight` near 1.0 hugs features tightly; lower values look more even.
