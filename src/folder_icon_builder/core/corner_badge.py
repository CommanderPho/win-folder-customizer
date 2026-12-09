"""BadgeKit-style corner badges (shapes, scale, inset, stroke, shadow, text).

Ported from phohale/icon-badge-customizer (BadgeKit) canvas drawing logic to Pillow.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace
from typing import Any, Literal

from PIL import Image, ImageDraw, ImageFont

BadgeShape = Literal["circle", "rounded-rect", "pill", "ribbon", "banner", "notch"]
BadgeCorner = Literal["top-left", "top-right", "bottom-left", "bottom-right"]


@dataclass(slots=True)
class CornerBadgeConfig:
    text: str = "NEW"
    shape: BadgeShape = "circle"
    corner: BadgeCorner = "top-right"
    fill: str = "#0D9488"
    text_color: str = "#FFFFFF"
    stroke: str = "#0F766E"
    stroke_width: float = 2.0
    scale: float = 0.36  # fraction of icon edge
    inset: float = 0.02  # fraction of icon edge from corner
    font_weight: int = 800
    shadow: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CornerBadgeConfig:
        known = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


DEFAULT_CORNER_BADGE = CornerBadgeConfig()

STARTER_PRESETS: tuple[tuple[str, CornerBadgeConfig], ...] = (
    ("New", CornerBadgeConfig(text="NEW", shape="circle", fill="#0D9488", stroke="#0F766E")),
    (
        "Beta",
        CornerBadgeConfig(
            text="β",
            shape="rounded-rect",
            fill="#0EA5E9",
            stroke="#0369A1",
            scale=0.32,
        ),
    ),
    (
        "Sale",
        CornerBadgeConfig(text="SALE", shape="ribbon", fill="#E11D48", stroke="#9F1239", scale=0.42),
    ),
    (
        "Dev",
        CornerBadgeConfig(
            text="DEV",
            shape="banner",
            fill="#1E293B",
            stroke="#0F172A",
            corner="bottom-left",
            scale=0.4,
        ),
    ),
)


def _corner_origin(
    corner: BadgeCorner,
    size: int,
    badge: float,
    inset: float,
) -> tuple[float, float, bool, bool]:
    pad = size * inset
    if corner == "top-left":
        return pad, pad, False, False
    if corner == "top-right":
        return size - badge - pad, pad, True, False
    if corner == "bottom-left":
        return pad, size - badge - pad, False, True
    return size - badge - pad, size - badge - pad, True, True


def _load_font(size: int, weight: int = 800) -> ImageFont.ImageFont:
    candidates = [
        "segoeuib.ttf" if weight >= 600 else "segoeui.ttf",
        "DejaVuSans-Bold.ttf" if weight >= 600 else "DejaVuSans.ttf",
        "arialbd.ttf" if weight >= 600 else "arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for name in candidates:
        try:
            return ImageFont.truetype(name, size=max(8, size))
        except OSError:
            continue
    return ImageFont.load_default()


def _fit_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    max_w: float,
    max_h: float,
    weight: int,
) -> ImageFont.ImageFont:
    size = int(min(max_h * 0.72, max_w * 0.55))
    for _ in range(24):
        font = _load_font(size, weight)
        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        if tw <= max_w and th <= max_h:
            return font
        size = max(8, int(size * 0.9))
    return _load_font(8, weight)


def _rounded_rect(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float, float, float],
    radius: float,
    fill: str,
    outline: str | None,
    width: float,
) -> None:
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=int(max(0, width)))


def draw_corner_badge(base: Image.Image, config: CornerBadgeConfig) -> Image.Image:
    """Overlay a BadgeKit-style corner badge onto an RGBA image (mutates a copy)."""
    img = base.convert("RGBA").copy()
    size = img.width
    assert img.height == size, "corner badges expect a square canvas"

    text = (config.text or "·").strip() or "·"
    badge = size * config.scale
    x, y, flip_x, flip_y = _corner_origin(config.corner, size, badge, config.inset)
    stroke_w = config.stroke_width * (size / 1024)

    # Soft shadow layer
    if config.shadow:
        shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(shadow)
        _paint_shape(
            sdraw,
            config.shape,
            x + size * 0.01,
            y + size * 0.015,
            badge,
            flip_x,
            flip_y,
            fill="#000000",
            stroke=None,
            stroke_w=0,
        )
        shadow = shadow.filter(__import__("PIL.ImageFilter", fromlist=["GaussianBlur"]).GaussianBlur(radius=max(1, size * 0.02)))
        # Reduce shadow alpha
        r, g, b, a = shadow.split()
        a = a.point(lambda p: int(p * 0.35))
        shadow = Image.merge("RGBA", (r, g, b, a))
        img = Image.alpha_composite(img, shadow)

    draw = ImageDraw.Draw(img)
    _paint_shape(
        draw,
        config.shape,
        x,
        y,
        badge,
        flip_x,
        flip_y,
        fill=config.fill,
        stroke=config.stroke if stroke_w > 0 else None,
        stroke_w=stroke_w,
    )
    _paint_text(draw, config, text, x, y, badge, flip_x, flip_y)
    return img


def _paint_shape(
    draw: ImageDraw.ImageDraw,
    shape: BadgeShape,
    x: float,
    y: float,
    badge: float,
    flip_x: bool,
    flip_y: bool,
    *,
    fill: str,
    stroke: str | None,
    stroke_w: float,
) -> None:
    outline = stroke
    width = stroke_w
    if shape == "circle":
        draw.ellipse((x, y, x + badge, y + badge), fill=fill, outline=outline, width=int(max(0, width)))
        return
    if shape == "rounded-rect":
        _rounded_rect(draw, (x, y, x + badge, y + badge), badge * 0.22, fill, outline, width)
        return
    if shape == "pill":
        h = badge * 0.55
        py = y + (badge - h) / 2
        _rounded_rect(draw, (x, py, x + badge, py + h), h / 2, fill, outline, width)
        return
    if shape == "ribbon":
        s = badge * 1.05
        if not flip_x and not flip_y:
            pts = [(x, y), (x + s, y), (x, y + s)]
        elif flip_x and not flip_y:
            pts = [(x + badge, y), (x + badge - s, y), (x + badge, y + s)]
        elif not flip_x and flip_y:
            pts = [(x, y + badge), (x + s, y + badge), (x, y + badge - s)]
        else:
            pts = [(x + badge, y + badge), (x + badge - s, y + badge), (x + badge, y + badge - s)]
        draw.polygon(pts, fill=fill, outline=outline)
        return
    if shape == "banner":
        h = badge * 0.42
        overhang = badge * 0.12
        if not flip_y:
            top = y + badge * 0.12
            if not flip_x:
                pts = [
                    (x - overhang, top),
                    (x + badge, top),
                    (x + badge - overhang * 0.6, top + h / 2),
                    (x + badge, top + h),
                    (x - overhang, top + h),
                ]
            else:
                pts = [
                    (x + badge + overhang, top),
                    (x, top),
                    (x + overhang * 0.6, top + h / 2),
                    (x, top + h),
                    (x + badge + overhang, top + h),
                ]
        else:
            bottom = y + badge - badge * 0.12
            if not flip_x:
                pts = [
                    (x - overhang, bottom),
                    (x + badge, bottom),
                    (x + badge - overhang * 0.6, bottom - h / 2),
                    (x + badge, bottom - h),
                    (x - overhang, bottom - h),
                ]
            else:
                pts = [
                    (x + badge + overhang, bottom),
                    (x, bottom),
                    (x + overhang * 0.6, bottom - h / 2),
                    (x, bottom - h),
                    (x + badge + overhang, bottom - h),
                ]
        draw.polygon(pts, fill=fill, outline=outline)
        return
    # notch
    cut = badge * 0.22
    pts = [
        (x + cut, y),
        (x + badge - cut, y),
        (x + badge, y + cut),
        (x + badge, y + badge - cut),
        (x + badge - cut, y + badge),
        (x + cut, y + badge),
        (x, y + badge - cut),
        (x, y + cut),
    ]
    draw.polygon(pts, fill=fill, outline=outline)


def _paint_text(
    draw: ImageDraw.ImageDraw,
    config: CornerBadgeConfig,
    text: str,
    x: float,
    y: float,
    badge: float,
    flip_x: bool,
    flip_y: bool,
) -> None:
    if config.shape == "ribbon":
        s = badge * 1.05
        font = _fit_font(draw, text, s * 0.45, s * 0.28, config.font_weight)
        cx = x + badge - s * 0.32 if flip_x else x + s * 0.32
        cy = y + badge - s * 0.32 if flip_y else y + s * 0.32
        # Approximate diagonal placement without rotate (Pillow text rotate is heavy)
        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((cx - tw / 2, cy - th / 2), text, fill=config.text_color, font=font)
        return

    if config.shape == "pill":
        h = badge * 0.55
        py = y + (badge - h) / 2
        font = _fit_font(draw, text, badge * 0.82, h * 0.7, config.font_weight)
        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((x + badge / 2 - tw / 2, py + h / 2 - th / 2), text, fill=config.text_color, font=font)
        return

    if config.shape == "banner":
        h = badge * 0.42
        mid_y = (
            y + badge * 0.12 + h / 2
            if not flip_y
            else y + badge - badge * 0.12 - h / 2
        )
        font = _fit_font(draw, text, badge * 0.85, h * 0.7, config.font_weight)
        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((x + badge / 2 - tw / 2, mid_y - th / 2), text, fill=config.text_color, font=font)
        return

    # circle / rounded-rect / notch
    max_w = badge * (0.78 if config.shape == "rounded-rect" else 0.72)
    max_h = badge * (0.5 if config.shape != "notch" else 0.48)
    font = _fit_font(draw, text, max_w, max_h, config.font_weight)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((x + badge / 2 - tw / 2, y + badge / 2 - th / 2), text, fill=config.text_color, font=font)


def with_text(config: CornerBadgeConfig, text: str) -> CornerBadgeConfig:
    return replace(config, text=text)


# Silence unused import warning for math (kept for future ribbon rotation helpers)
_ = math
