"""Main Folder Icon Builder window — compose, apply, extract, sync."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QSplitter,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from folder_icon_builder.core.badges import BUILTIN_BADGES, BadgePosition, render_badge
from folder_icon_builder.core.colors import DEFAULT_COLOR, colors_by_group
from folder_icon_builder.core.compose import IconRecipe, OverlaySpec, compose_folder_icon
from folder_icon_builder.core.corner_badge import (
    DEFAULT_CORNER_BADGE,
    STARTER_PRESETS,
    CornerBadgeConfig,
)
from folder_icon_builder.core.database import connect, list_marks, record_folder_mark
from folder_icon_builder.core.desktop_ini import apply_folder_icon, apply_to_tree, clear_folder_icon
from folder_icon_builder.core.extract import extract_folder_icon, register_extracted_icon
from folder_icon_builder.core.ico import save_ico
from folder_icon_builder.core.packs import import_pack, list_pack_icons
from folder_icon_builder.core.sync import reapply_to_root, register_hierarchy
from folder_icon_builder.paths import composed_icon_dir
from folder_icon_builder.ui.app_icon import qicon
from folder_icon_builder.ui.folder_list import FolderDropList
from folder_icon_builder.ui.pack_download_worker import start_pack_download
from folder_icon_builder.ui.preview import IconPreview, pil_to_qpixmap


class MainWindow(QMainWindow):
    def __init__(self, folders: list[str] | None = None, *, close_to_tray: bool = True) -> None:
        super().__init__()
        self.setWindowTitle("Folder Icon Builder")
        self.setWindowIcon(qicon())
        self.resize(1180, 760)
        self._recipe = IconRecipe(color_id=DEFAULT_COLOR.id)
        self.tray = None
        self.allow_close = False
        self.close_to_tray = close_to_tray
        self._build()
        for f in folders or []:
            self._add_folder(Path(f))
        self._refresh_history()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.close_to_tray and self.tray is not None and not self.allow_close:
            event.ignore()
            self.hide()
            self.tray.icon.showMessage(
                "Folder Icon Builder",
                "Still running in the system tray. Choose Exit to quit.",
                self.windowIcon(),
                2500,
            )
            return
        event.accept()

    def _build(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)

        header = QHBoxLayout()
        brand = QLabel("Folder Icon Builder")
        brand.setObjectName("Brand")
        sub = QLabel("Color folders · BadgeKit overlays · Explorer menus · hierarchy sync")
        sub.setObjectName("Subtitle")
        head_col = QVBoxLayout()
        head_col.addWidget(brand)
        head_col.addWidget(sub)
        header.addLayout(head_col)
        header.addStretch(1)
        self.btn_menu = QPushButton("Customize Menu…")
        self.btn_menu.clicked.connect(self._open_menu_editor)
        self.btn_shell = QPushButton("Install Explorer Menu")
        self.btn_shell.clicked.connect(self._install_shell)
        header.addWidget(self.btn_menu)
        header.addWidget(self.btn_shell)
        outer.addLayout(header)

        split = QSplitter(Qt.Orientation.Horizontal)
        outer.addWidget(split, 1)

        # Left: folders (Explorer drag-and-drop)
        left = QWidget()
        left_l = QVBoxLayout(left)
        folders_label = QLabel("Folders")
        folders_hint = QLabel("Drag folders from Explorer")
        folders_hint.setObjectName("Subtitle")
        left_l.addWidget(folders_label)
        left_l.addWidget(folders_hint)
        self.folder_list = FolderDropList()
        self.folder_list.foldersDropped.connect(self._on_folders_dropped)
        left_l.addWidget(self.folder_list, 1)
        row = QHBoxLayout()
        add_btn = QPushButton("+ Add")
        add_btn.clicked.connect(self._browse_add)
        rem_btn = QPushButton("− Remove")
        rem_btn.clicked.connect(self._remove_selected)
        clear_btn = QPushButton("Clear")
        clear_btn.clicked.connect(self.folder_list.clear)
        row.addWidget(add_btn)
        row.addWidget(rem_btn)
        row.addWidget(clear_btn)
        left_l.addLayout(row)
        extract_btn = QPushButton("Extract Icon from Folder…")
        extract_btn.clicked.connect(self._extract)
        left_l.addWidget(extract_btn)
        split.addWidget(left)

        # Center: preview + overlay controls
        center = QWidget()
        center_l = QVBoxLayout(center)
        self.preview = IconPreview()
        center_l.addWidget(self.preview, 1)

        overlay_box = QGroupBox("Overlay (folder body)")
        form = QFormLayout(overlay_box)
        self.pos_combo = QComboBox()
        for p in BadgePosition:
            self.pos_combo.addItem(p.value, p.value)
        self.pos_combo.setCurrentText(BadgePosition.FRONT.value)
        self.pos_combo.currentIndexChanged.connect(self._on_overlay_changed)
        form.addRow("Position", self.pos_combo)
        self.scale_slider = QSlider(Qt.Orientation.Horizontal)
        self.scale_slider.setRange(15, 70)
        self.scale_slider.setValue(42)
        self.scale_slider.valueChanged.connect(self._on_overlay_changed)
        form.addRow("Scale", self.scale_slider)
        self.off_x = QDoubleSpinBox()
        self.off_x.setRange(-0.25, 0.25)
        self.off_x.setSingleStep(0.01)
        self.off_x.valueChanged.connect(self._on_overlay_changed)
        self.off_y = QDoubleSpinBox()
        self.off_y.setRange(-0.25, 0.25)
        self.off_y.setSingleStep(0.01)
        self.off_y.valueChanged.connect(self._on_overlay_changed)
        form.addRow("Offset X", self.off_x)
        form.addRow("Offset Y", self.off_y)
        clear_ov = QPushButton("Clear Overlay")
        clear_ov.clicked.connect(self._clear_overlay)
        form.addRow(clear_ov)
        center_l.addWidget(overlay_box)

        corner_box = QGroupBox("Corner badge (BadgeKit)")
        cform = QFormLayout(corner_box)
        self.corner_enable = QCheckBox("Enable corner badge")
        self.corner_enable.toggled.connect(self._on_corner_changed)
        cform.addRow(self.corner_enable)
        self.corner_text = QLineEdit("NEW")
        self.corner_text.textChanged.connect(self._on_corner_changed)
        cform.addRow("Text", self.corner_text)
        self.corner_shape = QComboBox()
        for s in ("circle", "rounded-rect", "pill", "ribbon", "banner", "notch"):
            self.corner_shape.addItem(s)
        self.corner_shape.currentIndexChanged.connect(self._on_corner_changed)
        cform.addRow("Shape", self.corner_shape)
        self.corner_corner = QComboBox()
        for c in ("top-right", "top-left", "bottom-right", "bottom-left"):
            self.corner_corner.addItem(c)
        self.corner_corner.currentIndexChanged.connect(self._on_corner_changed)
        cform.addRow("Corner", self.corner_corner)
        self.corner_scale = QSlider(Qt.Orientation.Horizontal)
        self.corner_scale.setRange(18, 55)
        self.corner_scale.setValue(36)
        self.corner_scale.valueChanged.connect(self._on_corner_changed)
        cform.addRow("Scale", self.corner_scale)
        preset_row = QHBoxLayout()
        for name, cfg in STARTER_PRESETS:
            b = QPushButton(name)
            b.clicked.connect(lambda _=False, c=cfg: self._apply_corner_preset(c))
            preset_row.addWidget(b)
        cform.addRow("Presets", preset_row)
        center_l.addWidget(corner_box)
        split.addWidget(center)

        # Right: colors / badges / packs / history
        right = QWidget()
        right_l = QVBoxLayout(right)
        tabs = QTabWidget()
        right_l.addWidget(tabs, 1)

        # Colors tab
        colors_w = QWidget()
        colors_l = QVBoxLayout(colors_w)
        self.color_grid = QGridLayout()
        colors_l.addLayout(self.color_grid)
        colors_l.addStretch(1)
        self._populate_colors()
        tabs.addTab(colors_w, "Colors")

        # Badges tab
        badges_w = QWidget()
        badges_l = QVBoxLayout(badges_w)
        self.badge_list = QListWidget()
        self.badge_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.badge_list.setIconSize(pil_to_qpixmap(render_badge("done", 64)).size())
        self.badge_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.badge_list.setMovement(QListWidget.Movement.Static)
        self.badge_list.setSpacing(8)
        for badge in BUILTIN_BADGES:
            pix = pil_to_qpixmap(render_badge(badge.id, 64))
            item = QListWidgetItem(QIcon(pix), badge.name)
            item.setData(Qt.ItemDataRole.UserRole, badge.id)
            self.badge_list.addItem(item)
        self.badge_list.itemClicked.connect(self._on_badge_clicked)
        badges_l.addWidget(self.badge_list)
        tabs.addTab(badges_w, "Badges")

        # Packs tab
        packs_w = QWidget()
        packs_l = QVBoxLayout(packs_w)
        pack_btns = QHBoxLayout()
        import_btn = QPushButton("Import Pack…")
        import_btn.clicked.connect(self._import_pack)
        self.download_packs_btn = QPushButton("Download free packs")
        self.download_packs_btn.clicked.connect(self._download_free_packs)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self._refresh_packs)
        pack_btns.addWidget(import_btn)
        pack_btns.addWidget(self.download_packs_btn)
        pack_btns.addWidget(refresh_btn)
        packs_l.addLayout(pack_btns)
        self._pack_download_thread = None
        self.pack_list = QListWidget()
        self.pack_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.pack_list.setIconSize(pil_to_qpixmap(render_badge("star", 48)).size())
        self.pack_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.pack_list.itemClicked.connect(self._on_pack_icon)
        packs_l.addWidget(self.pack_list)
        tabs.addTab(packs_w, "Packs")
        self._refresh_packs()

        # History / sync
        hist_w = QWidget()
        hist_l = QVBoxLayout(hist_w)
        self.history_list = QListWidget()
        hist_l.addWidget(self.history_list, 1)
        sync_row = QHBoxLayout()
        self.sync_target = QLineEdit()
        self.sync_target.setPlaceholderText("Target hierarchy root…")
        browse_sync = QPushButton("Browse")
        browse_sync.clicked.connect(self._browse_sync_target)
        sync_btn = QPushButton("Re-apply Tracked Icons")
        sync_btn.clicked.connect(self._sync)
        reg_btn = QPushButton("Register as Root")
        reg_btn.clicked.connect(self._register_root)
        sync_row.addWidget(self.sync_target, 1)
        sync_row.addWidget(browse_sync)
        hist_l.addLayout(sync_row)
        hist_l.addWidget(sync_btn)
        hist_l.addWidget(reg_btn)
        tabs.addTab(hist_w, "History / Sync")

        # Options + apply
        opts = QGroupBox("Options")
        opts_l = QVBoxLayout(opts)
        self.opt_dist = QCheckBox("Make customized folder distributable")
        self.opt_dist.setChecked(False)
        self.opt_dist.setToolTip(
            "Copy the icon into the folder and set System attributes so it travels "
            "with the folder. Off by default — better for Dropbox/synced folders."
        )
        self.opt_sub = QCheckBox("Apply selected icon for all subfolders")
        opts_l.addWidget(self.opt_dist)
        opts_l.addWidget(self.opt_sub)
        right_l.addWidget(opts)

        actions = QHBoxLayout()
        suggest_btn = QPushButton("Suggest…")
        suggest_btn.clicked.connect(self._suggest_selected)
        apply_btn = QPushButton("Apply")
        apply_btn.setObjectName("Primary")
        apply_btn.clicked.connect(self._apply)
        clear_icon = QPushButton("Clear Icons")
        clear_icon.setObjectName("Danger")
        clear_icon.clicked.connect(self._clear_icons)
        actions.addWidget(suggest_btn)
        actions.addStretch(1)
        actions.addWidget(clear_icon)
        actions.addWidget(apply_btn)
        right_l.addLayout(actions)

        split.addWidget(right)
        split.setSizes([260, 360, 520])
        self.statusBar().showMessage("Ready")
        self._push_recipe()

    def _populate_colors(self) -> None:
        # clear
        while self.color_grid.count():
            item = self.color_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        row = 0
        for group, title in (("dark", "Dark"), ("light", "Light"), ("classic", "Classic")):
            label = QLabel(title)
            label.setObjectName("Subtitle")
            self.color_grid.addWidget(label, row, 0, 1, 6)
            row += 1
            colors = colors_by_group(group) if group != "classic" else [DEFAULT_COLOR]
            col = 0
            for color in colors:
                btn = QToolButton()
                btn.setToolTip(f"{color.group} {color.name}")
                pix = QPixmap(28, 28)
                pix.fill(QColor(color.fill))
                btn.setIcon(QIcon(pix))
                btn.setIconSize(pix.size())
                btn.clicked.connect(lambda _=False, cid=color.id: self._set_color(cid))
                self.color_grid.addWidget(btn, row, col)
                col += 1
                if col >= 6:
                    col = 0
                    row += 1
            if col != 0:
                row += 1

    def _add_folder(self, path: Path) -> None:
        if not path.is_dir():
            return
        resolved = str(path.resolve())
        for i in range(self.folder_list.count()):
            if self.folder_list.item(i).text() == resolved:
                return
        self.folder_list.addItem(resolved)

    def _on_folders_dropped(self, paths: list[str]) -> None:
        added = 0
        for raw in paths:
            path = Path(raw)
            before = self.folder_list.count()
            self._add_folder(path)
            if self.folder_list.count() > before:
                added += 1
        if added:
            self.statusBar().showMessage(f"Added {added} folder(s) from drop")
            self.folder_list.viewport().update()
        else:
            self.statusBar().showMessage("No new folders in drop (files ignored; duplicates skipped)")

    def _browse_add(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Add folder")
        if path:
            self._add_folder(Path(path))

    def _remove_selected(self) -> None:
        for item in self.folder_list.selectedItems():
            self.folder_list.takeItem(self.folder_list.row(item))

    def _selected_folders(self) -> list[Path]:
        items = self.folder_list.selectedItems() or [
            self.folder_list.item(i) for i in range(self.folder_list.count())
        ]
        return [Path(i.text()) for i in items if i is not None]

    def _set_color(self, color_id: str) -> None:
        self._recipe.color_id = color_id
        self._push_recipe()

    def _on_badge_clicked(self, item: QListWidgetItem) -> None:
        badge_id = item.data(Qt.ItemDataRole.UserRole)
        overlay = self._recipe.overlay or OverlaySpec()
        overlay.badge_id = badge_id
        overlay.image_path = None
        overlay.position = self.pos_combo.currentData()
        overlay.scale = self.scale_slider.value() / 100.0
        overlay.offset_x = self.off_x.value()
        overlay.offset_y = self.off_y.value()
        self._recipe.overlay = overlay
        self._push_recipe()

    def _on_pack_icon(self, item: QListWidgetItem) -> None:
        path = item.data(Qt.ItemDataRole.UserRole)
        overlay = self._recipe.overlay or OverlaySpec()
        overlay.image_path = path
        overlay.badge_id = None
        overlay.position = self.pos_combo.currentData()
        overlay.scale = self.scale_slider.value() / 100.0
        overlay.offset_x = self.off_x.value()
        overlay.offset_y = self.off_y.value()
        self._recipe.overlay = overlay
        self._push_recipe()

    def _on_overlay_changed(self) -> None:
        if self._recipe.overlay is None:
            return
        self._recipe.overlay.position = self.pos_combo.currentData()
        self._recipe.overlay.scale = self.scale_slider.value() / 100.0
        self._recipe.overlay.offset_x = self.off_x.value()
        self._recipe.overlay.offset_y = self.off_y.value()
        self._push_recipe()

    def _clear_overlay(self) -> None:
        self._recipe.overlay = None
        self._push_recipe()

    def _apply_corner_preset(self, cfg: CornerBadgeConfig) -> None:
        self.corner_enable.setChecked(True)
        self.corner_text.setText(cfg.text)
        self.corner_shape.setCurrentText(cfg.shape)
        self.corner_corner.setCurrentText(cfg.corner)
        self.corner_scale.setValue(int(cfg.scale * 100))
        self._recipe.corner_badge = CornerBadgeConfig(
            text=cfg.text,
            shape=cfg.shape,  # type: ignore[arg-type]
            corner=cfg.corner,  # type: ignore[arg-type]
            fill=cfg.fill,
            text_color=cfg.text_color,
            stroke=cfg.stroke,
            stroke_width=cfg.stroke_width,
            scale=cfg.scale,
            inset=cfg.inset,
            font_weight=cfg.font_weight,
            shadow=cfg.shadow,
        )
        self._push_recipe()

    def _on_corner_changed(self) -> None:
        if not self.corner_enable.isChecked():
            self._recipe.corner_badge = None
            self._push_recipe()
            return
        base = self._recipe.corner_badge or DEFAULT_CORNER_BADGE
        self._recipe.corner_badge = CornerBadgeConfig(
            text=self.corner_text.text() or "NEW",
            shape=self.corner_shape.currentText(),  # type: ignore[arg-type]
            corner=self.corner_corner.currentText(),  # type: ignore[arg-type]
            fill=base.fill,
            text_color=base.text_color,
            stroke=base.stroke,
            stroke_width=base.stroke_width,
            scale=self.corner_scale.value() / 100.0,
            inset=base.inset,
            font_weight=base.font_weight,
            shadow=base.shadow,
        )
        self._push_recipe()

    def _push_recipe(self) -> None:
        self.preview.set_recipe(self._recipe)

    def _compose_ico(self) -> Path:
        fp = self._recipe.fingerprint()
        out = composed_icon_dir() / f"{fp}.ico"
        save_ico(compose_folder_icon(self._recipe), out)
        return out

    def _apply(self) -> None:
        folders = self._selected_folders()
        if not folders:
            QMessageBox.warning(self, "No folders", "Add at least one folder.")
            return
        ico = self._compose_ico()
        ok_n = 0
        failures: list[str] = []
        conn = connect()
        try:
            for folder in folders:
                folder_ok = False
                if self.opt_sub.isChecked():
                    results = apply_to_tree(folder, ico, distributable=self.opt_dist.isChecked())
                    ok_n += sum(1 for r in results if r.ok)
                    folder_ok = any(r.ok for r in results)
                    for r in results:
                        if not r.ok:
                            failures.append(f"{r.folder}: {r.message}")
                else:
                    result = apply_folder_icon(folder, ico, distributable=self.opt_dist.isChecked())
                    ok_n += int(result.ok)
                    folder_ok = result.ok
                    if not result.ok:
                        failures.append(f"{result.folder}: {result.message}")
                if folder_ok:
                    record_folder_mark(
                        conn,
                        folder,
                        fingerprint=self._recipe.fingerprint(),
                        recipe=self._recipe.to_dict(),
                        ico_path=ico,
                        root=folder if self.opt_sub.isChecked() else folder.parent,
                    )
        finally:
            conn.close()

        note = ""
        if sys.platform != "win32" and ok_n:
            note = " (Explorer refresh is Windows-only)"
        self.statusBar().showMessage(f"Applied to {ok_n} folder(s) · {ico.name}{note}")
        self._refresh_history()
        if ok_n == 0:
            detail = "\n".join(failures) if failures else "No folders were updated."
            QMessageBox.warning(self, "Apply failed", detail)
        elif failures:
            QMessageBox.warning(
                self,
                "Apply partially failed",
                f"Updated {ok_n} folder(s), but some failed:\n" + "\n".join(failures[:12]),
            )

    def _clear_icons(self) -> None:
        for folder in self._selected_folders():
            clear_folder_icon(folder)
        self.statusBar().showMessage("Cleared custom icons")

    def _extract(self) -> None:
        folders = self._selected_folders()
        if not folders:
            path = QFileDialog.getExistingDirectory(self, "Folder to extract icon from")
            if not path:
                return
            folders = [Path(path)]
            self._add_folder(folders[0])
        result = extract_folder_icon(folders[0])
        if result.ok:
            register_extracted_icon(result)
            self._refresh_packs()
            self._refresh_history()
            self.statusBar().showMessage(f"Extracted → {result.saved_as}")
        else:
            QMessageBox.warning(self, "Extract failed", result.message)

    def _suggest_selected(self) -> None:
        folders = self._selected_folders()
        if not folders:
            QMessageBox.information(self, "Suggest", "Select a folder first.")
            return
        from folder_icon_builder.ui.suggest_dialog import SuggestDialog

        dlg = SuggestDialog(folders[0], parent=self)
        if dlg.exec():
            recipe = dlg.chosen_recipe()
            if recipe:
                self._recipe = recipe
                self._push_recipe()

    def _import_pack(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Import icon pack folder")
        if not path:
            return
        dest = import_pack(path)
        self.statusBar().showMessage(f"Imported pack → {dest}")
        self._refresh_packs()

    def _download_free_packs(self) -> None:
        if self._pack_download_thread is not None and self._pack_download_thread.isRunning():
            self.statusBar().showMessage("Pack download already in progress…")
            return
        self.download_packs_btn.setEnabled(False)
        self.statusBar().showMessage("Downloading free icon packs…")
        thread, worker = start_pack_download(force=False, parent=self)
        self._pack_download_thread = thread
        worker.progress.connect(lambda msg: self.statusBar().showMessage(msg))
        worker.finished.connect(self._on_pack_download_finished)
        worker.failed.connect(self._on_pack_download_failed)
        thread.start()

    def _on_pack_download_finished(self, count: int) -> None:
        self.download_packs_btn.setEnabled(True)
        self._pack_download_thread = None
        self._refresh_packs()
        self.statusBar().showMessage(f"Downloaded {count} free pack(s)")

    def _on_pack_download_failed(self, message: str) -> None:
        self.download_packs_btn.setEnabled(True)
        self._pack_download_thread = None
        QMessageBox.warning(self, "Pack download failed", message)
        self.statusBar().showMessage("Pack download failed")

    def _refresh_packs(self) -> None:
        self.pack_list.clear()
        for icon in list_pack_icons():
            try:
                from PIL import Image

                img = Image.open(icon.path).convert("RGBA")
                img.thumbnail((48, 48))
                pix = pil_to_qpixmap(img)
            except OSError:
                continue
            item = QListWidgetItem(QIcon(pix), icon.name)
            item.setData(Qt.ItemDataRole.UserRole, str(icon.path))
            self.pack_list.addItem(item)

    def _refresh_history(self) -> None:
        self.history_list.clear()
        conn = connect()
        try:
            for mark in list_marks(conn, limit=200):
                self.history_list.addItem(f"{mark.name}  ·  {mark.fingerprint}  ·  {mark.path}")
        finally:
            conn.close()

    def _browse_sync_target(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Target hierarchy root")
        if path:
            self.sync_target.setText(path)

    def _sync(self) -> None:
        target = self.sync_target.text().strip()
        if not target:
            QMessageBox.warning(self, "Sync", "Choose a target root.")
            return
        results = reapply_to_root(target)
        ok = sum(1 for r in results if r.ok)
        self.statusBar().showMessage(f"Sync: {ok}/{len(results)} applied")
        self._refresh_history()

    def _register_root(self) -> None:
        target = self.sync_target.text().strip()
        if not target:
            return
        label = Path(target).name
        register_hierarchy(label, target)
        self.statusBar().showMessage(f"Registered hierarchy '{label}'")

    def _open_menu_editor(self) -> None:
        from folder_icon_builder.ui.menu_editor import MenuEditorDialog

        MenuEditorDialog(self).exec()

    def _install_shell(self) -> None:
        try:
            from folder_icon_builder.shell.registry import install_context_menu

            keys = install_context_menu()
            QMessageBox.information(
                self,
                "Explorer menu",
                f"Installed Customize Icon menu ({len(keys)} registry keys).\n"
                "Right-click any folder in Explorer to use it.",
            )
        except RuntimeError as exc:
            QMessageBox.warning(self, "Windows only", str(exc))
