"""SQLite tracking for folder icon customizations, history, and hierarchy sync."""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from folder_icon_builder.paths import database_path

_TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS icon_recipes (
    id INTEGER PRIMARY KEY,
    fingerprint TEXT NOT NULL UNIQUE,
    label TEXT NOT NULL DEFAULT '',
    recipe_json TEXT NOT NULL,
    ico_path TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS folder_marks (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,
    path_key TEXT NOT NULL,
    name TEXT NOT NULL,
    parent_name TEXT NOT NULL DEFAULT '',
    recipe_id INTEGER,
    fingerprint TEXT,
    ico_path TEXT,
    relative_from_root TEXT,
    root_label TEXT,
    applied_at TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    FOREIGN KEY(recipe_id) REFERENCES icon_recipes(id)
);

CREATE INDEX IF NOT EXISTS idx_marks_path_key ON folder_marks(path_key);
CREATE INDEX IF NOT EXISTS idx_marks_name ON folder_marks(name);
CREATE INDEX IF NOT EXISTS idx_marks_root ON folder_marks(root_label);

CREATE TABLE IF NOT EXISTS choice_history (
    id INTEGER PRIMARY KEY,
    folder_name TEXT NOT NULL,
    path_tokens TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    color_id TEXT,
    badge_id TEXT,
    chosen_at TEXT NOT NULL,
    weight REAL NOT NULL DEFAULT 1.0
);

CREATE INDEX IF NOT EXISTS idx_history_name ON choice_history(folder_name);
CREATE INDEX IF NOT EXISTS idx_history_fp ON choice_history(fingerprint);

CREATE TABLE IF NOT EXISTS watch_roots (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,
    enabled INTEGER NOT NULL DEFAULT 1,
    added_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS hierarchy_roots (
    id INTEGER PRIMARY KEY,
    label TEXT NOT NULL UNIQUE,
    path TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT ''
);
"""


def _utcnow() -> str:
    return datetime.now(UTC).isoformat()


def connect(db_path: Path | str | None = None) -> sqlite3.Connection:
    path = Path(db_path) if db_path is not None else database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.executescript(_SCHEMA)
    return conn


def path_key(path: Path | str) -> str:
    """Stable key: lowercase folder name + last 3 path tokens."""
    p = Path(path)
    parts = [x.lower() for x in p.parts if x not in {"/", "\\"}]
    name = p.name.lower()
    tail = "/".join(parts[-4:])
    return f"{name}|{tail}"


def tokenize_path(path: Path | str) -> list[str]:
    p = Path(path)
    text = " ".join(p.parts[-5:])
    tokens = [t.lower() for t in _TOKEN_RE.findall(text) if len(t) > 1]
    # de-dupe preserving order
    seen: set[str] = set()
    out: list[str] = []
    for t in tokens:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


@dataclass(slots=True)
class FolderMark:
    path: str
    path_key: str
    name: str
    parent_name: str
    fingerprint: str | None
    ico_path: str | None
    relative_from_root: str | None
    root_label: str | None
    applied_at: str
    recipe_json: str | None = None
    notes: str = ""


def upsert_recipe(
    conn: sqlite3.Connection,
    *,
    fingerprint: str,
    recipe: dict[str, Any],
    label: str = "",
    ico_path: str | Path | None = None,
) -> int:
    now = _utcnow()
    conn.execute(
        """
        INSERT INTO icon_recipes(fingerprint, label, recipe_json, ico_path, created_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(fingerprint) DO UPDATE SET
            label=excluded.label,
            recipe_json=excluded.recipe_json,
            ico_path=COALESCE(excluded.ico_path, icon_recipes.ico_path)
        """,
        (fingerprint, label, json.dumps(recipe), str(ico_path) if ico_path else None, now),
    )
    row = conn.execute(
        "SELECT id FROM icon_recipes WHERE fingerprint=?", (fingerprint,)
    ).fetchone()
    conn.commit()
    return int(row["id"])


def record_folder_mark(
    conn: sqlite3.Connection,
    folder: Path | str,
    *,
    fingerprint: str,
    recipe: dict[str, Any],
    ico_path: Path | str | None = None,
    root: Path | str | None = None,
    root_label: str | None = None,
    notes: str = "",
) -> None:
    folder_path = Path(folder).resolve()
    recipe_id = upsert_recipe(
        conn,
        fingerprint=fingerprint,
        recipe=recipe,
        label=str(recipe.get("label") or folder_path.name),
        ico_path=ico_path,
    )
    rel = None
    if root is not None:
        try:
            rel = str(folder_path.relative_to(Path(root).resolve())).replace("\\", "/")
        except ValueError:
            rel = folder_path.name

    conn.execute(
        """
        INSERT INTO folder_marks(
            path, path_key, name, parent_name, recipe_id, fingerprint,
            ico_path, relative_from_root, root_label, applied_at, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(path) DO UPDATE SET
            path_key=excluded.path_key,
            name=excluded.name,
            parent_name=excluded.parent_name,
            recipe_id=excluded.recipe_id,
            fingerprint=excluded.fingerprint,
            ico_path=excluded.ico_path,
            relative_from_root=excluded.relative_from_root,
            root_label=excluded.root_label,
            applied_at=excluded.applied_at,
            notes=excluded.notes
        """,
        (
            str(folder_path),
            path_key(folder_path),
            folder_path.name,
            folder_path.parent.name,
            recipe_id,
            fingerprint,
            str(ico_path) if ico_path else None,
            rel,
            root_label,
            _utcnow(),
            notes,
        ),
    )
    # History for suggestions
    overlay = recipe.get("overlay") or {}
    conn.execute(
        """
        INSERT INTO choice_history(
            folder_name, path_tokens, fingerprint, color_id, badge_id, chosen_at, weight
        ) VALUES (?, ?, ?, ?, ?, ?, 1.0)
        """,
        (
            folder_path.name.lower(),
            json.dumps(tokenize_path(folder_path)),
            fingerprint,
            recipe.get("color_id"),
            overlay.get("badge_id"),
            _utcnow(),
        ),
    )
    conn.commit()


def get_mark(conn: sqlite3.Connection, folder: Path | str) -> FolderMark | None:
    row = conn.execute(
        """
        SELECT m.*, r.recipe_json
        FROM folder_marks m
        LEFT JOIN icon_recipes r ON r.id = m.recipe_id
        WHERE m.path = ?
        """,
        (str(Path(folder).resolve()),),
    ).fetchone()
    if row is None:
        return None
    return FolderMark(
        path=row["path"],
        path_key=row["path_key"],
        name=row["name"],
        parent_name=row["parent_name"],
        fingerprint=row["fingerprint"],
        ico_path=row["ico_path"],
        relative_from_root=row["relative_from_root"],
        root_label=row["root_label"],
        applied_at=row["applied_at"],
        recipe_json=row["recipe_json"],
        notes=row["notes"] or "",
    )


def list_marks(conn: sqlite3.Connection, limit: int = 500) -> list[FolderMark]:
    rows = conn.execute(
        """
        SELECT m.*, r.recipe_json
        FROM folder_marks m
        LEFT JOIN icon_recipes r ON r.id = m.recipe_id
        ORDER BY m.applied_at DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [
        FolderMark(
            path=r["path"],
            path_key=r["path_key"],
            name=r["name"],
            parent_name=r["parent_name"],
            fingerprint=r["fingerprint"],
            ico_path=r["ico_path"],
            relative_from_root=r["relative_from_root"],
            root_label=r["root_label"],
            applied_at=r["applied_at"],
            recipe_json=r["recipe_json"],
            notes=r["notes"] or "",
        )
        for r in rows
    ]


def find_marks_by_relative(
    conn: sqlite3.Connection,
    relative_path: str,
    *,
    root_label: str | None = None,
) -> list[FolderMark]:
    rel = relative_path.replace("\\", "/")
    if root_label:
        rows = conn.execute(
            """
            SELECT m.*, r.recipe_json FROM folder_marks m
            LEFT JOIN icon_recipes r ON r.id = m.recipe_id
            WHERE m.relative_from_root = ? AND m.root_label = ?
            """,
            (rel, root_label),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT m.*, r.recipe_json FROM folder_marks m
            LEFT JOIN icon_recipes r ON r.id = m.recipe_id
            WHERE m.relative_from_root = ? OR m.name = ?
            """,
            (rel, Path(rel).name),
        ).fetchall()
    return [
        FolderMark(
            path=r["path"],
            path_key=r["path_key"],
            name=r["name"],
            parent_name=r["parent_name"],
            fingerprint=r["fingerprint"],
            ico_path=r["ico_path"],
            relative_from_root=r["relative_from_root"],
            root_label=r["root_label"],
            applied_at=r["applied_at"],
            recipe_json=r["recipe_json"],
            notes=r["notes"] or "",
        )
        for r in rows
    ]


def history_rows(conn: sqlite3.Connection, limit: int = 1000) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            "SELECT * FROM choice_history ORDER BY chosen_at DESC LIMIT ?",
            (limit,),
        )
    )


def add_watch_root(conn: sqlite3.Connection, path: Path | str) -> None:
    conn.execute(
        """
        INSERT INTO watch_roots(path, enabled, added_at) VALUES (?, 1, ?)
        ON CONFLICT(path) DO UPDATE SET enabled=1
        """,
        (str(Path(path).resolve()), _utcnow()),
    )
    conn.commit()


def list_watch_roots(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute("SELECT path FROM watch_roots WHERE enabled=1").fetchall()
    return [r["path"] for r in rows]


def upsert_hierarchy_root(conn: sqlite3.Connection, label: str, path: Path | str) -> None:
    conn.execute(
        """
        INSERT INTO hierarchy_roots(label, path) VALUES (?, ?)
        ON CONFLICT(label) DO UPDATE SET path=excluded.path
        """,
        (label, str(Path(path).resolve())),
    )
    conn.commit()


def list_hierarchy_roots(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    rows = conn.execute("SELECT label, path FROM hierarchy_roots ORDER BY label").fetchall()
    return [(r["label"], r["path"]) for r in rows]


def get_recipe_by_fingerprint(conn: sqlite3.Connection, fingerprint: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT recipe_json, ico_path FROM icon_recipes WHERE fingerprint=?",
        (fingerprint,),
    ).fetchone()
    if row is None:
        return None
    data = json.loads(row["recipe_json"])
    data["_ico_path"] = row["ico_path"]
    return data
