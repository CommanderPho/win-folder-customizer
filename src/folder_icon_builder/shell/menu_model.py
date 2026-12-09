"""Hierarchical Mark Folder context menu model (Folder Marker–style)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from folder_icon_builder.paths import menu_config_path, package_resource

MenuKind = Literal["category", "item", "separator"]


@dataclass(slots=True)
class MenuItem:
    id: str
    name: str
    kind: MenuKind = "item"
    # Recipe fields for leaf items
    color_id: str | None = None
    badge_id: str | None = None
    corner_text: str | None = None
    icon_path: str | None = None  # optional menu glyph .ico
    children: list[MenuItem] = field(default_factory=list)
    category_without_icon: bool = False

    def to_dict(self) -> dict[str, Any]:
        data = {
            "id": self.id,
            "name": self.name,
            "kind": self.kind,
            "color_id": self.color_id,
            "badge_id": self.badge_id,
            "corner_text": self.corner_text,
            "icon_path": self.icon_path,
            "category_without_icon": self.category_without_icon,
            "children": [c.to_dict() for c in self.children],
        }
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MenuItem:
        children = [cls.from_dict(c) for c in data.get("children") or []]
        return cls(
            id=str(data.get("id") or data.get("name") or "item"),
            name=str(data.get("name") or "Item"),
            kind=data.get("kind") or "item",  # type: ignore[arg-type]
            color_id=data.get("color_id"),
            badge_id=data.get("badge_id"),
            corner_text=data.get("corner_text"),
            icon_path=data.get("icon_path"),
            children=children,
            category_without_icon=bool(data.get("category_without_icon", False)),
        )


def default_menu() -> list[MenuItem]:
    bundled = package_resource("default_menu.json")
    if bundled.is_file():
        raw = json.loads(bundled.read_text(encoding="utf-8"))
        return [MenuItem.from_dict(x) for x in raw]
    return _hardcoded_default()


def _hardcoded_default() -> list[MenuItem]:
    dark_colors = MenuItem(
        id="colors-dark",
        name="Dark",
        kind="category",
        children=[
            MenuItem(id=f"c-dark-{n}", name=n.title(), kind="item", color_id=f"dark-{n}")
            for n in (
                "red",
                "orange",
                "brown",
                "lemon",
                "green",
                "azure",
                "blue",
                "pink",
                "violet",
                "white",
                "gray",
                "black",
            )
        ],
    )
    light_colors = MenuItem(
        id="colors-light",
        name="Light",
        kind="category",
        children=[
            MenuItem(id=f"c-light-{n}", name=n.title(), kind="item", color_id=f"light-{n}")
            for n in (
                "red",
                "orange",
                "brown",
                "lemon",
                "green",
                "azure",
                "blue",
                "pink",
                "violet",
                "white",
                "gray",
                "black",
            )
        ],
    )
    return [
        MenuItem(
            id="colors",
            name="Colors",
            kind="category",
            category_without_icon=True,
            children=[dark_colors, light_colors],
        ),
        MenuItem(id="sep1", name="-", kind="separator"),
        MenuItem(id="high", name="High Priority", badge_id="high-priority", color_id="dark-red"),
        MenuItem(id="normal", name="Normal Priority", badge_id="normal-priority", color_id="dark-lemon"),
        MenuItem(id="low", name="Low Priority", badge_id="low-priority", color_id="dark-blue"),
        MenuItem(id="planned", name="Planned Work", badge_id="planned", color_id="light-gray"),
        MenuItem(id="half", name="Half-Done Work", badge_id="half-done", color_id="dark-blue"),
        MenuItem(id="done", name="Done Work", badge_id="done", color_id="dark-green"),
        MenuItem(id="approved", name="Approved", badge_id="approved", color_id="dark-azure"),
        MenuItem(id="pending", name="Pending", badge_id="pending", color_id="dark-lemon"),
        MenuItem(id="rejected", name="Rejected", badge_id="rejected", color_id="dark-red"),
        MenuItem(id="sep2", name="-", kind="separator"),
        MenuItem(id="work", name="Work Files", badge_id="work", color_id="dark-brown"),
        MenuItem(id="private", name="Private Files", badge_id="private", color_id="dark-violet"),
        MenuItem(id="important", name="Important Files", badge_id="important", color_id="dark-orange"),
        MenuItem(id="temp", name="Temp Files", badge_id="temp", color_id="dark-gray"),
        MenuItem(id="sep3", name="-", kind="separator"),
        MenuItem(
            id="suggest",
            name="Suggest Folder Icon…",
            kind="item",
            color_id=None,
            badge_id=None,
            corner_text="SUGGEST",
        ),
        MenuItem(id="open-app", name="Open Folder Icon Builder…", kind="item", corner_text="OPEN"),
    ]


def load_menu(path: Path | None = None) -> list[MenuItem]:
    cfg = path or menu_config_path()
    if cfg.is_file():
        raw = json.loads(cfg.read_text(encoding="utf-8"))
        return [MenuItem.from_dict(x) for x in raw]
    menu = default_menu()
    save_menu(menu, cfg)
    return menu


def save_menu(items: list[MenuItem], path: Path | None = None) -> Path:
    cfg = path or menu_config_path()
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(json.dumps([i.to_dict() for i in items], indent=2), encoding="utf-8")
    return cfg


def iter_leaf_items(items: list[MenuItem], prefix: str = "") -> list[tuple[str, MenuItem]]:
    out: list[tuple[str, MenuItem]] = []
    for item in items:
        key = f"{prefix}/{item.id}" if prefix else item.id
        if item.kind == "separator":
            continue
        if item.kind == "category" or item.children:
            out.extend(iter_leaf_items(item.children, key))
        else:
            out.append((key, item))
    return out
