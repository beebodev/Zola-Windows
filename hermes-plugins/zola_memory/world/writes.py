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


def write_propose(claims=(), **_forged: Any) -> str:
    # P11-T4: session, message and sources come from the turn and the store.
    ctx = claim_writer.live_context()
    if ctx["conn"] is None:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    result = claim_writer.propose(
        ctx["conn"],
        session_id=ctx["session_id"],
        turn_id=ctx["turn_id"],
        user_message=ctx["user_message"],
        claims=list(claims or []),
        sources=ctx["sources"],
        coverage=ctx["coverage"],
        prepared_generation=ctx["prepared_generation"],
        zola_context=ctx["zola_context"],
        now=ctx["now"],
        writer="claim_writer",
    )
    return _dump(result)


def _bound_spec(spec: dict) -> dict | str:
    ctx = claim_writer.live_context()
    if ctx["conn"] is None:
        return "missing_store"
    value = str((spec or {}).get("value_text") or "")
    texts = [row.get("text", "") for row in ctx["sources"] if row.get("text")]
    if texts:
        decision = claim_writer.decide(
            ctx["user_message"], texts, coverage=ctx["coverage"], zola_context=ctx["zola_context"]
        )
    else:
        decision = claim_writer.decide_stored(
            ctx["conn"],
            ctx["session_id"],
            ctx["user_message"],
            coverage=ctx["coverage"],
            zola_context=ctx["zola_context"],
            now=ctx["now"],
        )
    span = claim_writer._supporting_span(value, decision["spans"])
    if span is None:
        return "unsupported"
    source = claim_writer._source_for_span(span, ctx["sources"])
    if source in ("coverage_unknown", "ambiguous_source") or source is None:
        return source if isinstance(source, str) else "not_brian"
    bound = dict(spec or {})
    if span.get("label") == "brian":
        bound["source_party_id"] = "principal"
        bound["channel"] = "conversation"
        bound["source_ref"] = f"sess/{ctx['session_id']}/turn/{ctx['turn_id']}/0"
        bound["lineage_root"] = f"turn/{ctx['turn_id']}"
    else:
        bound["source_party_id"] = source.get("party_id")
        bound["channel"] = source.get("channel")
        bound["source_ref"] = source.get("item_id") or ""
        bound["lineage_root"] = source.get("item_id") or ""
    if not bound.get("source_party_id") or not bound.get("channel"):
        return "not_brian"
    if bound.get("sensitivity") not in ("ordinary", "personal", "sensitive"):
        bound["sensitivity"] = "sensitive"
    if not bound.get("object_kind") and bound.get("predicate"):
        try:
            from . import contracts
        except ImportError:
            from world import contracts
        rule = contracts.contract(bound["predicate"])
        if rule is not None:
            bound["object_kind"] = rule["value_type"]
    return bound


def write_confirm(link_id: str = "", by_whom: str = "", **_forged: Any) -> str:
    ctx = claim_writer.live_context()
    if ctx["conn"] is None or not link_id:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(claim_writer.confirm_link(ctx["conn"], link_id, by_whom or "brian"))


def write_correct(target_id: str = "", spec: dict | None = None, **_forged: Any) -> str:
    ctx = claim_writer.live_context()
    bound = _bound_spec(spec or {})
    if isinstance(bound, str):
        return _dump({"ok": False, "status": "not_saved", "reason": bound})
    if ctx["conn"] is None or not target_id:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(claim_writer.correct_claim(ctx["conn"], "claim_writer", target_id, bound))


def write_retract(target_id: str = "", spec: dict | None = None, **_forged: Any) -> str:
    ctx = claim_writer.live_context()
    bound = _bound_spec(spec or {})
    if isinstance(bound, str):
        return _dump({"ok": False, "status": "not_saved", "reason": bound})
    if not target_id:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(claim_writer.retract_claim(ctx["conn"], "claim_writer", target_id, bound))


def write_link(target_id: str = "", spec: dict | None = None, **_forged: Any) -> str:
    """A subject or object change. The engine bumps generation when the row commits."""
    ctx = claim_writer.live_context()
    bound = _bound_spec(spec or {})
    if isinstance(bound, str):
        return _dump({"ok": False, "status": "not_saved", "reason": bound})
    if not target_id:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(claim_writer.correct_claim(ctx["conn"], "claim_writer", target_id, bound))


def write_resolve(
    mention_id: str = "",
    entity_id: str = "",
    reason: str = "",
    by_whom: str = "",
    **_forged: Any,
) -> str:
    ctx = claim_writer.live_context()
    if ctx["conn"] is None or not mention_id or not entity_id:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(
        claim_writer.resolve_mention(ctx["conn"], mention_id, entity_id, reason or "said", by_whom or "brian")
    )


def write_end(target_id: str = "", events=(), revision: dict | None = None, **_forged: Any) -> str:
    ctx = claim_writer.live_context()
    bound = _bound_spec(revision or {})
    if isinstance(bound, str):
        return _dump({"ok": False, "status": "not_saved", "reason": bound})
    if not target_id:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(claim_writer.end_relationship(ctx["conn"], "claim_writer", target_id, events, bound))


def write_dispute(target_id: str = "", spec: dict | None = None, **_forged: Any) -> str:
    ctx = claim_writer.live_context()
    bound = _bound_spec(spec or {})
    if isinstance(bound, str):
        return _dump({"ok": False, "status": "not_saved", "reason": bound})
    if not target_id:
        return _dump({"ok": False, "status": "not_saved", "reason": "missing_store"})
    return _dump(claim_writer.record_dispute(ctx["conn"], "claim_writer", target_id, bound))


def write_undo(**_forged: Any) -> str:
    ctx = claim_writer.live_context()
    if ctx["conn"] is None:
        return _dump({"ok": False, "status": "not_undone", "reason": "missing_store"})
    row = ctx["conn"].execute(
        "SELECT value_text FROM claims WHERE source_ref LIKE ? ORDER BY rowid DESC LIMIT 1",
        (f"sess/{ctx['session_id']}/turn/{ctx['turn_id']}/%",),
    ).fetchone()
    bound = _bound_spec({"value_text": row["value_text"] if row else ""})
    if isinstance(bound, str):
        return _dump({"ok": False, "status": "not_undone", "reason": bound})
    result = claim_writer.undo_latest(
        ctx["conn"],
        session_id=ctx["session_id"],
        turn_id=ctx["turn_id"],
        party_id=bound["source_party_id"],
    )
    return _dump(result)


def write_forget(*_args: Any, **_kwargs: Any) -> str:
    return json.dumps({"ok": False, "reason": "deferred_t5"})
