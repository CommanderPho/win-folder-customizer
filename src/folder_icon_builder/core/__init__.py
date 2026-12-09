"""Core icon composition, filesystem apply, and tracking."""

from folder_icon_builder.core.badges import BUILTIN_BADGES, BadgePosition, get_badge, render_badge
from folder_icon_builder.core.colors import DEFAULT_COLOR, FOLDER_COLORS, get_color
from folder_icon_builder.core.compose import IconRecipe, OverlaySpec, compose_folder_icon
from folder_icon_builder.core.corner_badge import DEFAULT_CORNER_BADGE, CornerBadgeConfig

__all__ = [
    "BUILTIN_BADGES",
    "BadgePosition",
    "CornerBadgeConfig",
    "DEFAULT_COLOR",
    "DEFAULT_CORNER_BADGE",
    "FOLDER_COLORS",
    "IconRecipe",
    "OverlaySpec",
    "compose_folder_icon",
    "get_badge",
    "get_color",
    "render_badge",
]
