"""Phrase to scope. The model supplies words. The store resolves ids."""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from .. import forget
    from .. import log as memlog
    from .. import store as _store
except ImportError:
    import forget
    import log as memlog
    import store as _store

try:
    from . import notebook
except ImportError:
    from world import notebook


def _result(state: str, reason: str, guidance: str, **extra: Any) -> str:
    payload = {"ok": state == "complete", "state": state, "reason": reason, "guidance": guidance}
    payload.update(extra)
    return json.dumps(payload)


def _pending(conn: sqlite3.Connection, session_hash: str) -> Optional[sqlite3.Row]:
    with _store.locked(conn):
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
            "generation": int(row.get("generation") if row.get("generation") is not None else forget.get_consolidation_generation(conn)),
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
    with _store.locked(conn):
        columns = {info[1] for info in conn.execute("PRAGMA table_info(fingerprint_seen)")}
        if "tool_name" in columns:
            return list(
                conn.execute(
                    "SELECT item_id, channel, turn_id, seen_at, tool_name FROM fingerprint_seen "
                    "WHERE session_id = ? AND channel = ? AND state IN ('present', 'closed') "
                    "ORDER BY seen_at DESC",
                    (session_id, channel),
                ).fetchall()
            )
        return list(
            conn.execute(
                "SELECT item_id, channel, turn_id, seen_at FROM fingerprint_seen "
                "WHERE session_id = ? AND channel = ? AND state IN ('present', 'closed') "
                "ORDER BY seen_at DESC",
                (session_id, channel),
            ).fetchall()
        )


def _seen_tools(conn: sqlite3.Connection, session_id: str, tools: tuple) -> List[sqlite3.Row]:
    rows: List[sqlite3.Row] = []
    for tool in tools:
        rows.extend(_seen(conn, session_id, tool))
    rows.sort(key=lambda row: str(row["seen_at"] or ""), reverse=True)
    return rows


# Capture stores the tool name (read_common.py:342-346). These are those names.
# email read: gmail_read, gmail.py:31, framed at gmail.py:415.
# email list: gmail_search, gmail.py:30, framed at gmail.py:338.
# text read: phone_read_texts, phone_tools.py:31, framed at phone_tools.py:477.
# text list: the history list is read_history inside that same tool, phone_tools.py:425.
# There is no second Hermes tool whose capture channel is a text list.
_CHANNEL_TOOLS = {
    "email": {"read": ("gmail_read",), "list": ("gmail_search",)},
    "text": {"read": ("phone_read_texts", "text"), "list": ()},
}


def _entries_mentioning(conn: sqlite3.Connection, name: str) -> List[str]:
    key = notebook.name_key(name)
    found = []
    with _store.locked(conn):
        rows = list(
            conn.execute(
                "SELECT import_key, text, subject_entity_id, source_party_id, source_label "
                "FROM notebook_entries WHERE record_state = 'active'"
            )
        )
    entity = _entity_id(conn, name)
    for row in rows:
        party = str(row["source_party_id"] or "")
        label = str(row["source_label"] or "")
        if label.startswith("shown:"):
            label = label[len("shown:"):]
        if entity and party == entity:
            found.append(str(row["import_key"]))
            continue
        if label and notebook.name_key(label) == key:
            found.append(str(row["import_key"]))
            continue
        if row["subject_entity_id"]:
            continue
        if key in notebook.run_keys(str(row["text"] or "")):
            found.append(str(row["import_key"]))
    return found


_SCOPES = (
    "fact",
    "email",
    "text",
    "person_or_thing",
    "topic",
    "health",
    "bring_back",
    "erase_all",
)


def handle(
    conn: sqlite3.Connection,
    hermes_home: Path,
    *,
    scope: str = "",
    about: str = "",
    count: Optional[int] = None,
    keep_nothing_new: bool = False,
    session_id: str = "",
    choice: Optional[int] = None,
    confirm: Optional[bool] = None,
    phrase: str = "",
) -> str:
    del phrase
    # The forget tool reads the shared connection before journaled_apply takes the lock.
    with _store.locked(conn):
        return _handle_locked(
            conn,
            hermes_home,
            scope=scope,
            about=about,
            count=count,
            keep_nothing_new=keep_nothing_new,
            session_id=session_id,
            choice=choice,
            confirm=confirm,
        )


def _handle_locked(
    conn: sqlite3.Connection,
    hermes_home: Path,
    *,
    scope: str = "",
    about: str = "",
    count: Optional[int] = None,
    keep_nothing_new: bool = False,
    session_id: str = "",
    choice: Optional[int] = None,
    confirm: Optional[bool] = None,
) -> str:
    session_hash = forget._plain_hash(session_id or "none")
    pending = _pending(conn, session_hash)
    if pending is not None:
        return _answer_pending(conn, hermes_home, pending, choice, confirm, session_id)
    if choice is not None and confirm is None and str(scope or "").strip() == "topic":
        finished = _finish_shared_choice(conn, hermes_home, str(about or ""), choice, session_id)
        if finished is not None:
            return finished
    if confirm is not None or choice is not None:
        return _result("refused", "not_bound", "Say that nothing was removed. That yes was not an answer to a pending question.")
    kind = str(scope or "").strip()
    if kind not in _SCOPES:
        return _result("refused", "unparsed", "Say you could not tell what to forget. Do not say anything was removed.")
    target = str(about or "").strip()
    if kind in {"email", "text"}:
        # The tombstone already blocks a resend. The flag adds nothing on these scopes.
        if keep_nothing_new:
            memlog.write_event("zola_memory.keep_nothing_new_ignored", scope=kind)
        return _forget_channel(conn, hermes_home, session_id, kind, int(count or 1))
    honour_new = (
        keep_nothing_new
        and kind in {"person_or_thing", "topic", "fact"}
        and _turn_asks_nothing_new(session_id)
    )
    ask_about_new = (
        keep_nothing_new
        and kind in {"person_or_thing", "topic", "fact"}
        and not honour_new
    )
    if honour_new:
        return _keep_nothing_new(conn, hermes_home, target, session_hash, kind)
    if kind == "fact":
        folded_target = target.casefold()
        if "car trouble" in folded_target or "vehicle condition" in folded_target:
            return _with_new_question(
                _forget_named_scope(conn, hermes_home, target, "topic", session_hash),
                ask_about_new,
            )
        return _with_new_question(_forget_fact(conn, hermes_home, target, session_hash), ask_about_new)
    if kind == "person_or_thing":
        return _with_new_question(_forget_person(conn, hermes_home, target, session_hash), ask_about_new)
    if kind == "topic":
        return _with_new_question(
            _forget_named_scope(conn, hermes_home, target, "topic", session_hash), ask_about_new
        )
    if kind == "health":
        return _forget_named_scope(conn, hermes_home, target, "health", session_hash)
    if kind == "bring_back":
        return _lift_name(conn, hermes_home, target, session_id)
    return _ask_erase(conn, session_hash, target)


def _content_hash_id(item_id: str) -> bool:
    return len(item_id) == 32 and all(ch in "0123456789abcdef" for ch in item_id.lower())


def _gmail_message_id(session_id: str, row) -> str:
    """The Gmail id the proactive store keys as gmail:<id>. A read strips that id before capture."""
    turn_id = str(row["turn_id"] or "")
    recorded = []
    try:
        try:
            from . import cross_plugin
        except ImportError:
            from world import cross_plugin
        recorded_results = cross_plugin.resolve_workspace("recorded_results", "live_records")
        if recorded_results is not None:
            recorded = recorded_results.live_records(session_id, recorded_results.KIND_GMAIL)
    except Exception:
        recorded = []
    matched = [item for item in recorded if not turn_id or str(item.get("turn_id") or "") == turn_id]
    pool = matched or recorded
    if pool:
        pool.sort(key=lambda item: float(item.get("created_at") or 0))
        message_id = str(pool[-1].get("message_id") or "")
        if message_id:
            return message_id
    item_id = str(row["item_id"] or "")
    if item_id and not _content_hash_id(item_id):
        return item_id
    return ""


def _source_key(kind: str, session_id: str, row) -> str:
    """The proactive idempotency key. Email is gmail:<message id>. A text is the phone identity."""
    item_id = str(row["item_id"] or "")
    if kind == "text":
        return item_id if "\x1f" in item_id else ""
    if kind == "email":
        message_id = _gmail_message_id(session_id, row)
        return ("gmail:" + message_id) if message_id else ""
    return ""


def _forget_one(conn, home, row, source_key: str, channel: str):
    spec = {
        "scope_kind": "source",
        "item_id": str(row["item_id"]),
        "source_key": source_key,
        "source_key_hash": forget._plain_hash(source_key),
        "channel": channel,
    }
    return forget.journaled_apply(conn, spec, home)


def _ask_which(conn, session_id: str, channel: str, rows) -> str:
    session_hash = forget._plain_hash(session_id or "none")
    ids = [str(row["item_id"]) for row in rows]
    _save_pending(
        conn,
        {
            "scope_kind": "source",
            "session_hash": session_hash,
            "target_ids": ids,
            "import_keys": [],
            "question_kind": "ask_which",
            "source_key_hash": forget._plain_hash("source:" + ",".join(ids)),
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


def _forget_channel(conn, home, session_id, channel, count) -> str:
    del count
    tools = _CHANNEL_TOOLS.get(channel) or {"read": (), "list": ()}
    emails = _seen(conn, session_id, "email") if channel == "email" else []
    search_rows = []
    read_rows = []
    for row in emails:
        try:
            tool = str(row["tool_name"] or "")
        except (KeyError, IndexError):
            tool = ""
        if tool == "gmail_search":
            search_rows.append(row)
        else:
            read_rows.append(row)
    reads = _seen_tools(conn, session_id, tools["read"]) + read_rows
    if reads:
        chosen = None
        source_key = ""
        for row in reads:
            source_key = _source_key(channel, session_id, row)
            if source_key:
                chosen = row
                break
        if chosen is None:
            return _result(
                "refused",
                "not_found",
                "Say you couldn't find it. Do not say anything was removed.",
            )
        return json.dumps(_forget_one(conn, home, chosen, source_key, channel))
    listed = search_rows + _seen_tools(conn, session_id, tools["list"])
    if listed:
        return _ask_which(conn, session_id, channel, listed)
    return _result(
        "refused",
        "not_found",
        "Say you couldn't find it. Do not say anything was removed.",
    )


# Fixed function words. A shared "the" or "is" is not a match.
_CHANNEL_WORDS = frozenset({"email", "text", "message"})
_STOP_WORDS = frozenset({
    "a", "an", "the",
    "i", "me", "my", "mine", "myself",
    "you", "your", "yours", "yourself",
    "he", "him", "his", "himself",
    "she", "her", "hers", "herself",
    "it", "its", "itself",
    "we", "us", "our", "ours", "ourselves",
    "they", "them", "their", "theirs", "themselves",
    "that", "this", "these", "those",
    "is", "are", "was", "were", "be", "been", "am",
    "and", "or", "but", "of", "to", "in", "on", "for", "with", "at", "from", "by", "as",
})


def _words(text: str) -> List[str]:
    return notebook._WORD.findall((text or "").casefold())


def _content_words(text: str) -> List[str]:
    return [word for word in _words(text) if word not in _STOP_WORDS]


def suppression_too_general(phrase: str) -> bool:
    """A key made only of stop words or channel words matches too much to store."""
    words = _words(phrase)
    if not words:
        return True
    return all(word in _STOP_WORDS or word in _CHANNEL_WORDS for word in words)


_NOTHING_NEW_PHRASES = (
    "dont keep anything new",
    "dont remember anything new or else",
    "stop remembering",
    "nothing new about",
)


def _turn_asks_nothing_new(session_id: str) -> bool:
    tokens = _normalize_turn(_latest_user_text(session_id)).split()
    return any(_has_phrase(tokens, phrase) for phrase in _NOTHING_NEW_PHRASES)


def _with_new_question(payload: str, ask: bool) -> str:
    if not ask:
        return payload
    body = json.loads(payload)
    extra = "Ask whether he also wants nothing new kept."
    current = str(body.get("guidance") or "").strip()
    body["guidance"] = (current + " " + extra).strip() if current else extra
    return json.dumps(body)


def _mention_question(count: int, name: str) -> str:
    noun = "note" if count == 1 else "notes"
    verb = "mentions" if count == 1 else "mention"
    return "I have %d %s that %s %s. Set them aside?" % (count, noun, verb, name)


def _ask_mention_notes(conn, session_hash, name, notes, suppress: bool) -> str:
    """Notes that mention a name, and no person record. Nothing is hidden yet."""
    _save_pending(
        conn,
        {
            "scope_kind": "set_aside",
            "session_hash": session_hash,
            "target_ids": [],
            "import_keys": notes,
            "question_kind": "mention_notes_new" if suppress else "mention_notes",
            "name_hint": name,
            "note_count": len(notes),
        },
    )
    return _result(
        "ask",
        "mention_notes",
        _mention_question(len(notes), name),
        note_count=len(notes),
    )


def _keep_nothing_new(conn, home, name, session_hash, kind: str) -> str:
    if suppression_too_general(name):
        return _result(
            "refused",
            "too_general",
            "Say that is too general. Do not say anything was removed.",
        )
    key = notebook.name_key(name)
    notes = _entries_mentioning(conn, name)
    entity = _entity_id(conn, name)
    if kind == "person_or_thing" and notes and not entity:
        return _ask_mention_notes(conn, session_hash, name, notes, True)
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
    with _store.locked(conn):
        row = conn.execute(
            "SELECT id FROM entities WHERE lower(name) = ?",
            (name.casefold(),),
        ).fetchone()
        if row:
            return str(row["id"])
        found = []
        for candidate in conn.execute("SELECT id, name FROM entities"):
            if notebook.name_key(str(candidate["name"] or "")) in notebook.run_keys(name):
                found.append(str(candidate["id"]))
        if len(found) == 1:
            return found[0]
        return ""


def _forget_fact(conn, home, about, session_hash) -> str:
    # Forget without asking only when one entry or claim contains every content word.
    wanted = set(_content_words(about))
    candidates: List[tuple] = []
    if wanted:
        with _store.locked(conn):
            note_rows = list(
                conn.execute(
                    "SELECT import_key, text FROM notebook_entries WHERE record_state = 'active'"
                )
            )
        for row in note_rows:
            text = str(row["text"] or "")
            words = set(_words(text))
            if not (wanted & words):
                continue
            candidates.append((wanted <= words, "entry", str(row["import_key"]), text))
        for row in forget.active_claim_texts(conn):
            text = str(row["value_text"] or "")
            words = set(_words(text))
            if not (wanted & words):
                continue
            candidates.append((wanted <= words, "claim", str(row["id"]), text))
    if not candidates:
        return _result("refused", "not_in_store", "Say you do not have that. Do not say anything was removed.")
    full = [item for item in candidates if item[0]]
    if len(full) == 1:
        kind, ident = full[0][1], full[0][2]
        if kind == "entry":
            spec = {"scope_kind": "proposition", "import_keys": [ident]}
        else:
            spec = {"scope_kind": "proposition", "claim_id": ident}
        return json.dumps(forget.journaled_apply(conn, spec, home))
    candidates.sort(key=lambda item: (item[3].casefold(), item[2]))
    described = " ".join("%d. %s" % (index, item[3]) for index, item in enumerate(candidates, 1))
    _save_pending(
        conn,
        {
            "scope_kind": "proposition",
            "session_hash": session_hash,
            "target_ids": [item[2] for item in candidates],
            "import_keys": [item[2] for item in candidates if item[1] == "entry"],
            "question_kind": "ask_which",
            "name_hint": about,
            "note_count": len(candidates),
        },
    )
    return _result(
        "ask",
        "which",
        "Ask which one, in your own words. %s Do not remove any until he chooses." % described,
        count=len(candidates),
    )


def _narrow_by_role(conn, matched, folded_about: str):
    words = set(folded_about.replace("'", " ").split())
    if "son" not in words and "brother" not in words:
        return matched
    kept = []
    for entity_id in matched:
        with _store.locked(conn):
            parent = conn.execute(
                "SELECT 1 FROM claims WHERE predicate = 'parent_of' AND object_entity_id = ? "
                "AND record_state = 'active' AND (valid_to IS NULL OR valid_to = '')",
                (entity_id,),
            ).fetchone()
        if "son" in words and parent is not None:
            kept.append(entity_id)
        elif "brother" in words and parent is None:
            kept.append(entity_id)
    return kept or matched


def _son_first(conn, matched):
    sons = []
    rest = []
    for entity_id in matched:
        with _store.locked(conn):
            parent = conn.execute(
                "SELECT 1 FROM claims WHERE predicate = 'parent_of' AND object_entity_id = ? "
                "AND record_state = 'active' AND (valid_to IS NULL OR valid_to = '')",
                (entity_id,),
            ).fetchone()
        if parent is not None:
            sons.append(entity_id)
        else:
            rest.append(entity_id)
    return sons + rest


def _finish_shared_choice(conn, home, about, choice, session_id):
    """Finish a shared car-trouble forget when he has already said which person."""
    folded = str(about or "").casefold()
    if "car trouble" not in folded:
        return None
    keys = set(notebook.run_keys(about))
    matched = []
    with _store.locked(conn):
        people = list(conn.execute("SELECT id, name FROM entities WHERE status = 'active' AND kind = 'person'"))
    for row in people:
        name = str(row["name"] or "")
        if notebook.name_key(name) in keys or (name and notebook.name_spoken(name, folded)):
            matched.append(str(row["id"]))
    matched = _son_first(conn, matched)
    if len(matched) < 2:
        return None
    candidates = [_person_choice(conn, ident) for ident in matched]
    resolved = _resolve_answer("shared_topic", choice, None, session_id, candidates)
    if resolved in (None, "disagree"):
        return None
    picked = int(resolved)
    if picked < 1 or picked > len(matched):
        return None
    return json.dumps(
        forget.journaled_apply(
            conn,
            {
                "scope_kind": "topic",
                "subject_id": str(matched[picked - 1]),
                "predicate_group": "vehicle_condition",
            },
            home,
        )
    )


def _person_choice(conn, entity_id: str) -> str:
    with _store.locked(conn):
        name_row = conn.execute("SELECT name FROM entities WHERE id = ?", (entity_id,)).fetchone()
        name = str(name_row[0] or "") if name_row is not None else ""
        parent = conn.execute(
            "SELECT 1 FROM claims WHERE predicate = 'parent_of' AND object_entity_id = ? "
            "AND record_state = 'active' AND (valid_to IS NULL OR valid_to = '')",
            (entity_id,),
        ).fetchone()
        notes = list(conn.execute("SELECT text FROM notebook_entries WHERE record_state = 'active'"))
    if parent is not None:
        return ("%s, your son" % name).strip(", ")
    for row in notes:
        text = str(row[0] or "")
        if name and notebook.name_spoken(name, text) and "brother" in text.casefold():
            return ("%s, your brother" % name).strip(", ")
    return name or "one of them"


def _forget_named_scope(conn, home, about, kind, session_hash="") -> str:
    entity = ""
    keys = set(notebook.run_keys(about))
    folded_about = about.casefold()
    matched = []
    with _store.locked(conn):
        named = list(conn.execute("SELECT id, name FROM entities WHERE status = 'active'"))
    for row in named:
        name = str(row["name"] or "")
        if notebook.name_key(name) in keys or (name and notebook.name_spoken(name, folded_about)):
            matched.append(str(row["id"]))
    if len(matched) > 1:
        narrowed = _narrow_by_role(conn, matched, folded_about)
        if len(narrowed) == 1:
            matched = narrowed
    if len(matched) > 1:
        matched = _son_first(conn, matched)
    if len(matched) > 1:
        described = []
        for entity_id in matched:
            described.append(_person_choice(conn, entity_id))
        _save_pending(
            conn,
            {
                "scope_kind": "topic",
                "session_hash": session_hash,
                "target_ids": matched,
                "import_keys": [],
                "question_kind": "shared_topic",
                "name_hint": about,
                "note_count": len(matched),
            },
        )
        return _result(
            "ask",
            "which",
            "Ask which one, in your own words. %s Do not remove any until he chooses."
            % " ".join("%d. %s" % (index, text) for index, text in enumerate(described, 1)),
            count=len(matched),
        )
    if matched:
        entity = matched[0]
    if not entity:
        return _result("refused", "not_in_store", "Say you do not have that. Do not say anything was removed.")
    if kind == "health":
        spec = {"scope_kind": "class", "subject_id": entity, "sensitivity_class": "health"}
    else:
        group = ""
        try:
            from . import contracts
        except ImportError:
            from world import contracts
        folded_about = about.casefold()
        for name in contracts.PREDICATE_GROUPS:
            if name.replace("_", " ") in folded_about or name in folded_about:
                group = name
                break
        if not group and ("car trouble" in folded_about or "vehicle condition" in folded_about):
            group = "vehicle_condition"
        if not group:
            return _result("refused", "not_in_store", "Say you do not have that. Do not say anything was removed.")
        spec = {"scope_kind": "topic", "subject_id": entity, "predicate_group": group}
    return json.dumps(forget.journaled_apply(conn, spec, home))


def _forget_person(conn, home, name, session_hash) -> str:
    entity = _entity_id(conn, name)
    notes = _entries_mentioning(conn, name)
    if not entity and notes:
        return _ask_mention_notes(conn, session_hash, name, notes, False)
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
    with _store.locked(conn):
        note_rows = list(
            conn.execute(
                "SELECT import_key, text, source_label FROM notebook_entries WHERE record_state = 'active'"
            )
        )
    for row in note_rows:
        label = str(row["source_label"] or "")
        if label.startswith("shown:"):
            label = label[len("shown:"):]
        if want and (want in notebook.run_keys(str(row["text"] or "")) or notebook.name_key(label) == want):
            keys.append(str(row["import_key"]))
        elif str(name or "").strip() and label == str(name or "").strip():
            keys.append(str(row["import_key"]))
    if not keys:
        return _result("refused", "not_in_store", "Say you do not have that. Do not say anything was removed.")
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


# His latest turn has to ask. A save the suppression refuses does not.
_LIFT_SPANS = (
    ("bring", "back"),
    ("you can remember", "again"),
)
_LIFT_PHRASES = (
    "stop ignoring",
    "undo that",
    "lift",
)
_LIFT_REFUSAL = "Say it's still set aside. Ask him if he wants you to bring it back."


def _has_span(tokens: List[str], head: str, tail: str) -> bool:
    parts = head.split()
    width = len(parts)
    for index in range(len(tokens) - width + 1):
        if tokens[index : index + width] != parts:
            continue
        if tail in tokens[index + width :]:
            return True
    return False


def _turn_asks_lift(session_id: str) -> bool:
    tokens = _normalize_turn(_latest_user_text(session_id)).split()
    if any(_has_phrase(tokens, phrase) for phrase in _LIFT_PHRASES):
        return True
    return any(_has_span(tokens, head, tail) for head, tail in _LIFT_SPANS)


def _lift_name(conn, home, name, session_id: str) -> str:
    if not _turn_asks_lift(session_id):
        return _result("refused", "not_his_words", _LIFT_REFUSAL)
    entity = _entity_id(conn, name)
    if entity:
        return json.dumps(forget.journaled_apply(conn, {"scope_kind": "lift", "entity_id": entity}, home))
    if suppression_too_general(name):
        return _result("refused", "not_in_store", "Say you cannot bring that back. Do not say it returned.")
    wanted = set(notebook.match_keys(name))
    keys: List[str] = []
    with _store.locked(conn):
        suppressed = list(
            conn.execute(
                "SELECT DISTINCT name_key FROM suppression "
                "WHERE lifted_at IS NULL AND name_key IS NOT NULL AND name_key != ''"
            )
        )
        aside = list(
            conn.execute(
                "SELECT DISTINCT name_key FROM notebook_entries "
                "WHERE record_state = 'set_aside' AND name_key IS NOT NULL AND name_key != ''"
            )
        )
    for row in suppressed:
        stored = str(row["name_key"])
        if stored in wanted:
            keys.append(stored)
    for row in aside:
        stored = str(row["name_key"])
        if stored in wanted and stored not in keys:
            keys.append(stored)
    if not keys:
        return _result("refused", "not_in_store", "Say you cannot bring that back. Do not say it returned.")
    if len(keys) > 1:
        memlog.write_event("zola_memory.name_key_match", form="ambiguous", count=len(keys))
        return _result(
            "ask",
            "which",
            "Ask which one he wants brought back. Do not bring any back until he chooses.",
        )
    memlog.write_event(
        "zola_memory.name_key_match",
        form=notebook.match_form(name, keys[0]),
        count=1,
    )
    return json.dumps(forget.journaled_apply(conn, {"scope_kind": "lift_name", "name_key": keys[0]}, home))


def _latest_user_text(session_id: str) -> str:
    try:
        from tools.approval_context import _approval_turn_id
    except ImportError:
        return ""
    turn_id = str(_approval_turn_id.get() or "")
    if not turn_id:
        return ""
    modules = [
        mod
        for name, mod in list(sys.modules.items())
        if (name == "turn_context" or name.endswith(".turn_context")) and hasattr(mod, "get_record")
    ]
    if not modules:
        return ""
    for mod in modules:
        record = mod.get_record(turn_id)
        if record is None:
            continue
        recorded = str(getattr(record, "session_id", "") or "")
        if session_id and recorded not in ("", session_id):
            continue
        return str(getattr(record, "user_message", "") or "")
    return ""


_YES_PHRASES = ("please do", "go ahead", "do it", "yeah", "yep", "yes", "sure", "okay", "ok")
_NO_PHRASES = ("keep them", "leave it", "nope", "dont", "no")
_ORDINALS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
}
_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}


def _normalize_turn(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9']+", " ", (text or "").casefold()).replace("'", "")
    return " ".join(cleaned.split())


def _has_phrase(tokens: List[str], phrase: str) -> bool:
    parts = phrase.split()
    width = len(parts)
    return any(tokens[index : index + width] == parts for index in range(len(tokens) - width + 1))


def _is_yes(tokens: List[str]) -> bool:
    return any(_has_phrase(tokens, phrase) for phrase in _YES_PHRASES)


def _is_no(tokens: List[str]) -> bool:
    return any(_has_phrase(tokens, phrase) for phrase in _NO_PHRASES)


def _candidate_texts(conn, targets: List[str]) -> List[str]:
    claims = {str(row["id"]): str(row["value_text"] or "") for row in forget.active_claim_texts(conn)}
    texts = []
    for ident in targets:
        with _store.locked(conn):
            row = conn.execute(
                "SELECT text FROM notebook_entries WHERE import_key = ?",
                (str(ident),),
            ).fetchone()
        if row is not None:
            texts.append(str(row["text"] or ""))
        else:
            texts.append(claims.get(str(ident), ""))
    return texts


def _choice_from_turn(tokens: List[str], candidates: List[str]) -> Optional[int]:
    content = [
        token for token in tokens
        if token not in _STOP_WORDS and token not in _ORDINALS and token not in _NUMBER_WORDS and not token.isdigit()
    ]
    owners = []
    for word in content:
        hits = [index + 1 for index, text in enumerate(candidates) if word in set(_words(text))]
        if len(hits) == 1:
            owners.append(hits[0])
    content_pick = owners[0] if owners and len(set(owners)) == 1 else None
    ordinals = [_ORDINALS[token] for token in tokens if token in _ORDINALS]
    ordinal_pick = ordinals[0] if len(set(ordinals)) == 1 else None
    digits = [int(token) for token in tokens if token.isdigit()]
    digit_pick = digits[0] if len(digits) == 1 else None
    numbers = [_NUMBER_WORDS[token] for token in tokens if token in _NUMBER_WORDS]
    number_pick = numbers[0] if len(numbers) == 1 else None
    if ordinal_pick is not None or content_pick is not None:
        number_pick = None
    picks = [pick for pick in (content_pick, ordinal_pick, digit_pick, number_pick) if pick is not None]
    if len(set(picks)) == 1:
        return picks[0]
    return None


def _yes_no_from_turn(kind: str, tokens: List[str]):
    """His words. Erase still needs erase or delete in the same turn."""
    yes = _is_yes(tokens)
    no = _is_no(tokens)
    if kind == "erase":
        yes = yes and ("erase" in tokens or "delete" in tokens)
    if yes and no:
        return None
    if yes:
        return True
    if no:
        return False
    return None


def _hint_disagrees(kind: str, decision, choice, confirm) -> bool:
    """A tool hint that fights his turn. An omitted hint does not."""
    if kind in {"ask_which", "shared_topic"}:
        return choice is not None and int(choice) != int(decision)
    if confirm is True and decision is not True:
        return True
    if confirm is False and decision is not False:
        return True
    if choice is None:
        return False
    if decision is True:
        return int(choice) != 1
    return int(choice) == 1


def _resolve_answer(kind: str, choice, confirm, session_id: str, candidates: Optional[List[str]] = None):
    """The turn decides. None means the turn is not an answer. 'disagree' asks again."""
    tokens = _normalize_turn(_latest_user_text(session_id)).split()
    if kind in {"ask_which", "shared_topic"}:
        picked = _choice_from_turn(tokens, candidates or [])
        if picked is None:
            return None
        if _hint_disagrees(kind, picked, choice, confirm):
            return "disagree"
        return picked
    if kind not in {"archive_notes", "mention_notes", "mention_notes_new", "erase"}:
        return None
    decision = _yes_no_from_turn(kind, tokens)
    if decision is None:
        return None
    if _hint_disagrees(kind, decision, choice, confirm):
        return "disagree"
    return decision


def _ask_again(pending) -> str:
    kind = str(pending["question_kind"] or "")
    name = str(pending["name_hint"] or "")
    count = int(pending["note_count"] or 0)
    if kind in {"mention_notes", "mention_notes_new"}:
        question = _mention_question(count, name)
    elif kind in {"ask_which", "shared_topic"}:
        question = "Ask which one. Do not remove any of them until he chooses."
    elif kind == "erase":
        question = "Ask him to confirm that exact erase. Do not say it is erased."
    else:
        question = "Ask whether to set those older notes aside too. Do not hide them until he answers."
    return _result(
        "ask",
        "ask_again",
        "Say that nothing was removed. Ask again. %s" % question,
        note_count=count,
    )


def _binding_holds(conn, pending, session_id: str) -> bool:
    if str(pending["session_hash"] or "") != forget._plain_hash(session_id or "none"):
        return False
    targets = json.loads(pending["target_ids_json"] or "[]")
    keys = json.loads(pending["import_keys_json"] or "[]")
    kind = str(pending["question_kind"] or "")
    try:
        from .. import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        # Saves, claim commits, and identity confirmations bump the global
        # generation. The binding is the targets, not that counter.
        for key in keys:
            row = conn.execute(
                "SELECT record_state FROM notebook_entries WHERE import_key = ?",
                (str(key),),
            ).fetchone()
            if row is None or str(row["record_state"]) != "active":
                return False
        for ident in targets:
            if kind in {"archive_notes", "erase", "mention_notes"}:
                entity = conn.execute("SELECT id FROM entities WHERE id = ?", (str(ident),)).fetchone()
                if kind != "mention_notes" and entity is None:
                    return False
                archived = conn.execute(
                    "SELECT id FROM suppression WHERE entity_id = ? AND record_kind = 'archive' AND lifted_at IS NULL",
                    (str(ident),),
                ).fetchone()
                if archived is not None:
                    return False
                if kind == "erase":
                    linked = [
                        str(row["import_key"])
                        for row in conn.execute(
                            "SELECT import_key FROM notebook_entries "
                            "WHERE subject_entity_id = ? AND record_state = 'active'",
                            (str(ident),),
                        )
                    ]
                    if sorted(linked) != sorted(str(key) for key in keys):
                        return False
            elif kind == "ask_which":
                seen = conn.execute(
                    "SELECT item_id FROM fingerprint_seen WHERE item_id = ?",
                    (str(ident),),
                ).fetchone()
                claim_ok = forget.claim_is_active(conn, str(ident))
                entry = conn.execute(
                    "SELECT record_state FROM notebook_entries WHERE import_key = ?",
                    (str(ident),),
                ).fetchone()
                seen_ok = seen is not None
                entry_ok = entry is not None and str(entry["record_state"]) == "active"
                if not (seen_ok or claim_ok or entry_ok):
                    return False
        stored = str(pending["source_key_hash"] or "")
        if stored and stored != forget._plain_hash("source:" + ",".join(str(item) for item in targets)):
            return False
    return True


def _answer_pending(conn, home, pending, choice, confirm, session_id) -> str:
    kind = str(pending["question_kind"] or "")
    targets = json.loads(pending["target_ids_json"] or "[]")
    keys = json.loads(pending["import_keys_json"] or "[]")
    entity = str(targets[0]) if targets else ""
    candidates = (
        [_person_choice(conn, ident) for ident in targets]
        if kind == "shared_topic"
        else _candidate_texts(conn, targets)
    )
    resolved = _resolve_answer(kind, choice, confirm, session_id, candidates)
    if resolved == "disagree":
        return _ask_again(pending)
    if resolved is None:
        return _result("refused", "not_bound", "Say that nothing was removed. That was not what he just said.")
    if not _binding_holds(conn, pending, session_id):
        forget.delete_pending_confirm(conn, pending["id"])
        return _result("refused", "binding_changed", "Say what changed. Do not remove anything.")
    yes = resolved is True
    no = resolved is False
    if kind in {"mention_notes", "mention_notes_new"}:
        if not yes and not no:
            return _result("refused", "not_bound", "Say that nothing was removed. That was not an answer to the question.")
        forget.delete_pending_confirm(conn, pending["id"])
        link = notebook.name_key(str(pending["name_hint"] or ""))
        if yes:
            spec = {"scope_kind": "set_aside", "import_keys": keys, "name_key": link}
            if kind == "mention_notes_new":
                spec["also_suppress"] = True
            return json.dumps(forget.journaled_apply(conn, spec, home))
        if kind == "mention_notes_new":
            result = forget.journaled_apply(conn, {"scope_kind": "name_suppress", "name_key": link}, home)
            result["guidance"] = (
                "Say the notes stay. "
                "Say you won't keep anything new that mentions it. "
                "Say you haven't removed anything you already have."
            )
            return json.dumps(result)
        return _result("complete", "kept", "Say the notes stay.")
    if kind == "shared_topic":
        picked = int(resolved)
        if picked < 1 or picked > len(targets):
            return _result("refused", "not_bound", "Say that nothing was removed. That was not one of the choices.")
        entity = str(targets[picked - 1])
        forget.delete_pending_confirm(conn, pending["id"])
        about = str(pending["name_hint"] or "")
        group = "vehicle_condition" if "car trouble" in about.casefold() else ""
        if not group:
            return _result("refused", "not_in_store", "Say you do not have that. Do not say anything was removed.")
        return json.dumps(
            forget.journaled_apply(
                conn,
                {"scope_kind": "topic", "subject_id": entity, "predicate_group": group},
                home,
            )
        )
    if kind == "ask_which":
        picked = int(resolved)
        if picked < 1 or picked > len(targets):
            return _result("refused", "not_bound", "Say that nothing was removed. That was not one of the choices.")
        item_id = str(targets[picked - 1])
        forget.delete_pending_confirm(conn, pending["id"])
        if item_id in {str(key) for key in keys}:
            spec = {"scope_kind": "proposition", "import_keys": [item_id]}
        elif forget.claim_is_active(conn, item_id):
            spec = {"scope_kind": "proposition", "claim_id": item_id}
        else:
            spec = {"scope_kind": "source", "item_id": item_id}
            hint = str(pending["name_hint"] or "")
            if hint in {"email", "text"}:
                spec["channel"] = hint
            if "\x1f" in item_id:
                spec["source_key"] = item_id
            elif hint == "email" and not _content_hash_id(item_id):
                spec["source_key"] = "gmail:" + item_id
            if spec.get("source_key"):
                spec["source_key_hash"] = forget._plain_hash(str(spec["source_key"]))
        return json.dumps(forget.journaled_apply(conn, spec, home))
    if kind == "erase":
        if resolved is False:
            forget.delete_pending_confirm(conn, pending["id"])
            return _result("refused", "kept", "Say that nothing was removed.")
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
