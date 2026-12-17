"""One save path. The stage is still off, so a fitting line is kept as a note."""

from __future__ import annotations

import json

try:
    from .. import identity
    from . import bound
    from . import notebook
    from . import outside
    from . import stages
except ImportError:
    import identity
    from world import bound, notebook, outside, stages

_WHICH = "Which %s do you mean?"
_KIND = "Is %s a person or a vehicle?"


def _kinds(text: str) -> set:
    found_words = set(bound.words(text))
    found = set()
    if found_words & {"son", "daughter", "neighbor"}:
        found.add("person")
    if found_words & {"4runner", "truck", "car", "brakes"}:
        found.add("vehicle")
    return found


def _words(text: str) -> list:
    cleaned = []
    for char in str(text or "").casefold():
        cleaned.append(char if char.isalnum() or char == "'" else " ")
    return [word for word in "".join(cleaned).split() if word]


def _in_shown(value: str, shown: list) -> bool:
    """C9: an eight-word run of the value is in one message body.

    A shorter value has to appear in full. A JSON key is not a body.
    """
    words = _words(value)
    if not words:
        return False
    for item in shown:
        body = _words(item)
        if len(body) < len(words) and len(words) < 8:
            continue
        joined = " ".join(body)
        if len(words) < 8:
            if " ".join(words) in joined:
                return True
            continue
        for start in range(0, len(words) - 7):
            if " ".join(words[start:start + 8]) in joined:
                return True
    return False


def _norm(text: str) -> str:
    return " ".join(bound.words(text))


def _found(clause: str, message: str) -> bool:
    needle = _norm(clause)
    return bool(needle) and needle in _norm(message)


def _refers_back(message: str) -> bool:
    norm = _norm(message)
    if norm in {"yes", "yeah", "right", "that's right", "thats right", "correct"}:
        return True
    return any(phrase in norm for phrase in ("what i said", "like i said", "i told you", "as i said"))


def _his_clause(payload: dict, ctx: dict) -> str:
    """Her `said` field, and only when those words are his this turn or the one he pointed at."""
    said = str(payload.get("said") or "").strip()
    if not said:
        return ""
    if _found(said, str(ctx.get("user_message") or "")):
        return said
    if _refers_back(str(ctx.get("user_message") or "")) and _found(
        said, str(ctx.get("previous_user_message") or "")
    ):
        return said
    return ""


def _matching_item(session_id: str, text: str):
    for item in outside.turn_sources(session_id):
        if _in_shown(text, [item.get("text") or ""]):
            return item
    return None


def _resolve_claim(conn, who: str, predicate: str, what: str) -> dict:
    """One active claim for this person, relationship and thing. Ids are not an input."""
    if conn is None:
        return {"status": "none"}
    try:
        rows = conn.execute(
            "SELECT c.id, e.name, c.predicate, COALESCE(c.value_text, '') "
            "FROM claims c JOIN entities e ON e.id = c.subject_id "
            "WHERE c.record_state = 'active'"
        ).fetchall()
    except Exception:
        return {"status": "none"}
    who_key = " ".join(str(who or "").split()).casefold()
    what_key = " ".join(str(what or "").split()).casefold()
    pred = str(predicate or "")
    matched = []
    for row in rows:
        if who_key and str(row[1] or "").casefold() != who_key:
            continue
        if pred and str(row[2] or "") != pred:
            continue
        if what_key and what_key not in str(row[3] or "").casefold():
            continue
        matched.append(str(row[0]))
    if len(matched) == 1:
        return {"status": "one", "id": matched[0]}
    if len(matched) > 1:
        return {"status": "ask"}
    return {"status": "none"}


def _dispatch_op(payload: dict, ctx: dict) -> str:
    """Claim operations come through this gate. The target is a name, not an id she sent."""
    try:
        from . import writes
    except ImportError:
        from world import writes
    op = str(payload.get("op") or "propose")
    spec = {
        "predicate": payload.get("predicate"),
        "claim_kind": payload.get("claim_kind") or "statement",
        "value_text": payload.get("said") or payload.get("value_text") or payload.get("text") or "",
        "who": payload.get("who") or payload.get("subject") or "",
        "what": payload.get("what") or "",
    }
    if op == "propose":
        return writes.write_propose(payload.get("claims") or [], ctx=ctx)
    found = _resolve_claim(
        ctx.get("conn"),
        str(payload.get("who") or payload.get("subject") or ""),
        str(payload.get("predicate") or ""),
        str(payload.get("what") or ""),
    )
    if found["status"] == "ask":
        return json.dumps(
            {
                "ok": False,
                "state": "ask",
                "reason": "which_one",
                "guidance": "Which one do you mean?",
            }
        )
    if found["status"] != "one":
        return json.dumps(
            {
                "ok": False,
                "state": "none",
                "reason": "no_match",
                "guidance": "Say you did not find that.",
            }
        )
    target = found["id"]
    if op == "confirm":
        return writes.write_confirm(target, payload.get("by_whom") or "", ctx=ctx)
    if op == "correct":
        return writes.write_correct(target, spec, ctx=ctx)
    if op == "retract":
        return writes.write_retract(target, spec, ctx=ctx)
    if op == "link":
        return writes.write_link(target, spec, ctx=ctx)
    if op == "resolve":
        return writes.write_resolve(target, "", payload.get("reason_text") or "", payload.get("by_whom") or "", ctx=ctx)
    if op == "end":
        return writes.write_end(target, (), spec, ctx=ctx)
    if op == "dispute":
        return writes.write_dispute(target, spec, ctx=ctx)
    return json.dumps({"ok": False, "status": "not_saved", "reason": "unknown_op"})


def _refuse(reason: str, guidance: str, state: str = "refused") -> str:
    return json.dumps({"ok": False, "state": state, "reason": reason, "guidance": guidance})


def _attribute(payload: dict, ctx: dict):
    """His clause, or the shown item's words. Never her sentence by default."""
    try:
        from . import claim_writer
    except ImportError:
        from world import claim_writer
    said = _his_clause(payload, ctx)
    session_id = str(ctx.get("session_id") or "")
    offered = str(payload.get("said") or payload.get("text") or payload.get("value_text") or "").strip()
    item = _matching_item(session_id, offered) if offered else None
    if said:
        coverage = str(ctx.get("coverage") or "unknown")
        now = ctx.get("now")
        if now is None:
            try:
                from .. import time_context
            except ImportError:
                import time_context
            now = time_context.capture_now()
        stored = claim_writer.decide_stored(
            ctx.get("conn"),
            session_id,
            said,
            coverage=coverage,
            zola_context=bool(ctx.get("zola_context")),
            now=now,
            lineage_key=str(ctx.get("lineage_key") or ""),
        )
        # A store with no outside rows has coverage none. A missing key is not outside content.
        if stored.get("label") == "brian" or (
            coverage == "none" and stored.get("reason") == "coverage_unknown"
        ):
            return {"stored": said, "his": True, "item": None}
    if item is not None:
        return {"stored": str(item.get("text") or ""), "his": False, "item": item}
    return None


def handle(payload: dict, ctx: dict) -> str:
    """Every save. The note keeps his words. A claim label is still a note while the stage is off."""
    op = str(payload.get("op") or "")
    if not op and payload.get("claims"):
        op = "propose"
        payload = dict(payload)
        payload["op"] = op
    attributed = _attribute(payload, ctx)
    if attributed is None:
        if payload.get("heard_from"):
            return _refuse(
                "not_in_item",
                "Say you did not keep it. It was not in what you showed him.",
            )
        return _refuse(
            "not_his_words",
            "Say you did not keep it. Those were not his words.",
        )
    text = attributed["stored"]
    proposal = dict(payload)
    proposal["said"] = text
    decision = bound.decide(proposal, text)
    label = decision["label"]
    if op in {"propose", "confirm", "correct", "retract", "link", "resolve", "end", "dispute"}:
        if label in ("question", "refusal"):
            pass
        else:
            return _dispatch_op(payload, ctx)
    if label == "question":
        return json.dumps(
            {
                "ok": False,
                "state": "ask",
                "reason": "question",
                "guidance": "Ask. Do not keep it.",
            }
        )
    if label == "refusal":
        return json.dumps(
            {
                "ok": False,
                "state": "refused",
                "reason": "not_kept",
                "guidance": "Say you did not keep it.",
            }
        )
    conn = ctx.get("conn")
    if conn is None:
        return json.dumps(
            {
                "ok": False,
                "state": "refused",
                "reason": "memory_unavailable",
                "guidance": "Say you can't do that right now; nothing was saved or removed.",
            }
        )
    session_id = str(ctx.get("session_id") or "")
    heard = str(payload.get("heard_from") or "")
    item = attributed.get("item")
    if heard and item is None:
        item = _matching_item(session_id, text)
    if heard and item is None:
        return _refuse(
            "not_in_item",
            "Say you did not keep it. It was not in what you showed him.",
        )
    subject = str(payload.get("subject") or payload.get("who") or "").strip()
    if subject and subject.casefold() not in text.casefold() and not payload.get("resolved"):
        subject = ""
    entity_id = ""
    if subject:
        found = identity.resolve_spoken(conn, subject)
        if found["status"] == "ask":
            return json.dumps(
                {
                    "ok": False,
                    "state": "ask",
                    "reason": "which_one",
                    "guidance": _WHICH % subject,
                }
            )
        if found["status"] == "one":
            entity_id = str(found["id"])
            pending_entity = None
        else:
            kinds = _kinds(text)
            given = str(payload.get("kind") or "")
            if given:
                kind = given
            elif len(kinds) == 1:
                kind = next(iter(kinds))
            else:
                return json.dumps(
                    {
                        "ok": False,
                        "state": "ask",
                        "reason": "which_kind",
                        "guidance": _KIND % subject,
                    }
                )
            pending_entity = (subject, kind)
    else:
        pending_entity = None
    sensitivity = str(payload.get("sensitivity") or "")
    if not sensitivity:
        sensitivity = "personal" if label == "claim" else "ordinary"
    source_label = str(payload.get("source_label") or "")
    # Outside words stay outside. Her label can only lower that, never raise it.
    if item is not None or heard or not attributed.get("his"):
        in_file = 0
        if not source_label:
            source_label = str((item or {}).get("channel") or heard or "outside")
    else:
        in_file = 0 if source_label else 1
    # The stage table is off. This does not write a claim.
    if any(value is not None for value in stages.PREDICATE_STAGE.values()):
        raise RuntimeError("stage switched on during phase 3A")
    result = notebook.save_entry(
        conn,
        notebook.profile_home(),
        text,
        sensitivity,
        about=str(payload.get("about") or "brian_or_people"),
        session_id=session_id,
        task_id=str(ctx.get("task_id") or session_id),
        turn_id=str(ctx.get("turn_id") or ""),
        source_channel=str(
            (item or {}).get("channel") or payload.get("source_channel") or payload.get("channel") or ""
        ),
        source_label=source_label,
        source_date=str(payload.get("source_date") or ""),
        topic_tag=str(payload.get("topic") or ""),
        in_file=in_file,
        subject_entity_id=entity_id,
        ensure_entity=(
            (lambda live, name=pending_entity[0], kind=pending_entity[1]: identity.propose_entity(live, name, kind))
            if pending_entity else None
        ),
    )
    result["label"] = label
    result["stored_as"] = "note"
    alongside = str(payload.get("text") or "").strip()
    if alongside and alongside != text:
        result["alongside"] = alongside
    return json.dumps(result)
