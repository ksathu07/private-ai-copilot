"""Application settings management."""

import os
import yaml
import copy
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Any, Optional

_DEFAULTS_PATH = Path(__file__).parent / "defaults.yaml"
_USER_DIR = Path(os.environ.get("APPDATA", Path.home())) / "PrivateAICopilot"
_USER_CONFIG = _USER_DIR / "settings.yaml"

_settings_instance: Optional["Settings"] = None


def _deep_merge(base: dict, override: dict) -> dict:
    """Merge override into base recursively."""
    result = copy.deepcopy(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def _flatten(d: dict, prefix: str = "") -> dict:
    """Flatten nested dict to dot-separated keys."""
    items = {}
    for k, v in d.items():
        new_key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            items.update(_flatten(v, new_key))
        else:
            items[new_key] = v
    return items


class Settings:
    """Application settings with dot-notation access."""

    def __init__(self, data: dict | None = None):
        self._data = data or {}
        self._flat = _flatten(self._data)

    def get(self, key: str, default: Any = None) -> Any:
        """Get a setting by dot-separated key."""
        return self._flat.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """Set a setting by dot-separated key."""
        self._flat[key] = value
        # Also update nested structure
        parts = key.split(".")
        d = self._data
        for part in parts[:-1]:
            d = d.setdefault(part, {})
        d[parts[-1]] = value

    def get_section(self, section: str) -> dict:
        """Get an entire section as a dict."""
        return self._data.get(section, {})

    def to_dict(self) -> dict:
        """Return full settings as dict."""
        return copy.deepcopy(self._data)

    def update(self, data: dict) -> None:
        """Update settings from a nested dict."""
        self._data = _deep_merge(self._data, data)
        self._flat = _flatten(self._data)

    def __getitem__(self, key: str) -> Any:
        val = self.get(key)
        if val is None:
            raise KeyError(key)
        return val

    def __setitem__(self, key: str, value: Any) -> None:
        self.set(key, value)

    def __contains__(self, key: str) -> bool:
        return key in self._flat

    def __repr__(self) -> str:
        return f"Settings({self._data})"


def load_settings() -> Settings:
    """Load settings from defaults + user overrides."""
    # Load defaults
    if _DEFAULTS_PATH.exists():
        with open(_DEFAULTS_PATH, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
    else:
        data = {}

    # Load user overrides
    if _USER_CONFIG.exists():
        with open(_USER_CONFIG, "r", encoding="utf-8") as f:
            user_data = yaml.safe_load(f) or {}
        data = _deep_merge(data, user_data)

    return Settings(data)


def save_settings(settings: Settings) -> None:
    """Save settings to user config file."""
    _USER_DIR.mkdir(parents=True, exist_ok=True)
    with open(_USER_CONFIG, "w", encoding="utf-8") as f:
        yaml.dump(settings.to_dict(), f, default_flow_style=False, allow_unicode=True)


def get_settings() -> Settings:
    """Get or create the global settings singleton."""
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = load_settings()
    return _settings_instance
