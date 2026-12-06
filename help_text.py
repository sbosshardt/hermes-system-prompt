"""Short reference shared by the CLI, the dashboard, and the Desktop page.

The Desktop page copies OPENING, KEEP_LINE, REWRITE_LINE, DROP_LINE, RESET_LINE,
and REVERT_LINE verbatim. tests/test_help_text.py fails if those sentences drift.
"""

from __future__ import annotations

OPENING = (
    "Installing and enabling this plugin does not change the system prompt.",
    "The prompt changes only when a preset is selected.",
    "Choosing a preset, or creating one, selects it.",
)

KEEP_LINE = "Keep leaves that part of the Hermes prompt as Hermes wrote it."
REWRITE_LINE = "Rewrite replaces that part with the text stored in this preset."
DROP_LINE = "Drop removes that part from the prompt that is sent."
RESET_LINE = "Reset rewrites one preset from its template and leaves every other preset in place."
REVERT_LINE = (
    "Revert deletes every preset on this profile, copies decision-maker back, and selects nothing."
)

COMMANDS = (
    ("preset list", "List this profile's presets and which one is selected."),
    ("preset use <name>", "Select a preset. This changes the prompt."),
    ("preset new <name> [--from <template-or-preset>]", "Create a preset and select it. This changes the prompt."),
    ("preset edit <name>", "Open the preset in $EDITOR. Does not change which preset is selected."),
    ("preset rename <name> <new>", "Rename a preset. Does not change which preset is selected, unless the renamed one was selected."),
    ("preset reset <name>", "Discard edits to one templated preset. Does not change which preset is selected."),
    ("preset restore <name>", "Copy a template back under that name when the preset was deleted. Does not select it."),
    ("preset rm <name>", "Delete a preset. Clears the selection when that preset was selected."),
    ("preset import <name>", "Replace or create a preset from YAML on stdin. Does not select it."),
    ("revert", "Restore this profile's prompt settings to a fresh inactive seed."),
)


def opening_block() -> str:
    return "\n".join(OPENING)


def command_list() -> str:
    lines = [opening_block(), "", "Commands:", ""]
    for usage, effect in COMMANDS:
        lines.append(f"  {usage}")
        lines.append(f"      {effect}")
    lines.append("")
    lines.append(RESET_LINE)
    lines.append(REVERT_LINE)
    lines.append("")
    lines.append("hermes system-prompt --help lists these commands. Add --help after a command for its arguments.")
    return "\n".join(lines)
