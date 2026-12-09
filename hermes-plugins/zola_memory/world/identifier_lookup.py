"""Read-only identifier lookup (P11-T3, N-2)."""

from __future__ import annotations

import sqlite3
from typing import Any, Dict

try:
    from .. import log as memlog
    from . import callers
except ImportError:
    import log as memlog
    from world import callers

LOG_WHO = "zola_memory.who_is"


def who_is(
    conn: sqlite3.Connection,
    caller: str,
    identifier_hash: str,
    kind: str,
) -> Dict[str, Any]:
    purpose = "judgment" if caller == "background" else "conversation"
    refused, reason = callers.refuse_pair(caller, purpose)
    if refused:
        memlog.write_event(LOG_WHO, ok=False, reason=reason, caller=caller)
        return {"ok": False, "reason": reason, "entity_id": "", "state": "unknown"}

    rows = conn.execute(
        "SELECT entity_id, state FROM identity_links "
        "WHERE link_kind = 'identifier' AND identifier_type = ? AND value = ?",
        (kind or "", identifier_hash or ""),
    ).fetchall()
    active = [r for r in rows if r["state"] == "active"]
    if len(active) == 1:
        memlog.write_event(LOG_WHO, ok=True, reason="exact", count=1)
        return {
            "ok": True,
            "entity_id": active[0]["entity_id"],
            "state": "known",
            "reason": "exact",
        }
    memlog.write_event(
        LOG_WHO,
        ok=True,
        reason="unknown",
        count=len(rows),
    )
    return {"ok": True, "entity_id": "", "state": "unknown", "reason": "ambiguous"}