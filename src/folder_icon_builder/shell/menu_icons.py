"""Derive IconRecipe / Explorer Icon= values from Mark Folder menu items."""

from __future__ import annotations

from folder_icon_builder.core.compose import IconRecipe, OverlaySpec
from folder_icon_builder.core.corner_badge import CornerBadgeConfig
from folder_icon_builder.core.ico_cache import ensure_composed_ico
from folder_icon_builder.shell.menu_model import MenuItem
from folder_icon_builder.ui.app_icon import ensure_shell_icon_file


def _is_utility_leaf(item: MenuItem) -> bool:
    return item.id in {"suggest", "open-app"} or (item.corner_text or "") in {"SUGGEST", "OPEN"}


def menu_item_to_recipe(item: MenuItem) -> IconRecipe | None:
    """Build a compose recipe for a leaf menu item, or None if it has no folder glyph."""
    if item.kind == "separator":
        return None
    if item.kind == "category" or item.children:
        return None
    if _is_utility_leaf(item):
        return None

    has_color = bool(item.color_id)
    has_badge = bool(item.badge_id)
    # Real corner badges (not SUGGEST/OPEN sentinels) can still compose a glyph
    corner_text = (item.corner_text or "").strip()
    has_corner = bool(corner_text) and corner_text not in {"SUGGEST", "OPEN"}
    if not (has_color or has_badge or has_corner):
        return None

    corner = None
    if has_corner:
        corner = CornerBadgeConfig(text=corner_text, scale=0.30)
    overlay = OverlaySpec(badge_id=item.badge_id) if item.badge_id else None
    return IconRecipe(
        color_id=item.color_id or "default-yellow",
        overlay=overlay,
        corner_badge=corner,
        label=item.name,
    )


def icon_for_menu_item(item: MenuItem) -> str | None:
    """Return an Explorer ``Icon`` registry value (``path,0``) for a menu item.

    Categories and separators return None. Utility leaves use the app icon.
    Recipe leaves use a fingerprint-cached composed .ico.
    """
    if item.kind == "separator":
        return None
    if item.kind == "category" or item.children:
        return None
    if item.category_without_icon and not (item.color_id or item.badge_id or item.corner_text):
        return None

    if _is_utility_leaf(item):
        return f"{ensure_shell_icon_file()},0"

    # Explicit override (rare)
    if item.icon_path:
        path = item.icon_path
        return path if "," in path else f"{path},0"

    recipe = menu_item_to_recipe(item)
    if recipe is None:
        return None
    ico = ensure_composed_ico(recipe)
    return f"{ico},0"
