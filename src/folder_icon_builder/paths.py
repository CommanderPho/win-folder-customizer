"""Application data and cache locations."""

from __future__ import annotations

from pathlib import Path

from platformdirs import user_cache_dir, user_config_dir, user_data_dir

APP_NAME = "FolderIconBuilder"
APP_AUTHOR = "FolderIconBuilder"


def data_dir() -> Path:
    path = Path(user_data_dir(APP_NAME, APP_AUTHOR))
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_dir() -> Path:
    path = Path(user_config_dir(APP_NAME, APP_AUTHOR))
    path.mkdir(parents=True, exist_ok=True)
    return path


def cache_dir() -> Path:
    path = Path(user_cache_dir(APP_NAME, APP_AUTHOR))
    path.mkdir(parents=True, exist_ok=True)
    return path


def icon_cache_dir() -> Path:
    path = cache_dir() / "icons"
    path.mkdir(parents=True, exist_ok=True)
    return path


def composed_icon_dir() -> Path:
    path = data_dir() / "composed"
    path.mkdir(parents=True, exist_ok=True)
    return path


def extracted_icon_dir() -> Path:
    path = data_dir() / "extracted"
    path.mkdir(parents=True, exist_ok=True)
    return path


def database_path() -> Path:
    return data_dir() / "folder_icons.db"


def menu_config_path() -> Path:
    return config_dir() / "context_menu.json"


def watch_config_path() -> Path:
    return config_dir() / "watch_roots.json"


def package_resource(relative: str) -> Path:
    return Path(__file__).resolve().parent / "resources" / relative
