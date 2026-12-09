"""Mark Folder menu customizer (Folder Marker–style tree + properties)."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from folder_icon_builder.core.badges import BUILTIN_BADGES, render_badge
from folder_icon_builder.core.colors import FOLDER_COLORS
from folder_icon_builder.core.compose import IconRecipe, compose_folder_icon
from folder_icon_builder.shell.menu_icons import menu_item_to_recipe
from folder_icon_builder.shell.menu_model import MenuItem, default_menu, load_menu, save_menu
from folder_icon_builder.shell.registry import install_context_menu
from folder_icon_builder.ui.app_icon import qicon
from folder_icon_builder.ui.preview import pil_to_qpixmap

_TREE_ICON_SIZE = 28


class MenuEditorDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Customize Icon menu")
        self.resize(900, 620)
        self._items = load_menu()
        self._icon_cache: dict[str, QIcon] = {}
        self._build()
        self._reload_tree()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        split = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(split, 1)

        left = QWidget()
        left_l = QVBoxLayout(left)
        left_l.addWidget(QLabel("Menu Items:"))
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIconSize(QSize(_TREE_ICON_SIZE, _TREE_ICON_SIZE))
        self.tree.currentItemChanged.connect(self._on_select)
        left_l.addWidget(self.tree, 1)
        split.addWidget(left)

        right = QWidget()
        right_l = QVBoxLayout(right)
        btns = QHBoxLayout()
        for text, slot in (
            ("↑", self._move_up),
            ("↓", self._move_down),
            ("Add Item", self._add_item),
            ("Add Subitem", self._add_subitem),
            ("Add Separator", self._add_separator),
            ("Delete", self._delete),
        ):
            b = QPushButton(text)
            b.clicked.connect(slot)
            btns.addWidget(b)
        right_l.addLayout(btns)

        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.name_edit.textChanged.connect(self._write_props)
        form.addRow("Item Name", self.name_edit)
        self.color_combo = QComboBox()
        self.color_combo.addItem("(none)", None)
        for c in FOLDER_COLORS:
            self.color_combo.addItem(f"{c.group}/{c.name}", c.id)
        self.color_combo.currentIndexChanged.connect(self._write_props)
        form.addRow("Color", self.color_combo)
        self.no_icon = QCheckBox("Category Without Icon")
        self.no_icon.toggled.connect(self._write_props)
        form.addRow(self.no_icon)
        right_l.addLayout(form)

        right_l.addWidget(QLabel("Badge"))
        self.badge_list = QListWidget()
        self.badge_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.badge_list.setIconSize(pil_to_qpixmap(render_badge("done", 48)).size())
        self.badge_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        none_item = QListWidgetItem("(none)")
        none_item.setData(Qt.ItemDataRole.UserRole, None)
        self.badge_list.addItem(none_item)
        for badge in BUILTIN_BADGES:
            item = QListWidgetItem(QIcon(pil_to_qpixmap(render_badge(badge.id, 48))), badge.name)
            item.setData(Qt.ItemDataRole.UserRole, badge.id)
            self.badge_list.addItem(item)
        self.badge_list.itemClicked.connect(self._on_badge)
        right_l.addWidget(self.badge_list, 1)
        split.addWidget(right)
        split.setSizes([320, 560])

        box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.RestoreDefaults
            | QDialogButtonBox.StandardButton.Cancel
        )
        install_btn = box.addButton("Save & Install", QDialogButtonBox.ButtonRole.AcceptRole)
        box.rejected.connect(self.reject)
        box.button(QDialogButtonBox.StandardButton.Save).clicked.connect(self._save)
        box.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(self._reset)
        install_btn.clicked.connect(self._save_install)
        layout.addWidget(box)

    def _icon_for_node(self, node: MenuItem) -> QIcon:
        if node.kind == "separator" or node.kind == "category" or node.children:
            return QIcon()
        if node.id in {"suggest", "open-app"} or (node.corner_text or "") in {"SUGGEST", "OPEN"}:
            return qicon()
        recipe = menu_item_to_recipe(node)
        if recipe is None:
            return QIcon()
        # Cache by recipe content at preview size (fingerprint includes size)
        preview = IconRecipe(
            color_id=recipe.color_id,
            overlay=recipe.overlay,
            corner_badge=recipe.corner_badge,
            size=_TREE_ICON_SIZE,
            label=recipe.label,
        )
        key = preview.fingerprint()
        cached = self._icon_cache.get(key)
        if cached is not None:
            return cached
        icon = QIcon(pil_to_qpixmap(compose_folder_icon(preview)))
        self._icon_cache[key] = icon
        return icon

    def _apply_tree_icon(self, item: QTreeWidgetItem, node: MenuItem) -> None:
        item.setIcon(0, self._icon_for_node(node))

    def _reload_tree(self) -> None:
        self.tree.clear()

        def add_nodes(parent: QTreeWidgetItem | QTreeWidget, nodes: list[MenuItem]) -> None:
            for node in nodes:
                label = node.name if node.kind != "separator" else "────────"
                item = QTreeWidgetItem(parent, [label])
                item.setData(0, Qt.ItemDataRole.UserRole, node)
                self._apply_tree_icon(item, node)
                if node.children:
                    add_nodes(item, node.children)
                    item.setExpanded(True)

        add_nodes(self.tree, self._items)

    def _current_menu_item(self) -> MenuItem | None:
        item = self.tree.currentItem()
        if item is None:
            return None
        return item.data(0, Qt.ItemDataRole.UserRole)

    def _on_select(self, current: QTreeWidgetItem | None, _prev: QTreeWidgetItem | None) -> None:
        node = current.data(0, Qt.ItemDataRole.UserRole) if current else None
        if node is None:
            return
        self.name_edit.blockSignals(True)
        self.color_combo.blockSignals(True)
        self.no_icon.blockSignals(True)
        self.name_edit.setText(node.name)
        idx = self.color_combo.findData(node.color_id)
        self.color_combo.setCurrentIndex(max(0, idx))
        self.no_icon.setChecked(node.category_without_icon)
        self.name_edit.blockSignals(False)
        self.color_combo.blockSignals(False)
        self.no_icon.blockSignals(False)

    def _write_props(self) -> None:
        node = self._current_menu_item()
        item = self.tree.currentItem()
        if node is None or item is None:
            return
        node.name = self.name_edit.text() or node.name
        node.color_id = self.color_combo.currentData()
        node.category_without_icon = self.no_icon.isChecked()
        item.setText(0, node.name if node.kind != "separator" else "────────")
        self._apply_tree_icon(item, node)

    def _on_badge(self, list_item: QListWidgetItem) -> None:
        node = self._current_menu_item()
        item = self.tree.currentItem()
        if node is None or node.kind == "separator":
            return
        node.badge_id = list_item.data(Qt.ItemDataRole.UserRole)
        if item is not None:
            self._apply_tree_icon(item, node)

    def _siblings_and_index(self) -> tuple[list[MenuItem], int] | None:
        item = self.tree.currentItem()
        if item is None:
            return None
        parent_item = item.parent()
        if parent_item is None:
            siblings = self._items
            index = self.tree.indexOfTopLevelItem(item)
        else:
            parent_node: MenuItem = parent_item.data(0, Qt.ItemDataRole.UserRole)
            siblings = parent_node.children
            index = parent_item.indexOfChild(item)
        return siblings, index

    def _move_up(self) -> None:
        info = self._siblings_and_index()
        if not info:
            return
        siblings, index = info
        if index <= 0:
            return
        siblings[index - 1], siblings[index] = siblings[index], siblings[index - 1]
        self._reload_tree()

    def _move_down(self) -> None:
        info = self._siblings_and_index()
        if not info:
            return
        siblings, index = info
        if index < 0 or index >= len(siblings) - 1:
            return
        siblings[index + 1], siblings[index] = siblings[index], siblings[index + 1]
        self._reload_tree()

    def _add_item(self) -> None:
        self._items.append(MenuItem(id=f"item-{len(self._items)}", name="New Item", color_id="dark-blue"))
        self._reload_tree()

    def _add_subitem(self) -> None:
        node = self._current_menu_item()
        if node is None:
            return
        node.kind = "category"
        node.children.append(
            MenuItem(id=f"{node.id}-child-{len(node.children)}", name="New Subitem", color_id="dark-green")
        )
        self._reload_tree()

    def _add_separator(self) -> None:
        self._items.append(MenuItem(id=f"sep-{len(self._items)}", name="-", kind="separator"))
        self._reload_tree()

    def _delete(self) -> None:
        info = self._siblings_and_index()
        if not info:
            return
        siblings, index = info
        if 0 <= index < len(siblings):
            siblings.pop(index)
            self._reload_tree()

    def _save(self) -> None:
        save_menu(self._items)
        self.accept()

    def _save_install(self) -> None:
        save_menu(self._items)
        try:
            install_context_menu(menu=self._items)
            QMessageBox.information(self, "Installed", "Menu saved and Explorer verbs updated.")
            self.accept()
        except RuntimeError as exc:
            QMessageBox.warning(self, "Saved locally", f"{exc}\nMenu JSON was still saved.")
            self.accept()

    def _reset(self) -> None:
        self._items = default_menu()
        self._reload_tree()
