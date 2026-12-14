"""Find another plugin's already-loaded module. Never import one."""

from __future__ import annotations

import sys


def _digest(text: str) -> bool:
    return len(text) == 16 and all(c in "0123456789abcdefABCDEF" for c in text)


def guards_module_name(name: str) -> bool:
    """True for the workspace guards module under its serve name."""
    if name == "hermes_plugins.zola_workspace.guards":
        return True
    prefix = "hermes_plugins.zola_workspace__source_"
    suffix = ".guards"
    if name.startswith(prefix) and name.endswith(suffix):
        return _digest(name[len(prefix) : -len(suffix)])
    return False


def resolve_memory_guard():
    """The one loaded guards module, or None when it is missing or ambiguous."""
    found = []
    for name, mod in list(sys.modules.items()):
        if not guards_module_name(name):
            continue
        if not hasattr(mod, "evaluate_memory_taint"):
            continue
        found.append(mod)
    if len(found) != 1:
        return None
    return found[0]
