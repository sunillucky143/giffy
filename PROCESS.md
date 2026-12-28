# giffy — Per-Art-Form Development Process

The repeatable workflow for adding a new art form. Follow every step in order.

## 0. Deep understanding of the art form  *(research first, before any code)*
Before writing a single line, build real knowledge of the art form:
- **What it is** — its history, defining visual characteristics, and what makes
  a *good* example of it (e.g. for oil: visible directional brushstrokes, impasto
  texture, edge softening, limited blending).
- **How it's produced** — the real-world technique, and the known
  **algorithms** that reproduce it digitally (with trade-offs). Research these,
  including from the web, not just memory.
- **What separates great from mediocre** output, so we know what to aim for.
- **Look at real examples**: collect 10-15 real works in this art form from a
  public-domain museum collection. After building, put our output beside them and
  fix what looks different before calling it done.
- Write a short **"understanding" note** (a few paragraphs) capturing this — it
  drives the parameter and algorithm choices. Keep it in the style's README or a
  scratch note.

## 1. Define edge cases
List the inputs that stress this art form specifically (they differ per form):
bright/dark, high/low contrast, busy vs. simple, thin structures, flat regions,
tiny/huge/odd aspect ratios, grayscale, transparency, colour extremes, etc.

## 2. Collect test images  *(only for the art form being worked on)*
- Synthetic edge cases: `python scripts/collect_test_images.py <artform>`
- Real photos (run on an open network): `python scripts/fetch_web_images.py <artform> --count N`
- Both save into `test/<artform>/` (gitignored). Do NOT gather for other forms.

## 3. Build the module
`giffy/styles/<artform>/` with `style.py` (a `@register`ed class exposing
`name`, `help`, `add_args`, `render`), `__init__.py`, `requirements.txt`,
`README.md` (include the understanding note). Reuse `giffy/core` (IO, enhance,
output). Add **auto-tuned defaults** keyed to the input so uploads "just work."

## 4. Test hard
Same command for every art form:

```bash
python scripts/test_style.py <artform>              # test/ -> test/output/<artform>/
python scripts/test_style.py <artform> --presets    # every --style preset
python scripts/test_style.py <artform> -- <options> # try the art form's options
```

It reads every image in `test/` (subfolders included). Review
`test/output/<artform>/_contact_sheet.png`. Confirm: no crashes on any edge case, good results on
real photos, and every option combination runs. Fix issues and re-test.

## 5. Document & update catalog
Mark the form ✅ in `ART_FORMS.md`; note any limitations honestly.

## 6. Raise a PR
```bash
git checkout -b feat/<artform>
git add . && git commit -m "Add <artform> style"
git push -u origin feat/<artform>
gh pr create --fill --web
```

---
*Added step 0 (deep understanding first) at Sunil's request, 2026-12-24.*
