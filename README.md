# Win Folder Customizer

Windows folder icon studio with live composition, Explorer **Customize Icon** context menus, BadgeKit-style corner badges, overlay packs, SQLite tracking, hierarchy sync, and filename-based suggestions.

**Repository:** https://github.com/CommanderPho/win-folder-customizer

Inspired by Folder Marker’s workflow, [BadgeKit](https://badgekit.apps.grok.bot/) corner badges, [FolderArt](https://github.com/christianvmm/folderart) folder overlays, and patterns from [PhoFilesystemIconHelper](https://github.com/CommanderPho/PhoFilesystemIconHelper).

## Features

- **Compose** colored folder icons with glyph overlays (position / scale / offset) and BadgeKit corner badges (circle, rounded rect, pill, ribbon, banner, notch)
- **Apply / clear** icons via `desktop.ini` (local by default; optional distributable System attributes)
- **Extract** custom icons already on folders into app data (and the **Extracted** pack + DB)
- **Track** every apply in a local SQLite database (recipe fingerprint, relative path, history)
- **Sync** the same icon choices onto another copy of a hierarchy
- **Suggest** icons from folder name/path tokens + your past choices (context menu or watcher)
- **Explorer menu** — cascading static HKCU verbs (instant open; process starts only on click)
- **Menu customizer** — edit the Customize Icon tree like Folder Marker’s menu window
- **Download free packs** (Lucide, Bootstrap Icons) or import PNG/ICO overlays

## Requirements

- Python 3.12+
- Windows for Explorer context menus and live Explorer refresh (core compose/DB works on Linux/macOS)

## Install

```bash
git clone https://github.com/CommanderPho/win-folder-customizer.git
cd win-folder-customizer
uv sync
```

## Run

```bash
# Main studio
uv run fib gui
# Quit on window close instead of staying in the system tray
uv run fib gui --no-close-to-tray

# Suggest icons for a path
uv run fib suggest --path "D:\Work\temp_project" --ui

# Apply a color + badge
uv run fib apply --path "D:\Work\temp_project" --color dark-blue --badge work

# Install / remove Explorer Customize Icon menu (Windows)
uv run fib menu install
uv run fib menu uninstall
uv run fib menu edit

# Download curated free packs (Lucide + Bootstrap Icons → PNG)
uv run fib packs download

# Import a free icon pack folder
uv run fib packs import path\to\icons --name Qlementine

# Extract a folder icon into app data (no save dialog)
uv run fib extract --path "D:\Work\temp_project"

# Re-apply tracked icons onto another hierarchy copy
uv run fib sync --register MyTree --target "D:\Copy\MyTree"
uv run fib sync --target "E:\Backup\MyTree" --from-label MyTree
```

## Explorer context menu

After `fib menu install`, right-click a folder:

- **Customize Icon** → Colors (Dark/Light) → swatches
- Priority / status / type presets
- **Suggest Folder Icon…**
- **Open Folder Icon Builder…**

Menus are cascading registry verbs under `HKCU\Software\Classes\Directory\shell\…` — Explorer paints them without loading Python until you click a leaf. Customize the tree with **Customize Menu…** in the app or `fib menu edit`.

## Architecture

| Piece | Role |
| --- | --- |
| `core/compose.py` | Folder base + overlay + corner badge |
| `core/corner_badge.py` | BadgeKit drawing model (Pillow port) |
| `core/desktop_ini.py` | Apply/clear via `desktop.ini` / attributes / shell icon refresh |
| `core/database.py` | Recipes, folder marks, choice history, watch roots |
| `core/suggestions.py` | Keyword rules + history scoring |
| `core/sync.py` | Re-apply by relative path across hierarchy copies |
| `shell/registry.py` | Fast cascading Explorer verbs |
| `ui/` | PySide6 studio, menu editor, suggestion picker |

## Icon packs

Bundled procedural badges cover status/type glyphs. Use **Download free packs** in the Packs tab (or `fib packs download`) for Lucide + Bootstrap Icons. You can also import public sets:

- [Qlementine Icons](https://github.com/oclero/qlementine-icons) (MIT)
- PNG exports from Lucide / Material Symbols
- FolderArt’s small brand SVGs (rasterize to PNG first)

```bash
uv run fib packs download
uv run fib packs import ~/icons/qlementine-png --name Qlementine
```

## Tests

```bash
uv run pytest
```
