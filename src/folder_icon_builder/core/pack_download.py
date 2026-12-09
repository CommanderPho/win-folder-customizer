"""Download and install curated free icon packs into the local packs library."""

from __future__ import annotations

import io
import shutil
import tempfile
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from folder_icon_builder.core.packs import _write_manifest, packs_root
from folder_icon_builder.paths import cache_dir

ProgressFn = Callable[[str], None]


@dataclass(frozen=True, slots=True)
class PackCatalogEntry:
    id: str
    name: str
    license: str
    zip_url: str
    # Glob relative to the extracted zip root (after the top-level folder)
    svg_glob: str
    homepage: str


# Pinned release archives (ISC / MIT).
PACK_CATALOG: tuple[PackCatalogEntry, ...] = (
    PackCatalogEntry(
        id="Lucide",
        name="Lucide",
        license="ISC",
        zip_url="https://github.com/lucide-icons/lucide/archive/refs/tags/0.469.0.zip",
        svg_glob="icons/*.svg",
        homepage="https://lucide.dev",
    ),
    PackCatalogEntry(
        id="BootstrapIcons",
        name="Bootstrap Icons",
        license="MIT",
        zip_url="https://github.com/twbs/icons/archive/refs/tags/v1.11.3.zip",
        svg_glob="icons/*.svg",
        homepage="https://icons.getbootstrap.com",
    ),
)


def download_cache_dir() -> Path:
    path = cache_dir() / "pack_downloads"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _progress(cb: ProgressFn | None, message: str) -> None:
    if cb:
        cb(message)


def _download_zip(url: str, dest: Path, progress: ProgressFn | None = None) -> Path:
    _progress(progress, f"Downloading {dest.name}…")
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "FolderIconBuilder/0.1 (+https://github.com/CommanderPho/win-folder-customizer)"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = resp.read()
    dest.write_bytes(data)
    return dest


def _extract_matching_svgs(zip_path: Path, pattern_suffix: str) -> list[tuple[str, bytes]]:
    """Return (relative_name, svg_bytes) for SVGs matching …/icons/*.svg inside the archive."""
    out: list[tuple[str, bytes]] = []
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/")
            # Match */icons/*.svg (ignore nested junk)
            parts = name.split("/")
            if len(parts) < 2:
                continue
            if parts[-2] != "icons":
                continue
            if not parts[-1].lower().endswith(".svg"):
                continue
            # Skip macOS junk
            if "__MACOSX" in parts or parts[-1].startswith("."):
                continue
            out.append((parts[-1], zf.read(info)))
    out.sort(key=lambda t: t[0].lower())
    return out


def _rasterize_svg_qt(svg_bytes: bytes, size: int) -> bytes | None:
    try:
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
        from PySide6.QtGui import QGuiApplication, QImage, QPainter
        from PySide6.QtSvg import QSvgRenderer
    except Exception:
        return None

    app = QGuiApplication.instance()
    owns_app = False
    if app is None:
        import os
        import sys

        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            app = QGuiApplication(sys.argv[:1] or ["fib-pack-download"])
            owns_app = True
        except Exception:
            return None

    try:
        renderer = QSvgRenderer(QByteArray(svg_bytes))
        if not renderer.isValid():
            return None
        image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        renderer.render(painter)
        painter.end()
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        return bytes(buffer.data())
    except Exception:
        return None
    finally:
        if owns_app and app is not None:
            app.quit()


def _rasterize_svg_pillow_fallback(svg_bytes: bytes, size: int) -> bytes:
    """Simple letter-tile fallback when Qt SVG is unavailable (CI / headless)."""
    import re

    from PIL import Image, ImageDraw, ImageFont

    text = "?"
    match = re.search(rb'id="([^"]+)"', svg_bytes) or re.search(rb"<title>([^<]+)</title>", svg_bytes)
    if match:
        raw = match.group(1).decode("utf-8", errors="ignore")
        text = (raw[:2] or "?").upper()

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    margin = max(2, size // 16)
    draw.rounded_rectangle(
        (margin, margin, size - margin, size - margin),
        radius=size // 8,
        fill=(15, 118, 110, 230),
    )
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", size=size // 3)
    except OSError:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((size - tw) / 2, (size - th) / 2 - size * 0.04), text, fill=(255, 255, 255, 255), font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def rasterize_svg_to_png(svg_bytes: bytes, size: int = 128) -> bytes | None:
    """Rasterize SVG to PNG using Qt when available, else a Pillow tile fallback."""
    png = _rasterize_svg_qt(svg_bytes, size)
    if png is not None:
        return png
    try:
        return _rasterize_svg_pillow_fallback(svg_bytes, size)
    except Exception:
        return None


def install_svgs_as_pack(
    pack_name: str,
    svgs: list[tuple[str, bytes]],
    *,
    size: int = 128,
    progress: ProgressFn | None = None,
    max_icons: int | None = None,
) -> Path:
    """Rasterize SVG bytes into packs_root()/pack_name and write pack.json."""
    dest = packs_root() / pack_name
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)

    items = svgs if max_icons is None else svgs[:max_icons]
    total = len(items)
    written = 0
    for i, (filename, svg_bytes) in enumerate(items, start=1):
        if i == 1 or i % 50 == 0 or i == total:
            _progress(progress, f"Rasterizing {pack_name} ({i}/{total})…")
        png = rasterize_svg_to_png(svg_bytes, size=size)
        stem = Path(filename).stem
        if png is None:
            # Keep SVG as last resort (UI prefers PNG; still useful for Qt later)
            (dest / f"{stem}.svg").write_bytes(svg_bytes)
            continue
        (dest / f"{stem}.png").write_bytes(png)
        written += 1

    _write_manifest(dest, pack_name)
    _progress(progress, f"{pack_name}: {written} PNG icons")
    return dest


def pack_already_installed(pack_id: str) -> bool:
    manifest = packs_root() / pack_id / "pack.json"
    return manifest.is_file()


def download_and_install_pack(
    entry: PackCatalogEntry,
    *,
    force: bool = False,
    progress: ProgressFn | None = None,
    max_icons: int | None = None,
) -> Path:
    dest_pack = packs_root() / entry.id
    if pack_already_installed(entry.id) and not force:
        _progress(progress, f"{entry.name} already installed — skipped")
        return dest_pack

    zip_path = download_cache_dir() / f"{entry.id}.zip"
    if force or not zip_path.is_file() or zip_path.stat().st_size < 1000:
        try:
            _download_zip(entry.zip_url, zip_path, progress=progress)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise RuntimeError(f"Failed to download {entry.name}: {exc}") from exc

    _progress(progress, f"Extracting {entry.name}…")
    try:
        svgs = _extract_matching_svgs(zip_path, entry.svg_glob)
    except zipfile.BadZipFile as exc:
        zip_path.unlink(missing_ok=True)
        raise RuntimeError(f"Corrupt zip for {entry.name}: {exc}") from exc

    if not svgs:
        raise RuntimeError(f"No SVG icons found in {entry.name} archive")

    return install_svgs_as_pack(
        entry.id,
        svgs,
        progress=progress,
        max_icons=max_icons,
    )


def download_free_packs(
    *,
    force: bool = False,
    progress: ProgressFn | None = None,
    max_icons: int | None = None,
) -> list[Path]:
    """Download and install every catalog pack. Returns pack directories."""
    results: list[Path] = []
    errors: list[str] = []
    for entry in PACK_CATALOG:
        try:
            results.append(
                download_and_install_pack(
                    entry,
                    force=force,
                    progress=progress,
                    max_icons=max_icons,
                )
            )
        except RuntimeError as exc:
            errors.append(str(exc))
            _progress(progress, str(exc))
    if not results and errors:
        raise RuntimeError("; ".join(errors))
    _progress(progress, f"Done: {len(results)} pack(s)")
    return results


def install_pack_from_zip_bytes(
    pack_name: str,
    zip_bytes: bytes,
    *,
    progress: ProgressFn | None = None,
    max_icons: int | None = None,
) -> Path:
    """Test helper: install from an in-memory zip with icons/*.svg entries."""
    with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
        tmp.write(zip_bytes)
        tmp_path = Path(tmp.name)
    try:
        svgs = _extract_matching_svgs(tmp_path, "icons/*.svg")
        return install_svgs_as_pack(
            pack_name,
            svgs,
            progress=progress,
            max_icons=max_icons,
        )
    finally:
        tmp_path.unlink(missing_ok=True)
