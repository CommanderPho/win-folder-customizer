"""Import and index publicly available icon packs (PNG/ICO/SVG via raster fallback)."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from folder_icon_builder.paths import data_dir, package_resource

IMAGE_SUFFIXES = {".png", ".ico", ".webp", ".bmp", ".gif", ".jpg", ".jpeg"}


@dataclass(slots=True)
class PackIcon:
    id: str
    name: str
    pack: str
    path: Path
    category: str


def packs_root() -> Path:
    path = data_dir() / "packs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def bundled_packs_readme() -> Path:
    return package_resource("packs/README.md")


def import_pack(source: Path | str, *, name: str | None = None) -> Path:
    """Copy a folder of icons into the local packs library."""
    src = Path(source).resolve()
    if not src.is_dir():
        raise NotADirectoryError(src)
    pack_name = name or src.name
    dest = packs_root() / pack_name
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(
        src,
        dest,
        ignore=shutil.ignore_patterns("*.svg", "*.md", "*.txt", ".git", "node_modules"),
    )
    # Keep SVGs too if present — UI may rasterize with Qt later
    for svg in src.rglob("*.svg"):
        rel = svg.relative_to(src)
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(svg, target)
    _write_manifest(dest, pack_name)
    return dest


def _write_manifest(pack_dir: Path, name: str) -> None:
    icons = []
    for path in sorted(pack_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES | {".svg"}:
            rel = path.relative_to(pack_dir).as_posix()
            icons.append(
                {
                    "id": rel.replace("/", "__").rsplit(".", 1)[0],
                    "name": path.stem.replace("-", " ").replace("_", " ").title(),
                    "path": rel,
                    "category": path.parent.name if path.parent != pack_dir else "root",
                }
            )
    manifest = {"name": name, "icons": icons, "count": len(icons)}
    (pack_dir / "pack.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def list_packs() -> list[str]:
    return sorted(p.name for p in packs_root().iterdir() if p.is_dir())


def list_pack_icons(pack: str | None = None) -> list[PackIcon]:
    root = packs_root()
    packs = [pack] if pack else list_packs()
    out: list[PackIcon] = []
    for name in packs:
        pack_dir = root / name
        manifest_path = pack_dir / "pack.json"
        if manifest_path.is_file():
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            for item in data.get("icons", []):
                path = pack_dir / item["path"]
                if path.suffix.lower() == ".svg":
                    continue  # prefer raster for Pillow compose
                if path.is_file():
                    out.append(
                        PackIcon(
                            id=f"{name}/{item['id']}",
                            name=item["name"],
                            pack=name,
                            path=path,
                            category=item.get("category", "root"),
                        )
                    )
        else:
            for path in sorted(pack_dir.rglob("*")):
                if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                    out.append(
                        PackIcon(
                            id=f"{name}/{path.stem}",
                            name=path.stem,
                            pack=name,
                            path=path,
                            category=path.parent.name,
                        )
                    )
    return out
