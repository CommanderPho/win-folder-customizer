from pathlib import Path

from folder_icon_builder.core.badges import render_badge
from folder_icon_builder.core.compose import IconRecipe, OverlaySpec, compose_folder_icon
from folder_icon_builder.core.corner_badge import CornerBadgeConfig, draw_corner_badge
from folder_icon_builder.core.ico import save_ico


def test_render_badge_rgba():
    img = render_badge("done", size=64)
    assert img.mode == "RGBA"
    assert img.size == (64, 64)


def test_compose_color_and_overlay(tmp_path: Path):
    recipe = IconRecipe(
        color_id="dark-blue",
        overlay=OverlaySpec(badge_id="work", scale=0.4),
        corner_badge=CornerBadgeConfig(text="WIP", shape="pill", scale=0.28),
        size=128,
    )
    img = compose_folder_icon(recipe)
    assert img.size == (128, 128)
    out = tmp_path / "test.ico"
    save_ico(img, out, sizes=(16, 32, 48))
    assert out.is_file()
    assert out.stat().st_size > 0


def test_fingerprint_stable():
    a = IconRecipe(color_id="dark-red", overlay=OverlaySpec(badge_id="important"))
    b = IconRecipe(color_id="dark-red", overlay=OverlaySpec(badge_id="important"))
    assert a.fingerprint() == b.fingerprint()


def test_corner_badge_shapes():
    base = compose_folder_icon(IconRecipe(color_id="dark-green", size=96))
    for shape in ("circle", "rounded-rect", "pill", "ribbon", "banner", "notch"):
        cfg = CornerBadgeConfig(text="OK", shape=shape, scale=0.35)  # type: ignore[arg-type]
        out = draw_corner_badge(base, cfg)
        assert out.size == base.size
