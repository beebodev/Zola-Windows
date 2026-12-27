"""zola_memory — Zola-owned local memory provider foundation (P6-D01/D03/D06)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

try:
    from . import log as memlog
    from . import llm_access
    from . import forget
    from . import registry
    from . import time_context
    from .provider import ZolaMemoryProvider
except ImportError:  # P6-STORE: flat unittest discover top — P6-D03
    import log as memlog
    import llm_access
    import forget
    import registry
    import time_context
    from provider import ZolaMemoryProvider

_provider: Optional[ZolaMemoryProvider] = None

# P11-T6: general discovery loads this file as hermes_plugins.zola_memory.
# That copy runs startup and is then retired. The provider copy is a different module.
_BOOT_SPENT = False
_BOOT_RETIRED_LOGGED = False
BOOT_RETIRED_EVENT = "zola_memory.boot_retired"
_RETIRED_SUFFIXES = (
    "store",
    "forget",
    "world.journal",
    "world.notebook",
    "world.notebook_import",
    "world.startup",
)


class BootRetired(RuntimeError):
    """The discovery copy has finished and must not be called again."""


def discovery_module(name: str) -> bool:
    """True for the general-plugin module name, including a second home suffix."""
    if name == "hermes_plugins.zola_memory":
        return True
    prefix = "hermes_plugins.zola_memory__home_"
    if not name.startswith(prefix):
        return False
    digest = name[len(prefix):]
    return len(digest) == 12 and all(c in "0123456789abcdef" for c in digest)

# P6-TIME: re-export registry helpers for older call sites / tests — P6-D05
_registry_put = registry.put
_registry_rekey = registry.rekey
_registry_remove = registry.remove
_registry_get = registry.get
clear_registry_for_tests = registry.clear_for_tests


def _get_plugin_llm() -> Any:
    """Sole call site for ``ctx._plugin_context()`` (private Hermes API @ v2026.9.14)."""
    # P6-STORE: private PluginContext bridge; pinned hermes-agent v2026.9.14 — P6-D04
    ctx = llm_access.get_collector()
    if ctx is None:
        return None
    try:
        return ctx._plugin_context().llm
    except Exception:
        return None


def _probe_llm(provider: ZolaMemoryProvider) -> None:
    llm = _get_plugin_llm()
    provider.llm_available = llm is not None
    memlog.write_event(
        memlog.LOG_EVENT_LLM_PROBE,
        level=logging.WARNING if not provider.llm_available else logging.INFO,
        llm_available=provider.llm_available,
    )


# P6-TIME: stable alias for tests / register — P6-D05
_pre_llm_call_hook = time_context.pre_llm_call_hook


def _reconcile_before_sessions() -> None:
    """Earliest point the pin gives us: plugin load, before any session agent.

    ``AIAgent`` reads USER.md into the system prompt during ``_init_memory``,
    which is before ``provider.initialize``. Restoring here is what a new
    process sees. ``initialize`` and ``on_turn_start`` remain the backstop
    for a change that lands after this process is already up.
    """
    conn = None
    store_mod = None
    try:
        from hermes_constants import get_hermes_home

        try:
            from . import fact_index, store
        except ImportError:
            import fact_index
            import store
        store_mod = store

        if not store.fts5_available():
            return
        home = Path(get_hermes_home())
        conn = store.open_store(home)
        try:
            from .world import notebook as _notebook
            from .world import startup as _startup
        except ImportError:
            from world import notebook as _notebook
            from world import startup as _startup
        if _notebook.cutover_enabled(home):
            # P11-T6: ready is false before replay, import, render and the seal check.
            _startup.run(home, conn)
        else:
            fact_index.run_file_check(conn, home, force=False)
        try:
            from . import forget
        except ImportError:
            import forget
        forget.resume_recovery(conn)
    except Exception as exc:
        try:
            memlog.write_event(
                memlog.LOG_EVENT_RECONCILE,
                ok=False,
                error_type=type(exc).__name__,
            )
        except Exception:
            pass
        return
    finally:
        if conn is not None and store_mod is not None:
            try:
                store_mod.release_lock(conn)
            except Exception:
                pass
            try:
                conn.close()
            except Exception:
                pass


def _seal_open_store() -> None:
    """Fingerprint the notebook after a legitimate write in this process."""
    conn = None
    store_mod = None
    try:
        from hermes_constants import get_hermes_home

        try:
            from . import fact_index, store
        except ImportError:
            import fact_index
            import store
        store_mod = store

        if not store.fts5_available():
            return
        home = Path(get_hermes_home())
        conn = store.open_store(home)
        fact_index.note_legitimate_tool_write(conn, home)
    except Exception as exc:
        try:
            memlog.write_event(
                memlog.LOG_EVENT_LEGITIMATE_SEAL,
                ok=False,
                error_type=type(exc).__name__,
            )
        except Exception:
            pass
    finally:
        if conn is not None and store_mod is not None:
            try:
                store_mod.release_lock(conn)
            except Exception:
                pass
            try:
                conn.close()
            except Exception:
                pass


def post_tool_call_hook(*, tool_name: str = "", result: Any = None, **kwargs: Any) -> None:
    """Seal a committed memory-tool write, including the background-review fork.

    The fork is built with ``skip_memory=True``, so ``on_memory_write`` does not
    run. ``post_tool_call`` still fires in this process. A staged approval did
    not write the file, and any other tool is ignored.
    """
    try:
        from . import fact_index
    except ImportError:
        import fact_index
    if str(kwargs.get("status") or "") == "blocked":
        try:
            from .world import outside
        except ImportError:
            from world import outside
        outside.close_blocked(
            tool_name=str(tool_name or ""),
            session_id=str(kwargs.get("session_id") or ""),
            tool_call_id=kwargs.get("tool_call_id"),
            args=kwargs.get("args") or {},
        )
    else:
        try:
            from .world import outside
        except ImportError:
            from world import outside
        outside.capture_inline(
            tool_name=str(tool_name or ""),
            result=result,
            status=kwargs.get("status"),
            session_id=str(kwargs.get("session_id") or ""),
            tool_call_id=kwargs.get("tool_call_id"),
            turn_id=str(kwargs.get("turn_id") or ""),
            task_id=str(kwargs.get("task_id") or ""),
            args=kwargs.get("args") or {},
        )
    if str(tool_name or "") != "memory":
        return
    if not fact_index.memory_tool_result_committed(result):
        return
    _seal_open_store()


def install_approval_seal() -> None:
    """``/memory approve`` calls ``apply_memory_pending`` and never the hook.

    Chat and the gateway load this plugin, so the wrapper runs in that process
    and updates the shared index. ``hermes memory reset`` does not load plugins.
    """
    try:
        from tools import memory_tool as memory_tool_mod
    except Exception:
        return
    current = memory_tool_mod.apply_memory_pending
    if getattr(current, "_zola_memfile_sealed", False):
        return

    def wrapped(payload: Any, memory_store: Any) -> Any:
        result = current(payload, memory_store)
        try:
            try:
                from . import fact_index
            except ImportError:
                import fact_index
            if fact_index.memory_tool_result_committed(result):
                _seal_open_store()
        except Exception:
            pass
        return result

    wrapped._zola_memfile_sealed = True  # type: ignore[attr-defined]
    memory_tool_mod.apply_memory_pending = wrapped


def _refuse_retired(*_args: Any, **_kwargs: Any) -> None:
    """One content-free event, then refuse. The call writes nothing."""
    global _BOOT_RETIRED_LOGGED
    if not _BOOT_RETIRED_LOGGED:
        _BOOT_RETIRED_LOGGED = True
        try:
            memlog.write_event(BOOT_RETIRED_EVENT, reason="spent")
        except Exception:
            pass
    raise BootRetired()


def _retire_boot_copy() -> None:
    """Mark this module spent and refuse later calls into the startup modules."""
    global _BOOT_SPENT
    import sys

    _BOOT_SPENT = True
    root = __name__
    for suffix in _RETIRED_SUFFIXES:
        mod = sys.modules.get(root + "." + suffix)
        if mod is None:
            continue
        for key, value in list(vars(mod).items()):
            if key.startswith("_"):
                continue
            if not callable(value) or getattr(value, "_zola_boot_retired", False):
                continue
            refused = _refuse_retired
            refused._zola_boot_retired = True  # type: ignore[attr-defined]
            setattr(mod, key, refused)


def _command_handler(tool_name: str):
    """Registry handler. Hermes calls ``handler(args)``; the tool name is bound here."""

    def handler(args, **kwargs):
        try:
            from . import command_forward
        except ImportError:
            import command_forward
        payload = args if isinstance(args, dict) else {}
        return command_forward.call(tool_name, payload, **kwargs)

    return handler


def _register_live_hooks(ctx) -> None:
    """The hooks, on the discovery copy, which owns the hook group.

    Each callback is a forwarder. The provider load registers none. The boot
    copy's own hook functions are not registered, and retirement does not wrap
    the forwarder.
    """
    if ctx is None or not hasattr(ctx, "register_hook"):
        return
    try:
        from . import command_forward
    except ImportError:
        import command_forward
    ctx.register_hook("pre_llm_call", command_forward.forward_time_context)
    ctx.register_hook("pre_llm_call", command_forward.forward_adapter)
    ctx.register_hook("on_session_end", command_forward.forward_session_end)
    ctx.register_hook("post_tool_call", command_forward.forward_post_tool)
    ctx.register_hook("pre_tool_call", command_forward.forward_pre_tool)
    ctx.register_hook("transform_tool_result", command_forward.forward_transform)
    ctx.register_hook("post_llm_call", command_forward.forward_post_llm)
    if hasattr(ctx, "register_middleware"):
        ctx.register_middleware("tool_execution", command_forward.forward_tool_execution)


def _register_command_tools(ctx) -> None:
    """The three commands, at discovery, so the toolset exists before any agent."""
    if ctx is None or not hasattr(ctx, "register_tool"):
        return
    try:
        from .world import memory_tools
    except ImportError:
        from world import memory_tools
    for spec in memory_tools.schemas():
        ctx.register_tool(
            name=spec["name"],
            toolset=memory_tools.TOOLSET,
            schema=spec,
            handler=_command_handler(spec["name"]),
            description=spec.get("description", ""),
            is_async=False,
        )


def register(ctx) -> None:
    """Register the memory provider, or at discovery run startup and retire."""
    # P11-T6: discovery calls this on its own thread and waits for it to return.
    # The three commands are registered here, before any session builds its tool list.
    # The copy then goes inert. The provider load does not register them again.
    if discovery_module(__name__):
        _register_command_tools(ctx)
        _register_live_hooks(ctx)
        _reconcile_before_sessions()
        _retire_boot_copy()
        return
    global _provider
    llm_access.set_collector(ctx)
    provider = ZolaMemoryProvider()
    _provider = provider
    _probe_llm(provider)
    ctx.register_memory_provider(provider)
    install_approval_seal()
    try:
        from .world import writes as _writes
    except ImportError:
        from world import writes as _writes
    # P11-T6: the renderer is the production hook. It no-ops until the cutover is on.
    forget.register_render_hook(_writes.render_before_done)
    _reconcile_before_sessions()
    # P11-T6: hooks are registered once, at discovery. Registering them here
    # would be the fallback group, and discovery has already made that inert.
