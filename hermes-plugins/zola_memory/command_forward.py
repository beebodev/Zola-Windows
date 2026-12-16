"""Dispatch memory commands and plugin hooks onto the provider copy.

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


_HOOK_EVENT = "zola_memory.hook_unavailable"


def _miss(hook: str):
    """One content-free event. The turn continues with no injected context."""
    try:
        from . import log as memlog
    except ImportError:
        import log as memlog
    memlog.write_event(_HOOK_EVENT, hook=hook, reason="no_provider")


def _provider_hook(module_suffix: str, func_name: str, hook: str, kwargs: dict):
    """Run the provider copy's hook for this session, or return nothing.

    The boot copy is never called. No provider for the session logs once and
    leaves the turn's context unchanged.
    """
    package = one_provider()
    if package is None:
        _miss(hook)
        return None
    registry = importlib.import_module(package.__name__ + ".registry")
    session_id = str(kwargs.get("session_id") or "")
    if registry.get(session_id) is None:
        _miss(hook)
        return None
    if module_suffix:
        module = importlib.import_module(package.__name__ + "." + module_suffix)
    else:
        module = package
    return getattr(module, func_name)(**kwargs)


def forward_time_context(**kwargs):
    return _provider_hook("time_context", "pre_llm_call_hook", "time", kwargs)


def forward_adapter(**kwargs):
    return _provider_hook("world.hermes_adapter", "pre_llm_call_hook", "adapter", kwargs)


def forward_session_end(**kwargs):
    return _provider_hook("time_context", "on_session_end_hook", "session_end", kwargs)


def forward_post_tool(**kwargs):
    return _provider_hook("", "post_tool_call_hook", "post_tool", kwargs)


def forward_pre_tool(**kwargs):
    return _provider_hook("forget", "pre_tool_call_hook", "pre_tool", kwargs)


def forward_transform(**kwargs):
    return _provider_hook("forget", "transform_tool_result_hook", "transform", kwargs)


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
