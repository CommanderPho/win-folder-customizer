"""Folders list with Windows Explorer drag-and-drop support."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent, QPainter
from PySide6.QtWidgets import QListWidget, QStyleOptionViewItem, QWidget

from folder_icon_builder.core.drop_paths import local_folder_paths


def _paths_from_mime(event: QDragEnterEvent | QDragMoveEvent | QDropEvent) -> list[Path]:
    mime = event.mimeData()
    if mime is None or not mime.hasUrls():
        return []
    return local_folder_paths(list(mime.urls()))


class FolderDropList(QListWidget):
    """QListWidget that accepts folder drops from Explorer / Finder / file managers."""

    foldersDropped = Signal(list)  # list[str] absolute paths

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDragDropMode(QListWidget.DragDropMode.DropOnly)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.setDropIndicatorShown(True)
        self.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self._drag_hover = False
        self.setToolTip("Drop folders here from File Explorer, or use + Add")

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if _paths_from_mime(event):
            event.acceptProposedAction()
            self._drag_hover = True
            self.viewport().update()
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if _paths_from_mime(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:  # noqa: ANN001
        self._drag_hover = False
        self.viewport().update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self._drag_hover = False
        self.viewport().update()
        paths = _paths_from_mime(event)
        if not paths:
            event.ignore()
            return
        event.acceptProposedAction()
        self.foldersDropped.emit([str(p.resolve()) for p in paths])

    def paintEvent(self, event) -> None:  # noqa: ANN001
        super().paintEvent(event)
        if self.count() > 0 and not self._drag_hover:
            return
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        opt = QStyleOptionViewItem()
        opt.initFrom(self)
        color = opt.palette.placeholderText().color()
        if self._drag_hover:
            color = opt.palette.highlight().color()
            text = "Drop folders to add them"
        else:
            text = "Drop folders here\nor click + Add"
        painter.setPen(color)
        painter.drawText(
            self.viewport().rect().adjusted(12, 12, -12, -12),
            int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap),
            text,
        )
        painter.end()
