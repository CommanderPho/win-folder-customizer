"""First-run seeding of builtin overlay PNGs into the user packs library."""

from __future__ import annotations

from pathlib import Path

from folder_icon_builder.core.badges import BUILTIN_BADGES, render_badge
from folder_icon_builder.core.packs import _write_manifest, packs_root


def ensure_builtin_pack(force: bool = False) -> Path:
    dest = packs_root() / "Builtin"
    marker = dest / "pack.json"
    if marker.is_file() and not force:
        return dest
    dest.mkdir(parents=True, exist_ok=True)
    for badge in BUILTIN_BADGES:
        category = dest / badge.category
        category.mkdir(exist_ok=True)
        render_badge(badge.id, size=128).save(category / f"{badge.id}.png")
    _write_manifest(dest, "Builtin")
    return dest
