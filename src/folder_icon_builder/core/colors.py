"""Built-in folder color palette (dark / light variants)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FolderColor:
    id: str
    name: str
    group: str  # "dark" | "light"
    fill: str
    shade: str
    tab: str
    outline: str = "#1A1A1A"


# Matches the classic Folder Marker color menu closely.
FOLDER_COLORS: tuple[FolderColor, ...] = (
    # Dark
    FolderColor("dark-red", "Red", "dark", "#C62828", "#8E0000", "#E57373"),
    FolderColor("dark-orange", "Orange", "dark", "#EF6C00", "#B53D00", "#FFB74D"),
    FolderColor("dark-brown", "Brown", "dark", "#6D4C41", "#3E2723", "#A1887F"),
    FolderColor("dark-lemon", "Lemon", "dark", "#F9A825", "#C17900", "#FFE082"),
    FolderColor("dark-green", "Green", "dark", "#2E7D32", "#1B5E20", "#81C784"),
    FolderColor("dark-azure", "Azure", "dark", "#00838F", "#004D40", "#4DD0E1"),
    FolderColor("dark-blue", "Blue", "dark", "#1565C0", "#0D47A1", "#64B5F6"),
    FolderColor("dark-pink", "Pink", "dark", "#AD1457", "#880E4F", "#F48FB1"),
    FolderColor("dark-violet", "Violet", "dark", "#6A1B9A", "#4A148C", "#CE93D8"),
    FolderColor("dark-white", "White", "dark", "#ECEFF1", "#B0BEC5", "#FFFFFF", "#546E7A"),
    FolderColor("dark-gray", "Gray", "dark", "#546E7A", "#37474F", "#90A4AE"),
    FolderColor("dark-black", "Black", "dark", "#263238", "#000000", "#546E7A"),
    # Light
    FolderColor("light-red", "Red", "light", "#EF9A9A", "#E57373", "#FFCDD2"),
    FolderColor("light-orange", "Orange", "light", "#FFCC80", "#FFB74D", "#FFE0B2"),
    FolderColor("light-brown", "Brown", "light", "#BCAAA4", "#A1887F", "#D7CCC8"),
    FolderColor("light-lemon", "Lemon", "light", "#FFF59D", "#FFEE58", "#FFF9C4"),
    FolderColor("light-green", "Green", "light", "#A5D6A7", "#81C784", "#C8E6C9"),
    FolderColor("light-azure", "Azure", "light", "#80DEEA", "#4DD0E1", "#B2EBF2"),
    FolderColor("light-blue", "Blue", "light", "#90CAF9", "#64B5F6", "#BBDEFB"),
    FolderColor("light-pink", "Pink", "light", "#F48FB1", "#F06292", "#F8BBD0"),
    FolderColor("light-violet", "Violet", "light", "#CE93D8", "#BA68C8", "#E1BEE7"),
    FolderColor("light-white", "White", "light", "#FAFAFA", "#EEEEEE", "#FFFFFF", "#9E9E9E"),
    FolderColor("light-gray", "Gray", "light", "#B0BEC5", "#90A4AE", "#CFD8DC"),
    FolderColor("light-black", "Black", "light", "#78909C", "#607D8B", "#90A4AE"),
)

# Classic Windows yellow as default.
DEFAULT_COLOR = FolderColor(
    "default-yellow",
    "Yellow",
    "classic",
    "#F4C430",
    "#D4A017",
    "#FFE082",
)


def get_color(color_id: str) -> FolderColor:
    if color_id == DEFAULT_COLOR.id:
        return DEFAULT_COLOR
    for color in FOLDER_COLORS:
        if color.id == color_id:
            return color
    raise KeyError(f"Unknown folder color: {color_id}")


def colors_by_group(group: str) -> list[FolderColor]:
    return [c for c in FOLDER_COLORS if c.group == group]
