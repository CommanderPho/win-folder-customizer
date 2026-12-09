"""Tests for silent extract paths and mocked free-pack install."""

from __future__ import annotations

import hashlib
import io
import zipfile
from pathlib import Path

import pytest
from PIL import Image

from folder_icon_builder.core.compose import IconRecipe, compose_folder_icon
from folder_icon_builder.core.database import connect, get_mark
from folder_icon_builder.core.desktop_ini import apply_folder_icon
from folder_icon_builder.core.extract import (
    default_extract_path,
    extract_folder_icon,
    register_extracted_icon,
)
from folder_icon_builder.core.ico import save_ico
from folder_icon_builder.core.pack_download import (
    PACK_CATALOG,
    PackCatalogEntry,
    install_pack_from_zip_bytes,
    pack_already_installed,
)
from folder_icon_builder.core.packs import list_pack_icons, list_packs


def _isolate_data(tmp_path: Path, monkeypatch) -> Path:
    data = tmp_path / "appdata"
    monkeypatch.setenv("XDG_DATA_HOME", str(data))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("LOCALAPPDATA", str(data))
    monkeypatch.setenv("APPDATA", str(data))
    return data


def test_pack_catalog_shape():
    assert len(PACK_CATALOG) >= 2
    for entry in PACK_CATALOG:
        assert isinstance(entry, PackCatalogEntry)
        assert entry.id
        assert entry.name
        assert entry.zip_url.startswith("https://")
        assert entry.svg_glob.endswith("*.svg")
        assert entry.license


def test_default_extract_path_under_data_dir(tmp_path: Path, monkeypatch):
    _isolate_data(tmp_path, monkeypatch)
    folder = tmp_path / "My Cool Folder!"
    folder.mkdir()
    out = default_extract_path(folder)
    assert out.parent.name == "extracted"
    assert "My_Cool_Folder" in out.name or "My" in out.name
    digest = hashlib.sha1(str(folder.resolve()).encode("utf-8")).hexdigest()[:10]
    assert digest in out.name
    assert out.suffix == ".ico"


def test_extract_defaults_to_program_data_and_registers(tmp_path: Path, monkeypatch):
    _isolate_data(tmp_path, monkeypatch)
    monkeypatch.setattr(
        "folder_icon_builder.core.database.database_path",
        lambda: tmp_path / "marks.db",
    )

    folder = tmp_path / "Docs"
    folder.mkdir()
    ico = tmp_path / "source.ico"
    save_ico(compose_folder_icon(IconRecipe(color_id="dark-teal", size=64)), ico, sizes=(32, 48))
    assert apply_folder_icon(folder, ico, distributable=True, notify=False).ok

    result = extract_folder_icon(folder)
    assert result.ok
    assert result.saved_as is not None
    assert result.saved_as.is_file()
    assert result.saved_as.parent.name == "extracted"
    assert folder.name in result.saved_as.name or "Docs" in result.saved_as.name

    register_extracted_icon(result)
    assert "Extracted" in list_packs()
    icons = list_pack_icons("Extracted")
    assert icons
    assert (tmp_path / "appdata").exists() or result.saved_as.is_file()

    conn = connect(tmp_path / "marks.db")
    try:
        mark = get_mark(conn, folder)
        assert mark is not None
        assert mark.ico_path
        assert mark.notes == "extracted" or (mark.recipe and "extracted" in str(mark.recipe))
    finally:
        conn.close()


def _tiny_svg(name: str) -> bytes:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" id="{name}" width="24" height="24">'
        f'<title>{name}</title><circle cx="12" cy="12" r="8" fill="black"/></svg>'
    ).encode()


def _mock_pack_zip(*names: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("fake-pack-1.0/README.md", b"ignore me")
        for name in names:
            zf.writestr(f"fake-pack-1.0/icons/{name}.svg", _tiny_svg(name))
    return buf.getvalue()


def test_install_pack_from_mocked_zip(tmp_path: Path, monkeypatch):
    _isolate_data(tmp_path, monkeypatch)
    messages: list[str] = []
    dest = install_pack_from_zip_bytes(
        "TestPack",
        _mock_pack_zip("alpha", "beta", "gamma"),
        progress=messages.append,
        max_icons=None,
    )
    assert dest.is_dir()
    assert (dest / "pack.json").is_file()
    assert pack_already_installed("TestPack")
    pngs = list(dest.glob("*.png"))
    # Pillow fallback or Qt — either writes PNG; SVG only if both fail
    assert len(pngs) == 3 or len(list(dest.glob("*.svg"))) == 3
    for png in pngs:
        with Image.open(png) as im:
            assert im.size == (128, 128)
            assert im.mode in {"RGBA", "RGB", "P"}
    assert any("TestPack" in m or "Rasterizing" in m or "PNG" in m for m in messages)


@pytest.mark.network
def test_download_free_packs_live(tmp_path: Path, monkeypatch):
    """Optional live network smoke test — skipped unless -m network."""
    pytest.importorskip("urllib")
    _isolate_data(tmp_path, monkeypatch)
    from folder_icon_builder.core.pack_download import download_free_packs

    paths = download_free_packs(force=True, max_icons=5, progress=print)
    assert paths
    assert all((p / "pack.json").is_file() for p in paths)
