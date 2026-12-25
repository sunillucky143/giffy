"""Shared data types passed between styles and the output layer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

try:
    from PIL import Image
except ImportError:                       # pragma: no cover
    Image = None  # type: ignore


@dataclass
class Rendering:
    """The result of rendering one frame in some art style.

    A style fills in whatever it can produce; the output layer decides which
    parts to use for a given target format.

    - text:  plain-text version (e.g. Braille/ASCII characters), monochrome.
    - ansi:  terminal string with ANSI colour escapes (falls back to `text`).
    - image: a PIL image (mono or colour) for PNG / GIF / video output.
    """

    text: Optional[str] = None
    ansi: Optional[str] = None
    image: "Optional[Image.Image]" = None

    @property
    def terminal(self) -> str:
        """Best string for terminal display."""
        return self.ansi or self.text or ""
