"""ZolaMemoryProvider — fact index foundation (P6-D01/D03/D06)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from agent.memory_provider import MemoryProvider

try:
    from . import (
        consolidate,
        fact_index,
        forget,
        log as memlog,
        pending,
        registry,
        retrieve,
        store,
    )
except ImportError:  # P6-STORE: flat unittest discover top — P6-D03
    import consolidate
    import fact_index
    import forget
    import log as memlog
    import pending
    import registry
    import retrieve
    import store

# P6-STORE: provider identity — P6-D03
PROVIDER_NAME = "zola_memory"
# P11-T7-PROMOTE: the most shutdown waits, in total, for background workers.
SHUTDOWN_JOIN_S = 2.0


def _asks_undo(message: str) -> bool:
    words = " ".join((message or "").casefold().split())
    return words in {"undo", "undo that", "undo it"} or words.startswith("undo ")


class ZolaMemoryProvider(MemoryProvider):
    """Indexes USER.md/MEMORY.md; exposes erase-only forget_memory (P6-D06)."""

    def __init__(self) -> None:
        import threading

        self.llm_available = False
        self._conn = None
        self._hermes_home: Optional[Path] = None
        self._session_id: Optional[str] = None
        self._platform: str = ""
        self._parent_session_id: str = ""
        self._current_user_message = ""
        self._initialized = False
        self._shutting_down = False
        # P6-STORE: provider-level lock mirrors connection lock — P6-D03
        self._lock = threading.RLock()
        # P6-FORGET: disposition / hold / candidates (process memory) — P6-D06
        self._forget_state = forget.ForgetSessionState()
        # P6-EPISODES: per-session turn index (ordering metadata only; not dedupe) — P6-D04
        self._turn_index = 0
        self._save_turn_index: Optional[int] = None
        self._turn_id = ""
        self._previous_turn_id = ""
        self._take_back: Optional[Dict[str, Any]] = None
        self._take_back_for = ""
        self._last_forget_result: Dict[str, Any] = {
            "ok": False,
            "state": "nothing_committed",
            "disclosure": "",
        }

    @staticmethod
    def _get_plugin_llm():
        """Resolve plugin LLM without importing package __init__ by shadowed name."""
        try:
            from . import _get_plugin_llm as getter  # type: ignore

            return getter
        except ImportError:
            import llm_access

            def getter() -> Any:
                ctx = llm_access.get_collector()
                if ctx is None:
                    return None
                try:
                    return ctx._plugin_context().llm
                except Exception:
                    return None

            return getter

    @property
    def name(self) -> str:
        return PROVIDER_NAME

    def is_available(self) -> bool:
        # P6-STORE: fail closed without FTS5 — P6-D03
        return store.fts5_available()

    def unavailable_reason(self) -> str:
        if not store.fts5_available():
            return "SQLite FTS5 is not available in this Python runtime"
        return ""

    def initialize(self, session_id: str, **kwargs) -> None:
        import time as _time

        t0 = _time.perf_counter()
        hermes_home = Path(kwargs.get("hermes_home") or "")
        if not hermes_home:
            from hermes_constants import get_hermes_home

            hermes_home = Path(get_hermes_home())
        self._hermes_home = hermes_home
        # P11-T4: read tools capture into this store. They do not open it themselves.
        # The first turn surfaces mail in pre_llm_call, before on_turn_start.
        # world.outside has to be loaded here, or that briefing writes a gap.
        try:
            from .world import outside as _outside
            from .world import fingerprints as _fingerprints
        except ImportError:
            from world import outside as _outside
            from world import fingerprints as _fingerprints
        _fingerprints.set_capture_home(hermes_home)
        try:
            from .world import notebook as _notebook
        except ImportError:
            from world import notebook as _notebook
        _notebook.note_builtin_memory_tool(hermes_home)
        # P6-FORGET: platform/parent for schema omit + tool refuse — P6-D06
        self._platform = str(kwargs.get("platform") or "")
        self._parent_session_id = str(kwargs.get("parent_session_id") or "")

        # P6-STORE: probe host LLM once — P6-D04
        try:
            llm = self._get_plugin_llm()()
        except Exception:
            llm = None
        self.llm_available = llm is not None
        memlog.write_event(
            memlog.LOG_EVENT_LLM_PROBE,
            level=logging.WARNING if not self.llm_available else logging.INFO,
            llm_available=self.llm_available,
        )

        fts_ok = store.fts5_available()
        if not fts_ok:
            memlog.write_event(
                memlog.LOG_EVENT_INITIALIZE,
                ok=False,
                schema_version=store.SCHEMA_VERSION,
                fts_ok=False,
                import_count=0,
                elapsed_ms=int((_time.perf_counter() - t0) * 1000),
            )
            return

        with self._lock:
            self._shutting_down = False
            try:
                from .world import after_save as _after_save
            except ImportError:
                from world import after_save as _after_save
            _after_save.start()
            self._conn = store.open_store(hermes_home)
            result = fact_index.run_file_check(self._conn, hermes_home, force=True)
            self._initialized = True
            self._session_id = session_id or ""
            # P6-FORGET: restart with meta hold but empty candidates → expire — P6-D06
            forget.expire_orphan_hold_on_restart(self)
        # P6-TIME: registry only after store open + file check succeed — P6-D05
        if self._session_id:
            registry.put(self._session_id, self)
        # P6-EPISODES: quiet timer + initialize backlog consolidate signal — P6-D04
        # S51M-FIX: register this provider; timer picks any live peer for the shared DB
        consolidate.start_quiet_timer(self)
        try:
            with store.locked(self._conn):
                backlog = pending.count_pending(self._conn)
        except Exception:
            backlog = 0
        if backlog:
            consolidate.request_consolidate(self, "initialize")
        try:
            from .world import after_save as _after_save
        except ImportError:
            from world import after_save as _after_save
        _after_save.retry(self)
        memlog.write_event(
            memlog.LOG_EVENT_INITIALIZE,
            ok=True,
            schema_version=store.SCHEMA_VERSION,
            fts_ok=True,
            import_count=result.get("added", 0),
            elapsed_ms=int((_time.perf_counter() - t0) * 1000),
        )

    def system_prompt_block(self) -> str:
        return ""

    def get_tool_schemas(self) -> List[Dict[str, Any]]:
        # P6-FORGET: Hermes add_provider reads schemas before initialize (platform unset) — P6-D06
        if not self._initialized:
            return [forget.FORGET_MEMORY_SCHEMA]
        # After initialize: omit for non-the speaker conversations (cron/parent); refuse still in handler
        if not forget.is_speaker_conversation(self._platform, self._parent_session_id):
            return []
        return [forget.FORGET_MEMORY_SCHEMA]

    def handle_tool_call(self, tool_name: str, args: Dict[str, Any], **kwargs: Any) -> str:
        # P11-T0: no lock across the tool call. Forget's network step stays
        # outside every lock; the marker and the process lock cover memory.
        if tool_name != forget.TOOL_NAME:
            return '{"ok":false,"refused_reason":"unknown_tool"}'
        return forget.handle_forget_memory(
            self, args if isinstance(args, dict) else {}, **kwargs
        )

    def prefetch(self, query: str, *, session_id: str = "") -> str:
        # P11-T3: recall is assembled on pre_llm_call, outside the authoritative fence.
        text = ""
        memlog.write_event(
            memlog.LOG_EVENT_PREFETCH,
            session_id=session_id or self._session_id or "-",
            returned_len=len(text),
        )
        return text

    def on_memory_write(
        self,
        action: str,
        target: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        if self._conn is None or self._hermes_home is None:
            return
        # Sweep already holds the process lock. Taking provider._lock here
        # would deadlock a thread that holds provider._lock and is waiting
        # for that process lock.
        if store.forget_owned_by_current_thread():
            self._mirror_memory_write(action, target, content, metadata)
            return
        with self._lock:
            self._mirror_memory_write(action, target, content, metadata)

    def _mirror_memory_write(
        self,
        action: str,
        target: str,
        content: str,
        metadata: Optional[Dict[str, Any]],
    ) -> None:
        meta = dict(metadata or {})
        # P11-T5: record this turn on a memory-tool add or replace. Callers do not pass it.
        if self._session_id and self._save_turn_index is not None:
            meta.setdefault("save_session_id", self._session_id)
            meta.setdefault("save_turn_index", self._save_turn_index)
        forget.clear_tool_notice()
        fact_index.handle_memory_write(
            self._conn,
            self._hermes_home,
            action=action,
            target=target,
            content=content,
            metadata=meta,
            user_message=self._current_user_message,
            provider=self,
        )
        self._last_forget_result = forget.last_forget_result()
        if action in ("remove", "replace") and self._last_forget_result.get("ok"):
            try:
                from .world import outside
            except ImportError:
                from world import outside
            outside.clear_shown(self._session_id or "")
            spoken = str(meta.get("old_text") or content or "that")
            extra = str(self._last_forget_result.get("disclosure") or "")
            forget.note_forget(self._session_id or "", forget.same_turn_notice(spoken, extra))

    def note_turn_id(self, turn_id: str) -> None:
        """Remember this turn. The one before it is what a take-back removes."""
        tid = str(turn_id or "")
        if not tid or tid == self._turn_id:
            return
        self._previous_turn_id = self._turn_id
        self._turn_id = tid

    def take_back_previous_if_asked(self, message: str) -> None:
        """Cancel an unfinished job, and take back the previous turn when he asked."""
        spoken = message if isinstance(message, str) else ""
        try:
            from .world import after_save as _after_save
            from .world import save_gate as _save_gate
            from .world import notebook as _notebook
        except ImportError:
            from world import after_save as _after_save
            from world import save_gate as _save_gate
            from world import notebook as _notebook
        session_id = self._session_id or ""
        if (
            _save_gate._refuses_keep(spoken)
            or forget.has_forget_intent(spoken)
            or _asks_undo(spoken)
        ):
            _after_save.cancel_session(self, session_id, "later_turn")
        if not _save_gate._refuses_keep(spoken):
            return
        if self._take_back_for and self._take_back_for == self._turn_id:
            return
        if self._conn is None or self._hermes_home is None:
            self._take_back = {"ok": False, "state": "failed", "reason": "no_store"}
        else:
            self._take_back = _notebook.take_back_turn(
                self._conn, self._hermes_home, session_id, self._previous_turn_id
            )
        self._take_back_for = self._turn_id

    def on_turn_start(self, turn_number: int, message: str, **kwargs) -> None:
        # P6-STORE: keep current user message in memory only for forget-intent — P6-D06
        with self._lock:
            self._current_user_message = message if isinstance(message, str) else ""
            # P11-T5: sync_turn increments _turn_index later. The save link uses this number.
            # The pending row is written later as _turn_index + 1. Use that, so the
            # save link cannot disagree with the turn sync_turn records.
            self._save_turn_index = int(self._turn_index) + 1
            try:
                int(turn_number)
            except (TypeError, ValueError):
                pass
            session_id = self._session_id or ""
            memlog.write_event(
                memlog.LOG_EVENT_ON_TURN_START,
                session_id=session_id or "-",
                turn_number=turn_number,
                msg_len=len(self._current_user_message),
            )
            # P9-STORE: Hermes does not pass turn_id; the permit lookup is inside the hook — P8-D02
            # pre_llm_call already has this turn's id. An empty value here must not wipe it.
            self.note_turn_id(str(kwargs.get("turn_id") or ""))
            spoken = self._current_user_message
            self.take_back_previous_if_asked(spoken)
            try:
                from .world import outside
            except ImportError:
                from world import outside
            outside.note_turn(session_id, self._turn_id or str(self._save_turn_index))
            try:
                from .world import heard as _heard
            except ImportError:
                from world import heard as _heard
            _heard.note(session_id, self._current_user_message)
            forget.on_turn_start_forget_hooks(
                self, self._current_user_message, turn_id=self._turn_id
            )
            if self._conn is not None and self._hermes_home is not None:
                # P6-EPISODES: retry deferred G-ERASE WAL TRUNCATE — P6-D04
                try:
                    with store.locked(self._conn):
                        store.try_pending_sanitize(
                            self._conn, trigger="on_turn_start"
                        )
                except Exception:
                    pass
                fact_index.run_file_check(self._conn, self._hermes_home, force=False)

    def sync_turn(
        self,
        user_content: str,
        assistant_content: str,
        *,
        session_id: str = "",
        messages: Optional[List[Dict[str, Any]]] = None,
        turn_author: Optional[Dict[str, Any]] = None,
    ) -> None:
        with self._lock:
            # P6-EPISODES X6: disposition once → log + pending writer — P6-D04
            decision, reason = forget.turn_disposition(
                self._forget_state, user_content or ""
            )
            memlog.write_event(
                memlog.LOG_EVENT_TURN_DISPOSITION,
                decision=decision,
                reason=reason,
                ok=True,
            )
            memlog.write_event(
                memlog.LOG_EVENT_SYNC_TURN,
                session_id=session_id or self._session_id or "-",
                user_len=len(user_content or ""),
                assistant_len=len(assistant_content or ""),
            )
            queued = False
            if (
                self._conn is not None
                and forget.is_speaker_conversation(
                    self._platform, self._parent_session_id
                )
                # P9-FIX-ARM: the permit matches this text; a remembered turn id is not used — P8-D02
                and forget.sync_turn_allowed(user_content or "")
                and decision == "keep"
            ):
                sid = session_id or self._session_id or ""
                if self._save_turn_index is not None:
                    self._turn_index = int(self._save_turn_index)
                    self._save_turn_index = None
                else:
                    self._turn_index += 1
                user_time = pending.resolve_user_time(
                    messages, user_content or ""
                )
                assistant_time = pending.resolve_assistant_time(messages)
                with store.locked(self._conn):
                    written = pending.write_pending(
                        self._conn,
                        session_id=sid,
                        turn_index=self._turn_index,
                        user_text=user_content or "",
                        assistant_text=assistant_content or "",
                        user_time=user_time,
                        assistant_time=assistant_time,
                        disposition=decision,
                    )
                try:
                    from .world import after_save as _after_save
                    from .world import save_gate as _save_gate
                except ImportError:
                    from world import after_save as _after_save
                    from world import save_gate as _save_gate
                if written:
                    consolidate.note_pending_write()
                    if not _save_gate._refuses_keep(user_content or ""):
                        snap = _after_save.take_turn_end(sid, user_content or "")
                        if snap is None:
                            snap = {
                                "session_id": sid,
                                "turn_id": "",
                                "lineage_key": "",
                                "coverage": "unknown",
                            }
                        _after_save.queue(self, written, snap)
                        queued = True
            if not queued:
                try:
                    from .world import after_save as _after_save
                except ImportError:
                    from world import after_save as _after_save
                _after_save.drop_turn_end(
                    session_id or self._session_id or "", user_content or ""
                )
            if self._conn is not None and not self._shutting_down:
                sid = session_id or self._session_id or ""
                if sid:
                    try:
                        from .world import generation as read_gen
                    except ImportError:
                        from world import generation as read_gen  # type: ignore
                    read_gen.record_session_context_generation(self._conn, sid)

    def on_session_end(self, messages: List[Dict[str, Any]]) -> None:
        # P6-EPISODES: signal only — never inline consolidate (E5) — P6-D04
        # S51M-FIX: safe if Hermes fires twice or after shutdown
        if self._conn is not None and not self._shutting_down:
            try:
                from .world import generation as read_gen
            except ImportError:
                from world import generation as read_gen  # type: ignore
            read_gen.record_session_context_generation(
                self._conn, self._session_id or ""
            )
            consolidate.request_consolidate(self, "session_end")
        try:
            from .world import after_save as _after_save
        except ImportError:
            from world import after_save as _after_save
        _after_save.clear_turn_ends(self._session_id or "")
        memlog.write_event(
            memlog.LOG_EVENT_ON_SESSION_END,
            session_id="-",
            message_count=len(messages or []),
        )

    def on_session_switch(
        self,
        new_session_id: str,
        *,
        parent_session_id: str = "",
        reset: bool = False,
        rewound: bool = False,
        **kwargs,
    ) -> None:
        old = self._session_id or ""
        new = new_session_id or ""
        try:
            from .world import outside
        except ImportError:
            from world import outside
        outside.clear_shown(old)
        try:
            from .world import after_save as _after_save
        except ImportError:
            from world import after_save as _after_save
        _after_save.clear_turn_ends(old)
        # P6-TIME: re-key session→provider registry on switch — P6-D05
        registry.rekey(old, new, self)
        self._session_id = new
        self._parent_session_id = parent_session_id or ""
        try:
            from .world import interface as mem_interface
        except ImportError:
            from world import interface as mem_interface  # type: ignore
        if self._conn is not None and parent_session_id:
            mem_interface.note_session_open(new, self._conn)
            try:
                from .world import fingerprints as _fingerprints
            except ImportError:
                from world import fingerprints as _fingerprints  # type: ignore
            try:
                from . import time_context as _time_context
            except ImportError:
                import time_context as _time_context  # type: ignore
            _fingerprints.note_continued(
                self._conn, new, parent_session_id, _time_context.capture_now()
            )
        with self._lock:
            # P6-FORGET: E1 — disposition drops survive switch; E3 — hold ends — P6-D06
            forget.on_session_switch_forget_hooks(self)
            self._turn_index = 0
            self._save_turn_index = None
        # P6-EPISODES: signal only — never inline consolidate (E5) — P6-D04
        consolidate.request_consolidate(self, "session_switch")
        memlog.write_event(
            memlog.LOG_EVENT_ON_SESSION_SWITCH,
            session_id=new_session_id or "-",
            parent_session_id=parent_session_id or "-",
            reset=reset,
            rewound=rewound,
        )

    def on_pre_compress(self, messages: List[Dict[str, Any]]) -> str:
        # P6-EPISODES: waits for nothing — signal only (E5) — P6-D04
        consolidate.request_consolidate(self, "pre_compress")
        memlog.write_event(
            memlog.LOG_EVENT_ON_PRE_COMPRESS,
            session_id="-",
            message_count=len(messages or []),
        )
        return ""

    def _stop_workers(self) -> None:
        """Stop and join the background workers on this store before it closes.

        While another provider still uses the same store, its workers carry on
        and the last provider to close joins them.
        """
        import sys as _sys
        import time as _time

        home = self._hermes_home
        if home is None or self._conn is None:
            return
        if consolidate.live_peer_on(home, self):
            return
        try:
            from .world import after_save, fingerprints
        except ImportError:
            from world import after_save, fingerprints
        package = fingerprints.__name__.rsplit(".", 1)[0]
        deadline = _time.monotonic() + SHUTDOWN_JOIN_S
        stops = [
            (fingerprints, "stop_workers"),
            (after_save, "join_workers"),
            (_sys.modules.get(package + ".shadow"), "stop_worker"),
            (_sys.modules.get(package + ".hermes_adapter"), "join_workers"),
            (consolidate, "stop_workers"),
        ]
        failed = None
        for module, name in stops:
            stop = getattr(module, name, None)
            if not callable(stop):
                continue
            try:
                stop(home, deadline)
            except Exception as exc:
                failed = exc
        if failed is not None:
            raise failed

    def shutdown(self) -> None:
        try:
            from .world import outside
        except ImportError:
            from world import outside
        outside.clear_shown()
        try:
            from .world import after_save as _after_save
        except ImportError:
            from world import after_save as _after_save
        # S51M-FIX: mark closed under provider lock, then close while holding store.locked
        # (lock order: provider._lock → store.locked). D1=(A): wait only for the current
        # protected DB block; never clear another provider's consolidate lease.
        ok = True
        try:
            # P6-TIME: identity-checked registry remove before closing conn — P6-D05
            registry.remove(self._session_id or "", self)
            with self._lock:
                if self._shutting_down and self._conn is None:
                    memlog.write_event(memlog.LOG_EVENT_SHUTDOWN, ok=True)
                    return
                self._shutting_down = True
                consolidate.unregister_live_provider(self)
            _after_save.stop(self)
            _after_save.clear_turn_ends(self._session_id or "")
            try:
                self._stop_workers()
            except Exception:
                ok = False
            with self._lock:
                self._forget_state.clear_on_shutdown()
                conn = self._conn
                self._conn = None
                if conn is not None:
                    with store.locked(conn):
                        try:
                            forget.clear_hold_meta(conn)
                        except Exception:
                            pass
                        try:
                            consolidate.release_lease_if_held_by(self, conn)
                        except Exception:
                            pass
                        try:
                            conn.close()
                        except Exception:
                            ok = False
                    store.release_lock(conn)
        except Exception:
            ok = False
        memlog.write_event(memlog.LOG_EVENT_SHUTDOWN, ok=ok)
