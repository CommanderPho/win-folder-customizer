"""QSystemTrayIcon for Folder Icon Builder (show / hide / exit)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from folder_icon_builder.ui.app_icon import qicon

if TYPE_CHECKING:
    from folder_icon_builder.ui.main_window import MainWindow


class AppTray:
    def __init__(self, window: MainWindow) -> None:
        self.window = window
        self.icon = QSystemTrayIcon(qicon(), window)
        self.icon.setToolTip("Folder Icon Builder")

        menu = QMenu(window)
        show_action = QAction("Show window", menu)
        show_action.triggered.connect(self.show_window)
        hide_action = QAction("Hide", menu)
        hide_action.triggered.connect(self.hide_window)
        exit_action = QAction("Exit", menu)
        exit_action.triggered.connect(self.exit_app)
        menu.addAction(show_action)
        menu.addAction(hide_action)
        menu.addSeparator()
        menu.addAction(exit_action)
        self.icon.setContextMenu(menu)
        self.icon.activated.connect(self._on_activated)

    def show(self) -> None:
        self.icon.show()

    def show_window(self) -> None:
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def hide_window(self) -> None:
        self.window.hide()

    def exit_app(self) -> None:
        self.window.allow_close = True
        self.icon.hide()
        QApplication.instance().quit()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self.window.isVisible():
                self.hide_window()
            else:
                self.show_window()


def create_tray(window: MainWindow) -> AppTray | None:
    if not QSystemTrayIcon.isSystemTrayAvailable():
        return None
    tray = AppTray(window)
    tray.show()
    window.tray = tray
    return tray
