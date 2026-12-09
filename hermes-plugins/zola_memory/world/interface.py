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
    from . import sensitivity
except ImportError:
    import log as memlog
    import store
    from world import assembler
    from world import callers
    from world import generation as read_gen
    from world import sensitivity

LOG_READ = "zola_memory.read_context"
LOG_REFUSE = "zola_memory.read_refused"
DEFAULT_BUDGET = 12_000

_first_turn_seen: Set[str] = set()

CHANGED_SINCE_NOTE = (
    "[Memory note: Since this conversation began, some remembered details "
    "were corrected or removed. Treat older mentions in the chat history "
    "as possibly out of date.]"
)


def note_session_open(session_id: str, conn: sqlite3.Connection) -> None:
    if session_id:
        _first_turn_seen.discard(session_id)


def changed_since_note_text(
    conn: sqlite3.Connection,
    *,
    session_id: str = "",
    parent_session_id: str = "",
) -> str:
    if not read_gen.generation_changed_since_session(
        conn, session_id=session_id, parent_session_id=parent_session_id
    ):
        return ""
    return CHANGED_SINCE_NOTE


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
    turn_id: str = "",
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
    policy_ok = sensitivity.evaluate_policy()
    note = changed_since_note_text(
        conn, session_id=session_id, parent_session_id=parent_session_id
    )
    show_note = bool(parent_session_id and note and _is_first_resumed_turn(session_id))
    result = assembler.assemble(
        conn,
        caller=caller,
        purpose=purpose,
        query=query,
        budget_chars=int(budget or DEFAULT_BUDGET),
        platform=platform,
        parent_session_id=parent_session_id,
        turn_id=turn_id,
        policy_ok=policy_ok,
        resumed_note=note if show_note else "",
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
    _first_turn_seen.clear()