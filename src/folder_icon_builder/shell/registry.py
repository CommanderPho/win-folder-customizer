"""Install cascading Explorer context menus via HKCU registry (fast, no COM DLL).

Static cascading verbs appear instantly in Explorer; our process only starts
when the user clicks a leaf item. This matches Folder Marker UX without the
cost of an in-process shell extension for menu painting.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from folder_icon_builder.shell.menu_icons import icon_for_menu_item
from folder_icon_builder.shell.menu_model import MenuItem, load_menu, save_menu
from folder_icon_builder.ui.app_icon import ensure_shell_icon_file

ROOT_VERB = "FolderIconBuilder"
MENU_TITLE = "Customize Icon"


def windowless_python(executable: str | Path | None = None) -> Path:
    """Return a GUI-subsystem interpreter so Explorer verbs do not flash a console.

    ``python.exe`` is a console app, so a leaf click briefly opens a cmd-like
    window. ``pythonw.exe`` next to it runs the same environment with no console.
    """
    exe = Path(executable or sys.executable)
    if sys.platform != "win32":
        return exe
    if exe.name.lower() == "pythonw.exe":
        return exe
    pythonw = exe.with_name("pythonw.exe")
    if pythonw.is_file():
        return pythonw
    return exe


def _python_launcher() -> str:
    """Return a command that can run ``python -m folder_icon_builder``."""
    exe = windowless_python()
    # Prefer module form so editable installs keep working.
    return f'"{exe}" -m folder_icon_builder'


def install_context_menu(
    *,
    menu: list[MenuItem] | None = None,
    launcher: str | None = None,
) -> list[str]:
    """Write HKCU cascading Directory shell verbs. Returns list of keys written."""
    if sys.platform != "win32":
        raise RuntimeError("Explorer context menus can only be installed on Windows")

    import winreg

    items = menu if menu is not None else load_menu()
    save_menu(items)
    cmd_base = launcher or _python_launcher()
    icon_value = f"{ensure_shell_icon_file()},0"
    written: list[str] = []

    # Remove prior install first for a clean tree
    uninstall_context_menu()

    # Root cascade under Directory and Directory\Background is not needed —
    # Folder Marker style targets Directory (and Folder).
    for class_name in ("Directory", "Folder"):
        root = rf"Software\Classes\{class_name}\shell\{ROOT_VERB}"
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, root) as key:
            winreg.SetValueEx(key, "MUIVerb", 0, winreg.REG_SZ, MENU_TITLE)
            winreg.SetValueEx(key, "SubCommands", 0, winreg.REG_SZ, "")
            winreg.SetValueEx(key, "Position", 0, winreg.REG_SZ, "Bottom")
            winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, icon_value)
            # Extended subcommands live under shell\
        written.append(root)
        _write_cascade(winreg, rf"{root}\shell", items, cmd_base, written)

        # Also expose "Suggest Folder Icon" as a top-level extended command
        suggest = rf"Software\Classes\{class_name}\shell\{ROOT_VERB}Suggest"
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, suggest) as key:
            winreg.SetValueEx(key, "MUIVerb", 0, winreg.REG_SZ, "Suggest Folder Icon")
            winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, icon_value)
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, suggest + r"\command") as key:
            winreg.SetValueEx(
                key,
                None,
                0,
                winreg.REG_SZ,
                f'{cmd_base} suggest --path "%V" --ui',
            )
        written.append(suggest)

    return written


def _write_cascade(
    winreg,  # noqa: ANN001
    shell_key: str,
    items: list[MenuItem],
    cmd_base: str,
    written: list[str],
) -> None:
    order = 0
    for item in items:
        order += 10
        if item.kind == "separator":
            # Cascading static menus don't support true separators well;
            # skip — visual groups come from categories.
            continue
        key_path = rf"{shell_key}\,{order:04d}_{item.id}"
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key_path) as key:
            winreg.SetValueEx(key, "MUIVerb", 0, winreg.REG_SZ, item.name)
            if item.kind == "category" or item.children:
                winreg.SetValueEx(key, "SubCommands", 0, winreg.REG_SZ, "")
            else:
                icon_value = icon_for_menu_item(item)
                if icon_value:
                    winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, icon_value)
        written.append(key_path)

        if item.kind == "category" or item.children:
            _write_cascade(winreg, rf"{key_path}\shell", item.children, cmd_base, written)
            continue

        # Leaf command
        if item.id in {"suggest", "open-app"} or (item.corner_text or "") in {"SUGGEST", "OPEN"}:
            if "suggest" in item.id or item.corner_text == "SUGGEST":
                command = f'{cmd_base} suggest --path "%V" --ui'
            else:
                command = f'{cmd_base} gui --folders "%V"'
        else:
            payload = {
                "color_id": item.color_id,
                "badge_id": item.badge_id,
                "corner_text": item.corner_text,
            }
            # Encode recipe inline — keep short for registry
            flag = json.dumps(payload, separators=(",", ":")).replace('"', '\\"')
            command = f'{cmd_base} apply-menu --path "%V" --spec "{flag}"'

        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key_path + r"\command") as key:
            winreg.SetValueEx(key, None, 0, winreg.REG_SZ, command)


def uninstall_context_menu() -> None:
    if sys.platform != "win32":
        return
    import winreg

    for class_name in ("Directory", "Folder"):
        for verb in (ROOT_VERB, f"{ROOT_VERB}Suggest"):
            _delete_tree(winreg, rf"Software\Classes\{class_name}\shell\{verb}")


def _delete_tree(winreg, key_path: str) -> None:  # noqa: ANN001
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_ALL_ACCESS) as key:
            while True:
                try:
                    sub = winreg.EnumKey(key, 0)
                except OSError:
                    break
                _delete_tree(winreg, key_path + "\\" + sub)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key_path)
    except FileNotFoundError:
        return
    except OSError:
        return


def export_menu_preview(path: Path | str | None = None) -> Path:
    """Write a human-readable menu tree (useful off Windows)."""
    items = load_menu()
    out = Path(path) if path else Path("menu_preview.txt")
    lines: list[str] = ["Customize Icon", "===============", ""]

    def walk(nodes: list[MenuItem], indent: int = 0) -> None:
        pad = "  " * indent
        for n in nodes:
            if n.kind == "separator":
                lines.append(f"{pad}----------")
                continue
            extra = []
            if n.color_id:
                extra.append(n.color_id)
            if n.badge_id:
                extra.append(n.badge_id)
            suffix = f" ({', '.join(extra)})" if extra else ""
            lines.append(f"{pad}{n.name}{suffix}")
            if n.children:
                walk(n.children, indent + 1)

    walk(items)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def which_fib() -> str | None:
    return shutil.which("fib") or shutil.which("folder-icon-builder")
