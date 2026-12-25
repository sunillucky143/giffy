"""Style registry — styles register themselves so the CLI can discover them.

Each art style lives in its own package under ``giffy/styles/<name>/`` and calls
``@register`` on its style class. Dropping a new folder in there (that gets
imported) is all it takes to add an art; no core code needs editing.
"""

from __future__ import annotations

import importlib
import pkgutil
from typing import Dict, Type

_REGISTRY: "Dict[str, Type]" = {}


def register(cls):
    """Class decorator: add a style to the registry under its ``name``."""
    name = getattr(cls, "name", None)
    if not name:
        raise ValueError(f"Style {cls!r} must define a class attribute 'name'")
    if name in _REGISTRY:
        raise ValueError(f"Duplicate style name: {name!r}")
    _REGISTRY[name] = cls
    return cls


def discover():
    """Import every subpackage of giffy.styles so each one registers itself."""
    import giffy.styles as styles_pkg
    for mod in pkgutil.iter_modules(styles_pkg.__path__):
        importlib.import_module(f"giffy.styles.{mod.name}.style")


def available() -> Dict[str, Type]:
    """Return {name: style_class} for all registered styles (discovering first)."""
    if not _REGISTRY:
        discover()
    return dict(_REGISTRY)


def get(name: str):
    """Return the style class for ``name`` or raise KeyError with a helpful list."""
    styles = available()
    if name not in styles:
        raise KeyError(
            f"Unknown style {name!r}. Available: {', '.join(sorted(styles))}")
    return styles[name]
