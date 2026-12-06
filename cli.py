"""``hermes system-prompt`` for the profile selected by ``hermes -p``."""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from . import help_text
from . import model
from . import store


def setup(parser: argparse.ArgumentParser) -> None:
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.description = help_text.command_list()
    commands = parser.add_subparsers(dest="system_prompt_command")

    preset = commands.add_parser(
        "preset",
        help="List, select, and edit presets",
        description=help_text.command_list(),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    preset_commands = preset.add_subparsers(dest="preset_command")

    preset_commands.add_parser("list", help="List presets and which one is selected")

    use = preset_commands.add_parser(
        "use",
        help="Select a preset. This changes the prompt.",
        description=help_text.command_list() + "\n\nuse selects a preset. The prompt changes on the next model call.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    use.add_argument("name")

    edit = preset_commands.add_parser(
        "edit",
        help="Edit a preset in $EDITOR. Does not change which preset is selected.",
        description=help_text.command_list() + "\n\nedit saves the YAML you write. It does not change which preset is selected.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    edit.add_argument("name")

    new = preset_commands.add_parser(
        "new",
        help="Create a preset and select it. This changes the prompt.",
        description=help_text.command_list() + "\n\nnew creates a preset, selects it, and opens it in $EDITOR.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    new.add_argument("name")
    new.add_argument("--from", dest="source", default="", help="Template (decision-maker or strip) or an existing preset")

    rename = preset_commands.add_parser(
        "rename",
        help="Rename a preset. Updates the selection only when that preset is selected.",
        description=help_text.command_list(),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    rename.add_argument("name")
    rename.add_argument("new_name")

    reset = preset_commands.add_parser(
        "reset",
        help="Rewrite one preset from its template. Does not change which preset is selected.",
        description=help_text.command_list() + "\n\n" + help_text.RESET_LINE,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    reset.add_argument("name")
    reset.add_argument("--yes", action="store_true")

    restore = preset_commands.add_parser(
        "restore",
        help="Copy a deleted template back. Does not select it.",
        description=help_text.command_list() + "\n\nrestore copies a template under its own name and does not select it.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    restore.add_argument("name")
    restore.add_argument("--yes", action="store_true")

    remove = preset_commands.add_parser(
        "rm",
        help="Delete a preset. Clears the selection when that preset was selected.",
        description=help_text.command_list(),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    remove.add_argument("name")

    imported = preset_commands.add_parser(
        "import",
        help="Create or replace a preset from YAML on stdin. Does not select it.",
        description=help_text.command_list() + "\n\nimport reads a preset document on stdin and does not select it.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    imported.add_argument("name")

    revert = commands.add_parser(
        "revert",
        help="Delete every preset, copy decision-maker back, and select nothing.",
        description=help_text.command_list() + "\n\n" + help_text.REVERT_LINE,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    revert.add_argument("--yes", action="store_true")


def handle(args: argparse.Namespace) -> int:
    command = getattr(args, "system_prompt_command", None)
    if command is None:
        print(help_text.command_list())
        return 0
    if command == "revert":
        return _revert(args)
    if command != "preset":
        print(help_text.command_list())
        return 0
    sub = getattr(args, "preset_command", None)
    if sub is None:
        print(help_text.command_list())
        return 0
    try:
        return _PRESET[sub](args)
    except model.PresetError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        print("Could not update prompt settings: %s" % exc, file=sys.stderr)
        return 1


def _confirm(message: str, yes: bool) -> bool:
    print(message)
    if yes:
        return True
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Re-run with --yes to confirm.", file=sys.stderr)
        return False
    answer = input("Type yes to continue: ")
    return answer.strip().lower() == "yes"


def _interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def _edit_yaml(initial: str) -> str | None:
    editor = os.environ.get("EDITOR") or "vi"
    handle = tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8")
    path = handle.name
    try:
        handle.write(initial)
        handle.close()
        completed = subprocess.run(shlex.split(editor) + [path], check=False)
        if completed.returncode != 0:
            print("Editor exited %s. The preset was not changed." % completed.returncode, file=sys.stderr)
            return None
        return Path(path).read_text(encoding="utf-8")
    finally:
        Path(path).unlink(missing_ok=True)


def _list(_args: argparse.Namespace) -> int:
    settings = store.ensure()
    selected = settings.get("active") or ""
    print("Profile: %s" % store.profile_name())
    if selected and selected in settings["presets"]:
        print("Selected: %s" % selected)
        print("The prompt changes on the next model call.")
    else:
        print("Selected: (none)")
        print("The prompt is unchanged.")
    names = sorted(settings["presets"])
    if not names:
        print("No presets.")
        return 0
    for name in names:
        template = settings["presets"][name].get("template") or ""
        marker = " (selected)" if name == selected else ""
        origin = " from %s" % template if template else ""
        print("  %s%s%s" % (name, origin, marker))
    return 0


def _use(args: argparse.Namespace) -> int:
    def mutate(settings: dict) -> bool:
        model.use(settings, args.name)
        return True
    store.update(mutate)
    print("Selected %s on profile %s. The prompt changes on the next model call." % (args.name, store.profile_name()))
    return 0


def _edit(args: argparse.Namespace) -> int:
    if not _interactive():
        print("edit needs a terminal. Pass the YAML on stdin to: system-prompt preset import %s" % args.name, file=sys.stderr)
        return 1
    settings = store.ensure()
    name = model.check_name(args.name)
    if name not in settings["presets"]:
        raise model.PresetError("No preset named %s." % name)
    edited = _edit_yaml(model.dump_preset(settings["presets"][name]))
    if edited is None:
        return 1
    document = model.load_preset_yaml(edited)

    def mutate(current: dict) -> bool:
        model.save_document(current, name, document, select=False)
        return True
    store.update(mutate)
    print("Saved %s. The selected preset is unchanged." % name)
    return 0


def _new(args: argparse.Namespace) -> int:
    if not _interactive():
        print("new opens an editor. Use preset import to write a preset without a terminal.", file=sys.stderr)
        return 1
    source = (args.source or "").strip()

    def mutate(settings: dict) -> bool:
        model.create(settings, args.name, source or None)
        return True
    settings = store.update(mutate)
    name = model.check_name(args.name)
    edited = _edit_yaml(model.dump_preset(settings["presets"][name]))
    if edited is not None:
        document = model.load_preset_yaml(edited)

        def save_edit(current: dict) -> bool:
            model.save_document(current, name, document, select=False)
            return True
        store.update(save_edit)
    print("Selected %s on profile %s. The prompt changes on the next model call." % (name, store.profile_name()))
    return 0


def _rename(args: argparse.Namespace) -> int:
    def mutate(settings: dict) -> bool:
        model.rename(settings, args.name, args.new_name)
        return True
    store.update(mutate)
    print("Renamed %s to %s." % (args.name, args.new_name))
    return 0


def _reset(args: argparse.Namespace) -> int:
    settings = store.ensure()
    name = model.check_name(args.name)
    current = settings["presets"].get(name)
    if not isinstance(current, dict):
        raise model.PresetError("No preset named %s." % name)
    template = current.get("template") or ""
    if template not in model.TEMPLATES:
        raise model.PresetError("%s was not created from a template, so there is nothing to reset it to." % name)
    if not _confirm(
        "Reset rewrites %s from its %s template and leaves every other preset in place. "
        "The selected preset stays the same." % (name, template or "(none)"),
        args.yes,
    ):
        print("Reset cancelled.")
        return 1

    def mutate(current_settings: dict) -> bool:
        model.reset(current_settings, name)
        return True
    store.update(mutate)
    print("Reset %s." % name)
    return 0


def _restore(args: argparse.Namespace) -> int:
    name = model.check_name(args.name)
    if not _confirm(
        "Restore copies the %s template onto profile %s. It does not select it and does not change other presets."
        % (name, store.profile_name()),
        args.yes,
    ):
        print("Restore cancelled.")
        return 1

    def mutate(settings: dict) -> bool:
        model.restore(settings, name)
        return True
    store.update(mutate)
    print("Restored %s. It is not selected." % name)
    return 0


def _rm(args: argparse.Namespace) -> int:
    def mutate(settings: dict) -> bool:
        model.delete(settings, args.name)
        return True
    store.update(mutate)
    print("Deleted %s." % args.name)
    return 0


def _import(args: argparse.Namespace) -> int:
    document = model.load_preset_yaml(sys.stdin.read())

    def mutate(settings: dict) -> bool:
        model.import_document(settings, args.name, document)
        return True
    store.update(mutate)
    print("Imported %s. It is not selected." % args.name)
    return 0


def _revert(args: argparse.Namespace) -> int:
    try:
        profile = store.profile_name()
        if not _confirm(
            "Revert deletes every preset on profile %s, copies decision-maker back, and selects nothing. "
            "The prompt goes back to unchanged." % profile,
            bool(getattr(args, "yes", False)),
        ):
            print("Revert cancelled.")
            return 1

        def mutate(settings: dict) -> bool:
            model.revert(settings)
            return True
        store.update(mutate)
        print("Reverted prompt settings on profile %s. No preset is selected." % profile)
        return 0
    except model.PresetError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        print("Could not update prompt settings: %s" % exc, file=sys.stderr)
        return 1


_PRESET = {
    "list": _list,
    "use": _use,
    "edit": _edit,
    "new": _new,
    "rename": _rename,
    "reset": _reset,
    "restore": _restore,
    "rm": _rm,
    "import": _import,
}
