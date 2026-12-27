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


def _unavailable(status: str) -> str:
    claim_writer.note_tool_unavailable()
    return _dump(
        {
            "ok": False,
            "status": status,
            "state": "refused",
            "reason": "memory_unavailable",
            "guidance": "Say you can't do that right now; nothing was saved or removed.",
        }
    )


def write_propose(claims=(), ctx=None, **_forged: Any) -> str:
    # P11-T4: session, message and sources come from the turn and the store.
    ctx = ctx or claim_writer.live_context()
    if ctx["conn"] is None:
        return _unavailable("not_saved")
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
        lineage_key=ctx.get("lineage_key") or "",
    )
    return _dump(result)


def _bound_spec(spec: dict, ctx=None) -> dict | str:
    ctx = ctx or claim_writer.live_context()
    if ctx["conn"] is None:
        return "memory_unavailable"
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
            lineage_key=ctx.get("lineage_key") or "",
        )
    span = claim_writer._supporting_span(value, decision["spans"])
    if span is None:
        return "unsupported"
    source = claim_writer._source_for_span(span, ctx["sources"])
    if source in ("coverage_unknown", "ambiguous_source") or source is None:
        return source if isinstance(source, str) else "not_speaker"
    bound = dict(spec or {})
    if span.get("label") == "speaker":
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
        return "not_speaker"
    bound["sensitivity"] = claim_writer._stored_sensitivity(
        bound.get("predicate") or "", bound.get("sensitivity")
    )
    if not bound.get("object_kind") and bound.get("predicate"):
        try:
            from . import contracts
        except ImportError:
            from world import contracts
        rule = contracts.contract(bound["predicate"])
        if rule is not None:
            bound["object_kind"] = rule["value_type"]
    return bound


def write_confirm(link_id: str = "", by_whom: str = "", ctx=None, **_forged: Any) -> str:
    ctx = ctx or claim_writer.live_context()
    if ctx["conn"] is None or not link_id:
        return _unavailable("not_saved")
    return _dump(claim_writer.confirm_link(ctx["conn"], link_id, by_whom or "speaker"))


def write_correct(target_id: str = "", spec: dict | None = None, ctx=None, **_forged: Any) -> str:
    ctx = ctx or claim_writer.live_context()
    bound = _bound_spec(spec or {}, ctx)
    if isinstance(bound, str):
        return _dump({"ok": False, "state": "refused", "status": "not_saved", "reason": bound})
    if ctx["conn"] is None or not target_id:
        return _unavailable("not_saved")
    return _dump(claim_writer.correct_claim(ctx["conn"], "claim_writer", target_id, bound))


def write_retract(target_id: str = "", spec: dict | None = None, ctx=None, **_forged: Any) -> str:
    ctx = ctx or claim_writer.live_context()
    bound = _bound_spec(spec or {}, ctx)
    if isinstance(bound, str):
        return _dump({"ok": False, "state": "refused", "status": "not_saved", "reason": bound})
    if not target_id:
        return _unavailable("not_saved")
    return _dump(claim_writer.retract_claim(ctx["conn"], "claim_writer", target_id, bound))


def write_link(target_id: str = "", spec: dict | None = None, ctx=None, **_forged: Any) -> str:
    """A subject or object change. The engine bumps generation when the row commits."""
    ctx = ctx or claim_writer.live_context()
    bound = _bound_spec(spec or {}, ctx)
    if isinstance(bound, str):
        return _dump({"ok": False, "state": "refused", "status": "not_saved", "reason": bound})
    if not target_id:
        return _unavailable("not_saved")
    return _dump(claim_writer.correct_claim(ctx["conn"], "claim_writer", target_id, bound))


def write_resolve(
    mention_id: str = "",
    entity_id: str = "",
    reason: str = "",
    by_whom: str = "",
    ctx=None,
    **_forged: Any,
) -> str:
    ctx = ctx or claim_writer.live_context()
    if ctx["conn"] is None or not mention_id or not entity_id:
        return _unavailable("not_saved")
    return _dump(
        claim_writer.resolve_mention(ctx["conn"], mention_id, entity_id, reason or "said", by_whom or "speaker")
    )


def write_end(target_id: str = "", events=(), revision: dict | None = None, ctx=None, **_forged: Any) -> str:
    ctx = ctx or claim_writer.live_context()
    bound = _bound_spec(revision or {}, ctx)
    if isinstance(bound, str):
        return _dump({"ok": False, "state": "refused", "status": "not_saved", "reason": bound})
    if not target_id:
        return _unavailable("not_saved")
    return _dump(claim_writer.end_relationship(ctx["conn"], "claim_writer", target_id, events, bound))


def write_dispute(target_id: str = "", spec: dict | None = None, ctx=None, **_forged: Any) -> str:
    ctx = ctx or claim_writer.live_context()
    bound = _bound_spec(spec or {}, ctx)
    if isinstance(bound, str):
        return _dump({"ok": False, "state": "refused", "status": "not_saved", "reason": bound})
    if not target_id:
        return _unavailable("not_saved")
    return _dump(claim_writer.record_dispute(ctx["conn"], "claim_writer", target_id, bound))


def write_undo(**_forged: Any) -> str:
    ctx = claim_writer.live_context()
    if ctx["conn"] is None:
        return _unavailable("not_undone")
    try:
        from . import after_save
    except ImportError:
        from world import after_save
    after_save.cancel_conn(ctx["conn"], str(ctx.get("session_id") or ""), "undo")
    try:
        from . import notebook
    except ImportError:
        from world import notebook
    session_id = str(ctx.get("session_id") or "")
    try:
        note_at = notebook.latest_note_stamp(ctx["conn"], session_id)
    except Exception:
        note_at = ""
    try:
        claim_at = claim_writer.latest_batch_stamp(ctx["conn"], session_id)
    except Exception:
        claim_at = ""
    if note_at and note_at >= claim_at:
        try:
            note = notebook.undo_last(ctx["conn"], notebook.profile_home(), session_id)
        except Exception:
            note = None
        if note is not None:
            return _dump(note)
    if claim_at:
        result = claim_writer.undo_latest(
            ctx["conn"],
            session_id=session_id,
            turn_id=str(ctx.get("turn_id") or ""),
            party_id="principal",
        )
        if isinstance(result, dict) and "state" not in result:
            result = dict(result)
            result["state"] = "complete" if result.get("ok") else "refused"
        return _dump(result)
    bound = _bound_spec({
        "value_text": claim_writer.latest_turn_value(ctx["conn"], ctx["session_id"], ctx["turn_id"])
    })
    if isinstance(bound, str):
        return _dump({"ok": False, "status": "not_undone", "reason": bound})
    result = claim_writer.undo_latest(
        ctx["conn"],
        session_id=ctx["session_id"],
        turn_id=ctx["turn_id"],
        party_id=bound["source_party_id"],
    )
    return _dump(result)


def render_before_done(_record: Any = None) -> None:
    """Render after a committed forget when this profile's cutover is on."""
    # P11-T6: registered. A profile that still uses the memory tool is left alone.
    try:
        from . import notebook
    except ImportError:
        from world import notebook
    try:
        home = notebook.profile_home()
    except Exception:
        return None
    if not notebook.cutover_enabled(home):
        return None
    ctx = claim_writer.live_context()
    conn = ctx.get("conn")
    if conn is None:
        return None
    notebook.render(conn, home)


def write_forget(**kwargs: Any) -> str:
    """Forget a scope the store already resolved. Not offered to the model."""
    # P11-T5: the deferred entry is gone. The handler passes scope kind and ids.
    if not kwargs.get("scope_kind"):
        return json.dumps(
            {"ok": False, "state": "nothing_committed", "reason": "missing_scope", "disclosure": ""}
        )
    ctx = claim_writer.live_context()
    conn = ctx.get("conn")
    if conn is None:
        claim_writer.note_tool_unavailable()
        return json.dumps(
            {
                "ok": False,
                "state": "refused",
                "reason": "memory_unavailable",
                "disclosure": "",
                "guidance": "Say you can't do that right now; nothing was saved or removed.",
            }
        )
    try:
        from .. import forget
    except ImportError:
        import forget
    result = forget.apply_scope(conn, kwargs)
    if ctx.get("session_id"):
        spoken = str(kwargs.get("spoken") or kwargs.get("entity_id") or kwargs.get("item_id") or "that")
        forget.note_forget(
            str(ctx["session_id"]),
            forget.same_turn_notice(spoken, str(result.get("disclosure") or "")),
        )
    return json.dumps(result)
