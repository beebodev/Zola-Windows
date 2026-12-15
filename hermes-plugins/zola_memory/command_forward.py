"""Dispatch the three memory commands onto the provider copy.

This module imports nothing from the store, the world package, forget, the
journal, or the notebook. Discovery registers it. The boot copy is never called.
"""

from __future__ import annotations

import importlib
import json
import sys

_SOURCE_PREFIX = "_hermes_user_memory.zola_memory__source_"
_GUIDANCE = "Say you can't do that right now; nothing was saved or removed."
_EVENT = "zola_memory.tool_unavailable"


def _source_package(name: str) -> bool:
    if not isinstance(name, str) or not name.startswith(_SOURCE_PREFIX):
        return False
    rest = name[len(_SOURCE_PREFIX):]
    if "." in rest or len(rest) != 16:
        return False
    return all(char in "0123456789abcdef" for char in rest)


def one_provider():
    """The one unspent provider package, or None when it is missing or ambiguous.

    Same shape as ``read_common.memory_forget``: scan loaded modules, skip a
    spent copy, and refuse unless exactly one provider package remains. The
    discovery package is not a candidate.
    """
    found = []
    for name, mod in list(sys.modules.items()):
        if not _source_package(name):
            continue
        if getattr(mod, "_BOOT_SPENT", False):
            continue
        found.append(mod)
    if len(found) == 1:
        return found[0]
    return None


def call(name: str, args: dict | None = None, **kwargs):
    package = one_provider()
    if package is None:
        try:
            from . import log as memlog
        except ImportError:
            import log as memlog
        memlog.write_event(_EVENT, reason="memory_unavailable")
        return json.dumps(
            {
                "ok": False,
                "state": "refused",
                "reason": "memory_unavailable",
                "guidance": _GUIDANCE,
            }
        )
    tools = importlib.import_module(package.__name__ + ".world.memory_tools")
    return tools.handle(name, args, **kwargs)
