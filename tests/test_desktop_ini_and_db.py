import sys
from pathlib import Path

from folder_icon_builder.core.compose import IconRecipe, OverlaySpec, compose_folder_icon
from folder_icon_builder.core.database import connect, get_mark, record_folder_mark
from folder_icon_builder.core.desktop_ini import (
    FILE_ATTRIBUTE_NORMAL,
    FILE_ATTRIBUTE_READONLY,
    FILE_ATTRIBUTE_SYSTEM,
    _attrs_mask,
    _icon_resource_ref,
    _make_writable,
    _write_bytes,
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


def test_icon_resource_ref_relative_and_absolute(tmp_path: Path):
    folder = tmp_path / "Project"
    folder.mkdir()
    embedded = folder / "foldericon.ico"
    external = tmp_path / "cache" / "icon.ico"
    relative = _icon_resource_ref(folder, embedded, relative=True)
    absolute = _icon_resource_ref(folder, external, relative=False)
    assert relative.replace("\\", "/") == "foldericon.ico"
    assert Path(absolute) == external


def test_apply_with_notify_keeps_desktop_ini(tmp_path: Path, monkeypatch):
    """Live Explorer refresh must not drop the desktop.ini icon assignment."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "data"))

    folder = tmp_path / "LiveRefresh"
    folder.mkdir()
    first = tmp_path / "first.ico"
    second = tmp_path / "second.ico"
    save_ico(compose_folder_icon(IconRecipe(color_id="dark-red", size=64)), first, sizes=(32,))
    save_ico(compose_folder_icon(IconRecipe(color_id="dark-blue", size=64)), second, sizes=(32,))

    assert apply_folder_icon(folder, first, notify=True).ok
    result = apply_folder_icon(folder, second, notify=True)
    assert result.ok
    text = (folder / "desktop.ini").read_text(encoding="utf-8", errors="ignore")
    if "\x00" in text[:40]:
        text = (folder / "desktop.ini").read_text(encoding="utf-16", errors="ignore")
    assert "IconResource=" in text
    assert str(second).replace("\\", "/") in text.replace("\\", "/")
    if sys.platform == "win32":
        cleared = clear_folder_icon(folder, notify=True)
        assert cleared.ok
        assert not (folder / "desktop.ini").exists()


def test_apply_local_default_uses_absolute_icon_path(tmp_path: Path, monkeypatch):
    """Default Apply is local-only: no embedded foldericon.ico, absolute IconResource."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "data"))

    folder = tmp_path / "LocalOnly"
    folder.mkdir()
    ico = tmp_path / "icon.ico"
    save_ico(compose_folder_icon(IconRecipe(color_id="dark-blue", size=64)), ico, sizes=(32, 48))

    result = apply_folder_icon(folder, ico, notify=False)
    assert result.ok
    assert (folder / "desktop.ini").is_file()
    assert not (folder / "foldericon.ico").exists()
    text = (folder / "desktop.ini").read_text(encoding="utf-8")
    assert "IconResource=" in text
    assert "foldericon.ico" not in text.replace("\\", "/").lower()
    assert str(ico).replace("\\", "/") in text.replace("\\", "/")


def test_local_apply_removes_prior_distributable_embed(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "data"))

    folder = tmp_path / "WasDistributed"
    folder.mkdir()
    ico = tmp_path / "icon.ico"
    save_ico(compose_folder_icon(IconRecipe(color_id="dark-blue", size=64)), ico, sizes=(32,))

    assert apply_folder_icon(folder, ico, distributable=True, notify=False).ok
    assert (folder / "foldericon.ico").is_file()

    result = apply_folder_icon(folder, ico, distributable=False, notify=False)
    assert result.ok
    assert not (folder / "foldericon.ico").exists()
    text = (folder / "desktop.ini").read_text(encoding="utf-8").replace("\\", "/")
    assert str(ico).replace("\\", "/") in text


def test_reapply_distributable_overwrites_existing_foldericon(tmp_path: Path, monkeypatch):
    """Distributable re-Apply must overwrite foldericon.ico without requiring Clear."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "data"))

    folder = tmp_path / "Marked"
    folder.mkdir()
    first = tmp_path / "first.ico"
    second = tmp_path / "second.ico"
    save_ico(compose_folder_icon(IconRecipe(color_id="dark-red", size=64)), first, sizes=(32,))
    save_ico(compose_folder_icon(IconRecipe(color_id="dark-green", size=64)), second, sizes=(32,))

    assert apply_folder_icon(folder, first, distributable=True, notify=False).ok
    first_bytes = (folder / "foldericon.ico").read_bytes()

    # Simulate a prior Apply leaving the embedded icon "locked" until attrs cleared.
    cleared: list[Path] = []

    def track_make_writable(path: Path) -> None:
        cleared.append(path)
        _make_writable(path)

    monkeypatch.setattr(
        "folder_icon_builder.core.desktop_ini._make_writable",
        track_make_writable,
    )

    result = apply_folder_icon(folder, second, distributable=True, notify=False)
    assert result.ok
    assert folder / "foldericon.ico" in cleared
    assert (folder / "foldericon.ico").read_bytes() != first_bytes
    assert (folder / "foldericon.ico").read_bytes() == second.read_bytes()


def test_write_bytes_falls_back_to_replace_on_permission_error(tmp_path: Path, monkeypatch):
    dest = tmp_path / "foldericon.ico"
    dest.write_bytes(b"old")
    calls = {"n": 0}
    original = Path.write_bytes

    def flaky_write(self: Path, data: bytes) -> int:  # noqa: ANN001
        if self == dest and calls["n"] == 0:
            calls["n"] += 1
            raise PermissionError(13, "Permission denied", str(self))
        return original(self, data)

    monkeypatch.setattr(Path, "write_bytes", flaky_write)
    _write_bytes(dest, b"new-icon-bytes")
    assert dest.read_bytes() == b"new-icon-bytes"
    assert calls["n"] == 1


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
