"""Read generation for stale-context withholding (P11-T3)."""

from __future__ import annotations

import json
import sqlite3
from typing import Optional

try:
    from .. import forget
    from .. import store
except ImportError:
    import forget
    import store


def current_read_generation(conn: sqlite3.Connection) -> int:
    return forget.get_consolidation_generation(conn)


def is_stale(conn: sqlite3.Connection, generation: Optional[int]) -> bool:
    return store.memory_read_stale(conn, generation)


SESSION_CONTEXT_GENS_KEY = "session_context_generations"


def _load_session_gens(conn: sqlite3.Connection) -> dict:
    raw = store.meta_get(conn, SESSION_CONTEXT_GENS_KEY)
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def record_session_context_generation(conn: sqlite3.Connection, session_id: str) -> None:
    """Persist consolidation generation at session/turn boundary (not on read_context)."""
    sid = str(session_id or "")
    if not sid:
        return
    data = _load_session_gens(conn)
    data[sid] = current_read_generation(conn)
    store.meta_set(conn, SESSION_CONTEXT_GENS_KEY, json.dumps(data, sort_keys=True))


def session_baseline_generation(
    conn: sqlite3.Connection,
    *,
    session_id: str = "",
    parent_session_id: str = "",
) -> Optional[int]:
    """Generation last recorded when the session (or parent) ended its prior run."""
    key_sid = str(parent_session_id or session_id or "")
    if not key_sid:
        return None
    value = _load_session_gens(conn).get(key_sid)
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def generation_changed_since_session(
    conn: sqlite3.Connection,
    *,
    session_id: str = "",
    parent_session_id: str = "",
) -> bool:
    baseline = session_baseline_generation(
        conn, session_id=session_id, parent_session_id=parent_session_id
    )
    if baseline is None:
        return False
    return current_read_generation(conn) > baseline