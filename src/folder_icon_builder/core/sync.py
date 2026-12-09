"""Re-apply icon customizations across copies of the same hierarchy."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from folder_icon_builder.core.compose import IconRecipe, compose_folder_icon
from folder_icon_builder.core.database import (
    connect,
    find_marks_by_relative,
    list_marks,
    record_folder_mark,
    upsert_hierarchy_root,
)
from folder_icon_builder.core.desktop_ini import ApplyResult, apply_folder_icon
from folder_icon_builder.core.ico import save_ico
from folder_icon_builder.paths import composed_icon_dir


@dataclass(slots=True)
class SyncResult:
    source_relative: str
    target: Path
    ok: bool
    message: str


def register_hierarchy(label: str, root: Path | str) -> None:
    conn = connect()
    try:
        upsert_hierarchy_root(conn, label, root)
        root_path = Path(root).resolve()
        # Snapshot existing marks under this root with relative paths
        for mark in list_marks(conn):
            p = Path(mark.path)
            try:
                p.relative_to(root_path)
            except ValueError:
                continue
            if mark.recipe_json:
                recipe = json.loads(mark.recipe_json)
                record_folder_mark(
                    conn,
                    p,
                    fingerprint=mark.fingerprint or IconRecipe.from_dict(recipe).fingerprint(),
                    recipe=recipe,
                    ico_path=mark.ico_path,
                    root=root_path,
                    root_label=label,
                )
    finally:
        conn.close()


def _ensure_ico(recipe: IconRecipe) -> Path:
    fp = recipe.fingerprint()
    out = composed_icon_dir() / f"{fp}.ico"
    if not out.is_file():
        img = compose_folder_icon(recipe)
        save_ico(img, out)
    return out


def reapply_to_root(
    target_root: Path | str,
    *,
    source_root_label: str | None = None,
    dry_run: bool = False,
) -> list[SyncResult]:
    """For each tracked relative path, apply the same recipe under target_root."""
    target = Path(target_root).resolve()
    conn = connect()
    results: list[SyncResult] = []
    try:
        marks = list_marks(conn, limit=5000)
        seen_rel: set[str] = set()
        for mark in marks:
            if source_root_label and mark.root_label and mark.root_label != source_root_label:
                continue
            rel = mark.relative_from_root or mark.name
            if not rel or rel in seen_rel:
                continue
            seen_rel.add(rel)
            dest = target / Path(rel)
            if not dest.is_dir():
                results.append(SyncResult(rel, dest, False, "Target folder missing"))
                continue
            if not mark.recipe_json:
                results.append(SyncResult(rel, dest, False, "No recipe stored"))
                continue
            recipe = IconRecipe.from_dict(json.loads(mark.recipe_json))
            if dry_run:
                results.append(SyncResult(rel, dest, True, f"Would apply {recipe.fingerprint()}"))
                continue
            ico = Path(mark.ico_path) if mark.ico_path and Path(mark.ico_path).is_file() else _ensure_ico(recipe)
            applied = apply_folder_icon(dest, ico)
            if applied.ok:
                record_folder_mark(
                    conn,
                    dest,
                    fingerprint=recipe.fingerprint(),
                    recipe=recipe.to_dict(),
                    ico_path=ico,
                    root=target,
                    root_label=source_root_label or target.name,
                )
            results.append(SyncResult(rel, dest, applied.ok, applied.message))
    finally:
        conn.close()
    return results


def match_and_apply_by_name(
    target_folder: Path | str,
    *,
    dry_run: bool = False,
) -> ApplyResult | SyncResult:
    """Find a prior mark with the same relative name/path and apply it."""
    target = Path(target_folder).resolve()
    conn = connect()
    try:
        matches = find_marks_by_relative(conn, target.name)
        if not matches:
            return SyncResult(target.name, target, False, "No matching history")
        mark = matches[0]
        if not mark.recipe_json:
            return SyncResult(target.name, target, False, "Match has no recipe")
        recipe = IconRecipe.from_dict(json.loads(mark.recipe_json))
        if dry_run:
            return SyncResult(target.name, target, True, f"Would apply {recipe.fingerprint()}")
        ico = Path(mark.ico_path) if mark.ico_path and Path(mark.ico_path).is_file() else _ensure_ico(recipe)
        result = apply_folder_icon(target, ico)
        if result.ok:
            record_folder_mark(
                conn,
                target,
                fingerprint=recipe.fingerprint(),
                recipe=recipe.to_dict(),
                ico_path=ico,
            )
        return result
    finally:
        conn.close()
