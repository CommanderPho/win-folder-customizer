"""Watch directories for newly created folders and emit suggestion events."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from folder_icon_builder.core.database import add_watch_root, connect, list_watch_roots
from folder_icon_builder.core.suggestions import Suggestion, suggest_icons

try:
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer
except ImportError:  # pragma: no cover
    FileSystemEventHandler = object  # type: ignore[misc, assignment]
    Observer = None  # type: ignore[assignment]


@dataclass(slots=True)
class NewFolderEvent:
    path: Path
    suggestions: list[Suggestion]


SuggestCallback = Callable[[NewFolderEvent], None]


class _Handler(FileSystemEventHandler):  # type: ignore[misc]
    def __init__(self, callback: SuggestCallback, debounce_s: float = 0.8) -> None:
        super().__init__()
        self._callback = callback
        self._debounce_s = debounce_s
        self._pending: dict[str, float] = {}
        self._lock = threading.Lock()

    def on_created(self, event) -> None:  # noqa: ANN001
        if getattr(event, "is_directory", False) is False:
            return
        path = Path(event.src_path)
        with self._lock:
            self._pending[str(path)] = time.time()

    def drain(self) -> None:
        now = time.time()
        ready: list[Path] = []
        with self._lock:
            for key, ts in list(self._pending.items()):
                if now - ts >= self._debounce_s:
                    ready.append(Path(key))
                    del self._pending[key]
        for path in ready:
            if not path.is_dir():
                continue
            suggestions = suggest_icons(path)
            self._callback(NewFolderEvent(path=path, suggestions=suggestions))


class FolderWatcher:
    """Background folder creation watcher."""

    def __init__(self, callback: SuggestCallback) -> None:
        self._callback = callback
        self._observer = None
        self._handler = _Handler(callback)
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    def start(self, roots: list[Path | str] | None = None) -> bool:
        if Observer is None:
            return False
        paths = [Path(p) for p in (roots or [])]
        if not paths:
            conn = connect()
            try:
                paths = [Path(p) for p in list_watch_roots(conn)]
            finally:
                conn.close()
        paths = [p for p in paths if p.is_dir()]
        if not paths:
            return False

        observer = Observer()
        for root in paths:
            observer.schedule(self._handler, str(root), recursive=True)
            conn = connect()
            try:
                add_watch_root(conn, root)
            finally:
                conn.close()
        observer.start()
        self._observer = observer
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="fib-watcher", daemon=True)
        self._thread.start()
        return True

    def _loop(self) -> None:
        while not self._stop.wait(0.4):
            self._handler.drain()

    def stop(self) -> None:
        self._stop.set()
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=2)
            self._observer = None
        if self._thread is not None:
            self._thread.join(timeout=2)
            self._thread = None
