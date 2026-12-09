"""Procedural overlay badges (free, generated — no third-party asset license needed)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from PIL import Image, ImageDraw


class BadgePosition(str, Enum):
    CENTER = "center"
    BOTTOM_RIGHT = "bottom-right"
    BOTTOM_LEFT = "bottom-left"
    TOP_RIGHT = "top-right"
    TOP_LEFT = "top-left"
    FRONT = "front"


@dataclass(frozen=True, slots=True)
class BadgeDef:
    id: str
    name: str
    category: str
    draw: Callable[[ImageDraw.ImageDraw, int, int, str], None]
    default_color: str = "#FFFFFF"


def _circle(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int, fill: str, outline: str | None = None) -> None:
    bbox = (cx - r, cy - r, cx + r, cy + r)
    draw.ellipse(bbox, fill=fill, outline=outline, width=max(1, r // 8) if outline else 0)


def draw_exclamation(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    r = size // 2 - 2
    _circle(draw, cx, cy, r, "#E53935", "#B71C1C")
    bar_w = max(2, size // 10)
    draw.rounded_rectangle(
        (cx - bar_w // 2, cy - r // 2, cx + bar_w // 2, cy + r // 6),
        radius=bar_w // 2,
        fill=color,
    )
    _circle(draw, cx, cy + r // 2, max(2, size // 14), color)


def draw_circle_filled(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    _circle(draw, cx, cy, size // 2 - 2, color, "#00000055")


def draw_circle_outline(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    r = size // 2 - 2
    width = max(2, size // 10)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=width)


def draw_circle_half(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    r = size // 2 - 2
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=max(2, size // 12))
    draw.pieslice((cx - r, cy - r, cx + r, cy + r), 90, 270, fill=color)


def draw_check(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    r = size // 2 - 2
    _circle(draw, cx, cy, r, "#43A047", "#1B5E20")
    w = max(2, size // 12)
    points = [
        (cx - r // 2, cy),
        (cx - r // 8, cy + r // 3),
        (cx + r // 2, cy - r // 3),
    ]
    draw.line(points, fill=color, width=w, joint="curve")


def draw_approved(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    r = size // 2 - 2
    _circle(draw, cx, cy, r, "#1E88E5", "#0D47A1")
    w = max(2, size // 12)
    points = [
        (cx - r // 2, cy),
        (cx - r // 8, cy + r // 3),
        (cx + r // 2, cy - r // 3),
    ]
    draw.line(points, fill=color, width=w, joint="curve")


def draw_clock(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    r = size // 2 - 2
    _circle(draw, cx, cy, r, "#FDD835", "#F9A825")
    w = max(2, size // 14)
    draw.line((cx, cy, cx, cy - r // 2), fill="#5D4037", width=w)
    draw.line((cx, cy, cx + r // 3, cy + r // 5), fill="#5D4037", width=w)
    _circle(draw, cx, cy, max(2, size // 20), "#5D4037")


def draw_reject(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    r = size // 2 - 2
    _circle(draw, cx, cy, r, "#E53935", "#B71C1C")
    w = max(2, size // 10)
    o = r // 2
    draw.line((cx - o, cy - o, cx + o, cy + o), fill=color, width=w)
    draw.line((cx + o, cy - o, cx - o, cy + o), fill=color, width=w)


def draw_lock(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2 + size // 16
    body_w, body_h = size // 2, size // 3
    shackle_r = size // 5
    draw.arc(
        (cx - shackle_r, cy - body_h // 2 - shackle_r, cx + shackle_r, cy - body_h // 2 + shackle_r // 2),
        200,
        340,
        fill=color,
        width=max(2, size // 12),
    )
    draw.rounded_rectangle(
        (cx - body_w // 2, cy - body_h // 4, cx + body_w // 2, cy + body_h // 2),
        radius=max(2, size // 16),
        fill=color,
    )


def draw_warning(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    h = size - 4
    points = [(cx, cy - h // 2), (cx + h // 2, cy + h // 2), (cx - h // 2, cy + h // 2)]
    draw.polygon(points, fill="#FFB300", outline="#E65100")
    bar_w = max(2, size // 12)
    draw.rectangle((cx - bar_w // 2, cy - h // 6, cx + bar_w // 2, cy + h // 8), fill="#3E2723")
    _circle(draw, cx, cy + h // 3, max(2, size // 16), "#3E2723")


def draw_star(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    import math

    cx, cy = size // 2, size // 2
    outer, inner = size // 2 - 2, size // 5
    pts: list[tuple[float, float]] = []
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        r = outer if i % 2 == 0 else inner
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    draw.polygon(pts, fill=color, outline="#F57F17")


def draw_gear(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    import math

    cx, cy = size // 2, size // 2
    outer, inner, hub = size // 2 - 1, size // 3, size // 6
    teeth = 8
    pts: list[tuple[float, float]] = []
    for i in range(teeth * 2):
        ang = math.radians(i * (180 / teeth) - 90)
        r = outer if i % 2 == 0 else inner
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    draw.polygon(pts, fill=color)
    _circle(draw, cx, cy, hub, "#263238")


def draw_cloud(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2 + size // 16
    draw.ellipse((cx - size // 3, cy - size // 8, cx + size // 12, cy + size // 3), fill=color)
    draw.ellipse((cx - size // 12, cy - size // 5, cx + size // 3, cy + size // 4), fill=color)
    draw.ellipse((cx - size // 5, cy - size // 3, cx + size // 6, cy), fill=color)


def draw_music(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    w = max(2, size // 12)
    draw.ellipse((cx - size // 3, cy, cx - size // 12, cy + size // 4), fill=color)
    draw.ellipse((cx + size // 16, cy - size // 8, cx + size // 3, cy + size // 8), fill=color)
    draw.line((cx - size // 6, cy + size // 8, cx - size // 6, cy - size // 3), fill=color, width=w)
    draw.line((cx + size // 5, cy, cx + size // 5, cy - size // 2 + 2), fill=color, width=w)
    draw.line(
        (cx - size // 6, cy - size // 3, cx + size // 5, cy - size // 2 + 2),
        fill=color,
        width=w,
    )


def draw_search(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2 - size // 12, size // 2 - size // 12
    r = size // 3
    w = max(2, size // 10)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=w)
    draw.line((cx + r // 2, cy + r // 2, size - 3, size - 3), fill=color, width=w)


def draw_arrow_up(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    w = max(2, size // 8)
    draw.polygon(
        [(cx, cy - size // 3), (cx + size // 3, cy + size // 12), (cx - size // 3, cy + size // 12)],
        fill=color,
    )
    draw.rectangle((cx - w // 2, cy, cx + w // 2, cy + size // 3), fill=color)


def draw_arrow_down(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    w = max(2, size // 8)
    draw.polygon(
        [(cx, cy + size // 3), (cx + size // 3, cy - size // 12), (cx - size // 3, cy - size // 12)],
        fill=color,
    )
    draw.rectangle((cx - w // 2, cy - size // 3, cx + w // 2, cy), fill=color)


def draw_briefcase(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    draw.rounded_rectangle(
        (cx - size // 3, cy - size // 6, cx + size // 3, cy + size // 3),
        radius=max(2, size // 16),
        fill=color,
    )
    draw.rectangle((cx - size // 8, cy - size // 3, cx + size // 8, cy - size // 8), outline=color, width=max(2, size // 14))


def draw_temp(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    draw.polygon(
        [
            (cx - size // 5, cy - size // 3),
            (cx + size // 5, cy - size // 3),
            (cx + size // 8, cy + size // 8),
            (cx - size // 8, cy + size // 8),
        ],
        fill=color,
    )
    draw.ellipse((cx - size // 6, cy + size // 10, cx + size // 6, cy + size // 3), fill=color)


def draw_pencil(draw: ImageDraw.ImageDraw, size: int, _pad: int, color: str) -> None:
    cx, cy = size // 2, size // 2
    # Diagonal pencil
    draw.polygon(
        [
            (cx - size // 3, cy + size // 3),
            (cx - size // 5, cy + size // 3),
            (cx + size // 3, cy - size // 5),
            (cx + size // 5, cy - size // 3),
        ],
        fill=color,
    )
    draw.polygon(
        [(cx + size // 5, cy - size // 3), (cx + size // 3, cy - size // 5), (cx + size // 3 - 2, cy - size // 3 + 2)],
        fill="#FFCC80",
    )


BUILTIN_BADGES: tuple[BadgeDef, ...] = (
    BadgeDef("high-priority", "High Priority", "status", draw_exclamation),
    BadgeDef("normal-priority", "Normal Priority", "status", draw_circle_filled, "#FDD835"),
    BadgeDef("low-priority", "Low Priority", "status", draw_circle_filled, "#1E88E5"),
    BadgeDef("planned", "Planned Work", "status", draw_circle_outline, "#90A4AE"),
    BadgeDef("half-done", "Half-Done Work", "status", draw_circle_half, "#42A5F5"),
    BadgeDef("done", "Done Work", "status", draw_check),
    BadgeDef("approved", "Approved", "status", draw_approved),
    BadgeDef("pending", "Pending", "status", draw_clock),
    BadgeDef("rejected", "Rejected", "status", draw_reject),
    BadgeDef("work", "Work Files", "type", draw_briefcase, "#5D4037"),
    BadgeDef("private", "Private Files", "type", draw_lock, "#37474F"),
    BadgeDef("important", "Important Files", "type", draw_warning),
    BadgeDef("temp", "Temp Files", "type", draw_temp, "#78909C"),
    BadgeDef("star", "Star", "extra", draw_star, "#FFD54F"),
    BadgeDef("gear", "Settings", "extra", draw_gear, "#90A4AE"),
    BadgeDef("cloud", "Cloud", "extra", draw_cloud, "#4FC3F7"),
    BadgeDef("music", "Music", "extra", draw_music, "#7E57C2"),
    BadgeDef("search", "Search", "extra", draw_search, "#546E7A"),
    BadgeDef("arrow-up", "Priority Up", "extra", draw_arrow_up, "#E53935"),
    BadgeDef("arrow-down", "Priority Down", "extra", draw_arrow_down, "#1E88E5"),
    BadgeDef("pencil", "Edit", "extra", draw_pencil, "#FFA726"),
)


def get_badge(badge_id: str) -> BadgeDef:
    for badge in BUILTIN_BADGES:
        if badge.id == badge_id:
            return badge
    raise KeyError(f"Unknown badge: {badge_id}")


def render_badge(
    badge_id: str,
    size: int = 128,
    color: str | None = None,
) -> Image.Image:
    badge = get_badge(badge_id)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    badge.draw(draw, size, 0, color or badge.default_color)
    return img


def badges_by_category(category: str | None = None) -> list[BadgeDef]:
    if category is None:
        return list(BUILTIN_BADGES)
    return [b for b in BUILTIN_BADGES if b.category == category]
