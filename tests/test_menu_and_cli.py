import sys
from pathlib import Path

from folder_icon_builder.cli import build_parser
from folder_icon_builder.shell.menu_model import default_menu, iter_leaf_items, load_menu, save_menu
from folder_icon_builder.shell.registry import export_menu_preview, windowless_python


def test_default_menu_has_colors_and_status():
    menu = default_menu()
    names = [m.name for m in menu]
    assert "Colors" in names
    leaves = iter_leaf_items(menu)
    ids = {item.id for _, item in leaves}
    assert "high" in ids
    assert "c-dark-red" in ids or any(i.startswith("c-dark-") for i in ids)


def test_menu_roundtrip(tmp_path):
    path = tmp_path / "menu.json"
    menu = default_menu()
    save_menu(menu, path)
    loaded = load_menu(path)
    assert loaded[0].name == menu[0].name


def test_menu_preview(tmp_path):
    out = tmp_path / "preview.txt"
    export_menu_preview(out)
    text = out.read_text(encoding="utf-8")
    assert "Customize Icon" in text
    assert "Colors" in text


def test_cli_parser():
    parser = build_parser()
    args = parser.parse_args(["suggest", "--path", "/tmp/foo"])
    assert args.cmd == "suggest"
    args = parser.parse_args(["apply", "--path", "/tmp/a", "--color", "dark-red", "--badge", "done"])
    assert args.color == "dark-red"
    assert args.badge == "done"
    args = parser.parse_args(["packs", "download", "--force"])
    assert args.cmd == "packs"
    assert args.packs_cmd == "download"
    assert args.force is True
    args = parser.parse_args(["extract", "--path", "/tmp/folder"])
    assert args.cmd == "extract"
    assert args.output is None
    args = parser.parse_args(["gui"])
    assert args.cmd == "gui"
    assert args.no_close_to_tray is False
    args = parser.parse_args(["gui", "--no-close-to-tray"])
    assert args.cmd == "gui"
    assert args.no_close_to_tray is True


def test_windowless_python_prefers_pythonw_on_windows():
    exe = Path(sys.executable)
    chosen = windowless_python(exe)
    if sys.platform != "win32":
        assert chosen == exe
        return
    pythonw = exe.with_name("pythonw.exe")
    if pythonw.is_file():
        assert chosen == pythonw
        assert chosen.name.lower() == "pythonw.exe"
    else:
        assert chosen == exe
