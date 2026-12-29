"""One save path. The stage is still off, so a fitting line is kept as a note."""

from __future__ import annotations

import json

try:
    from .. import identity
    from . import bound
    from . import notebook
    from . import outside
    from . import stages
    from .. import store
except ImportError:
    import identity
    import store
    from world import bound, notebook, outside, stages

_WHICH = "Which %s do you mean?"


def _previous_for_party(ctx: dict) -> str:
    """The previous user line, plus her reply when that line names no one person."""
    user = str(ctx.get("previous_user_message") or "")
    assistant = str(ctx.get("previous_assistant_message") or "")
    if len(bound._people(user)) == 1:
        return user
    if assistant:
        return (user + "\n" + assistant).strip()
    return user


def after_save_about() -> str:
    try:
        from . import after_save
    except ImportError:
        from world import after_save
    return after_save.speaker_about()


def _turn_for_save(ctx: dict, session_id: str) -> str:
    turn_id = str(ctx.get("turn_id") or "")
    if turn_id:
        return turn_id
    try:
        from .. import registry
    except ImportError:
        import registry
    provider = registry.get(session_id) if session_id else None
    return str(getattr(provider, "_turn_id", "") or "")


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


_KEEP_WORDS = {
    "keep", "the", "a", "an", "line", "lines", "part", "what", "it", "says",
    "about", "that", "this", "me", "please", "just", "thing", "things",
    "i", "showed", "you", "from", "in", "of", "to", "and",
}


def _is_keep_request(message: str) -> bool:
    words = _norm(message).split()
    while words and words[0] in {"and", "also", "then"}:
        words = words[1:]
    return bool(words) and words[0] == "keep"


def _shown_hits(message: str, session_id: str) -> list:
    """Shown sentences his request points at."""
    wanted = [
        word for word in _norm(message).split()
        if word not in _KEEP_WORDS and len(word) > 2
    ]
    hits = []
    seen = set()
    for item in outside.turn_sources(session_id):
        for sentence in _split_sentences(str(item.get("text") or "")):
            folded = _norm(sentence)
            if not folded or folded in seen:
                continue
            if wanted and not all(word in folded for word in wanted):
                continue
            seen.add(folded)
            hits.append(sentence)
    return hits


def _pick_shown_line(message: str, session_id: str):
    """The one shown sentence his request points at. None when it is not one line."""
    hits = _shown_hits(message, session_id)
    if len(hits) == 1:
        return hits[0]
    return None


_OPEN_EMAIL = (
    "Open that email with gmail_search and gmail_read, find the matching sentence, "
    "and save it exactly. A pending list or a summary is not the email. "
    "If you cannot find one, say so. Do not say you kept it."
)
_CONTENT_WORDS = {
    "is", "are", "was", "were", "am", "be", "been",
    "has", "have", "had", "shows", "show", "needs", "need",
    "leaks", "leak", "starts", "start", "told", "call", "called", "off",
}


def _refers_back(message: str) -> bool:
    norm = _norm(message)
    if norm in {
        "yes", "yeah", "right", "that's right", "thats right", "correct",
        "yes that's right", "yes thats right", "yes that is right",
    }:
        return True
    return any(phrase in norm for phrase in ("what i said", "like i said", "i told you", "as i said"))


_STORED_CAP = 240


def _split_sentences(message: str) -> list[str]:
    parts: list[str] = []
    start = 0
    for index, char in enumerate(message):
        if char in ".!?" and (index + 1 == len(message) or message[index + 1].isspace()):
            piece = message[start : index + 1].strip()
            if piece:
                parts.append(piece)
            start = index + 1
    tail = message[start:].strip()
    if tail:
        parts.append(tail)
    return parts


# Longest first. Optional "that" is in the longer form. A following comma is skipped after the match.
_LEADING_KEEP = (
    "make a note that",
    "make a note",
    "keep in mind that",
    "keep in mind",
    "do not forget that",
    "don't forget that",
    "dont forget that",
    "do not forget",
    "don't forget",
    "dont forget",
    "remember that",
    "note that",
    "save this",
    "remember",
    "note",
)
_REMEMBER_NOT_KEEP = frozenset({"when", "to", "if", "me"})


def kept_words(text: str) -> str:
    """His stored sentence, without a leading request to keep it. The rest stays word for word."""
    stripped = str(text or "").strip()
    if not stripped:
        return stripped
    folded = stripped.casefold()
    for phrase in _LEADING_KEEP:
        if not folded.startswith(phrase):
            continue
        rest = stripped[len(phrase) :]
        if rest and rest[0] not in " \t,.:;":
            continue
        rest = rest.lstrip()
        if rest[:1] in {",", ":"}:
            rest = rest[1:].lstrip()
        words = rest.split()
        if len(words) >= 2 and words[0].casefold().rstrip("?.,!") == "to":
            # A reminder to do something is not a fact to keep without the request.
            return stripped
        if phrase == "remember":
            first = rest.split(None, 1)[0].casefold().rstrip("?.,!") if rest else ""
            if not rest or first in _REMEMBER_NOT_KEEP:
                return stripped
        if phrase == "note":
            after = stripped[len(phrase) :].lstrip()
            if not after.startswith(","):
                continue
        if not rest:
            return stripped
        if rest[0].isalpha():
            return rest[0].upper() + rest[1:]
        return rest
    return stripped


def _same_kept_line(left: str, right: str) -> bool:
    """True when two lines are the same kept sentence, with or without a leading request."""
    a = " ".join(str(left or "").split())
    b = " ".join(str(right or "").split())
    if not a or not b:
        return False
    if a.casefold() == b.casefold():
        return True
    return kept_words(a).casefold() == kept_words(b).casefold()


def _covering_sentences(message: str, said: str) -> str | None:
    """The sentences of his message that contain said. Empty when they exceed the cap."""
    needle = _norm(said)
    sentences = _split_sentences(message)
    if not needle or not sentences:
        return None
    best = None
    for start in range(len(sentences)):
        chosen: list[str] = []
        for end in range(start, len(sentences)):
            chosen.append(sentences[end])
            acc = " ".join(chosen)
            if needle in _norm(acc):
                if best is None or len(acc) < len(best):
                    best = acc
                break
    if best is None:
        return None
    if len(best) > _STORED_CAP:
        return ""
    return best


def _his_clause(payload: dict, ctx: dict) -> str:
    """Her `said` field, and only when those words are his this turn or the one he pointed at."""
    said = str(payload.get("said") or payload.get("text") or payload.get("value_text") or "").strip()
    if not said:
        return ""
    if _found(said, str(ctx.get("user_message") or "")):
        return said
    if _refers_back(str(ctx.get("user_message") or "")) and _found(
        said, str(ctx.get("previous_user_message") or "")
    ):
        return said
    return ""


def _exact_shown_sentence(offered: str, session_id: str) -> str | None:
    """The shown sentence equal to offered. A rewording is not that sentence."""
    needle = _norm(offered)
    if not needle:
        return None
    for item in outside.turn_sources(session_id):
        for sentence in _split_sentences(str(item.get("text") or "")):
            if _norm(sentence) == needle:
                return sentence
    return None


def _matching_item(session_id: str, text: str):
    for item in outside.turn_sources(session_id):
        if _in_shown(text, [item.get("text") or ""]):
            return item
    return None


def _held_sender(item) -> str:
    if not item:
        return ""
    sender = str(item.get("sender") or "").strip()
    if sender:
        return sender
    label = str(item.get("label") or "").strip()
    if label.startswith("shown:"):
        label = label[len("shown:"):]
    if label and label not in {"text", "sms", "email"}:
        return label
    return ""


def _entity_name(conn, entity_id: str) -> str:
    if conn is None or not entity_id:
        return ""
    row = conn.execute("SELECT name FROM entities WHERE id = ?", (entity_id,)).fetchone()
    if row is None:
        return ""
    return str(row["name"] or "")


def _party_for_held(conn, item, label: str) -> str:
    """The person for this held sender. A raw number creates nobody."""
    if conn is None:
        return ""
    sender = _held_sender(item) or str(label or "").strip()
    if sender.startswith("shown:"):
        sender = sender[len("shown:"):]
    if not sender:
        return ""
    if _looks_like_sender_number(sender):
        try:
            from . import claim_writer
            from . import fingerprints
        except ImportError:
            from world import claim_writer, fingerprints
        digest = fingerprints._phone_hash(sender)
        party = claim_writer._party_for_hash(conn, digest, "text")
        return str(party or "")
    found = identity.resolve_spoken(conn, sender)
    if found.get("status") == "one" and found.get("kind") == "person":
        return str(found["id"])
    try:
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    contact_index = cross_plugin.resolve_workspace("contact_index")
    if contact_index is None:
        return ""
    matches = ()
    try:
        matches = contact_index.match_people_by_name(sender)
    except Exception:
        matches = ()
    if len(matches) != 1:
        return ""
    name = str(getattr(matches[0], "display_name", "") or sender).strip()
    found = identity.resolve_spoken(conn, name)
    if found.get("status") == "one":
        return str(found["id"])
    return str(identity.propose_entity(conn, name, "person"))


def _looks_like_sender_number(value: str) -> bool:
    text = str(value or "").strip()
    digits = "".join(ch for ch in text if ch.isdigit())
    return len(digits) >= 7 and all(ch.isdigit() or ch in "+-() ." for ch in text)


def _resolve_claim(conn, who: str, predicate: str, what: str, new_value: bool = False) -> dict:
    """One active claim for this person, relationship and thing. Ids are not an input."""
    if conn is None:
        return {"status": "none"}
    try:
        with store.locked(conn):
            rows = conn.execute(
                "SELECT c.id, sub.name, c.predicate, COALESCE(c.value_text, ''), "
                "COALESCE(obj.name, '') "
                "FROM claims c JOIN entities sub ON sub.id = c.subject_id "
                "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
                "WHERE c.record_state = 'active'"
            ).fetchall()
    except Exception:
        return {"status": "none"}
    who_key = " ".join(str(who or "").split()).casefold()
    what_key = " ".join(str(what or "").split()).casefold()
    pred = str(predicate or "")
    by_who = []
    matched = []
    for row in rows:
        names = {str(row[1] or "").casefold(), str(row[4] or "").casefold()}
        if who_key and who_key not in names:
            continue
        if pred and str(row[2] or "") != pred:
            continue
        by_who.append(str(row[0]))
        hay = " ".join((str(row[3] or ""), str(row[1] or ""), str(row[4] or ""))).casefold()
        if what_key and what_key not in hay:
            continue
        matched.append(str(row[0]))
    # A correction names the new thing, so the old row will not contain it.
    # An end must name the thing. No match is not the other fact about this person.
    chosen = by_who if new_value else matched
    if len(chosen) == 1:
        return {"status": "one", "id": chosen[0]}
    if len(chosen) > 1:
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
        new_value=op == "correct",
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
        return _revise(ctx, target, payload, "correct")
    if op == "retract":
        return writes.write_retract(target, spec, ctx=ctx)
    if op == "link":
        return writes.write_link(target, spec, ctx=ctx)
    if op == "resolve":
        return writes.write_resolve(target, "", payload.get("reason_text") or "", payload.get("by_whom") or "", ctx=ctx)
    if op == "end":
        return _revise(ctx, target, payload, "end")
    if op == "dispute":
        return writes.write_dispute(target, spec, ctx=ctx)
    return json.dumps({"ok": False, "status": "not_saved", "reason": "unknown_op"})


def _old_rule_on(text: str, ctx: dict) -> str | None:
    """The old save rule still runs. A missing guard is not hidden by a later check."""
    try:
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    guard = cross_plugin.resolve_memory_guard()
    if guard is None:
        try:
            from .. import log as memlog
        except ImportError:
            import log as memlog
        memlog.write_event("zola_memory.save_rule_unavailable", reason="resolver")
        return _refuse("save_rule_unavailable", "Say you did not keep it.")
    # The phrase check stays on the built-in memory tool. This gate decides a zola_save.
    return None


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
    matched_outside = False
    if said:
        source = str(ctx.get("user_message") or "")
        if not _found(said, source):
            source = str(ctx.get("previous_user_message") or "")
        covered = _covering_sentences(source, said)
        if covered == "":
            return {"stored": "", "his": True, "item": None, "too_long": True}
        if covered:
            said = covered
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
        if stored.get("label") == "speaker" or (
            coverage == "none" and stored.get("reason") == "coverage_unknown"
        ):
            return {"stored": kept_words(said), "his": True, "item": None}
        # The only block is that the outside check could not run. Keep his sentence,
        # marked unchecked. A match with outside or forgotten text is never his.
        if stored.get("reason") == "coverage_unknown" and _found(said, str(ctx.get("user_message") or "")):
            try:
                from . import fingerprints
            except ImportError:
                from world import fingerprints
            kind = ""
            try:
                kind = fingerprints.quote_kind(
                    ctx.get("conn"),
                    session_id,
                    said,
                    now,
                    str(ctx.get("lineage_key") or ""),
                )
            except Exception:
                kind = ""
            if kind not in ("present", "forgotten"):
                return {"stored": kept_words(said), "his": True, "item": None, "unchecked": True}
            matched_outside = True
    if item is not None:
        body = str(item.get("text") or "")
        covered = _covering_sentences(body, offered)
        if covered == "":
            return {"stored": "", "his": False, "item": item, "too_long": True}
        if str(item.get("direction") or "") == "out":
            return {"stored": covered or offered, "his": True, "item": item}
        return {"stored": covered or offered, "his": False, "item": item}
    if matched_outside:
        return {"stored": "", "his": True, "item": None, "check_failed": True}
    return None


def _stored_vehicles(conn) -> list:
    if conn is None:
        return []
    found = []
    try:
        with store.locked(conn):
            rows = conn.execute(
                "SELECT id, name FROM entities WHERE status = 'active' AND kind = 'vehicle'"
            ).fetchall()
    except Exception:
        return []
    for row in rows:
        owner = ""
        try:
            with store.locked(conn):
                claim = conn.execute(
                    "SELECT subject_id FROM claims WHERE object_entity_id = ? "
                    "AND predicate IN ('owns', 'uses') AND record_state = 'active' LIMIT 1",
                    (row["id"],),
                ).fetchone()
                named = None
                if claim is not None:
                    owner = str(claim["subject_id"] or "")
                    named = conn.execute(
                        "SELECT name FROM entities WHERE id = ?", (owner,)
                    ).fetchone()
            if claim is not None:
                if named is not None and owner != "principal":
                    owner = str(named["name"] or owner)
                elif owner == "principal":
                    owner = bound.SELF
        except Exception:
            owner = ""
        found.append({"phrase": str(row["name"] or ""), "owner": owner})
    return found


def _remember_ask(conn, session_id: str, ask: str) -> None:
    if conn is None or not ask:
        return
    try:
        from .. import store
    except ImportError:
        import store
    with store.locked(conn):
        current = store.meta_get(conn, "pending_ask") or ""
        if current:
            return
        store.meta_set(conn, "pending_ask", ask)
        if session_id:
            store.meta_set(conn, "pending_ask_session", session_id)
        conn.commit()


def take_ask(conn) -> str:
    """The one question waiting for her next reply. Asking clears it."""
    if conn is None:
        return ""
    try:
        from .. import store
    except ImportError:
        import store
    with store.locked(conn):
        ask = store.meta_get(conn, "pending_ask") or ""
        if ask:
            store.meta_set(conn, "pending_ask", "")
            conn.commit()
        return ask


def _parent_claim_exists(conn, subject: str, obj: str) -> bool:
    """A parent claim already joins these two people, in either direction."""
    if conn is None:
        return False
    with store.locked(conn):
        started = not conn.in_transaction
        left = _entity(conn, subject, "person")
        right = _entity(conn, obj, "person")
        if left.get("status") != "one" or right.get("status") != "one":
            if started and conn.in_transaction:
                conn.commit()
            return False
        row = conn.execute(
            "SELECT 1 FROM claims WHERE predicate = 'parent_of' AND record_state = 'active' "
            "AND ((subject_id = ? AND object_entity_id = ?) OR (subject_id = ? AND object_entity_id = ?)) "
            "LIMIT 1",
            (str(left["id"]), str(right["id"]), str(right["id"]), str(left["id"])),
        ).fetchone()
        if started and conn.in_transaction:
            conn.commit()
    return row is not None


def _parent_the_way_he_said(payload: dict, text: str, ctx: dict):
    """A reversed parent proposal is kept in the direction his sentence confirms."""
    try:
        from . import meaning
    except ImportError:
        from world import meaning
    who = str(payload.get("who") or payload.get("subject") or "")
    what = str(payload.get("what") or "")
    previous = _previous_for_party(ctx)
    subject = bound.resolve_party(who, text, previous, what) if who else ""
    obj = bound.resolve_party(what, text, previous, who) if what else ""
    if not subject or not obj or subject == obj:
        return None
    if bound.is_role_phrase(subject) or bound.is_role_phrase(obj):
        return None
    if _parent_claim_exists(ctx.get("conn"), subject, obj):
        return None
    seen = bound.check_fact("parent_of", obj, subject, text, who=what, what=who)
    answer = meaning.agrees(text, seen, previous if bound._needs_previous(text) else "")
    if answer != "yes":
        return None
    return obj, subject


def _unnamed_car(conn, name: str) -> bool:
    """A person's car, when he already has one, is not a new vehicle."""
    folded = " ".join(str(name or "").casefold().split())
    owner = ""
    for suffix in ("'s car", "'s truck", " car", " truck"):
        if folded.endswith(suffix):
            owner = folded[: -len(suffix)].strip()
            break
    if not owner or owner in {"his", "her", "my", "the", "a", "an"}:
        return False
    with store.locked(conn):
        person = conn.execute(
            "SELECT id FROM entities WHERE status = 'active' AND kind = 'person' AND lower(name) = ?",
            (owner,),
        ).fetchone()
        if person is None:
            return False
        held = conn.execute(
            "SELECT 1 FROM claims WHERE subject_id = ? AND predicate IN ('owns', 'uses') "
            "AND record_state = 'active' LIMIT 1",
            (str(person[0]),),
        ).fetchone()
        return held is not None


def _entity(conn, name: str, kind: str) -> dict:
    """One person or thing. A miss creates it. Two of the name asks."""
    cleaned = " ".join(str(name or "").split())
    if not cleaned:
        return {"status": "none"}
    if cleaned.casefold() in {"i", "me", "mine", "my", "principal"} or bound._is_self(cleaned):
        return {"status": "one", "id": "principal"}
    if kind == "vehicle" and cleaned.casefold() in {name.casefold() for name in bound._SKIP_NAME}:
        return {"status": "none"}
    if kind == "vehicle" and _unnamed_car(conn, cleaned):
        return {"status": "none"}
    found = identity.resolve_spoken(conn, cleaned)
    if found["status"] == "one":
        return {"status": "one", "id": str(found["id"])}
    if found["status"] == "ask":
        return {"status": "ask", "name": cleaned}
    return {"status": "one", "id": identity.propose_entity(conn, cleaned, kind)}


def _claim_spec(conn, payload: dict, ctx: dict) -> dict | str:
    """The engine row for one claim. A string is a refusal or an ask reason."""
    predicate = str(payload.get("predicate") or "")
    who = str(payload.get("who") or payload.get("subject") or "")
    what = str(payload.get("what") or "")
    said = str(payload.get("said") or payload.get("text") or "")
    if predicate in {"parent_of", "partner_of"}:
        subject = _entity(conn, who, "person")
        obj = _entity(conn, what, "person")
        object_kind = "entity"
        object_id = obj.get("id")
    elif predicate in {"owns", "uses"}:
        subject = _entity(conn, who or "I", "person")
        obj = _entity(conn, what, "vehicle")
        object_kind = "entity"
        object_id = obj.get("id")
    elif predicate in {"running_state", "in_shop"}:
        subject = _entity(conn, what, "vehicle")
        obj = {"status": "one", "id": ""}
        object_kind = "text"
        object_id = None
    else:
        return "note"
    sides = (subject,) if object_kind == "text" else (subject, obj)
    for side in sides:
        if side.get("status") == "ask":
            return "which_one"
    for side in sides:
        if side.get("status") != "one" or (object_kind != "text" and not side.get("id")):
            return "note"
        if object_kind != "text" and not subject.get("id"):
            return "note"
    if object_kind != "text" and subject.get("id") and subject.get("id") == object_id:
        return "same_entity"
    if object_kind != "text":
        sub_name = _entity_name(conn, str(subject.get("id") or ""))
        obj_name = _entity_name(conn, str(object_id or ""))
        if sub_name and obj_name and sub_name.casefold() == obj_name.casefold():
            return "same_entity"
    return {
        "subject_id": subject["id"],
        "predicate": predicate,
        "object_entity_id": object_id,
        "object_kind": object_kind,
        "value_text": said[:240] or what or who,
        "claim_kind": "relationship" if object_kind == "entity" else "attribute",
        "sensitivity": "ordinary",
        "channel": "conversation",
        "source_party_id": "principal",
        "source_ref": "sess/%s/turn/%s/0" % (ctx.get("session_id") or "", ctx.get("turn_id") or ""),
        "lineage_root": "turn/%s" % (ctx.get("turn_id") or ""),
    }


def _end_earlier_fact(payload: dict, ctx: dict, decision: dict) -> str | None:
    """End every matching earlier fact for this person. Nothing is deleted."""
    conn = ctx.get("conn")
    if conn is None:
        return None
    who = str(payload.get("who") or payload.get("subject") or "")
    predicate = str(payload.get("predicate") or "")
    what = str(payload.get("what") or "")
    sale = bool(bound.is_sale(str(payload.get("said") or ""))) and predicate == "owns"
    end_named = bool(decision.get("end_named")) or sale
    found = _matching_active_claims(conn, who, predicate, what, same_object=end_named)
    for claim_id in found:
        ended = json.loads(_revise(ctx, claim_id, payload, "end"))
        if not ended.get("ok") and ended.get("state") not in {"complete", None}:
            if ended.get("state") == "ask":
                return json.dumps(ended)
        else:
            _hide_replaced_line(ctx, claim_id, payload)
    if end_named:
        return json.dumps(
            {
                "ok": True,
                "state": "complete",
                "stored_as": "claim",
                "label": "claim",
                "predicate": predicate,
            }
        )
    return None


def _matching_active_claims(conn, who: str, predicate: str, what: str, same_object: bool, value: str = "") -> list:
    who_key = " ".join(str(who or "").split()).casefold()
    what_key = " ".join(str(what or "").split()).casefold()
    value_key = " ".join(str(value or "").split()).casefold()
    pred = str(predicate or "")
    found = []
    try:
        with store.locked(conn):
            rows = conn.execute(
                "SELECT c.id, sub.name, COALESCE(obj.name, ''), COALESCE(c.value_text, '') "
                "FROM claims c JOIN entities sub ON sub.id = c.subject_id "
                "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
                "WHERE c.record_state = 'active' AND c.predicate = ? "
                "AND (c.valid_to IS NULL OR c.valid_to = '')",
                (pred,),
            ).fetchall()
    except Exception:
        return []
    for row in rows:
        subject = str(row[1] or "").casefold()
        obj = str(row[2] or "").casefold()
        held = " ".join(str(row[3] or "").split()).casefold()
        if who_key and who_key not in {subject, obj}:
            continue
        if same_object:
            if what_key and not _same_vehicle(what_key, obj) and not _same_vehicle(what_key, subject):
                continue
        elif what_key and (_same_vehicle(what_key, obj) or _same_vehicle(what_key, subject)):
            continue
        if pred in {"running_state", "in_shop"} and value_key and held and held != value_key:
            continue
        found.append(str(row[0]))
    return found


def _same_vehicle(left: str, right: str) -> bool:
    a = " ".join(str(left or "").split()).casefold()
    b = " ".join(str(right or "").split()).casefold()
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    head_a = bound._vehicle_head(a)
    head_b = bound._vehicle_head(b)
    return bool(head_a) and head_a == head_b


def _store_claim(payload: dict, ctx: dict) -> str:
    """A real claim, only when the test harness has this predicate on."""
    try:
        from . import claim_writer
    except ImportError:
        from world import claim_writer
    conn = ctx.get("conn")
    # Creating a name starts a write. Hold the lock until that write commits,
    # including when the claim asks or is refused, so another connection can write.
    with store.locked(conn):
        spec = _claim_spec(conn, payload, ctx)
        if spec == "which_one":
            if conn.in_transaction:
                conn.commit()
            return json.dumps(
                {"ok": False, "state": "ask", "reason": "which_one", "guidance": "Which one do you mean?"}
            )
        if spec == "same_entity":
            if conn.in_transaction:
                conn.commit()
            return json.dumps(
                {
                    "ok": False,
                    "state": "refused",
                    "reason": "same_entity",
                    "guidance": "Say you did not keep it.",
                }
            )
        if not isinstance(spec, dict):
            if conn.in_transaction:
                conn.commit()
            return json.dumps({"ok": False, "state": "refused", "reason": "not_written", "stored_as": ""})
        already = _matching_active_claims(
            conn,
            str(payload.get("who") or payload.get("subject") or ""),
            str(payload.get("predicate") or ""),
            str(payload.get("what") or ""),
            True,
            str(payload.get("said") or payload.get("text") or payload.get("value_text") or ""),
        )
        if already:
            if conn.in_transaction:
                conn.commit()
            return json.dumps(
                {
                    "ok": True,
                    "state": "complete",
                    "stored_as": "claim",
                    "label": "claim",
                    "predicate": spec["predicate"],
                    "claim_ids": already,
                }
            )
        if conn.in_transaction:
            conn.commit()
    try:
        from .. import forget
    except ImportError:
        import forget
    generation = forget.get_consolidation_generation(conn)
    said = str(payload.get("said") or payload.get("text") or "")
    message = str(ctx.get("user_message") or "")
    coverage = str(ctx.get("coverage") or "unknown")
    try:
        from .. import time_context
    except ImportError:
        import time_context
    now = ctx.get("now") or time_context.capture_now()
    if said and said not in message:
        message = said
        try:
            from . import fingerprints
            from . import cross_plugin
        except ImportError:
            from world import fingerprints, cross_plugin
        tainted = True
        workspace_taint = cross_plugin.resolve_workspace("taint", "is_tainted")
        if workspace_taint is not None:
            try:
                tainted = bool(workspace_taint.is_tainted(str(ctx.get("session_id") or "")))
            except Exception:
                tainted = True
        coverage = fingerprints.coverage(
            conn,
            str(ctx.get("session_id") or ""),
            tainted=tainted,
            now=now,
            lineage_key=str(ctx.get("lineage_key") or ""),
        )
    sources = list(ctx.get("sources") or [])
    if not sources:
        sources = claim_writer._sources_from_store(
            conn,
            str(ctx.get("session_id") or ""),
            str(ctx.get("turn_id") or ""),
            now,
            str(ctx.get("lineage_key") or ""),
        )
    result = claim_writer.propose(
        conn,
        session_id=str(ctx.get("session_id") or ""),
        turn_id=str(ctx.get("turn_id") or ""),
        user_message=message,
        claims=[spec],
        sources=sources,
        coverage=coverage,
        prepared_generation=generation,
        zola_context=bool(ctx.get("zola_context")),
        now=ctx.get("now"),
        lineage_key=str(ctx.get("lineage_key") or ""),
    )
    if not result.get("ok"):
        return json.dumps(
            {
                "ok": False,
                "state": "refused",
                "reason": result.get("reason") or "not_saved",
                "guidance": "Say you did not keep it.",
            }
        )
    return json.dumps(
        {
            "ok": True,
            "state": "complete",
            "stored_as": "claim",
            "label": "claim",
            "predicate": spec["predicate"],
            "claim_ids": result.get("claim_ids") or [],
        }
    )


def reattach_condition(ctx: dict, claim_id: str, vehicle_id: str) -> str:
    """Copy one condition onto the other vehicle. The original source stays."""
    try:
        from . import claim_engine
        from . import claim_writer
    except ImportError:
        from world import claim_engine, claim_writer
    try:
        from .. import forget
        from .. import time_context
    except ImportError:
        import forget
        import time_context
    conn = ctx.get("conn")
    if conn is None or not claim_id or not vehicle_id:
        return _refuse("no_match", "Say you did not find that.", state="none")
    with store.locked(conn):
        row = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    if row is None or str(row["predicate"] or "") not in {"running_state", "in_shop"}:
        return _refuse("no_match", "Say you did not find that.", state="none")
    if str(row["subject_id"] or "") == vehicle_id:
        return json.dumps({"ok": True, "state": "complete", "reason": "already", "stored_as": "claim"})
    spec = {
        "subject_id": vehicle_id,
        "predicate": row["predicate"],
        "claim_kind": row["claim_kind"] or "statement",
        "object_kind": row["object_kind"] or "text",
        "object_entity_id": row["object_entity_id"],
        "value_text": row["value_text"],
        "sensitivity": row["sensitivity"] or "ordinary",
        "source_party_id": row["source_party_id"],
        "channel": row["channel"],
        "source_ref": row["source_ref"],
        "lineage_root": row["lineage_root"],
        "observed_at": row["observed_at"],
    }
    result = claim_engine.write_batch(
        conn,
        "save_gate",
        [spec],
        prepared_generation=forget.get_consolidation_generation(conn),
    )
    if not result.get("ok"):
        return _refuse(str(result.get("reason") or "not_saved"), "Say you did not change it.")
    ended = dict(spec)
    ended["subject_id"] = row["subject_id"]
    ended["valid_to"] = time_context.marker_iso(time_context.capture_now())
    ended["valid_to_basis"] = "stated"
    closed = claim_writer.end_relationship(
        conn,
        "claim_writer",
        claim_id,
        (),
        ended,
        prepared_generation=forget.get_consolidation_generation(conn),
    )
    if not closed.get("ok"):
        return _refuse(str(closed.get("reason") or "not_saved"), "Say you did not change it.")
    return json.dumps(
        {
            "ok": True,
            "state": "complete",
            "stored_as": "claim",
            "claim_ids": result.get("claim_ids") or [],
        }
    )


def _claim_party_names(conn, claim_id: str) -> tuple:
    try:
        from . import claim_engine
    except ImportError:
        from world import claim_engine
    rows = claim_engine.load_claims_by_ids(conn, [claim_id])
    if not rows:
        return "", ""
    row = rows[0]
    person = ""
    subject_id = str(row.get("subject_id") or "")
    with store.locked(conn):
        if subject_id and subject_id != "principal":
            found = conn.execute(
                "SELECT name FROM entities WHERE id = ?", (subject_id,)
            ).fetchone()
            if found is not None:
                person = str(found["name"] or "")
        old = str(row.get("value_text") or "")
        object_id = str(row.get("object_entity_id") or "")
        if object_id:
            found = conn.execute(
                "SELECT name FROM entities WHERE id = ?", (object_id,)
            ).fetchone()
            if found is not None:
                old = str(found["name"] or "") or old
    return person, old


def _hide_replaced_line(ctx: dict, claim_id: str, payload: dict) -> None:
    """A correction hides the line it replaced. The old row stays as history."""
    conn = ctx.get("conn")
    if conn is None or not claim_id:
        return
    person, old = _claim_party_names(conn, claim_id)
    new = str(payload.get("what") or "")
    if not old:
        return
    old_key = old.casefold()
    new_key = new.casefold()
    person_key = person.casefold()
    hide_ids = []
    with store.locked(conn):
        notes = list(
            conn.execute(
                "SELECT id, text FROM notebook_entries WHERE record_state = 'active' AND in_file = 1"
            )
        )
    for note in notes:
        text = str(note["text"] or "")
        folded = text.casefold()
        if old_key not in folded and not _same_vehicle(old_key, folded):
            head = bound._vehicle_head(old)
            if not head or head not in folded:
                continue
        if new_key and new_key in folded:
            continue
        if person_key and person_key not in folded:
            words = bound.words(text)
            if not words or words[0] not in {"he", "she", "him", "her", "his"}:
                continue
        hide_ids.append(note["id"])
    if hide_ids:
        notebook.hide_from_file(conn, notebook.profile_home(), hide_ids)


def _revise(ctx: dict, target: str, payload: dict, kind: str) -> str:
    """Correct or end the one claim, using its row plus the words he just said."""
    try:
        from . import claim_writer
    except ImportError:
        from world import claim_writer
    conn = ctx.get("conn")
    with store.locked(conn):
        row = conn.execute("SELECT * FROM claims WHERE id = ?", (target,)).fetchone()
    if row is None:
        return _refuse("no_match", "Say you did not find that.", state="none")
    spec = {
        "subject_id": row["subject_id"],
        "predicate": row["predicate"],
        "claim_kind": row["claim_kind"] or "relationship",
        "object_kind": row["object_kind"],
        "object_entity_id": row["object_entity_id"],
        "value_text": (
            str(payload.get("value_text") or payload.get("said") or row["value_text"])
            if kind == "correct"
            else row["value_text"]
        ),
        "sensitivity": row["sensitivity"] or "ordinary",
        "source_party_id": row["source_party_id"] if kind == "end" else "principal",
        "channel": row["channel"] if kind == "end" else "conversation",
        "source_ref": (
            row["source_ref"]
            if kind == "end"
            else "sess/%s/turn/%s/rev" % (ctx.get("session_id") or "", ctx.get("turn_id") or "")
        ),
        "lineage_root": (
            row["lineage_root"]
            if kind == "end"
            else "turn/%s" % (ctx.get("turn_id") or "")
        ),
        "observed_at": row["observed_at"],
    }
    if kind == "end":
        try:
            from .. import time_context
        except ImportError:
            import time_context
        spec["valid_to"] = time_context.marker_iso(time_context.capture_now())
        spec["valid_to_basis"] = "stated"
    what = str(payload.get("what") or "")
    if kind == "correct" and what and row["object_kind"] == "entity":
        obj_kind = "vehicle" if row["predicate"] in {"owns", "uses", "leases"} else "person"
        with store.locked(conn):
            started = not conn.in_transaction
            found = _entity(conn, what, obj_kind)
            if found.get("status") == "ask":
                if started and conn.in_transaction:
                    conn.commit()
                return json.dumps(
                    {"ok": False, "state": "ask", "reason": "which_one", "guidance": "Which one do you mean?"}
                )
            if found.get("status") == "one":
                spec["object_entity_id"] = found["id"]
    if conn.in_transaction:
        with store.locked(conn):
            conn.commit()
    try:
        from .. import forget
    except ImportError:
        import forget
    generation = forget.get_consolidation_generation(conn)
    if kind == "end":
        result = claim_writer.end_relationship(
            conn, "claim_writer", target, (), spec, prepared_generation=generation
        )
    else:
        result = claim_writer.correct_claim(
            conn, "claim_writer", target, spec, prepared_generation=generation
        )
    if not result.get("ok"):
        return json.dumps(
            {
                "ok": False,
                "state": "refused",
                "reason": result.get("reason") or "not_saved",
                "guidance": "Say you did not change it.",
            }
        )
    return json.dumps(
        {"ok": True, "state": "complete", "status": "saved", "stored_as": "claim", "op": kind}
    )


_CHANGES = {"confirm", "correct", "retract", "link", "resolve", "end", "dispute"}
_KEEP_ASK = (
    "keep", "save", "remember", "note", "notes",
    "write down", "hold on to", "hang on to",
    "don't forget", "dont forget", "do not forget",
    "don't lose", "dont lose", "do not lose",
    "don't want to forget", "dont want to forget", "do not want to forget",
)
_DOWN_VERBS = {"write", "jot", "put", "get"}
_NOTES_VERBS = {"add", "put"}
_YES = {"yes", "yeah", "sure", "please do", "go ahead", "yes please"}


_DONT_KEEP = (
    "don't keep that",
    "dont keep that",
    "do not keep that",
    "don't save that",
    "dont save that",
    "do not save that",
    "don't write that down",
    "dont write that down",
    "do not write that down",
)
_BARE_FILLER = {
    "keep", "save", "remember", "write", "jot", "put", "get", "add",
    "down", "the", "a", "an", "line", "lines", "part", "parts", "bit",
    "what", "it", "says", "about", "that", "this", "me", "please", "just",
    "thing", "things", "i", "showed", "you", "from", "in", "of", "to",
    "and", "my", "notes", "note",
}


def _refuses_keep(message: str) -> bool:
    """Don't keep that, don't save that, and don't write that down never save."""
    return _norm(message) in _DONT_KEEP


def _names_a_part(message: str) -> bool:
    """A keep request that names a line or a part, rather than the sentence itself."""
    tokens = set(_norm(message).split())
    return bool(tokens.intersection({"line", "lines", "part", "parts", "bit", "thing"})) and "about" in tokens


def _bare_request(message: str) -> bool:
    """A request that names a line or a part, and no sentence of his own."""
    if _refuses_keep(message):
        return False
    words = _norm(message).split()
    if not words:
        return False
    tokens = set(words)
    asked = (
        _asks_to_keep(message)
        or ("down" in tokens and tokens.intersection(_DOWN_VERBS))
        or ("notes" in tokens and tokens.intersection(_NOTES_VERBS))
    )
    if not asked:
        return False
    leftover = [word for word in words if word not in _BARE_FILLER]
    if not leftover:
        return True
    pointer = bool(tokens.intersection({"line", "lines", "part", "parts", "bit", "thing"}))
    return pointer and "about" in tokens


def _held_sentences(session_id: str) -> list:
    found = []
    seen = set()
    for item in outside.turn_sources(session_id):
        for sentence in _split_sentences(str(item.get("text") or "")):
            folded = _norm(sentence)
            if not folded or folded in seen:
                continue
            seen.add(folded)
            found.append(sentence)
    return found


def _asks_to_keep(message: str) -> bool:
    """A plain word check. His own sentence does not need one of these."""
    words = _norm(message)
    if not words:
        return False
    for phrase in _KEEP_ASK:
        if " " in phrase and phrase in words:
            return True
    tokens = set(words.split())
    if tokens.intersection({"keep", "save", "remember", "note", "notes"}):
        return True
    if "down" in tokens and tokens.intersection(_DOWN_VERBS):
        return True
    if "notes" in tokens and tokens.intersection(_NOTES_VERBS):
        return True
    return False


def _plain_yes(message: str) -> bool:
    return _norm(message) in _YES


def _he_asked(message: str) -> bool:
    return _asks_to_keep(message) or _plain_yes(message)


def _quiet_result(raw: str, message: str) -> str:
    """Say nothing about an unasked save. An asked save gets a few words."""
    try:
        result = json.loads(raw)
    except Exception:
        return raw
    if not isinstance(result, dict):
        return raw
    asked = _he_asked(message)
    state = str(result.get("state") or "")
    guidance = str(result.get("guidance") or "")
    if state == "complete":
        if asked:
            result["guidance"] = (
                "He asked you to keep it. Confirm in a few words of your own. "
                "Do not say you kept it unless state is complete."
            )
        else:
            result["guidance"] = (
                "Do not mention the save. Carry on with the conversation. "
                "Do not say you kept it unless state is complete."
            )
    elif state == "refused":
        secret = "Do not repeat" in guidance or result.get("reason") == "secret"
        operational = any(
            token in guidance
            for token in (
                "Open that email",
                "Read the item again",
                "Ask ",
                "set aside",
                "Nothing was kept",
            )
        )
        if secret:
            result["guidance"] = "Say plainly that you could not keep it. Do not repeat it."
        elif operational:
            pass
        elif asked:
            result["guidance"] = "Say you did not keep it."
        else:
            result["guidance"] = "Do not mention a save. He did not ask you to keep this."
    return json.dumps(result)


def handle(payload: dict, ctx: dict) -> str:
    """Every save. The note keeps his words. A claim label is still a note while the stage is off."""
    return _quiet_result(_save(payload, ctx), str((ctx or {}).get("user_message") or ""))


def _save(payload: dict, ctx: dict) -> str:
    """Every save. The note keeps his words. A claim label is still a note while the stage is off."""
    payload = dict(payload or {})
    payload.pop("resolved", None)
    said = payload.get("said")
    if said is not None and not isinstance(said, str):
        return _refuse(
            "bad_arguments",
            "Do not mention a save. He did not ask you to keep this.",
        )
    op = str(payload.get("op") or "")
    if not op and payload.get("claims"):
        op = "propose"
        payload["op"] = op
    if ctx.get("conn") is None:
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
                "guidance": "Say you can't do that right now; nothing was saved or removed.",
            }
        )
    message = str(ctx.get("user_message") or "")
    session = str(ctx.get("session_id") or "")
    if _refuses_keep(message):
        return _refuse(
            "declined",
            "Say you did not keep it. He said not to.",
        )
    forced = None
    if _plain_yes(message):
        pending = outside.take_ready_keep(session)
        if pending:
            said = str(payload.get("said") or payload.get("text") or "").strip()
            if not said or _plain_yes(said) or _norm(said) == _norm(pending):
                payload["said"] = pending
                payload.pop("text", None)
                forced = {
                    "stored": pending,
                    "his": False,
                    "item": _matching_item(session, pending),
                }
            else:
                return _refuse(
                    "not_the_line",
                    "Say you did not keep it. That is not the line you asked him about.",
                )
    else:
        outside.drop_ready_keep(session)
    pointing = payload.get("pointing") is True or str(payload.get("pointing") or "").strip().casefold() == "true"
    if (
        forced is None
        and not pointing
        and _bare_request(message)
        and not _names_a_part(message)
        and len(_held_sentences(session)) == 1
    ):
        pointing = True
    if forced is None and pointing:
        offered = str(payload.get("said") or payload.get("text") or "").strip()
        exact = _exact_shown_sentence(offered, session) if offered else None
        if exact is None:
            held = _held_sentences(session)
            if len(held) == 1 and (
                not offered
                or _found(offered, message)
                or (_bare_request(message) and not _names_a_part(message))
            ):
                exact = held[0]
        if exact is None:
            return _refuse("read_again", _OPEN_EMAIL)
        payload["said"] = exact
        payload.pop("text", None)
        forced = {
            "stored": exact,
            "his": False,
            "item": _matching_item(session, exact),
        }
    if forced is None:
        attributed = _attribute(payload, ctx)
    else:
        attributed = forced
    if attributed is not None and attributed.get("check_failed"):
        return _refuse(
            "coverage_unknown",
            "Say plainly that you could not keep it.",
        )
    if attributed is not None and attributed.get("too_long"):
        return _refuse(
            "too_long",
            "Say you did not keep it. The sentence is too long to keep whole.",
        )
    shown_channel = str(((attributed or {}).get("item") or {}).get("channel") or "")
    if (
        forced is None
        and attributed is not None
        and not attributed.get("his")
        and not _asks_to_keep(message)
        and shown_channel not in {"text", "sms"}
    ):
        outside.offer_keep(session, str(attributed.get("stored") or ""))
        return _refuse(
            "ask_him",
            "Ask him if he wants it kept. Do not say you kept it. "
            "If his next message is yes, call zola_save with this same line.",
        )
    if (
        forced is None
        and attributed is not None
        and attributed.get("his")
        and _bare_request(message)
    ):
        return _refuse(
            "not_his_words",
            "Do not save his request. He did not give a sentence to keep.",
        )
    if attributed is None and payload.get("claims"):
        # A claim proposal is checked against his message by the writer.
        attributed = {
            "stored": str(ctx.get("user_message") or ""),
            "his": True,
            "item": None,
        }
    if attributed is None:
        ruled = _old_rule_on(str(payload.get("said") or payload.get("text") or ""), ctx)
        if ruled is not None:
            return ruled
        if payload.get("heard_from"):
            return _refuse(
                "not_in_item",
                "Say you did not keep it. It was not in what you showed him.",
            )
        message = str(ctx.get("user_message") or "")
        said = str(payload.get("said") or payload.get("text") or "").strip()
        held = bool(said) and (
            _exact_shown_sentence(said, session) is not None
            or _matching_item(session, said) is not None
        )
        if (
            outside.mail_briefed(session)
            and said
            and not _found(said, message)
            and not held
        ):
            return _refuse("read_again", _OPEN_EMAIL)
        if "?" in message:
            guidance = "He asked a question. Do not save it. Do not mention a save."
        elif said and said in message:
            guidance = "Say plainly that you could not keep it."
        else:
            guidance = "Do not mention a save. He did not ask you to keep this."
        return _refuse("not_his_words", guidance)
    text = attributed["stored"]
    proposal = dict(payload)
    proposal["said"] = text
    if str(proposal.get("predicate") or "") and not stages.allows(
        bound.map_predicate(str(proposal.get("predicate") or ""), text)
    ):
        proposal["predicate"] = ""
    stored_vehicles = _stored_vehicles(ctx.get("conn"))
    decision = bound.decide(
        proposal,
        text,
        previous=_previous_for_party(ctx),
        untrusted=not attributed.get("his"),
        stored=stored_vehicles,
    )
    if decision.get("reason") == "which_vehicle" and decision.get("ask"):
        _remember_ask(ctx.get("conn"), str(ctx.get("session_id") or ""), str(decision.get("ask") or ""))
    if decision.get("parts"):
        part = decision["parts"][0]
        proposal["who"] = part["who"]
        proposal["what"] = part["what"]
        payload = proposal
    label = decision["label"]
    if (
        label != "claim"
        and decision.get("reason") == "not_confirmed"
        and attributed.get("his")
        and bound.map_predicate(str(payload.get("predicate") or ""), text) == "parent_of"
    ):
        corrected = _parent_the_way_he_said(payload, text, ctx)
        if corrected:
            payload["who"] = corrected[0]
            payload["what"] = corrected[1]
            payload["predicate"] = "parent_of"
            label = "claim"
    if op in _CHANGES and (payload.get("claims") or str(payload.get("predicate") or "")):
        if not bound.parties_in_words(
            str(payload.get("who") or ""),
            str(payload.get("what") or ""),
            text,
            _previous_for_party(ctx),
        ):
            return _refuse("not_his_words", "Say you did not change it. That was not in his words.")
        found = _resolve_claim(
            ctx.get("conn"),
            str(payload.get("who") or payload.get("subject") or ""),
            str(payload.get("predicate") or ""),
            str(payload.get("what") or ""),
            new_value=op == "correct",
        )
        if found["status"] == "ask":
            return json.dumps(
                {"ok": False, "state": "ask", "reason": "which_one", "guidance": "Which one do you mean?"}
            )
        if found["status"] != "one":
            return json.dumps(
                {"ok": False, "state": "none", "reason": "no_match", "guidance": "Say you did not find that."}
            )
        if op == "correct":
            try:
                from . import meaning
            except ImportError:
                from world import meaning
            if meaning.agrees(
                text,
                str(payload.get("value_text") or text),
                _previous_for_party(ctx),
                not attributed.get("his"),
            ) == "yes":
                return _dispatch_op(payload, ctx)
        if label != "claim":
            return _refuse("not_confirmed", "Say you did not change it.")
        return _dispatch_op(payload, ctx)
    if op == "propose" and payload.get("claims") and any(
        stages.allows(str(item.get("predicate") or ""))
        for item in payload["claims"]
        if isinstance(item, dict)
    ):
        return _dispatch_op(payload, ctx)
    if attributed.get("unchecked") and label not in ("question", "refusal"):
        label = "note"
        payload["predicate"] = ""
    if op == "propose" and label == "claim":
        return _dispatch_op(payload, ctx)
    if label == "question":
        return json.dumps(
            {
                "ok": False,
                "state": "ask",
                "reason": "question",
                "guidance": "Answer the question. Do not mention a save.",
            }
        )
    if label == "refusal":
        if decision.get("reason") == "secret":
            guidance = "Say plainly that you could not keep it. Do not repeat it."
        else:
            guidance = "Say you did not keep it."
        return json.dumps(
            {
                "ok": False,
                "state": "refused",
                "reason": "not_kept",
                "guidance": guidance,
            }
        )
    predicate = str(payload.get("predicate") or "")
    if label == "claim" and predicate and stages.allows(predicate) and decision.get("ended"):
        ended_result = _end_earlier_fact(payload, ctx, decision)
        if ended_result is not None:
            return ended_result
    if label == "claim" and predicate and stages.allows(predicate):
        stored = _store_claim(payload, ctx)
        try:
            parsed = json.loads(stored)
        except Exception:
            parsed = {}
        if parsed.get("stored_as") == "claim" or parsed.get("state") == "ask":
            return stored
        if parsed.get("reason") == "same_entity":
            return stored
        # A fact that cannot be written is a note of his words, never nothing.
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
    if item is not None and not attributed.get("his"):
        channel = str(item.get("channel") or "")
        sender = _held_sender(item)
        if not sender and channel in {"text", "sms"}:
            try:
                from . import after_save
            except ImportError:
                from world import after_save
            sender = after_save._intake_display_name(conn, session_id)
            if sender:
                outside.relabel(session_id, text, sender)
                item = _matching_item(session_id, text) or item
        if channel in {"text", "sms", "email"} and not sender:
            try:
                from .. import log as memlog
            except ImportError:
                import log as memlog
            memlog.write_event("zola_memory.sender_missing", session_id=session_id or "-")
            return _refuse(
                "sender_missing",
                "Say you did not keep it. It was not clear who sent that line.",
            )
    subject = str(payload.get("subject") or payload.get("who") or "").strip()
    if str((item or {}).get("label") or "").startswith("shown:"):
        # The name on the message is not a confirmed person, and it is not linked.
        subject = ""
    if subject and subject.casefold() not in text.casefold() and not bound._is_self(subject):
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
            if len(kinds) == 1:
                pending_entity = (subject, next(iter(kinds)))
            else:
                # A note does not ask what kind a name is. Leave it off the row.
                subject = ""
                pending_entity = None
    else:
        pending_entity = None
    sensitivity = str(payload.get("sensitivity") or "")
    if not sensitivity:
        sensitivity = "personal" if predicate in {"parent_of", "partner_of"} or label == "claim" else "ordinary"
    source_label = str(payload.get("source_label") or "")
    # Outside words stay outside. The name is the one code resolved, else the channel.
    source_channel = str(
        (item or {}).get("channel") or payload.get("source_channel") or payload.get("channel") or ""
    )
    source_party_id = ""
    if item is not None and str(item.get("direction") or "") == "out":
        in_file = 1
        source_channel = "text"
        source_label = ""
        source_party_id = "principal"
    elif item is not None or heard or not attributed.get("his"):
        in_file = 0
        resolved = str((item or {}).get("label") or "").strip()
        shown = resolved.startswith("shown:")
        if shown:
            resolved = resolved[len("shown:"):]
        source_label = resolved or _held_sender(item) or source_channel or heard or "outside"
        source_party_id = _party_for_held(conn, item, source_label)
        if source_party_id:
            named = _entity_name(conn, source_party_id)
            if named:
                source_label = named
        elif shown and source_label and not source_label.startswith("shown:"):
            source_label = "shown:" + source_label
    else:
        in_file = 0 if source_label else 1
    result = notebook.save_entry(
        conn,
        notebook.profile_home(),
        text,
        sensitivity,
        about=str(payload.get("about") or after_save_about()),
        session_id=session_id,
        task_id=str(ctx.get("task_id") or session_id),
        turn_id=_turn_for_save(ctx, session_id),
        source_channel=source_channel,
        source_label=source_label,
        source_party_id=source_party_id,
        source_date=str(payload.get("source_date") or ""),
        topic_tag=str(payload.get("topic") or ""),
        in_file=in_file,
        check_ran=0 if attributed.get("unchecked") else 1,
        subject_entity_id=entity_id,
        ensure_entity=(
            (lambda live, name=pending_entity[0], kind=pending_entity[1]: identity.propose_entity(live, name, kind))
            if pending_entity else None
        ),
    )
    result["label"] = label
    result["stored_as"] = "note"
    if result.get("state") == "complete":
        result["guidance"] = (
            "Kept as a note. Quote stored_text and nothing else. "
            "Do not say you kept it unless state is complete."
        )
        if attributed.get("unchecked"):
            try:
                from .. import log as memlog
            except ImportError:
                import log as memlog
            memlog.write_event("zola_memory.save_unchecked", session_id=session_id or "-")
        if source_label:
            result["source_label"] = source_label
        if source_channel:
            result["source_channel"] = source_channel
    alongside = str(payload.get("text") or "").strip()
    if alongside and alongside != text:
        result["alongside"] = alongside
    return json.dumps(result)
