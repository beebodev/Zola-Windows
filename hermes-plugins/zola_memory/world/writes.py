"""Write surface. Attribution and the generation bump stay in the claim writer."""

from __future__ import annotations

import json
from typing import Any

try:
    from . import claim_writer
except ImportError:
    from world import claim_writer


def _dump(payload: dict) -> str:
    return json.dumps(payload)


def write_propose(claims=(), **kwargs: Any) -> str:
    conn = kwargs.get("conn")
    if conn is None:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    result = claim_writer.propose(
        conn,
        session_id=str(kwargs.get("session_id") or ""),
        turn_id=str(kwargs.get("turn_id") or ""),
        user_message=str(kwargs.get("user_message") or ""),
        claims=list(claims or []),
        sources=list(kwargs.get("sources") or []),
        coverage=str(kwargs.get("coverage") or "unknown"),
        prepared_generation=kwargs.get("prepared_generation"),
        zola_context=bool(kwargs.get("zola_context")),
        writer="claim_writer",
    )
    return _dump(result)


def write_confirm(link_id: str = "", by_whom: str = "", **kwargs: Any) -> str:
    conn = kwargs.get("conn")
    if conn is None or not link_id:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(claim_writer.confirm_link(conn, link_id, by_whom or "brian"))


def write_correct(target_id: str = "", spec: dict | None = None, **kwargs: Any) -> str:
    conn = kwargs.get("conn")
    if conn is None or not target_id or not spec:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(claim_writer.correct_claim(conn, "claim_writer", target_id, spec))


def write_retract(target_id: str = "", spec: dict | None = None, **kwargs: Any) -> str:
    conn = kwargs.get("conn")
    if conn is None or not target_id or not spec:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(claim_writer.retract_claim(conn, "claim_writer", target_id, spec))


def write_link(target_id: str = "", spec: dict | None = None, **kwargs: Any) -> str:
    """A subject or object change. The engine bumps generation when the row commits."""
    conn = kwargs.get("conn")
    if conn is None or not target_id or not spec:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(claim_writer.correct_claim(conn, "claim_writer", target_id, spec))


def write_resolve(
    mention_id: str = "",
    entity_id: str = "",
    reason: str = "",
    by_whom: str = "",
    **kwargs: Any,
) -> str:
    conn = kwargs.get("conn")
    if conn is None or not mention_id or not entity_id:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(
        claim_writer.resolve_mention(conn, mention_id, entity_id, reason or "said", by_whom or "brian")
    )


def write_end(target_id: str = "", events=(), revision: dict | None = None, **kwargs: Any) -> str:
    conn = kwargs.get("conn")
    if conn is None or not target_id or not revision:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(claim_writer.end_relationship(conn, "claim_writer", target_id, events, revision))


def write_dispute(target_id: str = "", spec: dict | None = None, **kwargs: Any) -> str:
    conn = kwargs.get("conn")
    if conn is None or not target_id or not spec:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(claim_writer.record_dispute(conn, "claim_writer", target_id, spec))


def write_undo(**kwargs: Any) -> str:
    conn = kwargs.get("conn")
    if conn is None:
        return _dump({"ok": False, "status": "not_undone", "reason": "missing_store"})
    result = claim_writer.undo_latest(
        conn,
        session_id=str(kwargs.get("session_id") or ""),
        turn_id=str(kwargs.get("turn_id") or ""),
        party_id=str(kwargs.get("party_id") or "principal"),
    )
    return _dump(result)


def write_forget(*_args: Any, **_kwargs: Any) -> str:
    return json.dumps({"ok": False, "reason": "deferred_t5"})
