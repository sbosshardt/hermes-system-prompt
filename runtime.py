"""Middleware and the /system-prompt slash command.

Last-request stats stay in this process. They are not written to disk.
"""

from __future__ import annotations

import logging
import threading
from typing import Any

from . import rewrite
from . import store

logger = logging.getLogger("hermes_system_prompt")

_LOCK = threading.Lock()
_logged_sessions: set[str] = set()
last_stats: dict[str, Any] | None = None
last_system: str = ""


def remember(stats: dict[str, Any], system_text: str | None) -> None:
    global last_stats, last_system
    with _LOCK:
        last_stats = dict(stats)
        if system_text is not None:
            last_system = system_text


def log_once(session_id: str, message: str) -> None:
    key = session_id or ""
    with _LOCK:
        if key in _logged_sessions:
            return
        _logged_sessions.add(key)
    logger.info("%s", message)


def _system_text(request: dict[str, Any]) -> str:
    return "\n\n".join(slot.value for slot in rewrite.system_slots(request))


def on_llm_request(request: dict[str, Any] | None = None, session_id: str = "", **_kwargs: Any):
    """Rewrite system and developer text when a preset is selected. Fail open."""
    if not isinstance(request, dict):
        return None
    try:
        settings = store.ensure()
        name = settings.get("active") or ""
        preset = (settings.get("presets") or {}).get(name) if name else None
        diagnose = settings.get("diagnostics", True) is not False
        if not isinstance(preset, dict):
            remember({"preset": "", "sections": [], "chars_before": 0, "chars_after": 0}, None)
            if diagnose:
                log_once(str(session_id or ""), "hermes-system-prompt: no preset selected; prompt unchanged")
            return None
        updated, stats = rewrite.apply_request(request, preset)
        stats["preset"] = name
        remember(stats, _system_text(updated) if updated is not None else None)
        if diagnose:
            sections = ", ".join(stats["sections"]) or "none"
            log_once(
                str(session_id or ""),
                "hermes-system-prompt: preset %s; sections %s; characters %s -> %s"
                % (name, sections, stats["chars_before"], stats["chars_after"]),
            )
        if updated is None:
            return None
        return {"request": updated, "source": "hermes-system-prompt", "reason": "preset %s" % name}
    except Exception:
        logger.warning("hermes-system-prompt left the prompt unchanged after an error", exc_info=True)
        return None


def on_command(raw_args: str = "", **_kwargs: Any) -> str:
    from . import help_text
    args = (raw_args or "").strip()
    if args == "help":
        return help_text.command_list()
    if args == "inspect":
        return last_system or "No rewritten prompt in this process yet."
    if args:
        return "Usage: /system-prompt [help|inspect]"
    if not last_stats:
        return "No prompt rewrite in this process yet.\n" + help_text.opening_block()
    sections = ", ".join(last_stats.get("sections") or []) or "(none)"
    preset = last_stats.get("preset") or "(none)"
    return (
        "Preset: %s\nSections: %s\nCharacters: %s -> %s"
        % (preset, sections, last_stats.get("chars_before", 0), last_stats.get("chars_after", 0))
    )
