"""Hermes pre_llm_call adapter (P11-T3)."""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

try:
    from .. import forget as forget_mod
    from .. import log as memlog
    from .. import registry
    from . import generation as read_gen
    from . import interface
except ImportError:
    import forget as forget_mod
    import log as memlog
    import registry
    from world import generation as read_gen
    from world import interface

ADAPTER_DEADLINE_S = 8.0
LOG_ADAPTER = "zola_memory.adapter"

_stall_for_tests = 0.0
_WORKERS_LOCK = threading.Lock()
_WORKERS: Dict[threading.Thread, Any] = {}


def join_workers(home, deadline: float) -> None:
    """Wait, until deadline, for adapter workers still reading this home's store."""
    me = threading.current_thread()
    with _WORKERS_LOCK:
        workers = [
            thread for thread, owner in _WORKERS.items()
            if thread is not me and thread.is_alive()
            and getattr(owner, "_hermes_home", None) is not None
            and Path(owner._hermes_home) == Path(home)
        ]
    for thread in workers:
        thread.join(max(0.0, deadline - time.monotonic()))


def set_adapter_stall_for_tests(seconds: float) -> None:
    global _stall_for_tests
    _stall_for_tests = float(seconds)


def _work(provider: Any, kwargs: Dict[str, Any]) -> str:
    if _stall_for_tests > 0:
        time.sleep(_stall_for_tests)
    conn = getattr(provider, "_conn", None)
    if conn is None or getattr(provider, "_shutting_down", False):
        return ""
    platform = kwargs.get("platform") or getattr(provider, "_platform", "")
    parent = kwargs.get("parent_session_id") or getattr(provider, "_parent_session_id", "")
    session_id = str(kwargs.get("session_id") or "")
    turn_id = str(kwargs.get("turn_id") or "")
    user_message = kwargs.get("user_message") if isinstance(kwargs.get("user_message"), str) else ""
    if not forget_mod.is_speaker_conversation(platform, parent):
        return ""
    if not forget_mod.origin_allows_recall(
        query=user_message,
        platform=platform,
        parent_session_id=parent,
        turn_id=turn_id,
    ):
        memlog.write_event(
            LOG_ADAPTER,
            ok=False,
            reason="no_origin_ticket",
        )
        return ""
    start_gen = read_gen.current_read_generation(conn)
    payload = interface.read_context(
        conn,
        "hermes_turn",
        "conversation",
        user_message,
        platform=platform,
        parent_session_id=parent,
        session_id=session_id,
        turn_id=turn_id,
    )
    text = str(payload.get("text") or "")
    if read_gen.is_stale(conn, start_gen):
        payload = interface.read_context(
            conn,
            "hermes_turn",
            "conversation",
            user_message,
            platform=platform,
            parent_session_id=parent,
            session_id=session_id,
            turn_id=turn_id,
        )
        text = str(payload.get("text") or "")
        if read_gen.is_stale(conn, payload.get("generation")):
            text = ""
    return text


def _note_open_conversation(notebook: Any, sid: str) -> None:
    """Remember the open conversation. The hook itself runs on a plugin thread."""
    starts = [sys._getframe()]
    try:
        starts.extend(sys._current_frames().values())
    except Exception:
        pass
    seen = set()
    for start in starts:
        frame = start
        while frame is not None:
            marker = id(frame)
            if marker in seen:
                break
            seen.add(marker)
            agent = frame.f_locals.get("agent")
            if agent is not None and getattr(agent, "session_id", None) == sid:
                notebook.note_live_agent(agent)
                return
            frame = frame.f_back


def pre_llm_call_hook(**kwargs: Any) -> Optional[Dict[str, str]]:
    t0 = time.perf_counter()
    sid = kwargs.get("session_id") or ""
    provider = registry.get(str(sid))
    if provider is None:
        return None
    try:
        from . import notebook
    except ImportError:
        from world import notebook
    _note_open_conversation(notebook, str(sid))
    box: Dict[str, Any] = {}
    error: Dict[str, Exception] = {}

    def _runner() -> None:
        try:
            box["text"] = _work(provider, dict(kwargs))
        except Exception as exc:
            error["exc"] = exc
        finally:
            with _WORKERS_LOCK:
                _WORKERS.pop(threading.current_thread(), None)

    thread = threading.Thread(target=_runner, name="zola-mem-adapter", daemon=True)
    with _WORKERS_LOCK:
        _WORKERS[thread] = provider
        thread.start()
    thread.join(ADAPTER_DEADLINE_S)
    if thread.is_alive():
        memlog.write_event(
            LOG_ADAPTER,
            ok=False,
            reason="deadline",
            elapsed_ms=int((time.perf_counter() - t0) * 1000),
        )
        return None
    if error:
        memlog.write_event(
            LOG_ADAPTER,
            ok=False,
            reason="error",
            elapsed_ms=int((time.perf_counter() - t0) * 1000),
        )
        return None
    text = str(box.get("text") or "")
    try:
        from .. import forget
    except ImportError:
        import forget
    standing = forget.standing_notice(str(sid))
    reminder = forget.past_chat_context_line(getattr(provider, "_conn", None))
    parts = [part for part in (text, standing, reminder) if part]
    text = "\n".join(parts).strip()
    if not text or not str(text).strip():
        return None
    memlog.write_event(
        LOG_ADAPTER,
        ok=True,
        returned_len=len(text),
        elapsed_ms=int((time.perf_counter() - t0) * 1000),
    )
    return {"context": text}