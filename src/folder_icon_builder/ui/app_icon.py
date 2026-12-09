"""Packaged app icon paths and Qt / shell helpers."""

from __future__ import annotations

import shutil
from pathlib import Path

from folder_icon_builder.paths import data_dir, package_resource


def app_icon_png_path() -> Path:
    return package_resource("app_icon.png")


def app_icon_ico_path() -> Path:
    return package_resource("app_icon.ico")


def ensure_shell_icon_file() -> Path:
    """Copy the packaged ICO into the user data dir for stable Explorer Icon= paths."""
    dest = data_dir() / "app_icon.ico"
    src = app_icon_ico_path()
    if not src.is_file():
        # Fall back to PNG → caller may still use Qt from PNG
        png = app_icon_png_path()
        if png.is_file() and not dest.is_file():
            from PIL import Image

            from folder_icon_builder.core.ico import save_ico

            with Image.open(png) as im:
                save_ico(im, dest)
        return dest
    if (not dest.is_file()) or dest.stat().st_mtime < src.stat().st_mtime or dest.stat().st_size != src.stat().st_size:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
    return dest


def qicon():
    """Return a QIcon from the packaged ICO (PNG fallback)."""
    from PySide6.QtGui import QIcon

    ico = app_icon_ico_path()
    if ico.is_file():
        return QIcon(str(ico))
    png = app_icon_png_path()
    if png.is_file():
        return QIcon(str(png))
    return QIcon()
