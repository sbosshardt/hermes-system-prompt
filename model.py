"""Preset documents and the profile settings that hold them.

Operations here mutate a plain dict. Callers persist that dict. Nothing in this
module imports Hermes.
"""

from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any


def _yaml_backend():
    """A PyYAML-compatible ``safe_load``/``safe_dump`` pair.

    Prefer PyYAML when it is installed; otherwise fall back to ruamel.yaml, the
    only YAML library the Hermes runtime ships (Hermes has no PyYAML), so this
    module loads both standalone and inside the Hermes plugin host.
    """
    try:
        import yaml as pyyaml

        return pyyaml
    except ModuleNotFoundError:
        pass

    import io

    from ruamel.yaml import YAML

    class _RuamelSafe:
        @staticmethod
        def safe_load(stream: Any) -> Any:
            return YAML(typ="safe").load(stream)

        @staticmethod
        def safe_dump(data: Any, stream: Any = None, *, sort_keys: bool = True,
                      allow_unicode: bool = True, default_flow_style: bool = False,
                      **_ignored: Any) -> Any:
            emitter = YAML(typ="safe")
            emitter.default_flow_style = default_flow_style
            emitter.allow_unicode = allow_unicode
            # Instance attribute ruamel's type stubs don't declare; set dynamically.
            setattr(emitter, "sort_base_mapping_type_on_output", sort_keys)
            if stream is None:
                buffer = io.StringIO()
                emitter.dump(data, buffer)
                return buffer.getvalue()
            emitter.dump(data, stream)
            return None

    return _RuamelSafe


yaml = _yaml_backend()

if __package__:  # loaded as part of this plugin's package (Hermes plugin host / dashboard API)
    from .rewrite import SECTION_IDS
else:  # loaded as a top-level module (standalone tests)
    from rewrite import SECTION_IDS

_ROOT = Path(__file__).resolve().parent
_PRESETS = _ROOT / "presets"
_NAME = re.compile(r"^[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*$")
_ACTIONS = frozenset({"keep", "rewrite", "drop"})
TEMPLATES = ("decision-maker", "strip")


class PresetError(ValueError):
    """A preset name, document, or settings change the user can correct."""


def empty_settings() -> dict[str, Any]:
    return {"seeded": False, "active": "", "diagnostics": True, "presets": {}}


def normalize_settings(raw: Any) -> dict[str, Any]:
    settings = empty_settings()
    if not isinstance(raw, dict):
        return settings
    settings["seeded"] = raw.get("seeded") is True
    active = raw.get("active")
    settings["active"] = active.strip() if isinstance(active, str) else ""
    if "diagnostics" in raw:
        settings["diagnostics"] = raw.get("diagnostics") is True
    presets = raw.get("presets")
    if isinstance(presets, dict):
        settings["presets"] = {str(key): copy.deepcopy(value) for key, value in presets.items() if isinstance(value, dict)}
    return settings


def check_name(name: str) -> str:
    cleaned = name.strip()
    if not _NAME.fullmatch(cleaned):
        raise PresetError("Preset names use letters, numbers, and hyphens, and start with a letter or number.")
    return cleaned


def load_template(name: str) -> dict[str, Any]:
    if name not in TEMPLATES:
        raise PresetError(f"Unknown template {name!r}. Templates: {', '.join(TEMPLATES)}.")
    path = _PRESETS / f"{name}.yaml"
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise PresetError(f"Template {name} is not a document.")
    return loaded


def validate_preset(preset: Any) -> dict[str, Any]:
    if not isinstance(preset, dict):
        raise PresetError("A preset is a YAML mapping.")
    sections = preset.get("sections", {})
    if not isinstance(sections, dict):
        raise PresetError("sections must be a mapping.")
    cleaned_sections: dict[str, Any] = {}
    for section_id in SECTION_IDS:
        spec = sections.get(section_id, {"action": "keep"})
        if not isinstance(spec, dict):
            raise PresetError(f"{section_id} must be a mapping.")
        action = spec.get("action") or "keep"
        if action not in _ACTIONS:
            raise PresetError(f"{section_id} action must be keep, rewrite, or drop.")
        entry: dict[str, Any] = {"action": action}
        if isinstance(spec.get("text"), str):
            entry["text"] = spec["text"]
        if isinstance(spec.get("tags"), dict):
            entry["tags"] = {str(key): value for key, value in spec["tags"].items() if isinstance(value, str)}
        cleaned_sections[section_id] = entry
    policy = preset.get("policy", "")
    if not isinstance(policy, str):
        raise PresetError("policy must be text.")
    edits = preset.get("edits") or []
    if not isinstance(edits, list):
        raise PresetError("edits must be a list.")
    cleaned_edits = []
    for edit in edits:
        if not isinstance(edit, dict):
            raise PresetError("Each edit must be a mapping.")
        if isinstance(edit.get("drop_heading"), str):
            cleaned_edits.append({"drop_heading": edit["drop_heading"]})
        elif isinstance(edit.get("find"), str) and isinstance(edit.get("replace"), str):
            cleaned_edits.append({"find": edit["find"], "replace": edit["replace"]})
        else:
            raise PresetError("An edit needs find and replace, or drop_heading.")
    template = preset.get("template") or ""
    if not isinstance(template, str):
        raise PresetError("template must be text.")
    return {"template": template, "policy": policy, "sections": cleaned_sections, "edits": cleaned_edits}


def blank_preset() -> dict[str, Any]:
    return validate_preset({"template": "", "policy": "", "sections": {}, "edits": []})


def seed(settings: dict[str, Any]) -> bool:
    """Copy decision-maker once. Does not select it. Returns True when settings changed."""
    if settings.get("seeded") is True:
        return False
    settings["seeded"] = True
    presets = settings.setdefault("presets", {})
    if "decision-maker" not in presets:
        presets["decision-maker"] = validate_preset(load_template("decision-maker"))
    return True


def revert(settings: dict[str, Any]) -> None:
    """Replace the profile's prompt settings with a fresh inactive seed."""
    fresh = empty_settings()
    fresh["seeded"] = True
    fresh["presets"]["decision-maker"] = validate_preset(load_template("decision-maker"))
    settings.clear()
    settings.update(fresh)


def _presets(settings: dict[str, Any]) -> dict[str, Any]:
    presets = settings.setdefault("presets", {})
    if not isinstance(presets, dict):
        settings["presets"] = {}
        return settings["presets"]
    return presets


def use(settings: dict[str, Any], name: str) -> str:
    cleaned = check_name(name)
    if cleaned not in _presets(settings):
        raise PresetError(f"No preset named {cleaned}.")
    settings["active"] = cleaned
    return cleaned


def create(settings: dict[str, Any], name: str, source: str | None) -> str:
    """Create a preset and select it. *source* is a template name or an existing preset."""
    cleaned = check_name(name)
    presets = _presets(settings)
    if cleaned in presets:
        raise PresetError(f"{cleaned} already exists.")
    if not source:
        document = blank_preset()
    elif source in presets:
        document = copy.deepcopy(presets[source])
    elif source in TEMPLATES:
        document = validate_preset(load_template(source))
    else:
        raise PresetError(f"Nothing named {source} to copy. Use a template ({', '.join(TEMPLATES)}) or an existing preset.")
    presets[cleaned] = document
    settings["active"] = cleaned
    return cleaned


def rename(settings: dict[str, Any], old: str, new: str) -> str:
    source = check_name(old)
    target = check_name(new)
    presets = _presets(settings)
    if source not in presets:
        raise PresetError(f"No preset named {source}.")
    if target in presets:
        raise PresetError(f"{target} already exists.")
    presets[target] = presets.pop(source)
    if settings.get("active") == source:
        settings["active"] = target
    return target


def delete(settings: dict[str, Any], name: str) -> None:
    cleaned = check_name(name)
    presets = _presets(settings)
    if cleaned not in presets:
        raise PresetError(f"No preset named {cleaned}.")
    del presets[cleaned]
    if settings.get("active") == cleaned:
        settings["active"] = ""


def reset(settings: dict[str, Any], name: str) -> None:
    cleaned = check_name(name)
    presets = _presets(settings)
    current = presets.get(cleaned)
    if not isinstance(current, dict):
        raise PresetError(f"No preset named {cleaned}.")
    template = current.get("template") or ""
    if template not in TEMPLATES:
        raise PresetError(f"{cleaned} was not created from a template, so there is nothing to reset it to.")
    restored = validate_preset(load_template(template))
    presets[cleaned] = restored


def restore(settings: dict[str, Any], name: str) -> None:
    cleaned = check_name(name)
    if cleaned not in TEMPLATES:
        raise PresetError(f"Restore copies a template. Templates: {', '.join(TEMPLATES)}.")
    presets = _presets(settings)
    if cleaned in presets:
        raise PresetError(f"{cleaned} already exists. Reset overwrites it; restore is for a preset that was deleted.")
    presets[cleaned] = validate_preset(load_template(cleaned))


def save_document(settings: dict[str, Any], name: str, document: Any, *, select: bool) -> None:
    cleaned = check_name(name)
    presets = _presets(settings)
    presets[cleaned] = validate_preset(document)
    if select:
        settings["active"] = cleaned


def import_document(settings: dict[str, Any], name: str, document: Any) -> None:
    """Replace or create a preset from YAML. Does not select it."""
    save_document(settings, name, document, select=False)


def dump_preset(preset: dict[str, Any]) -> str:
    return yaml.safe_dump(preset, sort_keys=False, allow_unicode=True)


def load_preset_yaml(text: str) -> dict[str, Any]:
    loaded = yaml.safe_load(text)
    return validate_preset(loaded)
