"""Load and save this plugin's settings for the profile Hermes currently has open.

The CLI, the middleware, and the dashboard API all call this module. Tests do not:
they pass plain dicts to ``model`` instead.
"""

from __future__ import annotations

import threading
from typing import Any

from . import model

PLUGIN_ID = "hermes-system-prompt"
_LOCK = threading.Lock()
_KEYS = ("seeded", "active", "diagnostics", "presets")


def profile_name() -> str:
    try:
        from hermes_cli.profiles import get_active_profile_name
        return get_active_profile_name()
    except Exception:
        return "default"


def load() -> dict[str, Any]:
    from hermes_cli.config import load_config_readonly
    config = load_config_readonly() or {}
    plugins = config.get("plugins") if isinstance(config, dict) else None
    entries = plugins.get("entries") if isinstance(plugins, dict) else None
    entry = entries.get(PLUGIN_ID) if isinstance(entries, dict) else None
    settings = entry.get("settings") if isinstance(entry, dict) else None
    return model.normalize_settings(settings)


def save(settings: dict[str, Any]) -> None:
    from hermes_cli.plugins_state import save_plugin_setting
    for key in _KEYS:
        save_plugin_setting(PLUGIN_ID, (key,), settings.get(key))


def ensure() -> dict[str, Any]:
    """Seed ``decision-maker`` once. Does not select it."""
    with _LOCK:
        settings = load()
        if model.seed(settings):
            save(settings)
        return settings


def update(mutator) -> dict[str, Any]:
    """Load, seed, run *mutator(settings)*, and save when it returns True."""
    with _LOCK:
        settings = load()
        model.seed(settings)
        changed = mutator(settings)
        if changed:
            save(settings)
        return settings
