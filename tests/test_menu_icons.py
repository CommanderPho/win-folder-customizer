"""Menu leaf → recipe / composed .ico helpers for customizer + Explorer."""

from __future__ import annotations

from pathlib import Path

from folder_icon_builder.core.compose import IconRecipe
from folder_icon_builder.core.ico_cache import ensure_composed_ico
from folder_icon_builder.shell.menu_icons import icon_for_menu_item, menu_item_to_recipe
from folder_icon_builder.shell.menu_model import MenuItem


def test_menu_item_to_recipe_color_only():
    item = MenuItem(id="c-dark-brown", name="Brown", kind="item", color_id="dark-brown")
    recipe = menu_item_to_recipe(item)
    assert recipe is not None
    assert recipe.color_id == "dark-brown"
    assert recipe.overlay is None


def test_menu_item_to_recipe_color_and_badge():
    item = MenuItem(
        id="high",
        name="High Priority",
        kind="item",
        color_id="dark-red",
        badge_id="high-priority",
    )
    recipe = menu_item_to_recipe(item)
    assert recipe is not None
    assert recipe.color_id == "dark-red"
    assert recipe.overlay is not None
    assert recipe.overlay.badge_id == "high-priority"


def test_menu_item_to_recipe_skips_separator_and_category():
    assert menu_item_to_recipe(MenuItem(id="sep", name="-", kind="separator")) is None
    assert (
        menu_item_to_recipe(
            MenuItem(
                id="colors",
                name="Colors",
                kind="category",
                children=[MenuItem(id="c", name="Red", color_id="dark-red")],
            )
        )
        is None
    )


def test_menu_item_to_recipe_skips_utility_leaves():
    assert menu_item_to_recipe(MenuItem(id="suggest", name="Suggest", corner_text="SUGGEST")) is None
    assert menu_item_to_recipe(MenuItem(id="open-app", name="Open", corner_text="OPEN")) is None


def test_ensure_composed_ico_writes_and_reuses(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "folder_icon_builder.core.ico_cache.composed_icon_dir",
        lambda: tmp_path / "composed",
    )
    (tmp_path / "composed").mkdir()
    recipe = IconRecipe(color_id="dark-brown", size=64)
    first = ensure_composed_ico(recipe)
    assert first.is_file()
    assert first.parent == tmp_path / "composed"
    mtime = first.stat().st_mtime_ns
    second = ensure_composed_ico(recipe)
    assert second == first
    assert second.stat().st_mtime_ns == mtime


def test_icon_for_menu_item_composed_path(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "folder_icon_builder.core.ico_cache.composed_icon_dir",
        lambda: tmp_path / "composed",
    )
    (tmp_path / "composed").mkdir()
    item = MenuItem(id="c-dark-brown", name="Brown", color_id="dark-brown")
    value = icon_for_menu_item(item)
    assert value is not None
    assert value.endswith(",0")
    path = Path(value[:-2])
    assert path.is_file()
    assert path.suffix.lower() == ".ico"


def test_icon_for_menu_item_category_none():
    item = MenuItem(
        id="dark",
        name="Dark",
        kind="category",
        children=[MenuItem(id="c", name="Red", color_id="dark-red")],
    )
    assert icon_for_menu_item(item) is None
