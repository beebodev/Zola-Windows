"""Dispatch memory commands and plugin hooks onto the provider copy.

Module-level imports stay off the store, the world package, forget, the
journal, and the notebook. Session end calls fingerprint maintenance.
Discovery registers it. The boot copy is never called.
"""

from __future__ import annotations

import importlib
import json
import sys
import threading
import time
import types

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


def forward_post_llm(**kwargs):
    return _provider_hook("time_context", "handle_post_llm_call", "post_llm", kwargs)


_RECALLED_TURN = ""


def _recall_box():
    """One stamp for every loaded copy of this module."""
    name = "_zola_memory_recalled_turn"
    box = sys.modules.get(name)
    if not isinstance(box, types.ModuleType):
        box = types.ModuleType(name)
        box.turn_id = ""
        sys.modules[name] = box
    return box


def clear_recall_for_tests() -> None:
    global _RECALLED_TURN
    _RECALLED_TURN = ""
    _recall_box().turn_id = ""


def _origin_modules():
    """Loaded workspace origin modules. Never imports one."""
    found = []
    seen = set()
    for name, mod in list(sys.modules.items()):
        if not hasattr(mod, "consume_for_hook"):
            continue
        matched = name == "origin" or (name.endswith(".origin") and "zola_workspace" in name)
        if not matched or id(mod) in seen:
            continue
        seen.add(id(mod))
        found.append(mod)
    return found


def _log_recall(reason: str) -> None:
    try:
        from . import log as memlog
    except ImportError:
        import log as memlog
    memlog.write_event("zola_memory.recall", reason=reason)


def recall_once(**kwargs):
    """Consume the ticket, then recall. One turn, then nothing is kept."""
    global _RECALLED_TURN
    turn_id = str(kwargs.get("turn_id") or "")
    box = _recall_box()
    if turn_id and turn_id == box.turn_id:
        return None
    contexts = []
    seen_contexts = set()
    for name, mod in list(sys.modules.items()):
        if not hasattr(mod, "record_pre_llm_call"):
            continue
        matched = name == "turn_context" or (
            name.endswith(".turn_context") and "zola_workspace" in name
        )
        if not matched or id(mod) in seen_contexts:
            continue
        seen_contexts.add(id(mod))
        contexts.append(mod)
    if len(contexts) > 1:
        _log_recall("ticket_not_consumed")
        return None
    if len(contexts) == 1:
        message = kwargs.get("user_message") if isinstance(kwargs.get("user_message"), str) else ""
        try:
            contexts[0].record_pre_llm_call(
                turn_id=turn_id,
                task_id=str(kwargs.get("task_id") or ""),
                session_id=str(kwargs.get("session_id") or ""),
                platform=str(kwargs.get("platform") or ""),
                parent_session_id=str(kwargs.get("parent_session_id") or ""),
                user_message=message,
            )
        except Exception:
            _log_recall("ticket_not_consumed")
            return None
    found = _origin_modules()
    if len(found) > 1:
        _log_recall("ticket_not_consumed")
        return None
    if len(found) == 1:
        message = kwargs.get("user_message") if isinstance(kwargs.get("user_message"), str) else ""
        try:
            reason = found[0].consume_for_hook(turn_id, message)
        except Exception:
            _log_recall("ticket_not_consumed")
            return None
        if reason:
            _log_recall("ticket_not_consumed")
            return None
    result = _provider_hook("world.hermes_adapter", "pre_llm_call_hook", "adapter", kwargs)
    if turn_id:
        box.turn_id = turn_id
        _RECALLED_TURN = turn_id
    return result


def flush_recall():
    """Old stash entry. It no longer replays a previous turn."""
    return None


def forward_adapter(**kwargs):
    return recall_once(**kwargs)


# Hermes pin 345cd2b fires the plugin hook on_session_end from finalize_turn
# (agent/turn_finalizer.py), once per turn. The memory provider's own
# on_session_end is not called there. Cleanup is off that return path.
_MAINTAIN_INTERVAL_S = 60.0
_MAINTAIN_LOCK = threading.Lock()
_MAINTAIN_THREAD = None
_MAINTAIN_LAST = 0.0


def _maintain_failed(reason: str) -> None:
    """One content-free event. A missed cleanup is not silent."""
    try:
        from . import log as memlog
    except ImportError:
        import log as memlog
    memlog.write_event("fingerprint_maintain", reason=reason)


def _run_maintain() -> None:
    try:
        package = one_provider()
        if package is None:
            _maintain_failed("no_provider")
            return
        module = importlib.import_module(package.__name__ + ".world.fingerprints")
        module.maintain_off_turn()
    except Exception:
        _maintain_failed("failed")


def _schedule_maintain() -> None:
    """Start one cleanup if none is running and the last one was not recent.

    The hook returns as soon as the thread is started. A scan cannot hold the
    next turn. A turn a moment later does not start a second scan.
    """
    global _MAINTAIN_THREAD, _MAINTAIN_LAST
    now = time.monotonic()
    with _MAINTAIN_LOCK:
        if _MAINTAIN_THREAD is not None and _MAINTAIN_THREAD.is_alive():
            return
        if _MAINTAIN_LAST and now - _MAINTAIN_LAST < _MAINTAIN_INTERVAL_S:
            return
        _MAINTAIN_LAST = now
        thread = threading.Thread(
            target=_run_maintain, name="zola_fingerprint_maintain", daemon=True,
        )
        _MAINTAIN_THREAD = thread
        try:
            thread.start()
        except Exception:
            _maintain_failed("failed")


def forward_session_end(**kwargs):
    ended = _provider_hook("time_context", "on_session_end_hook", "session_end", kwargs)
    _schedule_maintain()
    try:
        try:
            from .world import outside
        except ImportError:
            from world import outside
        outside.end_turn(
            str(kwargs.get("session_id") or ""),
            str(kwargs.get("turn_id") or ""),
        )
    except Exception:
        _maintain_failed("turn_text")
    return ended


def forward_post_tool(**kwargs):
    return _provider_hook("", "post_tool_call_hook", "post_tool", kwargs)


_BLOCK = {
    "action": "block",
    "message": "I can't use that tool right now.",
}


def _mark_outside_tool(kwargs: dict) -> None:
    """Taint through the workspace module. This does not need the memory provider."""
    name = str(kwargs.get("tool_name") or "")
    try:
        from .world.outside import INSIDE_TOOLS, _mark
    except ImportError:
        from world.outside import INSIDE_TOOLS, _mark
    if not name or name in INSIDE_TOOLS or name == "session_search":
        return
    _mark(str(kwargs.get("session_id") or ""), str(kwargs.get("task_id") or ""))


def _provider_ready(kwargs: dict) -> bool:
    """True when the live provider can capture. The boot copy has no store."""
    package = one_provider()
    if package is None:
        return False
    registry = importlib.import_module(package.__name__ + ".registry")
    session_id = str(kwargs.get("session_id") or "")
    return registry.get(session_id) is not None


def forward_pre_tool(**kwargs):
    # The mark is first only when the live provider cannot capture yet.
    # A mark on a ready session made the next capture look like a lost one.
    if not _provider_ready(kwargs):
        try:
            _mark_outside_tool(kwargs)
        except Exception:
            _miss("pre_tool")
            return dict(_BLOCK)
        _miss("pre_tool")
        try:
            return _provider_hook("forget", "pre_tool_call_hook", "pre_tool", kwargs)
        except Exception:
            _miss("pre_tool")
            return dict(_BLOCK)
    try:
        safety = _provider_hook("world.outside", "before_tool", "pre_tool", kwargs)
    except Exception:
        _miss("pre_tool")
        return dict(_BLOCK)
    if isinstance(safety, dict) and safety.get("action") == "block":
        return safety
    return _provider_hook("forget", "pre_tool_call_hook", "pre_tool", kwargs)


def forward_tool_execution(**kwargs):
    """Wrap a tool call. session_search results lose anything he asked to forget."""
    next_call = kwargs.get("next_call")
    args = kwargs.get("args")
    if not callable(next_call):
        return None
    result = next_call(args if isinstance(args, dict) else {})
    if str(kwargs.get("tool_name") or "") != "session_search":
        return result
    try:
        package = one_provider()
        if package is not None:
            forget_mod = importlib.import_module(package.__name__ + ".forget")
        else:
            try:
                from . import forget as forget_mod
            except ImportError:
                import forget as forget_mod
        return forget_mod.hide_forgotten_search(result)
    except Exception:
        return result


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
