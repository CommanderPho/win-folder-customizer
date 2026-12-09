"""Live folder icon preview widget."""

from __future__ import annotations

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from folder_icon_builder.core.compose import IconRecipe, compose_folder_icon


def pil_to_qpixmap(img: Image.Image) -> QPixmap:
    rgba = img.convert("RGBA")
    data = rgba.tobytes("raw", "RGBA")
    qimg = QImage(data, rgba.width, rgba.height, QImage.Format.Format_RGBA8888)
    return QPixmap.fromImage(qimg.copy())


class IconPreview(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._label = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self._label.setMinimumSize(220, 220)
        self._meta = QLabel("", alignment=Qt.AlignmentFlag.AlignCenter)
        self._meta.setObjectName("Subtitle")
        layout = QVBoxLayout(self)
        layout.addStretch(1)
        layout.addWidget(self._label)
        layout.addWidget(self._meta)
        layout.addStretch(1)
        self._recipe = IconRecipe()
        self.refresh()

    def set_recipe(self, recipe: IconRecipe) -> None:
        self._recipe = recipe
        self.refresh()

    def recipe(self) -> IconRecipe:
        return self._recipe

    def refresh(self) -> None:
        img = compose_folder_icon(IconRecipe(
            color_id=self._recipe.color_id,
            overlay=self._recipe.overlay,
            corner_badge=self._recipe.corner_badge,
            size=256,
            label=self._recipe.label,
        ))
        pix = pil_to_qpixmap(img).scaled(
            200,
            200,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._label.setPixmap(pix)
        parts = [self._recipe.color_id]
        if self._recipe.overlay and self._recipe.overlay.badge_id:
            parts.append(self._recipe.overlay.badge_id)
        if self._recipe.corner_badge:
            parts.append(f"corner:{self._recipe.corner_badge.text}")
        self._meta.setText(" · ".join(parts))
