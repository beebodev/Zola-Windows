"""Zola memory command tools — registered, not offered (P11-T3)."""

from __future__ import annotations

from typing import Any, Dict

try:
    from . import writes
except ImportError:
    from world import writes

TOOLSET = "zola_memory_cmds"

_SCHEMAS = (
    {
        "name": "zola_save",
        "description": "Internal save hook (not offered in T3).",
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "zola_forget_scope",
        "description": "Internal forget hook (not offered in T3).",
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
    },
)


def schemas() -> tuple[Dict[str, Any], ...]:
    return _SCHEMAS


def handle(name: str, _args: dict, **_kwargs: Any) -> str:
    if name == "zola_save":
        return writes.write_propose()
    if name == "zola_forget_scope":
        return writes.write_forget()
    return '{"ok":false,"reason":"unknown_tool"}'