"""Suggest folder icons from filename/path tokens and user history."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from folder_icon_builder.core.colors import FOLDER_COLORS
from folder_icon_builder.core.compose import IconRecipe, OverlaySpec
from folder_icon_builder.core.corner_badge import CornerBadgeConfig
from folder_icon_builder.core.database import connect, history_rows, tokenize_path

_TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)

# Keyword → (color_id, badge_id, optional corner text)
RULES: tuple[tuple[tuple[str, ...], str, str | None, str | None], ...] = (
    (("temp", "tmp", "scratch", "old", "archive", "backup"), "dark-gray", "temp", None),
    (("private", "secret", "personal", "confidential"), "dark-violet", "private", None),
    (("work", "office", "job", "client", "project"), "dark-blue", "work", None),
    (("important", "urgent", "critical", "asap"), "dark-red", "important", "!!"),
    (("done", "complete", "finished", "shipped"), "dark-green", "done", "OK"),
    (("pending", "waiting", "hold", "blocked"), "dark-lemon", "pending", None),
    (("reject", "rejected", "failed", "error"), "dark-red", "rejected", "X"),
    (("approved", "signed", "final"), "dark-azure", "approved", None),
    (("music", "audio", "songs"), "dark-pink", "music", None),
    (("cloud", "dropbox", "onedrive", "sync"), "dark-azure", "cloud", None),
    (("config", "settings", "setup"), "dark-gray", "gear", None),
    (("recent", "inbox", "new"), "dark-orange", "star", "NEW"),
    (("half", "wip", "draft", "progress"), "dark-blue", "half-done", None),
    (("plan", "todo", "backlog"), "light-gray", "planned", None),
    (("high", "priority", "prio"), "dark-red", "high-priority", None),
)


@dataclass(slots=True)
class Suggestion:
    recipe: IconRecipe
    score: float
    reason: str


def _name_tokens(path: Path) -> set[str]:
    return {t.lower() for t in _TOKEN_RE.findall(path.name) if len(t) > 1}


def _rule_suggestions(path: Path) -> list[Suggestion]:
    tokens = _name_tokens(path) | set(tokenize_path(path))
    out: list[Suggestion] = []
    for keywords, color_id, badge_id, corner_text in RULES:
        hits = tokens.intersection(keywords)
        if not hits:
            continue
        corner = None
        if corner_text:
            corner = CornerBadgeConfig(text=corner_text, scale=0.30, corner="top-right")
        recipe = IconRecipe(
            color_id=color_id,
            overlay=OverlaySpec(badge_id=badge_id) if badge_id else None,
            corner_badge=corner,
            label=f"{path.name} · {', '.join(sorted(hits))}",
        )
        out.append(
            Suggestion(
                recipe=recipe,
                score=2.0 + 0.5 * len(hits),
                reason=f"Matched keywords: {', '.join(sorted(hits))}",
            )
        )
    return out


def _history_suggestions(path: Path, limit: int = 4) -> list[Suggestion]:
    conn = connect()
    try:
        rows = history_rows(conn, limit=800)
    finally:
        conn.close()

    name = path.name.lower()
    tokens = set(tokenize_path(path))
    scores: dict[str, float] = defaultdict(float)
    meta: dict[str, tuple[str | None, str | None, str]] = {}

    for row in rows:
        fp = row["fingerprint"]
        weight = float(row["weight"] or 1.0)
        score = 0.0
        if row["folder_name"] == name:
            score += 3.0 * weight
        try:
            hist_tokens = set(json.loads(row["path_tokens"] or "[]"))
        except json.JSONDecodeError:
            hist_tokens = set()
        overlap = tokens.intersection(hist_tokens)
        score += 0.6 * len(overlap) * weight
        if score <= 0:
            continue
        scores[fp] += score
        meta[fp] = (row["color_id"], row["badge_id"], f"Similar to past choice for '{row['folder_name']}'")

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:limit]
    out: list[Suggestion] = []
    for fp, score in ranked:
        color_id, badge_id, reason = meta[fp]
        if not color_id:
            continue
        out.append(
            Suggestion(
                recipe=IconRecipe(
                    color_id=color_id,
                    overlay=OverlaySpec(badge_id=badge_id) if badge_id else None,
                    label=f"History · {fp[:8]}",
                ),
                score=score,
                reason=reason,
            )
        )
    return out


def _hash_color_suggestion(path: Path) -> Suggestion:
    colors = list(FOLDER_COLORS)
    idx = sum(ord(c) for c in path.name.lower()) % len(colors)
    color = colors[idx]
    return Suggestion(
        recipe=IconRecipe(color_id=color.id, label=f"{color.group.title()} {color.name}"),
        score=0.5,
        reason=f"Color from folder name hash → {color.name}",
    )


def suggest_icons(path: Path | str, *, limit: int = 6) -> list[Suggestion]:
    folder = Path(path)
    candidates = _rule_suggestions(folder) + _history_suggestions(folder)
    candidates.append(_hash_color_suggestion(folder))

    # Deduplicate by fingerprint, keep highest score
    best: dict[str, Suggestion] = {}
    for s in candidates:
        fp = s.recipe.fingerprint()
        prev = best.get(fp)
        if prev is None or s.score > prev.score:
            best[fp] = s

    ranked = sorted(best.values(), key=lambda s: s.score, reverse=True)
    return ranked[:limit]
