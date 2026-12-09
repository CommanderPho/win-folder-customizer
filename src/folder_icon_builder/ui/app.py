"""Qt application entrypoints."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from folder_icon_builder.core.suggestions import Suggestion
from folder_icon_builder.ui.styles import APP_STYLE


def _ensure_app() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
        app.setApplicationName("Folder Icon Builder")
        app.setOrganizationName("FolderIconBuilder")
        app.setStyleSheet(APP_STYLE)
        from folder_icon_builder.ui.app_icon import qicon

        app.setWindowIcon(qicon())
    return app  # type: ignore[return-value]


def run_app(folders: list[str] | None = None, *, close_to_tray: bool = True) -> int:
    app = _ensure_app()
    from folder_icon_builder.core.seed import ensure_builtin_pack
    from folder_icon_builder.ui.main_window import MainWindow
    from folder_icon_builder.ui.tray import create_tray

    ensure_builtin_pack()
    win = MainWindow(folders=folders or [], close_to_tray=close_to_tray)
    create_tray(win)
    win.show()
    return app.exec()


def run_menu_editor() -> int:
    app = _ensure_app()
    from folder_icon_builder.ui.menu_editor import MenuEditorDialog

    dlg = MenuEditorDialog()
    dlg.show()
    return app.exec()


def run_suggest_dialog(folder: Path, suggestions: list[Suggestion] | None = None) -> int:
    app = _ensure_app()
    from folder_icon_builder.ui.suggest_dialog import SuggestDialog

    dlg = SuggestDialog(folder, suggestions=suggestions)
    dlg.show()
    return app.exec()
