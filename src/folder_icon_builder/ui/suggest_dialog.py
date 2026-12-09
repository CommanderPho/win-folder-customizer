"""Pick among suggested folder icons for a path."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
)

from folder_icon_builder.core.compose import IconRecipe, compose_folder_icon
from folder_icon_builder.core.database import connect, record_folder_mark
from folder_icon_builder.core.desktop_ini import apply_folder_icon
from folder_icon_builder.core.ico import save_ico
from folder_icon_builder.core.suggestions import Suggestion, suggest_icons
from folder_icon_builder.paths import composed_icon_dir
from folder_icon_builder.ui.preview import pil_to_qpixmap


class SuggestDialog(QDialog):
    def __init__(
        self,
        folder: Path,
        suggestions: list[Suggestion] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Suggest Folder Icon")
        self.resize(640, 420)
        self._folder = Path(folder)
        self._suggestions = suggestions or suggest_icons(self._folder)
        self._chosen: IconRecipe | None = None
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Suggestions for:\n{self._folder}"))
        self.list = QListWidget()
        self.list.setViewMode(QListWidget.ViewMode.IconMode)
        self.list.setIconSize(pil_to_qpixmap(compose_folder_icon(IconRecipe(size=96))).size())
        self.list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.list.setMovement(QListWidget.Movement.Static)
        self.list.setSpacing(12)
        for s in self._suggestions:
            img = compose_folder_icon(
                IconRecipe(
                    color_id=s.recipe.color_id,
                    overlay=s.recipe.overlay,
                    corner_badge=s.recipe.corner_badge,
                    size=96,
                )
            )
            item = QListWidgetItem(QIcon(pil_to_qpixmap(img)), f"{s.reason}\n({s.score:.1f})")
            item.setData(Qt.ItemDataRole.UserRole, s.recipe)
            self.list.addItem(item)
        layout.addWidget(self.list, 1)

        box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Apply
        )
        box.accepted.connect(self._accept_choice)
        box.rejected.connect(self.reject)
        box.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(self._apply_choice)
        layout.addWidget(box)

    def _selected_recipe(self) -> IconRecipe | None:
        item = self.list.currentItem()
        if item is None:
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _accept_choice(self) -> None:
        self._chosen = self._selected_recipe()
        if self._chosen is None:
            return
        self.accept()

    def _apply_choice(self) -> None:
        recipe = self._selected_recipe()
        if recipe is None:
            return
        ico = composed_icon_dir() / f"{recipe.fingerprint()}.ico"
        save_ico(compose_folder_icon(recipe), ico)
        apply_folder_icon(self._folder, ico)
        conn = connect()
        try:
            record_folder_mark(
                conn,
                self._folder,
                fingerprint=recipe.fingerprint(),
                recipe=recipe.to_dict(),
                ico_path=ico,
            )
        finally:
            conn.close()
        self._chosen = recipe
        self.accept()

    def chosen_recipe(self) -> IconRecipe | None:
        return self._chosen
