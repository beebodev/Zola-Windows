"""Zola memory command tools. Offered when the memory toolset is off."""

from __future__ import annotations

import json
from typing import Any, Dict

try:
    from . import writes
except ImportError:
    from world import writes

TOOLSET = "zola_memory_cmds"
_UNAVAILABLE = "Say you can't do that right now; nothing was saved or removed."


def _refused_unavailable() -> str:
    try:
        from . import claim_writer
    except ImportError:
        from world import claim_writer
    claim_writer.note_tool_unavailable()
    return json.dumps(
        {
            "ok": False,
            "state": "refused",
            "reason": "memory_unavailable",
            "guidance": _UNAVAILABLE,
        }
    )

_CLAIM = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "subject_id": {"type": "string"},
        "predicate": {"type": "string"},
        "claim_kind": {"type": "string"},
        "value_text": {"type": "string"},
    },
}

_SCHEMAS = (
    {
        "name": "zola_save",
        "description": (
            "Keep something lasting: who people are to Brian, what they own or drive, "
            "what's wrong with it, a plan, a preference, a decision. He doesn't have to ask. "
            "Also use it when he corrects something, says it's over, confirms it, or asks you "
            "to keep something you showed him, and when a text you just told him about says "
            "something lasting about his people or their vehicles. Use names and words, never ids. "
            "It was kept only if the state is complete."
        ),
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "op": {
                    "type": "string",
                    "enum": ["propose", "confirm", "correct", "retract", "link", "resolve", "end", "dispute"],
                },
                "claims": {"type": "array", "items": _CLAIM},
                "link_id": {"type": "string"},
                "mention_id": {"type": "string"},
                "entity_id": {"type": "string"},
                "target_id": {"type": "string"},
                "by_whom": {"type": "string"},
                "reason_text": {"type": "string"},
                "predicate": {"type": "string"},
                "claim_kind": {"type": "string"},
                "value_text": {"type": "string"},
                "subject_id": {"type": "string"},
                "text": {"type": "string"},
                "subject": {"type": "string"},
                "kind": {"type": "string"},
                "heard_from": {"type": "string"},
                "source_label": {"type": "string"},
                "source_channel": {"type": "string"},
                "source_date": {"type": "string"},
                "topic": {"type": "string"},
                "about": {
                    "type": "string",
                    "enum": ["brian_or_people", "world"],
                },
                "sensitivity": {
                    "type": "string",
                    "enum": ["ordinary", "personal", "sensitive"],
                },
            },
        },
    },
    {
        "name": "zola_undo",
        "description": (
            "Undo the last save from this session. "
            "Say what the result state is. "
            "Do not say it is undone unless the state is complete."
        ),
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "zola_forget_scope",
        "description": (
            "Forget what Brian named. You pick the scope kind. "
            "about is his words for the target. "
            "Say it is gone only when the result state is complete."
        ),
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "scope": {
                    "type": "string",
                    "enum": [
                        "fact",
                        "email",
                        "text",
                        "person_or_thing",
                        "topic",
                        "health",
                        "bring_back",
                        "erase_all",
                    ],
                },
                "about": {"type": "string"},
                "count": {"type": "integer"},
                "keep_nothing_new": {"type": "boolean"},
                "choice": {"type": "integer"},
            },
        },
    },
)


def schemas() -> tuple[Dict[str, Any], ...]:
    return _SCHEMAS


def handle(name: str, args: dict | None = None, **kwargs: Any) -> str:
    # P11-T4: forged session, party, coverage and message keys are dropped.
    for banned in (
        "conn",
        "party_id",
        "user_message",
        "sources",
        "coverage",
        "prepared_generation",
        "zola_context",
        "session_id",
        "turn_id",
    ):
        kwargs.pop(banned, None)
    payload = args or {}
    if name == "zola_save" and (
        payload.get("subject") or payload.get("heard_from") or payload.get("source_label")
    ):
        try:
            from . import claim_writer
            from . import save_gate
        except ImportError:
            from world import claim_writer, save_gate
        return save_gate.handle(payload, claim_writer.live_context())
    if name == "zola_save" and (payload.get("text") or payload.get("sensitivity")):
        try:
            from . import claim_writer
            from . import notebook
        except ImportError:
            from world import claim_writer, notebook
        ctx = claim_writer.live_context()
        conn = ctx.get("conn")
        if conn is None:
            return _refused_unavailable()
        return json.dumps(
            notebook.save_entry(
                conn,
                notebook.profile_home(),
                str(payload.get("text") or ""),
                str(payload.get("sensitivity") or ""),
                about=str(payload.get("about") or ""),
                session_id=str(ctx.get("session_id") or ""),
                task_id=str(ctx.get("session_id") or ""),
                turn_id=str(ctx.get("turn_id") or ""),
            )
        )
    if name == "zola_save":
        op = str(payload.get("op") or "propose")
        spec = {
            "subject_id": payload.get("subject_id"),
            "predicate": payload.get("predicate"),
            "claim_kind": payload.get("claim_kind") or "statement",
            "value_text": payload.get("value_text") or "",
        }
        if op == "propose":
            return writes.write_propose(payload.get("claims") or [])
        if op == "confirm":
            return writes.write_confirm(payload.get("link_id") or "", payload.get("by_whom") or "")
        if op == "correct":
            return writes.write_correct(payload.get("target_id") or "", spec)
        if op == "retract":
            return writes.write_retract(payload.get("target_id") or "", spec)
        if op == "link":
            return writes.write_link(payload.get("target_id") or "", spec)
        if op == "resolve":
            return writes.write_resolve(
                payload.get("mention_id") or "",
                payload.get("entity_id") or "",
                payload.get("reason_text") or "",
                payload.get("by_whom") or "",
            )
        if op == "end":
            return writes.write_end(payload.get("target_id") or "", (), spec)
        if op == "dispute":
            return writes.write_dispute(payload.get("target_id") or "", spec)
        return json.dumps({"ok": False, "status": "not_saved", "reason": "unknown_op"})
    if name == "zola_undo":
        return writes.write_undo()
    if name == "zola_forget_scope" and payload.get("scope"):
        try:
            from . import claim_writer
            from . import notebook
            from . import phrase_scope
        except ImportError:
            from world import claim_writer, notebook, phrase_scope
        ctx = claim_writer.live_context()
        conn = ctx.get("conn")
        if conn is None:
            return _refused_unavailable()
        choice = payload.get("choice")
        confirm = payload.get("confirm")
        if confirm is None and "confirmed" in payload:
            confirm = bool(payload.get("confirmed"))
        count = payload.get("count")
        return phrase_scope.handle(
            conn,
            notebook.profile_home(),
            scope=str(payload.get("scope") or ""),
            about=str(payload.get("about") or ""),
            count=int(count) if count not in (None, "") else None,
            keep_nothing_new=bool(payload.get("keep_nothing_new")),
            session_id=str(ctx.get("session_id") or ""),
            choice=int(choice) if choice not in (None, "") else None,
            confirm=confirm if isinstance(confirm, bool) else None,
        )
    if name == "zola_forget_scope":
        return writes.write_forget(
            scope_kind=payload.get("scope_kind") or "",
            claim_id=payload.get("claim_id") or "",
            claim_ids=payload.get("claim_ids") or [],
            entity_id=payload.get("entity_id") or "",
            item_id=payload.get("item_id") or "",
            subject_id=payload.get("subject_id") or "",
            predicate_group=payload.get("predicate_group") or "",
            sensitivity_class=payload.get("sensitivity_class") or "",
            confirmed=bool(payload.get("confirmed")),
        )
    return '{"ok":false,"reason":"unknown_tool"}'
