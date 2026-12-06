"""Apply a preset document to provider request kwargs.

The functions here do not read config or import Hermes. A preset is a dict:

    {
      "template": "decision-maker" | "strip" | "",
      "policy": "...",
      "sections": {
        "<id>": {"action": "keep" | "rewrite" | "drop", "text": "...", "tags": {...}}
      },
      "edits": [{"find": "...", "replace": "..."} | {"drop_heading": "# Title"}]
    }
"""

from __future__ import annotations

import copy
import re
from typing import Any

MARKER = "<!-- hermes-system-prompt -->"

SECTION_IDS = (
    "execution_discipline",
    "skills_instruction",
    "task_completion",
    "tool_use_enforcement",
    "parallel_tool_calls",
    "hermes_help",
)

_HEADINGS = {
    "task_completion": "# Finishing the job",
    "parallel_tool_calls": "# Parallel tool calls",
    "tool_use_enforcement": "# Tool-use enforcement",
    "execution_discipline": "# Execution discipline",
}

_SYSTEM_ROLES = frozenset({"system", "developer"})
_TEXT_TYPES = frozenset({None, "text", "input_text"})
_TAG_RE_CACHE: dict[str, re.Pattern[str]] = {}


def _tag_re(tag: str) -> re.Pattern[str]:
    compiled = _TAG_RE_CACHE.get(tag)
    if compiled is None:
        compiled = re.compile(rf"<{re.escape(tag)}>.*?</{re.escape(tag)}>", re.DOTALL)
        _TAG_RE_CACHE[tag] = compiled
    return compiled


def _line_start(text: str, index: int) -> bool:
    return index == 0 or text[index - 1] == "\n"


def _find_line(text: str, token: str, start: int = 0) -> int:
    index = text.find(token, start)
    while index >= 0 and not _line_start(text, index):
        index = text.find(token, index + 1)
    return index


def _heading_span(text: str, heading: str) -> tuple[int, int] | None:
    start = _find_line(text, heading)
    if start < 0:
        return None
    rest_at = start + len(heading)
    match = re.search(r"\n\n#{1,6} ", text[rest_at:])
    end = rest_at + match.start() if match else len(text)
    return start, end


def _skills_span(text: str) -> tuple[int, int] | None:
    heading = _find_line(text, "## Skills")
    if heading < 0:
        return None
    start = heading + len("## Skills")
    if text[start:start + 1] == "\n":
        start += 1
    end = text.find("<available_skills>", start)
    if end < 0:
        return None
    return start, end


def _help_span(text: str) -> tuple[int, int] | None:
    start = _find_line(text, "For help with Hermes Agent itself")
    if start < 0:
        return None
    match = re.search(r"\n\n#{1,6} ", text[start:])
    end = start + match.start() if match else len(text)
    return start, end


def _section_span(text: str, section_id: str) -> tuple[int, int] | None:
    if section_id == "skills_instruction":
        return _skills_span(text)
    if section_id == "hermes_help":
        return _help_span(text)
    heading = _HEADINGS.get(section_id)
    if heading is None:
        return None
    return _heading_span(text, heading)


def _replace_span(text: str, span: tuple[int, int], replacement: str) -> str:
    start, end = span
    return text[:start] + replacement + text[end:]


def _apply_sections(text: str, preset: dict[str, Any], touched: list[str]) -> str:
    sections = preset.get("sections") if isinstance(preset.get("sections"), dict) else {}
    # Drop and rewrite from the end of the string so earlier spans stay valid.
    spans: list[tuple[int, str, dict[str, Any]]] = []
    for section_id in SECTION_IDS:
        spec = sections.get(section_id)
        if not isinstance(spec, dict):
            continue
        action = spec.get("action") or "keep"
        if action == "keep":
            continue
        span = _section_span(text, section_id)
        if span is None:
            continue
        spans.append((span[0], section_id, spec))
    for _start, section_id, spec in sorted(spans, key=lambda item: item[0], reverse=True):
        span = _section_span(text, section_id)
        if span is None:
            continue
        action = spec.get("action")
        if action == "drop":
            start, end = span
            # Keep a single blank line where a removed block sat between neighbors.
            text = text[:start].rstrip() + "\n\n" + text[end:].lstrip("\n")
            touched.append(section_id)
            continue
        if action != "rewrite":
            continue
        if section_id == "execution_discipline":
            block = text[span[0]:span[1]]
            tags = spec.get("tags") if isinstance(spec.get("tags"), dict) else {}
            changed = False
            for tag, replacement in tags.items():
                if not isinstance(tag, str) or not isinstance(replacement, str):
                    continue
                updated, count = _tag_re(tag).subn(replacement.strip(), block, count=1)
                if count:
                    block = updated
                    changed = True
            if changed:
                text = _replace_span(text, span, block)
                touched.append(section_id)
            continue
        replacement = spec.get("text")
        if not isinstance(replacement, str):
            continue
        if section_id == "skills_instruction":
            original = text[span[0]:span[1]]
            if not replacement.endswith("\n"):
                replacement += "\n"
            if original.endswith("\n\n") and not replacement.endswith("\n\n"):
                replacement += "\n"
        text = _replace_span(text, span, replacement)
        touched.append(section_id)
    return text


def _apply_edits(text: str, preset: dict[str, Any], touched: list[str]) -> str:
    edits = preset.get("edits")
    if not isinstance(edits, list):
        return text
    for edit in edits:
        if not isinstance(edit, dict):
            continue
        if isinstance(edit.get("drop_heading"), str) and edit["drop_heading"].strip():
            span = _heading_span(text, edit["drop_heading"].strip())
            if span is None:
                continue
            start, end = span
            text = text[:start].rstrip() + "\n\n" + text[end:].lstrip("\n")
            touched.append("edit")
            continue
        find = edit.get("find")
        replace = edit.get("replace")
        if isinstance(find, str) and find and isinstance(replace, str) and find in text:
            text = text.replace(find, replace)
            touched.append("edit")
    return text


def apply_text(text: str, preset: dict[str, Any], *, append_policy: bool, touched: list[str]) -> str:
    """Rewrite one system string. Policy is appended only when *append_policy* is set."""
    text = _apply_sections(text, preset, touched)
    text = _apply_edits(text, preset, touched)
    policy = preset.get("policy")
    if append_policy and isinstance(policy, str) and policy.strip() and MARKER not in text:
        text = text.rstrip() + "\n\n" + policy.strip() + "\n" + MARKER + "\n"
        touched.append("policy")
    return text


class _Slot:
    def __init__(self, container: dict[str, Any], key: str) -> None:
        self.container = container
        self.key = key

    @property
    def value(self) -> str:
        return self.container[self.key]

    @value.setter
    def value(self, new: str) -> None:
        self.container[self.key] = new


def _add_content_slots(slots: list[_Slot], container: dict[str, Any], key: str) -> None:
    content = container.get(key)
    if isinstance(content, str):
        slots.append(_Slot(container, key))
        return
    if not isinstance(content, list):
        return
    for part in content:
        if not isinstance(part, dict):
            continue
        if part.get("type") not in _TEXT_TYPES or not isinstance(part.get("text"), str):
            continue
        slots.append(_Slot(part, "text"))


def system_slots(request: dict[str, Any]) -> list[_Slot]:
    """System and developer text in a provider request. User text is not included."""
    slots: list[_Slot] = []
    if isinstance(request.get("instructions"), str):
        slots.append(_Slot(request, "instructions"))
    if "system" in request:
        _add_content_slots(slots, request, "system")
    for key in ("messages", "input"):
        items = request.get(key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict) or item.get("role") not in _SYSTEM_ROLES:
                continue
            _add_content_slots(slots, item, "content")
    return slots


def apply_request(request: dict[str, Any], preset: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Return ``(rewritten request, stats)``. The request is ``None`` when nothing changed."""
    cloned = copy.deepcopy(request)
    slots = system_slots(cloned)
    before = "".join(slot.value for slot in slots)
    touched: list[str] = []
    last = len(slots) - 1
    for index, slot in enumerate(slots):
        slot.value = apply_text(slot.value, preset, append_policy=index == last, touched=touched)
    after = "".join(slot.value for slot in slots)
    stats = {
        "sections": list(dict.fromkeys(touched)),
        "chars_before": len(before),
        "chars_after": len(after),
    }
    if cloned == request:
        return None, stats
    return cloned, stats
