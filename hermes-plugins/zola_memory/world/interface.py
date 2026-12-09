"""Zola memory interface (P11-T3, design §15.2)."""

from __future__ import annotations

import sqlite3
from typing import Any, Dict, Optional, Set

try:
    from .. import log as memlog
    from .. import store
    from . import assembler
    from . import callers
    from . import generation as read_gen
except ImportError:
    import log as memlog
    import store
    from world import assembler
    from world import callers
    from world import generation as read_gen

LOG_READ = "zola_memory.read_context"
LOG_REFUSE = "zola_memory.read_refused"
DEFAULT_BUDGET = 12_000

# Process memory only: generation observed when a session was opened or resumed (S1).
_session_open_generation: Dict[str, int] = {}
_first_turn_seen: Set[str] = set()


def note_session_open(session_id: str, conn: sqlite3.Connection) -> None:
    if session_id:
        _session_open_generation[session_id] = read_gen.current_read_generation(conn)
        _first_turn_seen.discard(session_id)


def changed_since_note(session_id: str, conn: sqlite3.Connection) -> str:
    if not session_id:
        return ""
    opened = _session_open_generation.get(session_id)
    if opened is None:
        return ""
    current = read_gen.current_read_generation(conn)
    if current <= opened:
        return ""
    return (
        "[Memory note: Since this conversation began, some remembered details "
        "were corrected or removed. Treat older mentions in the chat history "
        "as possibly out of date.]"
    )


def read_context(
    conn: sqlite3.Connection,
    caller: str,
    purpose: str,
    query: str,
    budget: Optional[int] = None,
    *,
    platform: str = "",
    parent_session_id: str = "",
    session_id: str = "",
    policy_ok: bool = True,
) -> Dict[str, Any]:
    refused, reason = callers.refuse_pair(caller, purpose)
    if refused:
        memlog.write_event(
            LOG_REFUSE, ok=False, caller=caller, purpose=purpose, reason=reason
        )
        return {
            "ok": False,
            "reason": reason,
            "generation": read_gen.current_read_generation(conn),
            "text": "",
            "item_count": 0,
        }
    note = ""
    if parent_session_id or _session_open_generation.get(session_id or ""):
        note = changed_since_note(session_id or "", conn)
    result = assembler.assemble(
        conn,
        caller=caller,
        purpose=purpose,
        query=query,
        budget_chars=int(budget or DEFAULT_BUDGET),
        platform=platform,
        parent_session_id=parent_session_id,
        policy_ok=policy_ok,
        resumed_note=note if note and _is_first_resumed_turn(session_id) else "",
    )
    memlog.write_event(
        LOG_READ,
        ok=True,
        caller=caller,
        purpose=purpose,
        item_count=result.item_count,
        returned_len=len(result.text),
        generation=result.generation,
    )
    return {
        "ok": True,
        "reason": None,
        "generation": result.generation,
        "text": result.text,
        "item_count": result.item_count,
        "withheld_sensitive": result.withheld_sensitive,
    }


def _is_first_resumed_turn(session_id: str) -> bool:
    if not session_id:
        return False
    if session_id in _first_turn_seen:
        return False
    _first_turn_seen.add(session_id)
    return True


def reset_session_tracking_for_tests() -> None:
    _session_open_generation.clear()
    _first_turn_seen.clear()