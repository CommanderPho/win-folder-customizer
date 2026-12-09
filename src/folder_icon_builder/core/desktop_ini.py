"""Apply / clear Windows folder icons via desktop.ini (distributable)."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

DESKTOP_INI = "desktop.ini"

FILE_ATTRIBUTE_READONLY = 0x01
FILE_ATTRIBUTE_HIDDEN = 0x02
FILE_ATTRIBUTE_SYSTEM = 0x04
FILE_ATTRIBUTE_NORMAL = 0x80


@dataclass(slots=True)
class ApplyResult:
    folder: Path
    icon: Path | None
    ok: bool
    message: str
    desktop_ini: Path | None = None


def _is_windows() -> bool:
    return sys.platform == "win32"


def _attrs_mask(*, readonly: bool = False, hidden: bool = False, system: bool = False) -> int:
    """Build a Win32 file-attribute mask.

    FILE_ATTRIBUTE_NORMAL is only valid alone (clear all special flags).
    """
    attrs = 0
    if readonly:
        attrs |= FILE_ATTRIBUTE_READONLY
    if hidden:
        attrs |= FILE_ATTRIBUTE_HIDDEN
    if system:
        attrs |= FILE_ATTRIBUTE_SYSTEM
    if attrs == 0:
        return FILE_ATTRIBUTE_NORMAL
    return attrs


def _set_file_attrs(path: Path, hidden: bool = False, system: bool = False, readonly: bool = False) -> None:
    if not _is_windows():
        return
    import ctypes

    attrs = _attrs_mask(readonly=readonly, hidden=hidden, system=system)
    ok = ctypes.windll.kernel32.SetFileAttributesW(str(path), attrs)
    if not ok:
        err = ctypes.GetLastError()
        raise OSError(err, f"SetFileAttributesW failed for {path} (error {err})")


def _notify_shell(folder: Path | None = None) -> None:
    if not _is_windows():
        return
    import ctypes

    SHCNE_ASSOCCHANGED = 0x08000000
    SHCNE_ATTRIBUTES = 0x00000800
    SHCNE_UPDATEITEM = 0x00002000
    SHCNF_PATHW = 0x0005
    SHCNF_FLUSH = 0x1000
    shell32 = ctypes.windll.shell32
    shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, 0, None, None)
    if folder is not None:
        buf = ctypes.create_unicode_buffer(str(folder))
        flags = SHCNF_PATHW | SHCNF_FLUSH
        shell32.SHChangeNotify(SHCNE_ATTRIBUTES, flags, buf, None)
        shell32.SHChangeNotify(SHCNE_UPDATEITEM, flags, buf, None)


def _write_desktop_ini(folder: Path, icon_path: Path, *, relative: bool) -> Path:
    ini = folder / DESKTOP_INI
    # Clear read-only/hidden so we can rewrite
    if ini.exists() and _is_windows():
        _set_file_attrs(ini, hidden=False, system=False, readonly=False)

    if relative:
        try:
            icon_ref = os.path.relpath(icon_path, folder)
        except ValueError:
            icon_ref = str(icon_path)
    else:
        icon_ref = str(icon_path)

    # Use forward-slash-safe Windows path
    icon_ref = icon_ref.replace("/", "\\")
    content = (
        "[.ShellClassInfo]\r\n"
        f"IconResource={icon_ref},0\r\n"
        "IconFile=\r\n"
        "IconIndex=0\r\n"
        "[ViewState]\r\n"
        "Mode=\r\n"
        "Vid=\r\n"
        "FolderType=Generic\r\n"
    )
    ini.write_text(content, encoding="utf-8")
    return ini


def apply_folder_icon(
    folder: Path | str,
    icon: Path | str,
    *,
    distributable: bool = True,
    copy_icon_into_folder: bool = True,
    notify: bool = True,
) -> ApplyResult:
    """Apply an .ico to a folder using desktop.ini.

    Explorer only honors folder ``desktop.ini`` icons when the folder has the
    Read-only attribute. When ``distributable`` is True, the folder also gets
    System and desktop.ini / foldericon.ico are Hidden+System so the icon
    travels with the folder (Folder Marker–style).
    """
    folder_path = Path(folder).resolve()
    icon_path = Path(icon).resolve()
    if not folder_path.is_dir():
        return ApplyResult(folder_path, icon_path, False, "Not a directory")
    if not icon_path.is_file():
        return ApplyResult(folder_path, icon_path, False, "Icon file not found")

    try:
        embedded = icon_path
        if copy_icon_into_folder:
            dest = folder_path / "foldericon.ico"
            if dest.resolve() != icon_path:
                dest.write_bytes(icon_path.read_bytes())
            embedded = dest
            if _is_windows():
                _set_file_attrs(embedded, hidden=True, system=True)

        ini = _write_desktop_ini(folder_path, embedded, relative=copy_icon_into_folder)
        if _is_windows():
            _set_file_attrs(ini, hidden=True, system=True)
            # Read-only is required for Explorer to read desktop.ini icons.
            # System is the distributable/cross-machine marker.
            _set_file_attrs(
                folder_path,
                readonly=True,
                system=distributable,
            )

        if notify:
            _notify_shell(folder_path)
        return ApplyResult(folder_path, embedded, True, "Applied", desktop_ini=ini)
    except OSError as exc:
        return ApplyResult(folder_path, icon_path, False, str(exc))


def clear_folder_icon(folder: Path | str, *, notify: bool = True) -> ApplyResult:
    folder_path = Path(folder).resolve()
    if not folder_path.is_dir():
        return ApplyResult(folder_path, None, False, "Not a directory")
    ini = folder_path / DESKTOP_INI
    embedded = folder_path / "foldericon.ico"
    try:
        if ini.exists():
            if _is_windows():
                _set_file_attrs(ini, hidden=False, system=False, readonly=False)
            ini.unlink()
        if embedded.exists():
            if _is_windows():
                _set_file_attrs(embedded, hidden=False, system=False, readonly=False)
            embedded.unlink()
        if _is_windows():
            _set_file_attrs(folder_path, system=False, readonly=False)
        if notify:
            _notify_shell(folder_path)
        return ApplyResult(folder_path, None, True, "Cleared", desktop_ini=None)
    except OSError as exc:
        return ApplyResult(folder_path, None, False, str(exc))


def apply_to_tree(
    root: Path | str,
    icon: Path | str,
    *,
    distributable: bool = True,
    include_root: bool = True,
) -> list[ApplyResult]:
    root_path = Path(root).resolve()
    results: list[ApplyResult] = []
    if include_root:
        results.append(apply_folder_icon(root_path, icon, distributable=distributable, notify=False))
    for dirpath, dirnames, _filenames in os.walk(root_path):
        # Skip our own hidden icon storage noise
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for name in dirnames:
            results.append(
                apply_folder_icon(
                    Path(dirpath) / name,
                    icon,
                    distributable=distributable,
                    notify=False,
                )
            )
    _notify_shell(root_path)
    return results
