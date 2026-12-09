"""Multi-size Windows .ico export (aligned with PhoFilesystemIconHelper / BadgeKit sizes)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PIL import Image

# BadgeKit ICO_SIZES + helper extras; Windows ICO max practical side is 256.
DEFAULT_ICO_SIZES: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256)


def _square_rgba(img: Image.Image, side: int) -> Image.Image:
    src = img.convert("RGBA")
    if src.width == side and src.height == side:
        return src
    return src.resize((side, side), Image.Resampling.LANCZOS)


def save_ico(
    image: Image.Image,
    path: Path | str,
    sizes: Sequence[int] = DEFAULT_ICO_SIZES,
) -> Path:
    """Write a multi-resolution .ico from a square RGBA source."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    requested = sorted({int(s) for s in sizes if 0 < int(s) <= 256})
    if not requested:
        requested = list(DEFAULT_ICO_SIZES)

    frames = [_square_rgba(image, side) for side in requested]
    # Pillow wants the largest as the primary image.
    primary = frames[-1]
    append = frames[:-1]
    primary.save(
        out,
        format="ICO",
        sizes=[(s, s) for s in requested],
        append_images=append,
    )
    return out


def png_to_ico(
    png_path: Path | str,
    ico_path: Path | str | None = None,
    sizes: Sequence[int] = DEFAULT_ICO_SIZES,
) -> Path:
    src = Path(png_path)
    dest = Path(ico_path) if ico_path else src.with_suffix(".ico")
    with Image.open(src) as im:
        return save_ico(im, dest, sizes=sizes)
