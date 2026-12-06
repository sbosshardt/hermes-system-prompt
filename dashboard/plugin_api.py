"""Dashboard routes mounted at /api/plugins/hermes-system-prompt/.

The dashboard's auth gate covers these routes. Hermes scopes the request to the
profile named by ``?profile=`` before the handler runs, so reads and writes land
on that profile's config.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

_ROOT = Path(__file__).resolve().parents[1]
_PKG = "hermes_system_prompt_api"


def _package():
    package = sys.modules.get(_PKG)
    if package is None:
        package = types.ModuleType(_PKG)
        package.__path__ = [str(_ROOT)]  # type: ignore[attr-defined]
        package.__package__ = _PKG
        sys.modules[_PKG] = package
    return package


def _module(name: str):
    full = "%s.%s" % (_PKG, name)
    loaded = sys.modules.get(full)
    if loaded is not None:
        return loaded
    _package()
    spec = importlib.util.spec_from_file_location(full, _ROOT / ("%s.py" % name))
    if spec is None or spec.loader is None:
        raise ImportError("Cannot load %s" % name)
    module = importlib.util.module_from_spec(spec)
    module.__package__ = _PKG
    sys.modules[full] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        # Never leave a half-initialized module cached: a later request would
        # get it back from sys.modules and fail with a confusing AttributeError
        # instead of re-running the import.
        sys.modules.pop(full, None)
        raise
    return module


store = _module("store")
model = _module("model")
help_text = _module("help_text")

router = APIRouter()


class Mutation(BaseModel):
    action: str
    name: str = ""
    new_name: str = ""
    source: str = ""
    document: Optional[dict[str, Any]] = None
    diagnostics: Optional[bool] = None
    confirm: bool = False


def _state() -> dict[str, Any]:
    settings = store.ensure()
    selected = settings.get("active") or ""
    if selected not in settings["presets"]:
        selected = ""
    return {
        "profile": store.profile_name(),
        "active": selected,
        "diagnostics": settings.get("diagnostics", True) is not False,
        "seeded": settings.get("seeded") is True,
        "presets": settings["presets"],
        "templates": list(model.TEMPLATES),
        "sections": _sections(),
        "help": {
            "opening": list(help_text.OPENING),
            "keep": help_text.KEEP_LINE,
            "rewrite": help_text.REWRITE_LINE,
            "drop": help_text.DROP_LINE,
            "reset": help_text.RESET_LINE,
            "revert": help_text.REVERT_LINE,
        },
    }


def _sections():
    rewrite = _module("rewrite")
    return list(rewrite.SECTION_IDS)


@router.get("/state")
def get_state() -> dict[str, Any]:
    payload = _state()
    payload["sections"] = _sections()
    return payload


def _require_confirm(body: Mutation, message: str) -> None:
    if not body.confirm:
        raise model.PresetError(message)


@router.post("/state")
def post_state(body: Mutation) -> dict[str, Any]:
    action = body.action.strip()

    def mutate(settings: dict[str, Any]) -> bool:
        if action == "use":
            model.use(settings, body.name)
        elif action == "create":
            model.create(settings, body.name, body.source.strip() or None)
        elif action == "rename":
            model.rename(settings, body.name, body.new_name)
        elif action == "delete":
            model.delete(settings, body.name)
        elif action == "reset":
            _require_confirm(body, "Reset needs confirmation.")
            model.reset(settings, body.name)
        elif action == "restore":
            _require_confirm(body, "Restore needs confirmation.")
            model.restore(settings, body.name)
        elif action == "revert":
            _require_confirm(body, "Revert needs confirmation.")
            model.revert(settings)
        elif action == "save":
            if body.document is None:
                raise model.PresetError("save needs a preset document.")
            model.save_document(settings, body.name, body.document, select=False)
        elif action == "diagnostics":
            if body.diagnostics is None:
                raise model.PresetError("diagnostics needs a true or false value.")
            settings["diagnostics"] = body.diagnostics is True
        else:
            raise model.PresetError("Unknown action %s." % action)
        return True

    try:
        store.update(mutate)
    except model.PresetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _state()
