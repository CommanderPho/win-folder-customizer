"""Extract custom folder icons from desktop.ini / IconResource."""

from __future__ import annotations

import configparser
import hashlib
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from folder_icon_builder.core.compose import IconRecipe, OverlaySpec
from folder_icon_builder.core.database import connect, record_folder_mark
from folder_icon_builder.core.ico import png_to_ico, save_ico
from folder_icon_builder.core.packs import _write_manifest, packs_root
from folder_icon_builder.paths import extracted_icon_dir

_ICON_RESOURCE_RE = re.compile(
    r"^\s*IconResource\s*=\s*(?P<path>.+?)(?:,\s*(?P<index>-?\d+))?\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_ICON_FILE_RE = re.compile(
    r"^\s*IconFile\s*=\s*(?P<path>.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_WIN_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")


@dataclass(slots=True)
class ExtractedIcon:
    folder: Path
    source: Path | None
    saved_as: Path | None
    index: int
    ok: bool
    message: str


def _resolve_icon_path(raw: str, folder_path: Path) -> Path:
    """Resolve IconResource/IconFile paths from desktop.ini (Windows or POSIX)."""
    cleaned = raw.strip().strip('"')
    if _WIN_ABS_RE.match(cleaned) or cleaned.startswith("\\\\"):
        return Path(cleaned)
    normalized = cleaned.replace("\\", "/")
    path = Path(normalized)
    if path.is_absolute():
        return path
    return (folder_path / path).resolve()


def read_icon_reference(folder: Path | str) -> tuple[Path | None, int]:
    folder_path = Path(folder)
    ini = folder_path / "desktop.ini"
    if not ini.is_file():
        return None, 0
    text = ini.read_text(encoding="utf-8", errors="ignore")
    # Also try utf-16 which Windows sometimes writes
    if "\x00" in text[:40]:
        text = ini.read_text(encoding="utf-16", errors="ignore")

    match = _ICON_RESOURCE_RE.search(text)
    if match:
        raw = match.group("path").strip().strip('"')
        index = int(match.group("index") or 0)
        return _resolve_icon_path(raw, folder_path), index

    match = _ICON_FILE_RE.search(text)
    if match:
        raw = match.group("path").strip().strip('"')
        path = _resolve_icon_path(raw, folder_path)
        # IconIndex
        idx_match = re.search(r"^\s*IconIndex\s*=\s*(-?\d+)", text, re.I | re.M)
        index = int(idx_match.group(1)) if idx_match else 0
        return path, index

    # configparser fallback
    parser = configparser.ConfigParser(strict=False)
    try:
        parser.read_string(text)
        if parser.has_section(".ShellClassInfo"):
            section = parser[".ShellClassInfo"]
            if "IconResource" in section:
                parts = section["IconResource"].split(",")
                path = _resolve_icon_path(parts[0].strip(), folder_path)
                index = int(parts[1]) if len(parts) > 1 else 0
                return path, index
    except configparser.Error:
        pass
    return None, 0


def default_extract_path(folder: Path | str) -> Path:
    folder_path = Path(folder).resolve()
    safe = _SAFE_NAME_RE.sub("_", folder_path.name).strip("._") or "folder"
    digest = hashlib.sha1(str(folder_path).encode("utf-8")).hexdigest()[:10]
    return extracted_icon_dir() / f"{safe}_{digest}.ico"


def extract_folder_icon(
    folder: Path | str,
    dest: Path | str | None = None,
) -> ExtractedIcon:
    folder_path = Path(folder).resolve()
    if not folder_path.is_dir():
        return ExtractedIcon(folder_path, None, None, 0, False, "Not a directory")

    source, index = read_icon_reference(folder_path)
    if source is None:
        # Common embedded name
        candidate = folder_path / "foldericon.ico"
        if candidate.is_file():
            source, index = candidate, 0
        else:
            return ExtractedIcon(folder_path, None, None, 0, False, "No custom icon found")

    if not source.is_file():
        return ExtractedIcon(folder_path, source, None, index, False, f"Icon missing: {source}")

    out = Path(dest) if dest else default_extract_path(folder_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    try:
        suffix = source.suffix.lower()
        if suffix == ".ico":
            shutil.copy2(source, out)
        elif suffix in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}:
            png_to_ico(source, out)
        else:
            with Image.open(source) as im:
                save_ico(im.convert("RGBA"), out)
        return ExtractedIcon(folder_path, source, out, index, True, "Extracted")
    except OSError as exc:
        return ExtractedIcon(folder_path, source, None, index, False, str(exc))


def add_to_extracted_pack(ico_path: Path | str, *, display_name: str | None = None) -> Path:
    """Copy an extracted .ico into packs/Extracted and refresh its manifest."""
    src = Path(ico_path)
    pack_dir = packs_root() / "Extracted"
    pack_dir.mkdir(parents=True, exist_ok=True)
    stem = display_name or src.stem
    safe = _SAFE_NAME_RE.sub("_", stem).strip("._") or src.stem
    dest = pack_dir / f"{safe}.ico"
    if src.resolve() != dest.resolve():
        shutil.copy2(src, dest)
    _write_manifest(pack_dir, "Extracted")
    return dest


def register_extracted_icon(result: ExtractedIcon) -> None:
    """Record extract in the DB and Extracted pack library."""
    if not result.ok or result.saved_as is None:
        return
    add_to_extracted_pack(result.saved_as, display_name=result.saved_as.stem)
    recipe = IconRecipe(
        color_id="default-yellow",
        overlay=OverlaySpec(image_path=str(result.saved_as), scale=0.55),
        label=f"extracted:{result.folder.name}",
    )
    conn = connect()
    try:
        record_folder_mark(
            conn,
            result.folder,
            fingerprint=recipe.fingerprint(),
            recipe=recipe.to_dict(),
            ico_path=result.saved_as,
            notes="extracted",
        )
    finally:
        conn.close()
