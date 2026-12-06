"""Application configuration, environment loading, and persistent local state."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

APP_STATE_DIR_NAME = ".markdown_knowledge_graph"
SETTINGS_FILENAME = "settings.json"
LOG_FILENAME = "app.log"
DEMO_VAULT_DIR_NAME = "demo_vault"


def get_project_root() -> Path:
    """Return the runtime project root (handles both source and PyInstaller bundles)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent.parent


def get_asset_path(relative_asset: str) -> Path:
    """Resolve an asset file path inside the project or frozen PyInstaller bundle."""
    return get_project_root() / relative_asset


def get_app_state_dir() -> Path:
    """Return (and ensure existence of) ~/.markdown_knowledge_graph/."""
    state_dir = Path.home() / APP_STATE_DIR_NAME
    state_dir.mkdir(parents=True, exist_ok=True)
    return state_dir


def get_settings_path() -> Path:
    """Return the path to settings.json inside the app state directory."""
    return get_app_state_dir() / SETTINGS_FILENAME


def get_log_file_path() -> Path:
    """Return the path to app.log inside the app state directory."""
    return get_app_state_dir() / LOG_FILENAME


def get_default_demo_vault_dir() -> Path:
    """Return the default path for the built-in starter demo knowledge vault."""
    return get_app_state_dir() / DEMO_VAULT_DIR_NAME


def load_env_config() -> None:
    """Load environment variables from .env in the project root if present."""
    env_path = get_project_root() / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path, override=False)
    else:
        load_dotenv(override=False)


def _get_int_env(name: str, default: int, minimum: int = 1) -> int:
    """Safely parse a positive integer environment variable."""
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw.strip())
        return max(minimum, value)
    except ValueError:
        return default


def get_log_level() -> str:
    """Return configured log level string (e.g., INFO, DEBUG)."""
    load_env_config()
    return os.getenv("APP_LOG_LEVEL", "INFO").strip().upper() or "INFO"


def get_daily_notes_subdir() -> str:
    """Return configured subfolder name for Daily Notes."""
    load_env_config()
    return os.getenv("DAILY_NOTES_SUBDIR", "Daily").strip() or "Daily"


def get_graph_physics_iterations() -> int:
    """Return configured Fruchterman-Reingold physics iteration count."""
    load_env_config()
    return _get_int_env("GRAPH_PHYSICS_ITERATIONS", default=120, minimum=10)


def get_index_debounce_ms() -> int:
    """Return configured editor debounce delay in milliseconds."""
    load_env_config()
    return _get_int_env("INDEX_DEBOUNCE_MS", default=300, minimum=50)


def load_settings() -> dict[str, Any]:
    """Load persisted JSON settings from ~/.markdown_knowledge_graph/settings.json."""
    settings_path = get_settings_path()
    if not settings_path.exists():
        return {}
    try:
        data = json.loads(settings_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_settings(settings: dict[str, Any]) -> None:
    """Persist JSON settings safely to ~/.markdown_knowledge_graph/settings.json."""
    settings_path = get_settings_path()
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def get_last_vault_path() -> str | None:
    """Return the last opened vault directory path if it still exists on disk."""
    settings = load_settings()
    last_path = settings.get("last_vault_path")
    if isinstance(last_path, str) and last_path.strip() and Path(last_path).is_dir():
        return last_path
    return None


def set_last_vault_path(vault_path: str) -> None:
    """Save the most recently opened vault directory path."""
    settings = load_settings()
    settings["last_vault_path"] = str(Path(vault_path).resolve())
    save_settings(settings)
