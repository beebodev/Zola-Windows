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
    folded = text.casefold()
    found = set()
    if any(word in folded for word in ("son", "daughter", "neighbor")):
        found.add("person")
    if any(word in folded for word in ("4runner", "truck", "car", "brakes")):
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


def handle(payload: dict, ctx: dict) -> str:
    """Save by the shared gate. A claim label is still a note while the stage is off."""
    text = str(payload.get("text") or payload.get("value_text") or "").strip()
    label = bound.classify(text)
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
    if payload.get("heard_from"):
        shown = outside.turn_text(session_id)
        if not _in_shown(text, shown):
            return json.dumps(
                {
                    "ok": False,
                    "state": "refused",
                    "reason": "not_in_item",
                    "guidance": "Say you did not keep it. It was not in what you showed him.",
                }
            )
    subject = str(payload.get("subject") or "").strip()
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
            entity_id = identity.propose_entity(conn, subject, kind)
            conn.commit()
    sensitivity = str(payload.get("sensitivity") or "")
    if not sensitivity:
        sensitivity = "personal" if label == "claim" else "ordinary"
    source_label = str(payload.get("source_label") or "")
    heard = str(payload.get("heard_from") or "")
    in_file = 0 if source_label or heard else 1
    if heard and not source_label:
        source_label = heard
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
        source_channel=str(payload.get("source_channel") or payload.get("channel") or ""),
        source_label=source_label,
        source_date=str(payload.get("source_date") or ""),
        topic_tag=str(payload.get("topic") or ""),
        in_file=in_file,
        subject_entity_id=entity_id,
    )
    result["label"] = label
    result["stored_as"] = "note"
    return json.dumps(result)
