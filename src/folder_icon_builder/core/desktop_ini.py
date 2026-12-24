"""Apply / clear Windows folder icons via desktop.ini."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

DESKTOP_INI = "desktop.ini"
FOLDER_ICON = "foldericon.ico"

FILE_ATTRIBUTE_READONLY = 0x01
FILE_ATTRIBUTE_HIDDEN = 0x02
FILE_ATTRIBUTE_SYSTEM = 0x04
FILE_ATTRIBUTE_NORMAL = 0x80

# SHGetSetFolderCustomSettings: MAX_PATH includes the trailing NUL.
_MAX_PATH = 260
_FCSM_ICONFILE = 0x00000010
_FCS_FORCEWRITE = 0x00000002
_S_OK = 0
_S_FALSE = 1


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


def _make_writable(path: Path) -> None:
    """Clear Hidden/System/ReadOnly so Windows allows overwrite or delete.

    After a distributable Apply, ``foldericon.ico`` and ``desktop.ini`` are marked
    Hidden+System. Python's normal open/write then fails with Errno 13 until
    those attributes are cleared (Clear Icon already did this; re-Apply must too).
    """
    if path.exists() and _is_windows():
        _set_file_attrs(path, hidden=False, system=False, readonly=False)


def _write_bytes(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path``, clearing Windows special attrs first if needed."""
    _make_writable(path)
    try:
        path.write_bytes(data)
        return
    except PermissionError:
        # Dropbox / AV may still hold the file briefly; replace via a sibling temp.
        tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        try:
            _make_writable(tmp)
            tmp.write_bytes(data)
            _make_writable(path)
            os.replace(tmp, path)
        finally:
            if tmp.exists():
                try:
                    _make_writable(tmp)
                    tmp.unlink()
                except OSError:
                    pass


def _remove_file(path: Path) -> None:
    if not path.exists():
        return
    _make_writable(path)
    path.unlink()


def _icon_resource_ref(folder: Path, icon_path: Path, *, relative: bool) -> str:
    """Return the desktop.ini / shell icon path for ``icon_path``."""
    if relative:
        try:
            icon_ref = os.path.relpath(icon_path, folder)
        except ValueError:
            icon_ref = str(icon_path)
    else:
        icon_ref = str(icon_path)
    # Explorer expects backslashes; keep native separators off Windows for tests.
    if _is_windows():
        icon_ref = icon_ref.replace("/", "\\")
    return icon_ref


def _co_initialize() -> bool:
    """Initialize COM for shell APIs. Return True if this call must uninitialize."""
    if not _is_windows():
        return False
    import ctypes

    hr = ctypes.windll.ole32.CoInitialize(None)
    return hr in (_S_OK, _S_FALSE)


def _co_uninitialize(needed: bool) -> None:
    if needed and _is_windows():
        import ctypes

        ctypes.windll.ole32.CoUninitialize()


def _shell32():
    import ctypes
    from ctypes import wintypes

    shell32 = ctypes.windll.shell32
    shell32.SHChangeNotify.argtypes = [
        wintypes.LONG,
        wintypes.UINT,
        wintypes.LPCVOID,
        wintypes.LPCVOID,
    ]
    shell32.SHChangeNotify.restype = None
    return shell32


def _set_folder_custom_icon(folder: Path, icon_ref: str) -> None:
    """Ask the shell to reload this folder's desktop.ini icon immediately.

    Writing desktop.ini and calling SHChangeNotify is not enough on modern
    Explorer: a later Apply can leave the previous custom icon on screen until
    the window is closed. SHGetSetFolderCustomSettings rewrites the same
    Desktop.ini keys and forces the live view to pick up the new icon.
    """
    if not _is_windows():
        return
    folder_s = str(folder)
    if len(folder_s) >= _MAX_PATH or not icon_ref:
        return

    import ctypes
    from ctypes import POINTER, Structure, byref, c_int, sizeof
    from ctypes.wintypes import BYTE, DWORD, WORD

    class GUID(Structure):
        _fields_ = [
            ("Data1", DWORD),
            ("Data2", WORD),
            ("Data3", WORD),
            ("Data4", BYTE * 8),
        ]

    class SHFOLDERCUSTOMSETTINGS(Structure):
        _fields_ = [
            ("dwSize", DWORD),
            ("dwMask", DWORD),
            ("pvid", POINTER(GUID)),
            ("pszWebViewTemplate", ctypes.c_wchar_p),
            ("cchWebViewTemplate", DWORD),
            ("pszWebViewTemplateVersion", ctypes.c_wchar_p),
            ("pszInfoTip", ctypes.c_wchar_p),
            ("cchInfoTip", DWORD),
            ("pclsid", POINTER(GUID)),
            ("dwFlags", DWORD),
            ("pszIconFile", ctypes.c_wchar_p),
            ("cchIconFile", DWORD),
            ("iIconIndex", c_int),
            ("pszLogo", ctypes.c_wchar_p),
            ("cchLogo", DWORD),
        ]

    fcs = SHFOLDERCUSTOMSETTINGS()
    fcs.dwSize = sizeof(fcs)
    fcs.dwMask = _FCSM_ICONFILE
    fcs.pszIconFile = icon_ref
    fcs.cchIconFile = 0
    fcs.iIconIndex = 0
    shell32 = ctypes.windll.shell32
    # Use c_long so a failed HRESULT does not raise and undo a successful Apply.
    shell32.SHGetSetFolderCustomSettings.restype = ctypes.c_long
    try:
        shell32.SHGetSetFolderCustomSettings(byref(fcs), folder_s, _FCS_FORCEWRITE)
    except OSError:
        return
    # Keep the icon path alive for the duration of the call.
    _ = icon_ref


def _notify_shell(folder: Path | None = None) -> None:
    """Tell Explorer a folder icon changed.

    ``SHGetSetFolderCustomSettings`` already reloads the live view. A global
    ``SHCNE_ASSOCCHANGED`` plus ``SHCNF_FLUSH`` on every path can stall for
    about a second, so notify only the folder (and its parent) and flush once.
    """
    if not _is_windows():
        return
    import ctypes

    SHCNE_ASSOCCHANGED = 0x08000000
    SHCNE_ATTRIBUTES = 0x00000800
    SHCNE_UPDATEDIR = 0x00001000
    SHCNE_UPDATEITEM = 0x00002000
    SHCNF_IDLIST = 0x0000
    SHCNF_PATHW = 0x0005
    SHCNF_FLUSH = 0x1000
    shell32 = _shell32()
    if folder is None:
        shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST, None, None)
        return
    folder_buf = ctypes.create_unicode_buffer(str(folder))
    shell32.SHChangeNotify(SHCNE_ATTRIBUTES, SHCNF_PATHW, folder_buf, None)
    # One flush is enough for Explorer to paint the new icon before we exit.
    shell32.SHChangeNotify(SHCNE_UPDATEITEM, SHCNF_PATHW | SHCNF_FLUSH, folder_buf, None)
    parent = folder.parent
    if parent != folder:
        parent_buf = ctypes.create_unicode_buffer(str(parent))
        shell32.SHChangeNotify(SHCNE_UPDATEDIR, SHCNF_PATHW, parent_buf, None)
        shell32.SHChangeNotify(SHCNE_UPDATEITEM, SHCNF_PATHW, parent_buf, None)


def _refresh_explorer_icon(
    folder: Path,
    *,
    icon_ref: str | None = None,
    distributable: bool = False,
) -> None:
    """Make Explorer show the folder's current icon without a manual refresh."""
    if not _is_windows():
        return
    com = _co_initialize()
    try:
        if icon_ref:
            _set_folder_custom_icon(folder, icon_ref)
            ini = folder / DESKTOP_INI
            if ini.exists():
                _set_file_attrs(ini, hidden=True, system=True)
            embedded = folder / FOLDER_ICON
            if distributable and embedded.exists():
                _set_file_attrs(embedded, hidden=True, system=True)
            if folder.is_dir():
                _set_file_attrs(folder, readonly=True, system=distributable)
        _notify_shell(folder)
    finally:
        _co_uninitialize(com)


def _write_desktop_ini(folder: Path, icon_path: Path, *, relative: bool) -> Path:
    ini = folder / DESKTOP_INI
    # Clear read-only/hidden so we can rewrite
    _make_writable(ini)

    icon_ref = _icon_resource_ref(folder, icon_path, relative=relative)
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
    distributable: bool = False,
    copy_icon_into_folder: bool | None = None,
    notify: bool = True,
) -> ApplyResult:
    """Apply an .ico to a folder using desktop.ini.

    Explorer only honors folder ``desktop.ini`` icons when the folder has the
    Read-only attribute.

    Default (``distributable=False``) is local-only: ``desktop.ini`` points at the
    absolute icon path (usually the composed cache) and the folder is Read-only.
    That avoids writing Hidden+System ``foldericon.ico`` into the target folder,
    which breaks re-Apply and fights sync tools like Dropbox.

    When ``distributable`` is True, the icon is copied in as ``foldericon.ico``,
    paths are relative, both files are Hidden+System, and the folder also gets
    the System attribute so the customization travels with the folder.
    """
    folder_path = Path(folder).resolve()
    icon_path = Path(icon).resolve()
    if not folder_path.is_dir():
        return ApplyResult(folder_path, icon_path, False, "Not a directory")
    if not icon_path.is_file():
        return ApplyResult(folder_path, icon_path, False, "Icon file not found")

    embed = distributable if copy_icon_into_folder is None else copy_icon_into_folder

    try:
        embedded = icon_path
        if embed:
            dest = folder_path / FOLDER_ICON
            if dest.resolve() != icon_path:
                # Must clear Hidden+System from a prior apply before overwrite.
                _write_bytes(dest, icon_path.read_bytes())
            embedded = dest
            if _is_windows():
                _set_file_attrs(embedded, hidden=True, system=True)
        else:
            # Drop a leftover distributable embed so re-Apply / Clear stay clean.
            _remove_file(folder_path / FOLDER_ICON)

        ini = _write_desktop_ini(folder_path, embedded, relative=embed)
        if _is_windows():
            # desktop.ini is Hidden+System so Explorer treats it as shell metadata.
            _set_file_attrs(ini, hidden=True, system=True)
            # Read-only is required for Explorer to read desktop.ini icons.
            # System on the folder is only for distributable/cross-machine copies.
            _set_file_attrs(
                folder_path,
                readonly=True,
                system=distributable,
            )

        if notify:
            _refresh_explorer_icon(
                folder_path,
                icon_ref=_icon_resource_ref(folder_path, embedded, relative=embed),
                distributable=distributable,
            )
        return ApplyResult(folder_path, embedded, True, "Applied", desktop_ini=ini)
    except OSError as exc:
        return ApplyResult(folder_path, icon_path, False, str(exc))


def clear_folder_icon(folder: Path | str, *, notify: bool = True) -> ApplyResult:
    folder_path = Path(folder).resolve()
    if not folder_path.is_dir():
        return ApplyResult(folder_path, None, False, "Not a directory")
    ini = folder_path / DESKTOP_INI
    embedded = folder_path / FOLDER_ICON
    try:
        _remove_file(ini)
        _remove_file(embedded)
        if _is_windows():
            _set_file_attrs(folder_path, system=False, readonly=False)
        if notify:
            _refresh_explorer_icon(folder_path)
        return ApplyResult(folder_path, None, True, "Cleared", desktop_ini=None)
    except OSError as exc:
        return ApplyResult(folder_path, None, False, str(exc))


def apply_to_tree(
    root: Path | str,
    icon: Path | str,
    *,
    distributable: bool = False,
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
    if _is_windows():
        com = _co_initialize()
        try:
            for result in results:
                if result.ok and result.icon is not None:
                    _set_folder_custom_icon(
                        result.folder,
                        _icon_resource_ref(
                            result.folder,
                            result.icon,
                            relative=distributable,
                        ),
                    )
                    ini = result.folder / DESKTOP_INI
                    if ini.exists():
                        _set_file_attrs(ini, hidden=True, system=True)
                    embedded = result.folder / FOLDER_ICON
                    if distributable and embedded.exists():
                        _set_file_attrs(embedded, hidden=True, system=True)
                    _set_file_attrs(
                        result.folder,
                        readonly=True,
                        system=distributable,
                    )
            _notify_shell(root_path)
        finally:
            _co_uninitialize(com)
    return results
