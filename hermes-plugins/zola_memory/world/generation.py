"""Read generation for stale-context withholding (P11-T3)."""

from __future__ import annotations

import json
import sqlite3
from typing import Callable, Optional

_assemble_mid_hook: Optional[Callable[[sqlite3.Connection], None]] = None

try:
    from .. import forget
    from .. import store
except ImportError:
    import forget
    import store


def set_assemble_mid_hook_for_tests(
    hook: Optional[Callable[[sqlite3.Connection], None]],
) -> None:
    global _assemble_mid_hook
    _assemble_mid_hook = hook


def invoke_assemble_mid_hook(conn: sqlite3.Connection) -> None:
    """Test hook: run between assembly reads and the stale re-check (C2)."""
    if _assemble_mid_hook is not None:
        _assemble_mid_hook(conn)


def current_read_generation(conn: sqlite3.Connection) -> int:
    return forget.get_consolidation_generation(conn)


def is_stale(conn: sqlite3.Connection, generation: Optional[int]) -> bool:
    return store.memory_read_stale(conn, generation)


SESSION_CONTEXT_GENS_KEY = "session_context_generations"
# Bound persisted session keys so meta does not grow without limit (B3).
SESSION_CONTEXT_GENS_MAX = 500


def _load_session_gens(conn: sqlite3.Connection) -> dict:
    raw = store.meta_get(conn, SESSION_CONTEXT_GENS_KEY)
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _trim_session_gens(data: dict) -> dict:
    """Keep the most recently updated sessions (insertion order)."""
    while len(data) > SESSION_CONTEXT_GENS_MAX:
        first = next(iter(data))
        del data[first]
    return data


def record_session_context_generation(conn: sqlite3.Connection, session_id: str) -> None:
    """Persist consolidation generation at session/turn boundary (never on read paths)."""
    sid = str(session_id or "")
    if not sid:
        return
    with store.locked(conn):
        data = _load_session_gens(conn)
        gen = current_read_generation(conn)
        data.pop(sid, None)
        data[sid] = gen
        data = _trim_session_gens(data)
        store.meta_set(conn, SESSION_CONTEXT_GENS_KEY, json.dumps(data))
        conn.commit()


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


def harness_bump_read_generation_for_tests(conn: sqlite3.Connection) -> None:
    """Test-only stand-in until T4 wires claim_engine.correct to bump generation (S4)."""
    with store.locked(conn):
        forget._bump_consolidation_generation(conn)
        conn.commit()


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