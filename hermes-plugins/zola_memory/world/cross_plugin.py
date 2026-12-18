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


def _spent_boot_copy(name: str) -> bool:
    """The discovery package has finished. Its modules are not a guards answer."""
    parts = str(name or "").split(".")
    if len(parts) < 2 or parts[0] != "hermes_plugins":
        return False
    second = parts[1]
    if second != "zola_memory" and not second.startswith("zola_memory__home_"):
        return False
    package = sys.modules.get("hermes_plugins." + second)
    return bool(getattr(package, "_BOOT_SPENT", False))


def resolve_memory_guard():
    """The one loaded guards module, or None when it is missing or ambiguous."""
    found = []
    for name, mod in list(sys.modules.items()):
        if _spent_boot_copy(name) or not guards_module_name(name):
            continue
        if not hasattr(mod, "evaluate_memory_taint"):
            continue
        found.append(mod)
    if len(found) != 1:
        return None
    return found[0]


def resolve_workspace(module_tail: str, required: str | None = None):
    """One loaded workspace module. Never imports it. None if missing or ambiguous."""
    found = []
    seen = set()
    for name, mod in list(sys.modules.items()):
        if _spent_boot_copy(name):
            continue
        parts = name.split(".")
        matched = name == module_tail or (
            bool(parts) and parts[-1] == module_tail and "zola_workspace" in parts[:-1]
        )
        if not matched:
            continue
        if required is not None and not hasattr(mod, required):
            continue
        if id(mod) in seen:
            continue
        seen.add(id(mod))
        found.append((name, mod))
    workspace = [mod for name, mod in found if "zola_workspace" in name]
    if len(workspace) == 1:
        return workspace[0]
    if len(workspace) > 1:
        return None
    if len(found) == 1:
        return found[0][1]
    return None
