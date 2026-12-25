"""Zola memory interface (P11-T3, design §15.2)."""

from __future__ import annotations

import sqlite3
from typing import Any, Dict, Optional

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

CHANGED_SINCE_NOTE = (
    "[Memory note: Since this conversation began, some remembered details "
    "were corrected or removed. Treat older mentions in the chat history "
    "as possibly out of date.]"
)


def note_session_open(session_id: str, conn: sqlite3.Connection) -> None:
    """Reserved for session-switch hooks; baseline comes from the store."""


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
        resumed_note=note or "",
        session_id=session_id,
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


def reset_session_tracking_for_tests() -> None:
    """No-op; generation baselines live in the store (tests may still call this)."""
    return None