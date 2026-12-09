"""Resolve local folder paths from drag-and-drop URL / path values."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def local_folder_paths(urls: list[Any]) -> list[Path]:
    """Return existing local directories from QUrl objects or path-like values."""
    paths: list[Path] = []
    for url in urls:
        if hasattr(url, "isLocalFile"):
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
        else:
            path = Path(str(url))
        if path.is_dir():
            paths.append(path)
    return paths
