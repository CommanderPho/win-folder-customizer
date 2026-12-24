"""Command-line interface used by Explorer verbs and scripting."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from folder_icon_builder import __version__


def _ensure_stdio() -> None:
    """pythonw sets stdio to None; keep print/argparse from failing under Explorer."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    if sys.stdin is None:
        sys.stdin = open(os.devnull, encoding="utf-8")


def _recipe_from_spec(spec: dict):
    from folder_icon_builder.core.compose import IconRecipe, OverlaySpec
    from folder_icon_builder.core.corner_badge import CornerBadgeConfig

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


def _apply_recipe(folder: Path, recipe, *, recursive: bool = False) -> int:
    from folder_icon_builder.core.database import connect, record_folder_mark
    from folder_icon_builder.core.desktop_ini import apply_folder_icon, apply_to_tree
    from folder_icon_builder.core.ico_cache import ensure_composed_ico

    ico = ensure_composed_ico(recipe)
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
    g.add_argument(
        "--no-close-to-tray",
        action="store_true",
        help="Quit when the main window is closed instead of keeping the app in the system tray",
    )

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
    m_sub.add_parser("install", help="Install Explorer Customize Icon menu (Windows)")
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
    _ensure_stdio()
    args = build_parser().parse_args(argv)

    if args.cmd == "gui":
        from folder_icon_builder.ui.app import run_app

        return run_app(folders=args.folders, close_to_tray=not args.no_close_to_tray)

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
        from folder_icon_builder.core.desktop_ini import clear_folder_icon

        result = clear_folder_icon(args.path)
        print(result.message)
        return 0 if result.ok else 1

    if args.cmd == "extract":
        from folder_icon_builder.core.extract import extract_folder_icon, register_extracted_icon

        result = extract_folder_icon(args.path, args.output)
        if result.ok:
            register_extracted_icon(result)
            print(f"Saved {result.saved_as}")
            return 0
        print(result.message)
        return 1

    if args.cmd == "suggest":
        from folder_icon_builder.core.suggestions import suggest_icons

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
        from folder_icon_builder.core.sync import reapply_to_root, register_hierarchy

        if args.register:
            register_hierarchy(args.register, args.target)
            print(f"Registered hierarchy '{args.register}' → {args.target}")
        results = reapply_to_root(args.target, source_root_label=args.from_label, dry_run=args.dry_run)
        for r in results:
            print(f"{'OK' if r.ok else 'FAIL'}: {r.source_relative} → {r.target} ({r.message})")
        return 0 if all(r.ok for r in results) or not results else 1

    if args.cmd == "menu":
        from folder_icon_builder.shell.registry import (
            export_menu_preview,
            install_context_menu,
            uninstall_context_menu,
        )

        if args.menu_cmd == "install":
            keys = install_context_menu()
            print(f"Installed {len(keys)} registry keys under HKCU")
            return 0
        if args.menu_cmd == "uninstall":
            uninstall_context_menu()
            print("Removed Customize Icon context menu")
            return 0
        if args.menu_cmd == "preview":
            path = export_menu_preview(args.output)
            print(f"Wrote {path}")
            from folder_icon_builder.shell.menu_model import load_menu

            print(f"{len(load_menu())} top-level entries")
            return 0
        if args.menu_cmd == "edit":
            from folder_icon_builder.ui.app import run_menu_editor

            return run_menu_editor()

    if args.cmd == "packs":
        from folder_icon_builder.core.packs import import_pack, list_pack_icons, list_packs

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
            from folder_icon_builder.core.pack_download import download_free_packs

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
        from folder_icon_builder.core.database import connect, list_marks

        if args.db_cmd == "list":
            conn = connect()
            try:
                for mark in list_marks(conn):
                    print(f"{mark.applied_at}  {mark.fingerprint}  {mark.path}")
            finally:
                conn.close()
            return 0

    return 1
