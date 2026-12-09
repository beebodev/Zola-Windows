"""Hermes pre_llm_call adapter (P11-T3)."""

from __future__ import annotations

import threading
import time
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


def set_adapter_stall_for_tests(seconds: float) -> None:
    global _stall_for_tests
    _stall_for_tests = float(seconds)


def _arm_origin_for_recall(kwargs: Dict[str, Any]) -> None:
    """Match workspace pre_llm origin arm so recall works regardless of hook order."""
    tc = forget_mod._turn_context_module()
    if tc is None:
        return
    tid = str(kwargs.get("turn_id") or "")
    if not tid:
        return
    msg = kwargs.get("user_message") if isinstance(kwargs.get("user_message"), str) else ""
    try:
        tc.record_pre_llm_call(
            turn_id=tid,
            task_id=str(kwargs.get("task_id") or ""),
            session_id=str(kwargs.get("session_id") or ""),
            platform=str(kwargs.get("platform") or ""),
            parent_session_id=str(kwargs.get("parent_session_id") or ""),
            user_message=msg,
        )
    except Exception:
        pass
    try:
        import importlib

        origin = importlib.import_module("origin")
        if callable(getattr(origin, "consume_for_hook", None)):
            origin.consume_for_hook(tid, msg)
    except Exception:
        pass


def _work(provider: Any, kwargs: Dict[str, Any]) -> str:
    if _stall_for_tests > 0:
        time.sleep(_stall_for_tests)
    conn = getattr(provider, "_conn", None)
    if conn is None:
        return ""
    platform = kwargs.get("platform") or getattr(provider, "_platform", "")
    parent = kwargs.get("parent_session_id") or getattr(provider, "_parent_session_id", "")
    session_id = str(kwargs.get("session_id") or "")
    user_message = kwargs.get("user_message") if isinstance(kwargs.get("user_message"), str) else ""
    if not forget_mod.is_brian_conversation(platform, parent):
        return ""
    _arm_origin_for_recall(kwargs)
    start_gen = read_gen.current_read_generation(conn)
    turn_id = str(kwargs.get("turn_id") or "")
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


def pre_llm_call_hook(**kwargs: Any) -> Optional[Dict[str, str]]:
    t0 = time.perf_counter()
    sid = kwargs.get("session_id") or ""
    provider = registry.get(str(sid))
    if provider is None:
        return None
    box: Dict[str, Any] = {}
    error: Dict[str, Exception] = {}

    def _runner() -> None:
        try:
            box["text"] = _work(provider, dict(kwargs))
        except Exception as exc:
            error["exc"] = exc

    thread = threading.Thread(target=_runner, name="zola-mem-adapter", daemon=True)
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
    if not text or not str(text).strip():
        return None
    memlog.write_event(
        LOG_ADAPTER,
        ok=True,
        returned_len=len(text),
        elapsed_ms=int((time.perf_counter() - t0) * 1000),
    )
    return {"context": text}