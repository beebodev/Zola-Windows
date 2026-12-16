"""Dispatch memory commands and plugin hooks onto the provider copy.

This module imports nothing from the store, the world package, forget, the
journal, or the notebook. Discovery registers it. The boot copy is never called.
"""

from __future__ import annotations

import importlib
import json
import sys
import threading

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


_RECALL_LOCK = threading.Lock()
_RECALL_STASH: list = []


def _recall_owner_loaded() -> bool:
    """Workspace owns the turn. Directory sort is not the order."""
    for name, mod in list(sys.modules.items()):
        if str(name).split(".")[-1] != "turn_context":
            continue
        if getattr(mod, "RECALL_OWNER", False):
            return True
    return False


def clear_recall_for_tests() -> None:
    with _RECALL_LOCK:
        _RECALL_STASH.clear()


def flush_recall():
    """Run the stashed adapter after the ticket has been consumed."""
    with _RECALL_LOCK:
        pending = list(_RECALL_STASH)
        _RECALL_STASH.clear()
    parts = []
    for kwargs in pending:
        result = _provider_hook(
            "world.hermes_adapter", "pre_llm_call_hook", "adapter", kwargs
        )
        if isinstance(result, dict):
            text = str(result.get("context") or "")
        elif isinstance(result, str):
            text = result
        else:
            text = ""
        if text.strip():
            parts.append(text)
    if not parts:
        return None
    return {"context": "\n\n".join(parts)}


def forward_adapter(**kwargs):
    # The workspace hook consumes the ticket, then flushes this stash.
    # Memory-only turns have no owner, so the adapter runs here.
    if _recall_owner_loaded():
        with _RECALL_LOCK:
            _RECALL_STASH.append(dict(kwargs))
        return None
    return _provider_hook("world.hermes_adapter", "pre_llm_call_hook", "adapter", kwargs)


def forward_session_end(**kwargs):
    return _provider_hook("time_context", "on_session_end_hook", "session_end", kwargs)


def forward_post_tool(**kwargs):
    return _provider_hook("", "post_tool_call_hook", "post_tool", kwargs)


_BLOCK = {
    "action": "block",
    "message": "I can't use that tool right now.",
}


def forward_pre_tool(**kwargs):
    # An exception here is a failed safety step. The tool does not run.
    try:
        safety = _provider_hook("world.outside", "before_tool", "pre_tool", kwargs)
    except Exception:
        _miss("pre_tool")
        return dict(_BLOCK)
    if isinstance(safety, dict) and safety.get("action") == "block":
        return safety
    return _provider_hook("forget", "pre_tool_call_hook", "pre_tool", kwargs)


def forward_transform(**kwargs):
    # Capture after the tool. The result string is left to the forget hook.
    try:
        _provider_hook("world.outside", "after_tool", "transform", kwargs)
    except Exception:
        _miss("transform")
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
