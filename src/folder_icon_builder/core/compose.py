"""Compose colored folder icons with glyph overlays and BadgeKit corner badges."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from folder_icon_builder.core.badges import BadgePosition, render_badge
from folder_icon_builder.core.colors import DEFAULT_COLOR, FolderColor, get_color
from folder_icon_builder.core.corner_badge import CornerBadgeConfig, draw_corner_badge


@dataclass(slots=True)
class OverlaySpec:
    """Glyph / image overlay placed on the folder body (folderart-style)."""

    badge_id: str | None = None
    image_path: str | None = None
    position: str = BadgePosition.FRONT.value
    scale: float = 0.42
    tint: str | None = None
    offset_x: float = 0.0  # fraction of canvas (-0.25..0.25)
    offset_y: float = 0.0
    opacity: float = 1.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OverlaySpec:
        known = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass(slots=True)
class IconRecipe:
    color_id: str = DEFAULT_COLOR.id
    overlay: OverlaySpec | None = None
    corner_badge: CornerBadgeConfig | None = None
    size: int = 256
    label: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "color_id": self.color_id,
            "overlay": self.overlay.to_dict() if self.overlay else None,
            "corner_badge": self.corner_badge.to_dict() if self.corner_badge else None,
            "size": self.size,
            "label": self.label,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IconRecipe:
        overlay = data.get("overlay")
        corner = data.get("corner_badge")
        return cls(
            color_id=data.get("color_id", DEFAULT_COLOR.id),
            overlay=OverlaySpec.from_dict(overlay) if overlay else None,
            corner_badge=CornerBadgeConfig.from_dict(corner) if corner else None,
            size=int(data.get("size", 256)),
            label=str(data.get("label", "")),
        )

    def fingerprint(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    v = value.lstrip("#")
    if len(v) == 8:
        v = v[:6]
    return int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)


def draw_folder_base(color: FolderColor, size: int = 256) -> Image.Image:
    """Draw a Windows-style tabbed folder silhouette."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Geometry in 0..1 space (inspired by Windows 11 folder proportions)
    tab_left, tab_top = 0.10, 0.18
    tab_w, tab_h = 0.34, 0.12
    body_left, body_top = 0.08, 0.26
    body_right, body_bottom = 0.92, 0.86
    radius = size * 0.04

    fill = _hex_to_rgb(color.fill)
    shade = _hex_to_rgb(color.shade)
    tab = _hex_to_rgb(color.tab)
    outline = _hex_to_rgb(color.outline)

    # Tab
    draw.rounded_rectangle(
        (
            tab_left * size,
            tab_top * size,
            (tab_left + tab_w) * size,
            (tab_top + tab_h + 0.04) * size,
        ),
        radius=radius,
        fill=tab + (255,),
    )

    # Body shadow edge
    draw.rounded_rectangle(
        (
            body_left * size,
            body_top * size,
            body_right * size,
            body_bottom * size,
        ),
        radius=radius * 1.2,
        fill=shade + (255,),
    )

    # Body face (slightly inset bottom for depth)
    draw.rounded_rectangle(
        (
            body_left * size,
            body_top * size,
            body_right * size,
            (body_bottom - 0.04) * size,
        ),
        radius=radius,
        fill=fill + (255,),
        outline=outline + (180,),
        width=max(1, size // 64),
    )

    # Subtle highlight on top edge of body
    hi = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    hi_draw = ImageDraw.Draw(hi)
    hi_draw.rectangle(
        (
            (body_left + 0.03) * size,
            (body_top + 0.02) * size,
            (body_right - 0.03) * size,
            (body_top + 0.08) * size,
        ),
        fill=(255, 255, 255, 55),
    )
    img = Image.alpha_composite(img, hi)
    return img


def _overlay_anchor(position: str, size: int, ow: int, oh: int) -> tuple[int, int]:
    # Folder body content area (approx)
    body_cx = int(size * 0.50)
    body_cy = int(size * 0.58)
    margin = int(size * 0.06)
    pos = position.lower().replace("_", "-")
    if pos in {"front", "center"}:
        return body_cx - ow // 2, body_cy - oh // 2
    if pos == "bottom-right":
        return size - margin - ow, size - margin - oh
    if pos == "bottom-left":
        return margin, size - margin - oh
    if pos == "top-right":
        return size - margin - ow, margin
    if pos == "top-left":
        return margin, margin
    return body_cx - ow // 2, body_cy - oh // 2


def _tint_image(img: Image.Image, tint: str) -> Image.Image:
    r, g, b = _hex_to_rgb(tint)
    src = img.convert("RGBA")
    pixels = src.load()
    assert pixels is not None
    for y in range(src.height):
        for x in range(src.width):
            pr, pg, pb, pa = pixels[x, y]
            if pa < 16:
                continue
            # Keep luminance of source, replace chroma
            lum = (pr + pg + pb) / (3 * 255)
            pixels[x, y] = (
                int(r * lum + r * (1 - lum) * 0.15),
                int(g * lum + g * (1 - lum) * 0.15),
                int(b * lum + b * (1 - lum) * 0.15),
                pa if pa > 100 else pa,
            )
    return src


def _load_overlay_image(spec: OverlaySpec, canvas_size: int) -> Image.Image | None:
    target = max(16, int(canvas_size * spec.scale))
    if spec.badge_id:
        img = render_badge(spec.badge_id, size=target, color=spec.tint)
    elif spec.image_path:
        path = Path(spec.image_path)
        if not path.is_file():
            return None
        img = Image.open(path).convert("RGBA")
        img.thumbnail((target, target), Image.Resampling.LANCZOS)
        # fit into square
        square = Image.new("RGBA", (target, target), (0, 0, 0, 0))
        ox = (target - img.width) // 2
        oy = (target - img.height) // 2
        square.paste(img, (ox, oy), img)
        img = square
        if spec.tint:
            img = _tint_image(img, spec.tint)
    else:
        return None

    if spec.opacity < 1.0:
        r, g, b, a = img.split()
        a = a.point(lambda p: int(p * max(0.0, min(1.0, spec.opacity))))
        img = Image.merge("RGBA", (r, g, b, a))
    return img


def apply_overlay(base: Image.Image, spec: OverlaySpec) -> Image.Image:
    overlay = _load_overlay_image(spec, base.width)
    if overlay is None:
        return base
    img = base.convert("RGBA").copy()
    x, y = _overlay_anchor(spec.position, img.width, overlay.width, overlay.height)
    x += int(spec.offset_x * img.width)
    y += int(spec.offset_y * img.height)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    layer.paste(overlay, (x, y), overlay)
    return Image.alpha_composite(img, layer)


def compose_folder_icon(recipe: IconRecipe) -> Image.Image:
    """Build a full folder icon from a recipe."""
    try:
        color = get_color(recipe.color_id)
    except KeyError:
        color = DEFAULT_COLOR
    img = draw_folder_base(color, size=recipe.size)
    if recipe.overlay is not None:
        img = apply_overlay(img, recipe.overlay)
    if recipe.corner_badge is not None:
        img = draw_corner_badge(img, recipe.corner_badge)
    return img


def compose_preset(
    *,
    color_id: str = DEFAULT_COLOR.id,
    badge_id: str | None = None,
    corner: CornerBadgeConfig | None = None,
    size: int = 256,
) -> Image.Image:
    overlay = OverlaySpec(badge_id=badge_id) if badge_id else None
    return compose_folder_icon(
        IconRecipe(color_id=color_id, overlay=overlay, corner_badge=corner, size=size)
    )
