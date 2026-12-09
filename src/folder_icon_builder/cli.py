"""Command-line interface used by Explorer verbs and scripting."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from folder_icon_builder import __version__
from folder_icon_builder.core.compose import IconRecipe, OverlaySpec, compose_folder_icon
from folder_icon_builder.core.corner_badge import CornerBadgeConfig
from folder_icon_builder.core.database import connect, list_marks, record_folder_mark
from folder_icon_builder.core.desktop_ini import apply_folder_icon, apply_to_tree, clear_folder_icon
from folder_icon_builder.core.extract import extract_folder_icon, register_extracted_icon
from folder_icon_builder.core.ico import save_ico
from folder_icon_builder.core.pack_download import download_free_packs
from folder_icon_builder.core.packs import import_pack, list_pack_icons, list_packs
from folder_icon_builder.core.suggestions import suggest_icons
from folder_icon_builder.core.sync import reapply_to_root, register_hierarchy
from folder_icon_builder.paths import composed_icon_dir
from folder_icon_builder.shell.menu_model import load_menu
from folder_icon_builder.shell.registry import (
    export_menu_preview,
    install_context_menu,
    uninstall_context_menu,
)


def _recipe_from_spec(spec: dict) -> IconRecipe:
    corner = None
    if spec.get("corner_text"):
        corner = CornerBadgeConfig(text=str(spec["corner_text"]), scale=0.30)
    overlay = None
    if spec.get("badge_id"):
        overlay = OverlaySpec(badge_id=spec["badge_id"])
    elif spec.get("image_path"):
        overlay = OverlaySpec(image_path=spec["image_path"])
    return IconRecipe(
        color_id=spec.get("color_id") or "default-yellow",
        overlay=overlay,
        corner_badge=corner,
        label=str(spec.get("label") or ""),
    )


def _compose_and_store(recipe: IconRecipe) -> Path:
    out = composed_icon_dir() / f"{recipe.fingerprint()}.ico"
    if not out.is_file():
        save_ico(compose_folder_icon(recipe), out)
    return out


def _apply_recipe(folder: Path, recipe: IconRecipe, *, recursive: bool = False) -> int:
    ico = _compose_and_store(recipe)
    if recursive:
        results = apply_to_tree(folder, ico)
        ok = all(r.ok for r in results)
        print(f"{'OK' if ok else 'PARTIAL'}: {len(results)} folders → {ico}")
    else:
        result = apply_folder_icon(folder, ico)
        print(f"{'OK' if result.ok else 'FAIL'}: {result.message} → {folder}")
        if not result.ok:
            return 1
    conn = connect()
    try:
        record_folder_mark(
            conn,
            folder,
            fingerprint=recipe.fingerprint(),
            recipe=recipe.to_dict(),
            ico_path=ico,
            root=folder if recursive else folder.parent,
            root_label=folder.name if recursive else None,
        )
    finally:
        conn.close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="fib",
        description="Folder Icon Builder — color, badge, apply, sync, and Explorer menus.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("gui", help="Open the main window")
    g.add_argument("--folders", nargs="*", default=[], help="Pre-select folders")

    a = sub.add_parser("apply", help="Compose and apply an icon to a folder")
    a.add_argument("--path", required=True)
    a.add_argument("--color", default="default-yellow")
    a.add_argument("--badge", default=None)
    a.add_argument("--image", default=None, help="Overlay image path")
    a.add_argument("--corner-text", default=None)
    a.add_argument("--recursive", action="store_true")

    am = sub.add_parser("apply-menu", help="Apply from a JSON menu leaf spec (shell helper)")
    am.add_argument("--path", required=True)
    am.add_argument("--spec", required=True, help="JSON object with color_id/badge_id/corner_text")

    c = sub.add_parser("clear", help="Remove custom icon from a folder")
    c.add_argument("--path", required=True)

    e = sub.add_parser("extract", help="Extract a folder's custom icon to .ico")
    e.add_argument("--path", required=True)
    e.add_argument("-o", "--output", default=None)

    s = sub.add_parser("suggest", help="Suggest icons for a folder path")
    s.add_argument("--path", required=True)
    s.add_argument("--ui", action="store_true", help="Open suggestion picker UI")
    s.add_argument("--apply", type=int, default=None, help="Apply suggestion index (0-based)")

    sy = sub.add_parser("sync", help="Re-apply tracked icons onto another hierarchy copy")
    sy.add_argument("--target", required=True)
    sy.add_argument("--from-label", default=None)
    sy.add_argument("--dry-run", action="store_true")
    sy.add_argument("--register", metavar="LABEL", help="Register target as a named hierarchy root")

    m = sub.add_parser("menu", help="Context menu tools")
    m_sub = m.add_subparsers(dest="menu_cmd", required=True)
    m_sub.add_parser("install", help="Install Explorer Mark Folder menu (Windows)")
    m_sub.add_parser("uninstall", help="Remove Explorer menu")
    mp = m_sub.add_parser("preview", help="Write a text preview of the menu tree")
    mp.add_argument("-o", "--output", default="menu_preview.txt")
    m_sub.add_parser("edit", help="Open the menu customizer window")

    pk = sub.add_parser("packs", help="Manage overlay icon packs")
    pk_sub = pk.add_subparsers(dest="packs_cmd", required=True)
    pk_sub.add_parser("list", help="List imported packs")
    impi = pk_sub.add_parser("import", help="Import a folder of icons")
    impi.add_argument("source")
    impi.add_argument("--name", default=None)
    dlp = pk_sub.add_parser("download", help="Download curated free icon packs (Lucide, Bootstrap Icons)")
    dlp.add_argument("--force", action="store_true", help="Re-download and reinstall even if present")
    dlp.add_argument("--max-icons", type=int, default=None, help="Limit icons per pack (for testing)")

    db = sub.add_parser("db", help="Inspect the internal tracking database")
    db_sub = db.add_subparsers(dest="db_cmd", required=True)
    db_sub.add_parser("list", help="List tracked folder marks")

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.cmd == "gui":
        from folder_icon_builder.ui.app import run_app

        return run_app(folders=args.folders)

    if args.cmd == "apply":
        recipe = _recipe_from_spec(
            {
                "color_id": args.color,
                "badge_id": args.badge,
                "image_path": args.image,
                "corner_text": args.corner_text,
            }
        )
        return _apply_recipe(Path(args.path), recipe, recursive=args.recursive)

    if args.cmd == "apply-menu":
        spec = json.loads(args.spec)
        recipe = _recipe_from_spec(spec)
        return _apply_recipe(Path(args.path), recipe)

    if args.cmd == "clear":
        result = clear_folder_icon(args.path)
        print(result.message)
        return 0 if result.ok else 1

    if args.cmd == "extract":
        result = extract_folder_icon(args.path, args.output)
        if result.ok:
            register_extracted_icon(result)
            print(f"Saved {result.saved_as}")
            return 0
        print(result.message)
        return 1

    if args.cmd == "suggest":
        folder = Path(args.path)
        suggestions = suggest_icons(folder)
        if args.ui:
            from folder_icon_builder.ui.app import run_suggest_dialog

            return run_suggest_dialog(folder, suggestions)
        for i, s in enumerate(suggestions):
            print(f"[{i}] {s.score:4.1f}  {s.recipe.fingerprint()}  {s.reason}")
            print(f"     color={s.recipe.color_id} badge={getattr(s.recipe.overlay, 'badge_id', None)}")
        if args.apply is not None:
            if args.apply < 0 or args.apply >= len(suggestions):
                print("Invalid suggestion index", file=sys.stderr)
                return 1
            return _apply_recipe(folder, suggestions[args.apply].recipe)
        return 0

    if args.cmd == "sync":
        if args.register:
            register_hierarchy(args.register, args.target)
            print(f"Registered hierarchy '{args.register}' → {args.target}")
        results = reapply_to_root(args.target, source_root_label=args.from_label, dry_run=args.dry_run)
        for r in results:
            print(f"{'OK' if r.ok else 'FAIL'}: {r.source_relative} → {r.target} ({r.message})")
        return 0 if all(r.ok for r in results) or not results else 1

    if args.cmd == "menu":
        if args.menu_cmd == "install":
            keys = install_context_menu()
            print(f"Installed {len(keys)} registry keys under HKCU")
            return 0
        if args.menu_cmd == "uninstall":
            uninstall_context_menu()
            print("Removed Mark Folder context menu")
            return 0
        if args.menu_cmd == "preview":
            path = export_menu_preview(args.output)
            print(f"Wrote {path}")
            # also print leaf count
            print(f"{len(load_menu())} top-level entries")
            return 0
        if args.menu_cmd == "edit":
            from folder_icon_builder.ui.app import run_menu_editor

            return run_menu_editor()

    if args.cmd == "packs":
        if args.packs_cmd == "list":
            for name in list_packs():
                icons = list_pack_icons(name)
                print(f"{name}: {len(icons)} icons")
            return 0
        if args.packs_cmd == "import":
            dest = import_pack(args.source, name=args.name)
            print(f"Imported pack → {dest}")
            return 0
        if args.packs_cmd == "download":

            def _print_progress(msg: str) -> None:
                print(msg)

            try:
                paths = download_free_packs(
                    force=args.force,
                    progress=_print_progress,
                    max_icons=args.max_icons,
                )
            except RuntimeError as exc:
                print(str(exc), file=sys.stderr)
                return 1
            for path in paths:
                print(f"Installed → {path}")
            return 0

    if args.cmd == "db":
        if args.db_cmd == "list":
            conn = connect()
            try:
                for mark in list_marks(conn):
                    print(f"{mark.applied_at}  {mark.fingerprint}  {mark.path}")
            finally:
                conn.close()
            return 0

    return 1
