"""Shadow attribution. It logs. It does not decide, and it does not take the store lock."""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path
from typing import Callable, Optional

_LOCK = threading.Lock()
_RUNNING = False
_TOKEN = 0
_CANCELLED = False
_STORE_PATH: Optional[str] = None
_SOURCES = None
_PAUSE = None
_WORKER: Optional[threading.Thread] = None

try:
    from . import claim_writer
    from . import fingerprints
except ImportError:
    from world import claim_writer
    from world import fingerprints


def set_store_path_for_tests(path: Optional[str]) -> None:
    global _STORE_PATH
    _STORE_PATH = path


def set_sources_for_tests(sources) -> None:
    global _SOURCES
    _SOURCES = sources


def set_pause_for_tests(pause) -> None:
    global _PAUSE
    _PAUSE = pause


def reset_for_tests() -> None:
    global _RUNNING, _TOKEN, _CANCELLED, _SOURCES, _PAUSE, _STORE_PATH, _EMIT
    with _LOCK:
        _RUNNING = False
        _TOKEN += 1
        _CANCELLED = False
    _SOURCES = None
    _PAUSE = None
    _STORE_PATH = None
    _EMIT = None


_EMIT: Optional[Callable] = None


def set_emit(emit: Optional[Callable]) -> None:
    global _EMIT
    _EMIT = emit


def ensure_emit(emit: Callable) -> None:
    global _EMIT
    if _EMIT is None:
        _EMIT = emit


def _log(event: str, **fields) -> None:
    emit = _EMIT
    if emit is None:
        return
    emit(event, **fields)


def _cancelled(token: int) -> bool:
    with _LOCK:
        return _CANCELLED or token != _TOKEN


def _finish(token: int) -> None:
    global _RUNNING
    with _LOCK:
        if token == _TOKEN:
            _RUNNING = False


def load_turn_context():
    """The workspace turn record already loaded in this process. None when it is absent."""
    # P11-T4: her turn record is workspace state. The length is logged, never the text.
    try:
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    return cross_plugin.resolve_workspace("turn_context")


def _session_tainted(session_id: str) -> bool:
    try:
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    workspace_taint = cross_plugin.resolve_workspace("taint", "is_tainted")
    if workspace_taint is None:
        return True
    try:
        return bool(workspace_taint.is_tainted(session_id))
    except Exception:
        return True


def _store_file() -> Optional[str]:
    if _STORE_PATH:
        return _STORE_PATH
    home = fingerprints.capture_home()
    if home is None:
        return None
    try:
        from .. import store as store_mod
    except ImportError:
        import store as store_mod
    path = store_mod.db_path(home)
    if not path.exists():
        return None
    return str(path)


def _evaluate(session_id: str, turn_id: str) -> dict:
    if _PAUSE is not None:
        _PAUSE()
    message = ""
    zola_context = False
    turn_context = load_turn_context()
    if turn_context is not None:
        record = turn_context.get_record(turn_id)
        if record is not None:
            message = record.user_message or ""
            zola_context = bool(record.zola_context)
    sources = list(_SOURCES or [])
    try:
        from .. import time_context
    except ImportError:
        import time_context
    now = time_context.capture_now()
    if sources:
        decision = claim_writer.decide(
            message, sources, coverage="present", zola_context=zola_context
        )
    else:
        path = _store_file()
        coverage = "unknown"
        decision = claim_writer.decide(message, [], coverage="unknown", zola_context=zola_context)
        if path:
            conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row
            try:
                lineage = fingerprints.resolve_lineage(session_id)
                if lineage == fingerprints.LINEAGE_UNRESOLVED:
                    coverage = "unknown"
                    decision = claim_writer.decide(
                        message, [], coverage="unknown", zola_context=zola_context
                    )
                else:
                    coverage = fingerprints.coverage(
                        conn, session_id, tainted=_session_tainted(session_id), now=now,
                        lineage_key=lineage,
                    )
                    decision = claim_writer.decide_stored(
                        conn,
                        session_id,
                        message,
                        coverage=coverage,
                        zola_context=zola_context,
                        now=now,
                        lineage_key=lineage,
                    )
            finally:
                conn.close()
    spans = decision.get("spans") or []
    quoted = sum(1 for span in spans if span.get("reason") == "outside")
    return {
        "writer_decision": decision.get("label") or "not_speaker",
        "reason": decision.get("reason") or "shadow_failed",
        "span_count": len(spans),
        "quoted_span_count": quoted,
        "message_len": len(message),
    }


def _worker(token: int, old_decision: str, session_id: str, turn_id: str) -> None:
    try:
        if _cancelled(token):
            return
        fields = _evaluate(session_id, turn_id)
        with _LOCK:
            if _CANCELLED or token != _TOKEN:
                return
            _log(
                "attribution_shadow",
                turn_id=turn_id or "-",
                channel="-",
                old_decision=old_decision,
                writer_decision=fields["writer_decision"],
                reason=fields["reason"],
                span_count=fields["span_count"],
                quoted_span_count=fields["quoted_span_count"],
                message_len=fields["message_len"],
            )
    except Exception:
        if not _cancelled(token):
            _log("shadow_failed", turn_id=turn_id or "-", old_decision=old_decision)
    finally:
        _finish(token)


def stop_worker(home, deadline: float) -> None:
    """Cancel the running shadow for this home and wait, until deadline, for it to leave."""
    global _CANCELLED
    with _LOCK:
        worker = _WORKER
        if worker is None or worker is threading.current_thread() or not worker.is_alive():
            return
        where = getattr(worker, "_zola_home", None)
        if where is not None and where != Path(home):
            return
        _CANCELLED = True
    worker.join(max(0.0, deadline - time.monotonic()))


def observe(old_decision: str, *, session_id: str = "", turn_id: str = "") -> None:
    """Schedule one shadow. A running one is skipped. A late one writes nothing."""
    global _RUNNING, _TOKEN, _CANCELLED, _WORKER
    with _LOCK:
        if _RUNNING:
            _log("shadow_skipped", turn_id=turn_id or "-", old_decision=old_decision)
            return
        home = fingerprints.capture_home()
        if home is not None and fingerprints.workers_closed(home):
            return
        _RUNNING = True
        _TOKEN += 1
        token = _TOKEN
        _CANCELLED = False
        worker = threading.Thread(
            target=_worker,
            args=(token, old_decision, session_id, turn_id),
            daemon=True,
        )
        worker._zola_home = None if home is None else Path(home)
        _WORKER = worker
        worker.start()
    worker.join(0.05)
    with _LOCK:
        late = _RUNNING and token == _TOKEN
        if late:
            _CANCELLED = True
    if late:
        _log("shadow_timeout", turn_id=turn_id or "-", old_decision=old_decision)
