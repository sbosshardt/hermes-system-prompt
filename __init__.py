"""Hermes System Prompt: rewrite the outgoing system prompt from a preset document."""

from __future__ import annotations

from .cli import handle as _cli_handle
from .cli import setup as _cli_setup
from .runtime import on_command, on_llm_request


def register(ctx) -> None:
    try:
        from . import store
        store.ensure()
    except Exception:
        import logging
        logging.getLogger("hermes_system_prompt").warning("hermes-system-prompt could not seed presets yet")
    ctx.register_middleware("llm_request", on_llm_request)
    ctx.register_command(
        "system-prompt",
        handler=on_command,
        description="Show the last prompt rewrite, or help",
        args_hint="[help|inspect]",
    )
    ctx.register_cli_command(
        name="system-prompt",
        help="Rewrite the system prompt from a preset. Installing and enabling does not change the prompt.",
        setup_fn=_cli_setup,
        handler_fn=_cli_handle,
        description=(
            "Installing and enabling this plugin does not change the system prompt. "
            "The prompt changes only when a preset is selected."
        ),
    )
