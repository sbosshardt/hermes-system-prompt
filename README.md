# Hermes System Prompt

This plugin lets you fully customize the system prompt of Hermes Agent.

You edit a preset: keep a part of the prompt, replace it, or remove it, and add instructions of your own. Hermes sends that version on the next model call. The change is made from your preset, with no extra model call.

Installing and enabling the plugin leaves the prompt as Hermes wrote it. The prompt changes when you select a preset. Choosing `decision-maker`, or creating a preset, selects it.

The System prompt tab, the Desktop page, and `hermes system-prompt --help` show this same note.

## Install

Plugin settings belong to one Hermes profile. Pass that profile's name with `-p` on each command below. Omit `-p` when you are already working in the profile you want to change.

```bash
hermes -p <profile> plugins install https://github.com/sbosshardt/hermes-system-prompt
hermes -p <profile> plugins enable hermes-system-prompt
```

Refresh `hermes dashboard`. A **System prompt** tab appears. The first time that profile loads the plugin, the plugin copies a `decision-maker` preset into the profile's settings and does not select it. The system prompt is still the one Hermes assembled.

The same editor is in two other places:

- **Hermes Desktop.** Settings → Plugins → System prompt. The app loads this page from the Hermes home on the computer running Desktop.
- **`hermes webapp`.** The gateway serves the same page, so a browser pointed at that gateway shows it without the native app.

`hermes plugins config hermes-system-prompt` edits only two fields: the selected preset's name, and a diagnostics switch. It cannot create or edit a preset. Leave the name empty to send the stock prompt. Diagnostics logs, once per session, which preset was applied and how many characters changed. It does not log the prompt.

## Select a preset

This is the step that changes the prompt. [examples/after.md](examples/after.md) is what `decision-maker` produces.

- On the System prompt tab, choose `decision-maker` and press **Use**, or
- run `hermes -p <profile> system-prompt preset use decision-maker`

The next model call sends the rewritten prompt. You do not need to restart the gateway.

## What `decision-maker` changes

[examples/before.md](examples/before.md) is a stock Hermes prompt, shortened so it can be published. The skill index lists a few bundled skills instead of a full catalog. The plugin leaves the real index alone. From `Active Hermes profile` down, the sample fills in a profile named `chief`, a date, and a home directory of `/home/me`.

[examples/after.md](examples/after.md) is that same text after `decision-maker`.

The preset makes three changes:

- In `# Execution discipline`, it rewrites `<verification>`, `<prerequisite_checks>`, `<missing_context>`, and `<tool_persistence>`. The other tags in that block stay, including the rules to use tools for time and file contents and not to invent results.
- Under `## Skills`, it replaces the paragraphs that tell the model to load any partially relevant skill. Load a skill when you are about to run a procedure that skill owns. `<available_skills>` is left as Hermes wrote it.
- It appends a short policy: decide and keep the work moving, do not add gates the user did not ask for, and still do not fabricate tool results or ignore an explicit prohibition.

These parts stay as Hermes wrote them: identity and `SOUL.md`, `# Finishing the job`, `# Tool-use enforcement`, `# Parallel tool calls`, the Hermes help paragraph, memory, and the runtime environment.

## Presets

A preset is a document stored in that profile's plugin settings. Changing one does not mean editing this plugin's source. The `decision-maker` copy made at first load is yours. Renaming or deleting it is permanent. A later update of the plugin does not copy the template back on its own.

Create, rename, delete, and reset from the System prompt tab, or from the CLI:

```bash
hermes -p <profile> system-prompt preset list
hermes -p <profile> system-prompt preset new my-preset --from strip
hermes -p <profile> system-prompt preset edit my-preset
hermes -p <profile> system-prompt preset rename decision-maker my-policy
hermes -p <profile> system-prompt preset reset my-policy
hermes -p <profile> system-prompt preset restore decision-maker
hermes -p <profile> system-prompt preset rm my-preset
hermes -p <profile> system-prompt revert
```

What each command does to the prompt:

- `use` and `new` select a preset, so the prompt changes. `new` opens the new preset in `$EDITOR` (or `vi` when `EDITOR` is unset). `--from` copies `decision-maker`, `strip`, or a preset you already have.
- `edit`, `rename`, `reset`, and `restore` save a document and leave the current selection alone. Rename does update the selection when the preset you renamed was the selected one.
- `rm` deletes a preset. If that preset was selected, the selection is cleared and the prompt goes back to unchanged.
- `revert` deletes every preset on this profile, copies `decision-maker` back, and selects nothing. The prompt is unchanged again. Other Hermes settings, `SOUL.md`, and other profiles are left alone.

Reset throws away your edits to one preset and rewrites it from the template it was created from (`decision-maker` or `strip`). Every other preset stays. A preset created blank has no template, so reset is not offered for it. Restore is the other direction: the preset was deleted, and you want that template copied back under its own name. Restore does not select it. If a preset of that name already exists, restore refuses, and reset is what overwrites it.

`reset`, `restore`, and `revert` ask you to confirm on a terminal. Add `--yes` when there is no terminal. `edit` needs a terminal too. To write a preset from a script, pass the YAML on stdin. Import does not select the preset:

```bash
hermes -p <profile> system-prompt preset import my-preset < preset.yaml
```

`strip` is only a starting point for a new preset. It drops the Hermes help paragraph, finishing-the-job, tool-use enforcement, and execution discipline, and it appends no policy. It is not copied in at install, and it is not selected for you.

`hermes system-prompt` and `hermes system-prompt preset`, with nothing after them, print the command list. Add `--help` to any command for its arguments.

In a chat session, `/system-prompt help` prints that same reference. `/system-prompt` reports the last rewrite in this process (preset, sections, characters before and after). `/system-prompt inspect` returns the last rewritten system text. Those notes stay in memory for the running process. They are not written to disk, because the prompt contains paths and memory.

Each profile is independent. Another profile keeps the stock prompt until the plugin is enabled there and a preset is selected.

## Tests

From a checkout of this repository:

```bash
python -m unittest
```

The tests do not import Hermes. They check that [examples/after.md](examples/after.md) is what the rewriter produces from the prompt in [examples/before.md](examples/before.md).

Licensed under MIT. See [LICENSE](LICENSE).
