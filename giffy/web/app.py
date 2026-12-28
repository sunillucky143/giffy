"""giffy web app — upload an image, pick an art form, tweak settings with a
live preview, and download the result.

A small FastAPI backend that reuses the giffy styles. The controls for each art
form are generated automatically by introspecting that style's own options, so
new styles get a UI for free.

Run:
    pip install -e ".[web,full]"
    giffy-web            # then open http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import io
import uuid
from collections import OrderedDict
from types import SimpleNamespace

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from PIL import Image

from giffy.core import registry, io_image

app = FastAPI(title="giffy")

_STATIC = Path(__file__).parent / "static"

# In-memory store of uploaded images: id -> {"full": PIL, "preview": PIL}.
# Only the most recently used ones are kept, so a long session can't fill memory.
_STORE: "OrderedDict[str, dict]" = OrderedDict()
_STORE_MAX = 8
_PREVIEW_MAX = 900          # longest side used for live previews (speed)

# Slider ranges (min, max, step) by argument name; others fall back to heuristics.
_RANGES = {
    "width": (20, 240, 2), "points": (200, 12000, 100), "cell": (2, 20, 1),
    "angle": (0, 90, 1), "max_size": (200, 2000, 50), "dot": (1, 10, 1),
    "dot_scale": (0.3, 3, 0.1), "contrast": (0.2, 3, 0.1), "gamma": (0.3, 2.5, 0.05),
    "local": (0, 4, 0.1), "exposure": (0, 8, 0.5), "edge": (0, 2, 0.1),
    "threshold": (0, 255, 1), "low": (0, 1, 0.02), "high": (0, 1, 0.02),
    "rand_max": (4, 200, 2), "detail": (0.3, 3, 0.1), "seed": (0, 100, 1),
    "edge_weight": (0, 1, 0.05), "ss": (1, 4, 1), "detail_blur": (0, 10, 0.5),
    "bleed": (0, 1.5, 0.05), "edge_dark": (0, 2, 0.05), "granulation": (0, 1.5, 0.05),
    "vivid": (0, 2.5, 0.05), "keep_detail": (0, 1, 0.05), "border": (0, 1, 0.05),
    "line": (0, 2, 0.05), "shade": (0, 1.5, 0.05), "stroke": (0.5, 4, 0.1),
    "smudge": (0, 1, 0.05),
}
_AUTO_VALUE = {   # a sane starting value for params whose default is None (auto)
    "width": 120, "gamma": 1.0, "low": 0.1, "high": 0.9, "exposure": 3.0,
    "points": 2000, "dot": 3, "threshold": 128,
    "bleed": 0.55, "edge_dark": 1.2, "granulation": 0.5, "vivid": 1.15,
    "keep_detail": 0.45, "line": 1.0, "shade": 1.0, "stroke": 1.0, "smudge": 0.5,
}


def _schema_for(cls):
    """Introspect a style's argparse options into a UI schema."""
    p = argparse.ArgumentParser()
    cls.add_args(p)
    seen = {}
    params = []
    for a in p._actions:
        if a.dest in ("help",) or not a.option_strings:
            continue
        if a.dest in seen:            # e.g. --no-invert pairs with --invert
            continue
        seen[a.dest] = True
        label = a.dest.replace("_", " ")
        entry = {"name": a.dest, "label": label, "help": a.help or ""}
        import argparse as _ap
        if isinstance(a, (_ap._StoreTrueAction, _ap._StoreFalseAction)):
            entry["type"] = "bool"
            entry["default"] = bool(a.default) if a.default is not None else False
        elif a.choices:
            entry["type"] = "choice"
            entry["choices"] = list(a.choices)
            entry["default"] = a.default
        elif a.type in (int, float):
            entry["type"] = "int" if a.type is int else "float"
            rng = _RANGES.get(a.dest)
            if rng:
                entry["min"], entry["max"], entry["step"] = rng
            else:
                d = a.default if isinstance(a.default, (int, float)) else 1
                entry["min"], entry["max"] = 0, max(10, d * 3)
                entry["step"] = 1 if a.type is int else 0.1
            if a.default is None:
                entry["auto"] = True
                entry["default"] = _AUTO_VALUE.get(a.dest, entry.get("min", 0))
            else:
                entry["default"] = a.default
        else:
            entry["type"] = "str"
            entry["default"] = a.default or ""
        params.append(entry)
    return params


@app.get("/api/styles")
def styles():
    out = []
    for name, cls in sorted(registry.available().items()):
        out.append({"name": name, "help": getattr(cls, "help", ""),
                    "color_switch": getattr(cls, "color_switch", False),
                    "params": _schema_for(cls)})
    return out


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    data = await file.read()
    # Use PIL directly (HEIC opener is already registered by importing io_image);
    # avoids the CLI loader's SystemExit paths in a server context.
    from PIL import ImageOps
    try:
        img = Image.open(io.BytesIO(data))
        img = io_image.to_rgb(ImageOps.exif_transpose(img))
    except Exception:
        raise HTTPException(400, "Could not read that image.")
    iid = uuid.uuid4().hex[:12]
    preview = img.copy()
    preview.thumbnail((_PREVIEW_MAX, _PREVIEW_MAX), Image.LANCZOS)
    _STORE[iid] = {"full": img, "preview": preview}
    while len(_STORE) > _STORE_MAX:
        _STORE.popitem(last=False)
    return {"id": iid, "width": img.width, "height": img.height}


def _render(iid, style_name, params, full=False):
    if iid not in _STORE:
        raise HTTPException(404, "Upload expired — please re-upload.")
    if style_name not in registry.available():
        raise HTTPException(400, f"Unknown art form: {style_name!r}")
    _STORE.move_to_end(iid)
    cls = registry.get(style_name)
    src = _STORE[iid]["full"] if full else _STORE[iid]["preview"]

    # build an args namespace: style defaults, then common, then posted overrides
    p = argparse.ArgumentParser()
    cls.add_args(p)
    ns = p.parse_args([])
    base = vars(ns)
    base.setdefault("color", False)
    base.setdefault("crop", None)
    for k, v in (params or {}).items():
        if k in base or k in ("color", "crop"):
            base[k] = v
    args = SimpleNamespace(**base)

    # the core reports problems as SystemExit, for the command line; pass the
    # message on to the browser instead of a bare "Internal Server Error"
    if getattr(args, "crop", None):
        try:
            src = io_image.crop_percent(src, args.crop)
        except SystemExit as e:
            raise HTTPException(400, str(e))
    try:
        r = cls.render(src, args)
    except SystemExit as e:
        raise HTTPException(500, str(e))
    if r.image is None:
        # text style: render its text onto an image so the web always shows something
        from PIL import ImageDraw, ImageFont
        txt = r.text or ""
        lines = txt.split("\n")
        img = Image.new("RGB", (max(1, len(lines[0]) * 8), max(1, len(lines) * 14)),
                        (0, 0, 0))
        d = ImageDraw.Draw(img)
        d.text((2, 2), txt, fill=(235, 235, 235))
        return img
    return r.image


@app.post("/api/render")
async def render(payload: dict):
    img = _render(payload.get("id"), payload.get("style"),
                  payload.get("params", {}), full=bool(payload.get("full")))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return Response(buf.getvalue(), media_type="image/png")


@app.get("/", response_class=HTMLResponse)
def index():
    return (_STATIC / "index.html").read_text(encoding="utf-8")


app.mount("/static", StaticFiles(directory=str(_STATIC)), name="static")
