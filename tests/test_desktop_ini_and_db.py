from pathlib import Path

from folder_icon_builder.core.compose import IconRecipe, OverlaySpec, compose_folder_icon
from folder_icon_builder.core.database import connect, get_mark, record_folder_mark
from folder_icon_builder.core.desktop_ini import (
    FILE_ATTRIBUTE_NORMAL,
    FILE_ATTRIBUTE_READONLY,
    FILE_ATTRIBUTE_SYSTEM,
    _attrs_mask,
    apply_folder_icon,
    clear_folder_icon,
)
from folder_icon_builder.core.extract import extract_folder_icon
from folder_icon_builder.core.extract import read_icon_reference as extract_ref
from folder_icon_builder.core.ico import save_ico
from folder_icon_builder.core.suggestions import suggest_icons
from folder_icon_builder.core.sync import reapply_to_root, register_hierarchy


def test_attrs_mask_clear_and_flags():
    assert _attrs_mask() == FILE_ATTRIBUTE_NORMAL
    assert _attrs_mask(readonly=False, hidden=False, system=False) == FILE_ATTRIBUTE_NORMAL
    assert _attrs_mask(readonly=True) == FILE_ATTRIBUTE_READONLY
    assert _attrs_mask(readonly=True, system=True) == (
        FILE_ATTRIBUTE_READONLY | FILE_ATTRIBUTE_SYSTEM
    )
    # NORMAL must not be combined with other flags
    assert _attrs_mask(readonly=True) & FILE_ATTRIBUTE_NORMAL == 0
    assert _attrs_mask(readonly=True, system=True) & FILE_ATTRIBUTE_NORMAL == 0


def test_apply_and_extract_roundtrip(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "data"))

    folder = tmp_path / "Project"
    folder.mkdir()
    ico = tmp_path / "icon.ico"
    save_ico(compose_folder_icon(IconRecipe(color_id="dark-orange", size=64)), ico, sizes=(32, 48))

    result = apply_folder_icon(folder, ico, distributable=True, notify=False)
    assert result.ok
    assert (folder / "desktop.ini").is_file()
    assert (folder / "foldericon.ico").is_file()

    src, index = extract_ref(folder)
    assert src is not None
    assert index == 0

    out = tmp_path / "extracted.ico"
    extracted = extract_folder_icon(folder, out)
    assert extracted.ok
    assert out.is_file()

    cleared = clear_folder_icon(folder, notify=False)
    assert cleared.ok
    assert not (folder / "desktop.ini").exists()


def test_apply_non_distributable_still_writes_files(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "data"))

    folder = tmp_path / "LocalOnly"
    folder.mkdir()
    ico = tmp_path / "icon.ico"
    save_ico(compose_folder_icon(IconRecipe(color_id="dark-blue", size=64)), ico, sizes=(32, 48))

    result = apply_folder_icon(folder, ico, distributable=False, notify=False)
    assert result.ok
    assert (folder / "desktop.ini").is_file()
    assert (folder / "foldericon.ico").is_file()
    text = (folder / "desktop.ini").read_text(encoding="utf-8")
    assert "IconResource=" in text
    assert "foldericon.ico" in text.replace("/", "\\")


def test_database_and_suggestions(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "folder_icon_builder.core.database.database_path",
        lambda: tmp_path / "marks.db",
    )
    conn = connect(tmp_path / "marks.db")
    folder = tmp_path / "temp_work_files"
    folder.mkdir()
    recipe = IconRecipe(color_id="dark-gray", overlay=OverlaySpec(badge_id="temp"))
    record_folder_mark(
        conn,
        folder,
        fingerprint=recipe.fingerprint(),
        recipe=recipe.to_dict(),
        ico_path=None,
        root=tmp_path,
        root_label="root",
    )
    mark = get_mark(conn, folder)
    assert mark is not None
    assert mark.name == "temp_work_files"
    conn.close()

    suggestions = suggest_icons(tmp_path / "my_temp_scratch")
    assert suggestions
    assert any(s.recipe.overlay and s.recipe.overlay.badge_id == "temp" for s in suggestions)


def test_sync_reapply(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "folder_icon_builder.core.database.database_path",
        lambda: tmp_path / "sync.db",
    )
    monkeypatch.setattr(
        "folder_icon_builder.core.ico_cache.composed_icon_dir",
        lambda: tmp_path / "composed",
    )
    (tmp_path / "composed").mkdir()

    src_root = tmp_path / "A"
    dst_root = tmp_path / "B"
    (src_root / "Docs").mkdir(parents=True)
    (dst_root / "Docs").mkdir(parents=True)

    ico = tmp_path / "composed" / "x.ico"
    recipe = IconRecipe(color_id="dark-blue", overlay=OverlaySpec(badge_id="work"))
    save_ico(compose_folder_icon(recipe), ico, sizes=(32,))
    apply_folder_icon(src_root / "Docs", ico, notify=False)

    conn = connect(tmp_path / "sync.db")
    record_folder_mark(
        conn,
        src_root / "Docs",
        fingerprint=recipe.fingerprint(),
        recipe=recipe.to_dict(),
        ico_path=ico,
        root=src_root,
        root_label="A",
    )
    conn.close()

    register_hierarchy("A", src_root)
    results = reapply_to_root(dst_root, source_root_label="A")
    assert any(r.ok and r.source_relative == "Docs" for r in results)
    assert (dst_root / "Docs" / "desktop.ini").is_file()
