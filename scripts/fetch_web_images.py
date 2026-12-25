#!/usr/bin/env python3
"""Download real test images from the internet into test/<artform>/.

Run this from your own terminal (where the network is open). It fetches a
curated, edge-case-oriented set of real photos per art form.

SAFETY — this only ever touches plain image files, from trusted hosts:
  * Host allowlist: a URL is refused unless its host is in TRUSTED_HOSTS, and
    every redirect is checked too (a redirect to an untrusted host is blocked).
  * https only, Content-Type must be image/*, size capped.
  * Each file is decoded AND re-encoded through Pillow (pixels only) — proving
    it's a genuine image and stripping any appended/hidden payload.
  * Nothing is ever executed; files are only written out as clean PNGs.

Usage:
    python scripts/fetch_web_images.py pixelsort
    python scripts/fetch_web_images.py pixelsort --count 8
    python scripts/fetch_web_images.py pixelsort --out test

Lorem Picsum "seed" URLs are deterministic (same seed -> same photo), so runs
are reproducible. test/ is gitignored, so downloads stay local.
"""

from __future__ import annotations

import argparse
import io
import os
import urllib.request
from urllib.parse import urlparse

from PIL import Image

TRUSTED_HOSTS = {
    "picsum.photos",
    "fastly.picsum.photos",
    "i.picsum.photos",
    "upload.wikimedia.org",
    "commons.wikimedia.org",
}
MAX_BYTES = 25 * 1024 * 1024
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "BMP", "GIF", "TIFF"}


def _ps(seed, w, h, extra=""):
    return f"https://picsum.photos/seed/{seed}/{w}/{h}{extra}"


# Edge-case-oriented real images per art form. Add hosts only from TRUSTED_HOSTS.
CURATED = {
    "pixelsort": [
        ("portrait.png",     _ps("gfy-portrait", 800, 1000)),
        ("landscape.png",    _ps("gfy-land", 1200, 800)),
        ("square.png",       _ps("gfy-square", 1000, 1000)),
        ("panorama_wide.png", _ps("gfy-pano", 1600, 500)),
        ("tall.png",         _ps("gfy-tall", 500, 1600)),
        ("grayscale.png",    _ps("gfy-gray", 1000, 1000, "?grayscale")),
        ("blurred.png",      _ps("gfy-blur", 1000, 1000, "?blur=4")),
        ("colorful.png",     _ps("gfy-color", 1000, 1000)),
        ("texture.png",      _ps("gfy-texture", 1000, 1000)),
        ("small.png",        _ps("gfy-small", 240, 240)),
    ],
}

# generic fallback for any art form without a curated list
GENERIC = [
    ("portrait.png",  _ps("gfy-portrait", 800, 1000)),
    ("landscape.png", _ps("gfy-land", 1200, 800)),
    ("square.png",    _ps("gfy-square", 1000, 1000)),
    ("grayscale.png", _ps("gfy-gray", 1000, 1000, "?grayscale")),
    ("colorful.png",  _ps("gfy-color", 1000, 1000)),
    ("texture.png",   _ps("gfy-texture", 1000, 1000)),
]


class _TrustedRedirect(urllib.request.HTTPRedirectHandler):
    """Block redirects that leave the trusted-host allowlist."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host = urlparse(newurl).hostname or ""
        if host not in TRUSTED_HOSTS or not newurl.lower().startswith("https://"):
            print(f"  REFUSED redirect to untrusted host: {newurl}")
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_TrustedRedirect())


def safe_download(url, dest):
    host = urlparse(url).hostname or ""
    if host not in TRUSTED_HOSTS:
        print(f"  REFUSED (untrusted host {host!r}): {url}")
        return False
    if not url.lower().startswith("https://"):
        print(f"  REFUSED (not https): {url}")
        return False
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "giffy-tests/1.0"})
        with _OPENER.open(req, timeout=30) as resp:
            final_host = urlparse(resp.geturl()).hostname or ""
            if final_host not in TRUSTED_HOSTS:
                print(f"  REFUSED (final host {final_host!r}): {resp.geturl()}")
                return False
            ctype = resp.headers.get("Content-Type", "")
            if not ctype.lower().startswith("image/"):
                print(f"  REFUSED (not image/*: {ctype}): {url}")
                return False
            data = resp.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            print(f"  REFUSED (over {MAX_BYTES} bytes): {url}")
            return False
        img = Image.open(io.BytesIO(data))
        img.verify()
        img = Image.open(io.BytesIO(data))
        if (img.format or "").upper() not in ALLOWED_FORMATS:
            print(f"  REFUSED (format {img.format}): {url}")
            return False
        img.convert("RGB").save(dest, "PNG")
        print(f"  saved {os.path.basename(dest)}")
        return True
    except Exception as e:
        print(f"  FAILED ({e.__class__.__name__}: {e}): {url}")
        return False


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("artform")
    ap.add_argument("--out", default="test")
    ap.add_argument("--count", type=int, default=0,
                    help="extra random picsum photos to add for variety")
    args = ap.parse_args()

    folder = os.path.join(args.out, args.artform)
    os.makedirs(folder, exist_ok=True)
    print(f"Downloading web test images for '{args.artform}' into {folder}/")

    items = list(CURATED.get(args.artform, GENERIC))
    for i in range(args.count):
        items.append((f"extra_{i+1}.png", _ps(f"gfy-{args.artform}-{i}", 1000, 1000)))

    ok = 0
    for name, url in items:
        if safe_download(url, os.path.join(folder, name)):
            ok += 1
    print(f"Done. {ok}/{len(items)} images saved in {folder}/")
    if ok == 0:
        print("Nothing downloaded — if you're on a restricted network, allow "
              "picsum.photos / wikimedia.org, or run on an open connection.")


if __name__ == "__main__":
    main()
