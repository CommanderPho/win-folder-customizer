from pathlib import Path

from folder_icon_builder.ui.app_icon import (
    app_icon_ico_path,
    app_icon_png_path,
    ensure_shell_icon_file,
)


def test_packaged_icon_assets_exist():
    png = app_icon_png_path()
    ico = app_icon_ico_path()
    assert png.is_file(), png
    assert ico.is_file(), ico
    assert png.suffix.lower() == ".png"
    assert ico.suffix.lower() == ".ico"
    # Transparent PNG
    from PIL import Image

    with Image.open(png) as im:
        assert im.size[0] == im.size[1]
        assert im.mode in {"RGBA", "LA"} or "transparency" in im.info
        corner = im.convert("RGBA").getpixel((0, 0))
        assert corner[3] == 0


def test_ensure_shell_icon_file_copies(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "folder_icon_builder.ui.app_icon.data_dir",
        lambda: tmp_path / "data",
    )
    dest = ensure_shell_icon_file()
    assert dest == tmp_path / "data" / "app_icon.ico"
    assert dest.is_file()
    assert dest.stat().st_size > 0
    # Second call is idempotent
    assert ensure_shell_icon_file() == dest
