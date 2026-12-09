"""Shared on-disk cache for composed folder .ico files."""

from __future__ import annotations

from pathlib import Path

from folder_icon_builder.core.compose import IconRecipe, compose_folder_icon
from folder_icon_builder.core.ico import save_ico
from folder_icon_builder.paths import composed_icon_dir


def ensure_composed_ico(recipe: IconRecipe) -> Path:
    """Return ``composed/{fingerprint}.ico``, writing it if missing."""
    out = composed_icon_dir() / f"{recipe.fingerprint()}.ico"
    if not out.is_file():
        save_ico(compose_folder_icon(recipe), out)
    return out
