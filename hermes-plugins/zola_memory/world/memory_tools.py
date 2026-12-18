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
        "predicate": {"type": "string"},
        "claim_kind": {"type": "string"},
        "value_text": {"type": "string"},
        "who": {"type": "string"},
        "what": {"type": "string"},
    },
}

_SCHEMAS = (
    {
        "name": "zola_save",
        "description": (
            "Save something lasting that Brian just told you, including a decision or a change of plan. "
            "He does not have to say remember. "
            "This is the only tool for that. Do not write it with the memory file tool. "
            "said is his exact words, copied, not reworded. "
            "When he asks you to keep something you showed him, said is that line copied from it, "
            "not his request, and the note keeps whose words they were. "
            "Set pointing when he is pointing at something you showed him. "
            "A request to keep something is not itself a note. "
            "If you cannot tell which line he means, ask. "
            "Do not save a question. "
            "Never save a password, PIN, code for a lock or alarm, or an account, card or ID number, and tell him so. "
            "If he did not ask you to keep it, do not mention the save. Carry on talking. "
            "If he asked, tell him in a few words, and only if the state is complete. "
            "If you do not keep it, say so only when he asked, or when it was a code or account number. "
            "Do not say you kept it unless the state is complete. "
            "You may only say you kept what stored_text says."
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
                "by_whom": {"type": "string"},
                "reason_text": {"type": "string"},
                "predicate": {"type": "string"},
                "claim_kind": {"type": "string"},
                "value_text": {"type": "string"},
                "said": {
                    "type": "string",
                    "description": (
                        "His exact words for this save, copied from this message or the one before it. "
                        "Do not reword them."
                    ),
                },
                "who": {
                    "type": "string",
                    "description": (
                        "The subject, in his words. For a parent, the parent. "
                        "For owns, uses, or leases, the person."
                    ),
                },
                "what": {
                    "type": "string",
                    "description": (
                        "The object, in his words. For a parent, the child. "
                        "For a vehicle, the vehicle."
                    ),
                },
                "ask": {"type": "boolean"},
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
                "pointing": {
                    "type": "boolean",
                    "description": (
                        "True when he is pointing at something you showed him. "
                        "said is then that held line, copied exactly."
                    ),
                },
            },
        },
    },
    {
        "name": "zola_kept_today",
        "description": (
            "List the notes kept on one local day, oldest first. "
            "Use it when he asks what you kept. "
            "day is YYYY-MM-DD, or leave it out for today. "
            "Each note says whose words it was. "
            "Private notes are counted, not read out, unless he asks for them. "
            "Set include_private only when he asks for the private ones. "
            "Do not mention any note that is not in the result."
        ),
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "day": {"type": "string"},
                "include_private": {"type": "boolean"},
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


_NOTE_FIELDS = ("said", "about", "sensitivity", "topic", "pointing")


def _stage_off() -> bool:
    try:
        from . import stages
    except ImportError:
        from world import stages
    return all(value is None for value in stages.PREDICATE_STAGE.values())


def save_call_shape() -> Dict[str, Any]:
    """The tool_call body for zola_save, built from the schema she is offered."""
    schema = next(item for item in schemas() if item["name"] == "zola_save")
    arguments = {}
    for key, spec in schema["parameters"]["properties"].items():
        choices = spec.get("enum") or []
        if spec.get("type") == "boolean":
            arguments[key] = False
        elif choices:
            arguments[key] = choices[0]
        else:
            arguments[key] = "<%s>" % key
    return {"calls": [{"name": "zola_save", "arguments": arguments}]}


def schemas() -> tuple[Dict[str, Any], ...]:
    """While the stage is off, a save offers only what a note needs."""
    if not _stage_off():
        return _SCHEMAS
    offered = []
    for item in _SCHEMAS:
        if item["name"] != "zola_save":
            offered.append(item)
            continue
        props = item["parameters"]["properties"]
        offered.append(
            {
                **item,
                "parameters": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {key: props[key] for key in _NOTE_FIELDS},
                    "required": ["said"],
                },
            }
        )
    return tuple(offered)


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
    if name == "zola_save":
        try:
            from . import claim_writer
            from . import save_gate
        except ImportError:
            from world import claim_writer, save_gate
        return save_gate.handle(payload, claim_writer.live_context())
    if name == "zola_kept_today":
        try:
            from . import claim_writer
            from . import notebook
        except ImportError:
            from world import claim_writer, notebook
        ctx = claim_writer.live_context()
        conn = ctx.get("conn")
        if conn is None:
            return _refused_unavailable()
        day = str(payload.get("day") or "").strip()
        if not day:
            from datetime import datetime

            day = datetime.now().astimezone().date().isoformat()
        return json.dumps(
            notebook.kept_on(conn, day, include_private=bool(payload.get("include_private")))
        )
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
