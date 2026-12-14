"""Phrase to scope. The model supplies words. The store resolves ids."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from .. import forget
except ImportError:
    import forget

try:
    from . import notebook
except ImportError:
    from world import notebook


def _result(state: str, reason: str, guidance: str, **extra: Any) -> str:
    payload = {"ok": state == "complete", "state": state, "reason": reason, "guidance": guidance}
    payload.update(extra)
    return json.dumps(payload)


def _pending(conn: sqlite3.Connection, session_hash: str) -> Optional[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM pending_confirms WHERE session_hash = ? ORDER BY created_at DESC LIMIT 1",
        (session_hash,),
    ).fetchone()


def _save_pending(conn: sqlite3.Connection, row: Dict[str, Any]) -> None:
    # P11-T6: awaiting rows are not journaled and are cleared at plugin load.
    forget.insert_pending_confirm(
        conn,
        {
            "id": forget.new_id(),
            "scope_kind": row["scope_kind"],
            "session_hash": row["session_hash"],
            "generation": int(row.get("generation") or 0),
            "target_ids_json": json.dumps(row.get("target_ids") or []),
            "source_key_hash": row.get("source_key_hash") or "",
            "import_keys_json": json.dumps(row.get("import_keys") or []),
            "question_kind": row["question_kind"],
            "name_hint": row.get("name_hint") or "",
            "note_count": int(row.get("note_count") or 0),
            "created_at": forget._now_stamp(),
        },
    )


def _seen(conn: sqlite3.Connection, session_id: str, channel: str) -> List[sqlite3.Row]:
    return list(
        conn.execute(
            "SELECT item_id, seen_at FROM fingerprint_seen WHERE session_id = ? AND channel = ? "
            "ORDER BY seen_at DESC",
            (session_id, channel),
        ).fetchall()
    )


def _entries_mentioning(conn: sqlite3.Connection, name: str) -> List[str]:
    key = notebook.name_key(name)
    found = []
    for row in conn.execute(
        "SELECT import_key, text, subject_entity_id FROM notebook_entries WHERE record_state = 'active'"
    ):
        if row["subject_entity_id"]:
            continue
        if key in notebook.run_keys(str(row["text"] or "")):
            found.append(str(row["import_key"]))
    return found


def handle(
    conn: sqlite3.Connection,
    hermes_home: Path,
    *,
    phrase: str,
    session_id: str,
    choice: Optional[int] = None,
    confirm: Optional[bool] = None,
) -> str:
    text = (phrase or "").strip()
    folded = " ".join(text.casefold().split())
    session_hash = forget._plain_hash(session_id or "none")
    pending = _pending(conn, session_hash)
    if pending is not None:
        return _answer_pending(conn, hermes_home, pending, folded, choice, confirm)
    if folded in {"yes", "no"}:
        return _result("refused", "not_bound", "Say that nothing was removed. That yes was not an answer to a pending question.")
    if folded == "forget that email":
        return _forget_channel(conn, hermes_home, session_id, "email", 1)
    if folded == "forget that text":
        return _forget_channel(conn, hermes_home, session_id, "text", 1)
    if folded == "forget the last two emails":
        return _forget_channel(conn, hermes_home, session_id, "email", 2)
    if folded.startswith("erase everything about "):
        name = text[len("erase everything about ") :].strip(" .")
        return _ask_erase(conn, session_hash, name)
    if folded.startswith("bring ") and folded.endswith(" back"):
        name = text[len("bring ") : -len(" back")].strip()
        return _lift_name(conn, hermes_home, name)
    if "don't keep anything new" in folded or "do not keep anything new" in folded:
        return _suppress_phrase(conn, hermes_home, text, session_hash)
    if folded.startswith("forget "):
        return _forget_name(conn, hermes_home, text[7:].strip(" ."), session_hash)
    return _result("refused", "unparsed", "Say you could not tell what to forget. Do not say anything was removed.")


def _forget_channel(conn, home, session_id, channel, count) -> str:
    rows = _seen(conn, session_id, channel)
    if len(rows) < count:
        return _result("refused", "not_found", "Say you cannot find it in what was read this session. Do not say it is gone.")
    if count == 1 and len(rows) > 1:
        session_hash = forget._plain_hash(session_id or "none")
        _save_pending(
            conn,
            {
                "scope_kind": "source",
                "session_hash": session_hash,
                "target_ids": [str(row["item_id"]) for row in rows],
                "import_keys": [],
                "question_kind": "ask_which",
                "name_hint": channel,
                "note_count": len(rows),
            },
        )
        return _result(
            "ask",
            "which",
            "Ask which one. Do not remove any of them until he chooses.",
            count=len(rows),
        )
    chosen = rows[:count]
    spec = {
        "scope_kind": "source",
        "item_id": str(chosen[0]["item_id"]),
        "source_key_hash": forget._plain_hash(channel + ":" + str(chosen[0]["item_id"])),
    }
    if count == 2:
        # Two source forgets, one intent that lists both item ids via import_keys field unused.
        first = forget.journaled_apply(conn, spec, home)
        second = forget.journaled_apply(
            conn,
            {"scope_kind": "source", "item_id": str(chosen[1]["item_id"])},
            home,
        )
        if first.get("state") == "complete" and second.get("state") == "complete":
            return _result("complete", "forgotten", "You may say both are forgotten. Do not add a promise the store did not make.")
        return json.dumps(second)
    return json.dumps(forget.journaled_apply(conn, spec, home))


def _suppress_phrase(conn, home, text, session_hash) -> str:
    # The name is the words before the comma, without the leading Forget.
    head = text.split(",")[0]
    name = head
    if name.lower().startswith("forget "):
        name = name[7:]
    name = name.strip(" .")
    key = notebook.name_key(name)
    notes = _entries_mentioning(conn, name)
    entity = _entity_id(conn, name)
    if entity and not notes:
        return json.dumps(forget.journaled_apply(conn, {"scope_kind": "archive", "entity_id": entity}, home))
    if notes and entity:
        _save_pending(
            conn,
            {
                "scope_kind": "archive",
                "session_hash": session_hash,
                "target_ids": [_entity_id(conn, name)],
                "import_keys": notes,
                "question_kind": "archive_notes",
                "name_hint": name,
                "note_count": len(notes),
            },
        )
        return _result(
            "ask",
            "older_notes",
            "Ask whether to set those older notes aside too. Do not hide them until he answers.",
            note_count=len(notes),
        )
    result = forget.journaled_apply(conn, {"scope_kind": "name_suppress", "name_key": key}, home)
    return json.dumps(result)


def _entity_id(conn, name: str) -> str:
    row = conn.execute(
        "SELECT id FROM entities WHERE lower(name) = ?",
        (name.casefold(),),
    ).fetchone()
    return str(row["id"]) if row else ""


def _forget_name(conn, home, name, session_hash) -> str:
    entity = _entity_id(conn, name)
    notes = _entries_mentioning(conn, name)
    if entity and notes:
        _save_pending(
            conn,
            {
                "scope_kind": "archive",
                "session_hash": session_hash,
                "target_ids": [entity],
                "import_keys": notes,
                "question_kind": "archive_notes",
                "name_hint": name,
                "note_count": len(notes),
            },
        )
        return _result(
            "ask",
            "older_notes",
            "Ask whether to set those older notes aside too. Do not hide them until he answers.",
            note_count=len(notes),
        )
    if entity:
        return json.dumps(forget.journaled_apply(conn, {"scope_kind": "archive", "entity_id": entity}, home))
    keys = []
    want = notebook.name_key(name)
    for row in conn.execute("SELECT import_key, text FROM notebook_entries WHERE record_state = 'active'"):
        if want in notebook.run_keys(str(row["text"] or "")):
            keys.append(str(row["import_key"]))
    if not keys:
        return _result("refused", "not_in_store", "Say you do not have that. Do not say it was forgotten.")
    return json.dumps(
        forget.journaled_apply(conn, {"scope_kind": "proposition", "import_keys": keys}, home)
    )


def _ask_erase(conn, session_hash, name) -> str:
    entity = _entity_id(conn, name)
    if not entity:
        return _result("refused", "not_in_store", "Say you do not have that person. Do not say anything was erased.")
    _save_pending(
        conn,
        {
            "scope_kind": "erase",
            "session_hash": session_hash,
            "target_ids": [entity],
            "import_keys": [],
            "question_kind": "erase",
            "name_hint": name,
            "note_count": 0,
        },
    )
    return _result("ask", "needs_confirmation", "Ask him to confirm that exact erase. Do not say it is erased.")


def _lift_name(conn, home, name) -> str:
    entity = _entity_id(conn, name)
    if not entity:
        return _result("refused", "not_in_store", "Say you cannot bring that back. Do not say it returned.")
    return json.dumps(forget.journaled_apply(conn, {"scope_kind": "lift", "entity_id": entity}, home))


def _answer_pending(conn, home, pending, folded, choice, confirm) -> str:
    kind = str(pending["question_kind"] or "")
    targets = json.loads(pending["target_ids_json"] or "[]")
    keys = json.loads(pending["import_keys_json"] or "[]")
    entity = str(targets[0]) if targets else ""
    generation = int(pending["generation"] or 0)
    current = conn.execute(
        "SELECT generation FROM notebook_entries WHERE subject_entity_id = ? LIMIT 1",
        (entity,),
    ).fetchone()
    if current is not None and int(current["generation"] or 0) != generation and generation:
        forget.delete_pending_confirm(conn, pending["id"])
        return _result("refused", "binding_changed", "Say what changed. Do not remove anything.")
    yes = folded in {"yes", "yes set those aside", "yes set them aside"} or confirm is True
    no = folded in {"no", "no leave them"} or confirm is False and kind == "archive_notes"
    if kind == "ask_which":
        if choice is None or choice < 1 or choice > len(targets):
            return _result("refused", "not_bound", "Say that nothing was removed. That was not one of the choices.")
        item_id = str(targets[choice - 1])
        forget.delete_pending_confirm(conn, pending["id"])
        return json.dumps(forget.journaled_apply(conn, {"scope_kind": "source", "item_id": item_id}, home))
    if kind == "erase":
        if confirm is not True and folded not in {"yes", "yes erase"}:
            return _result("refused", "not_bound", "Say that nothing was removed.")
        forget.delete_pending_confirm(conn, pending["id"])
        return json.dumps(
            forget.journaled_apply(conn, {"scope_kind": "erase", "entity_id": entity, "confirmed": True}, home)
        )
    if kind == "archive_notes":
        if not yes and not no:
            return _result("refused", "not_bound", "Say that nothing was removed. That was not an answer to the question.")
        forget.delete_pending_confirm(conn, pending["id"])
        spec = {"scope_kind": "archive", "entity_id": entity}
        if yes:
            spec["import_keys"] = keys
        result = forget.journaled_apply(conn, spec, home)
        if no:
            result["guidance"] = "Say the older notes stay. You may say the person is set aside."
        else:
            result["guidance"] = "You may say those older notes are set aside with them, and that this can be undone."
        return json.dumps(result)
    return _result("refused", "not_bound", "Say that nothing was removed.")
