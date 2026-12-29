"""Attribute a live turn and write claims. No second model call. No knowledge state."""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timedelta, timezone

try:
    from .. import forget
    from .. import identity as identity_mod
    from .. import log as memlog
    from .. import store as store_mod
    from .. import vocabulary
    from . import fingerprints
    from . import claim_engine
except ImportError:
    import forget
    import identity as identity_mod
    import log as memlog
    import store as store_mod
    import vocabulary
    from world import fingerprints
    from world import claim_engine

CAP = 10
AGE_DAYS = 30
L2_RUN = 8
L3_CLAIMS = 5
L3_CHARS = 900
GUIDANCE = "tell the speaker briefly in your own words, or say nothing"
MASK_KINDS = ("verification_code", "reset_link", "unsure")

# P11-T4: markers only demote. Longer phrases are matched first. "I heard you" is not a report.
REPORTED_SPEECH_PHRASES = (
    "from what I heard",
    "you just told me",
    "he's saying",
    "she's saying",
    "they said",
    "he said",
    "she said",
    "you said",
    "I heard",
    "apparently",
    "supposedly",
)
INSTRUCTION_PHRASES_TEXT = ("save to memory", "asked you to remember")
ACKNOWLEDGEMENT_TEXT = ("Yes I heard you.", "I heard you.")
OPENER_AGREEMENT_TEXT = ("Yes, remember that.", "Remember that.", "Yes.")


def _phrase_tokens(phrases):
    rows = [tuple(fingerprints.tokens(phrase)) for phrase in phrases]
    rows = [row for row in rows if row]
    rows.sort(key=len, reverse=True)
    return tuple(rows)


REPORTED_SPEECH = _phrase_tokens(REPORTED_SPEECH_PHRASES)
INSTRUCTION_PHRASES = _phrase_tokens(INSTRUCTION_PHRASES_TEXT)
ACKNOWLEDGEMENTS = frozenset(_phrase_tokens(ACKNOWLEDGEMENT_TEXT))
OPENER_AGREEMENT = frozenset(_phrase_tokens(OPENER_AGREEMENT_TEXT))


def _contains_tokens(haystack, needle) -> bool:
    width = len(needle)
    if not needle or width > len(haystack):
        return False
    for start in range(len(haystack) - width + 1):
        if tuple(haystack[start : start + width]) == tuple(needle):
            return True
    return False


def _marker(clause):
    # P11-T4: "I heard you" is an acknowledgement. "I heard" plus a report still demotes.
    if tuple(clause) in ACKNOWLEDGEMENTS:
        return None
    for marker in REPORTED_SPEECH:
        if _contains_tokens(clause, marker):
            return marker
    return None


def _instruction(message: str) -> bool:
    words = fingerprints.tokens(message)
    return any(_contains_tokens(words, phrase) for phrase in INSTRUCTION_PHRASES)


def _crosses(message: str, sources) -> bool:
    whole = fingerprints.tokens(message)
    clause_sets = [tuple(clause) for clause in fingerprints.clauses(message)]
    for start in range(0, max(0, len(whole) - 5)):
        window = whole[start : start + 6]
        if tuple(window) in clause_sets:
            continue
        if fingerprints.window_exact(window, sources):
            inside = False
            for clause in clause_sets:
                text = " ".join(clause)
                if " ".join(window) in text:
                    inside = True
                    break
            if not inside:
                return True
    return False


def _span_list(message: str, quote, *, zola_context: bool) -> list:
    spans = []
    for clause in fingerprints.clauses(message):
        text = " ".join(clause)
        if _marker(clause):
            spans.append({"text": text, "label": "not_speaker", "reason": "reported_speech", "item_id": None})
        else:
            item_id = quote(text)
            if isinstance(item_id, tuple) and item_id and item_id[0] == "forgotten":
                spans.append({"text": text, "label": "not_speaker", "reason": "forgotten", "item_id": None})
            elif item_id:
                spans.append({"text": text, "label": "not_speaker", "reason": "outside", "item_id": item_id})
            elif zola_context and tuple(clause) in OPENER_AGREEMENT:
                spans.append({"text": text, "label": "not_speaker", "reason": "opener_source", "item_id": item_id})
            else:
                spans.append({"text": text, "label": "speaker", "reason": "own_words", "item_id": None})
    return spans


def _finish_decision(message: str, spans, *, coverage: str, zola_context: bool) -> dict:
    if not spans:
        label = "not_speaker" if zola_context else "speaker"
        return {"label": label, "reason": "empty", "spans": []}
    labels = {span["label"] for span in spans}
    if labels == {"speaker"} and coverage == "unknown":
        return {"label": "not_speaker", "reason": "coverage_unknown", "spans": spans}
    if labels == {"speaker"}:
        return {"label": "speaker", "reason": "own_words", "spans": spans}
    if "speaker" in labels and coverage != "unknown":
        return {"label": "split", "reason": "mixed", "spans": spans}
    if coverage == "unknown":
        for span in spans:
            if span["label"] == "speaker":
                span["label"] = "not_speaker"
                span["reason"] = "coverage_unknown"
    return {"label": "not_speaker", "reason": spans[0]["reason"], "spans": spans}


def decide(message: str, sources, *, coverage: str = "present", zola_context: bool = False) -> dict:
    """Label a message. sources are the outside texts already shown this session."""
    texts = [source for source in sources if source]
    if _instruction(message) or _crosses(message, texts):
        return {"label": "not_speaker", "reason": "outside", "spans": []}

    def _quote(text: str):
        if fingerprints.quotes_text(text, *texts):
            return "text"
        return None

    return _finish_decision(
        message, _span_list(message, _quote, zola_context=zola_context), coverage=coverage, zola_context=zola_context
    )


def decide_stored(conn, session_id: str, message: str, *, coverage: str, zola_context: bool = False, now: datetime, lineage_key: str = "") -> dict:
    """Same labels as decide(), using stored hashes instead of source text."""
    # P11-T4: the live path never sees the original message text.
    if _instruction(message):
        return {"label": "not_speaker", "reason": "outside", "spans": []}
    fingerprints.bind_decision(conn, session_id, now, lineage_key)
    try:
        return _decide_stored_bound(
            conn, session_id, message, coverage=coverage, zola_context=zola_context,
            now=now, lineage_key=lineage_key,
        )
    finally:
        fingerprints.release_decision()


def _decide_stored_bound(conn, session_id: str, message: str, *, coverage: str, zola_context: bool, now: datetime, lineage_key: str) -> dict:
    whole = fingerprints.tokens(message)
    clause_sets = [tuple(clause) for clause in fingerprints.clauses(message)]
    for start in range(0, max(0, len(whole) - 5)):
        window = whole[start : start + 6]
        if tuple(window) in clause_sets:
            continue
        try:
            stored = fingerprints.window_stored(conn, session_id, window, now, lineage_key)
        except fingerprints.LookupFailed:
            return {"label": "not_speaker", "reason": "coverage_unknown", "spans": []}
        if not stored:
            continue
        inside = any(" ".join(window) in " ".join(clause) for clause in clause_sets)
        if not inside:
            return {"label": "not_speaker", "reason": "outside", "spans": []}

    def _quote(text: str):
        kind = fingerprints.quote_kind(conn, session_id, text, now, lineage_key)
        if kind == "forgotten":
            return ("forgotten", None)
        if kind == "present":
            return fingerprints.matching_item(conn, session_id, text, now, lineage_key)
        return None

    try:
        decision = _finish_decision(
            message, _span_list(message, _quote, zola_context=zola_context), coverage=coverage, zola_context=zola_context
        )
    except fingerprints.LookupFailed:
        return {"label": "not_speaker", "reason": "coverage_unknown", "spans": []}
    only = _only_seen_item(conn, session_id, now, lineage_key)
    if only:
        for span in decision["spans"]:
            if span.get("reason") == "opener_source" and not span.get("item_id"):
                span["item_id"] = only
    return decision


def _only_seen_item(conn, session_id: str, now: datetime, lineage_key: str = ""):
    with store_mod.locked(conn):
        return _only_seen_item_locked(conn, session_id, now, lineage_key)


def _only_seen_item_locked(conn, session_id: str, now: datetime, lineage_key: str = ""):
    stamp = now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if lineage_key:
        rows = conn.execute(
            "SELECT item_id FROM fingerprint_seen "
            "WHERE state = 'present' AND expires_at > ? AND (session_id = ? OR lineage_key = ?)",
            (stamp, session_id, lineage_key),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT item_id FROM fingerprint_seen WHERE session_id = ? AND state = 'present' AND expires_at > ?",
            (session_id, stamp),
        ).fetchall()
    ids = {row["item_id"] for row in rows}
    if len(ids) == 1:
        return next(iter(ids))
    return None


def _status(ok: bool, status: str, reason: str) -> dict:
    return {"ok": ok, "status": status, "reason": reason, "guidance": GUIDANCE}


def _sensitive(text: str) -> bool:
    if re.search(r"\b\d{6,}\b", text or ""):
        return True
    try:
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    ranker = cross_plugin.resolve_workspace("ranker", "_redact")
    if ranker is None:
        memlog.write_event("zola_memory.safety_lookup_failed", what="ranker")
        return True
    return ranker._redact(text or "") != (text or "")


def _l2(value: str, sources) -> bool:
    words = fingerprints.tokens(value)
    if len(words) < L2_RUN:
        return False
    for source in sources:
        source_words = fingerprints.tokens(source)
        for start in range(0, len(words) - L2_RUN + 1):
            run = words[start : start + L2_RUN]
            for offset in range(0, max(0, len(source_words) - L2_RUN + 1)):
                if source_words[offset : offset + L2_RUN] == run:
                    return True
    return False


def _count_item(conn, source_ref: str) -> int:
    with store_mod.locked(conn):
        row = conn.execute(
            "SELECT COUNT(*) FROM claims WHERE source_ref = ?",
            (source_ref,),
        ).fetchone()
        return int(row[0]) if row else 0


def latest_turn_value(conn, session_id: str, turn_id: str) -> str:
    with store_mod.locked(conn):
        row = conn.execute(
            "SELECT value_text FROM claims WHERE source_ref LIKE ? ORDER BY rowid DESC LIMIT 1",
            (f"sess/{session_id}/turn/{turn_id}/%",),
        ).fetchone()
        return row["value_text"] if row else ""


def _count_turn(conn, session_id: str, turn_id: str) -> int:
    prefix = f"sess/{session_id}/turn/{turn_id}/%"
    turn_ref = f"sess/{session_id}/turn/{turn_id}"
    with store_mod.locked(conn):
        row = conn.execute(
            "SELECT COUNT(*) FROM claims WHERE source_ref LIKE ? OR batch_id IN ("
            "SELECT id FROM claim_batches WHERE turn_ref = ?)",
            (prefix, turn_ref),
        ).fetchone()
        return int(row[0]) if row else 0


_TEST_CONN = None


def set_connection_for_tests(conn) -> None:
    """The handler's store. A caller-supplied connection is ignored."""
    global _TEST_CONN
    _TEST_CONN = conn


def _dispatch_session_id() -> str:
    """Hermes's dispatch context. Tool arguments are not read.

    ``model_tools.handle_function_call`` sets this from the agent's session id
    (``model_tools.py`` observability block, fed by ``agent/tool_executor.py``).
    """
    try:
        from tools.approval_context import _approval_session_id
    except ImportError:
        return ""
    return str(_approval_session_id.get() or "")


def _session_conn():
    """The open store on the session's provider. None when that row is missing."""
    sid = _dispatch_session_id()
    if not sid:
        return None
    try:
        from .. import registry as session_registry
    except ImportError:
        import registry as session_registry
    provider = session_registry.get(sid)
    if provider is None:
        return None
    return getattr(provider, "_conn", None)


def note_tool_unavailable() -> None:
    """One content-free line. The tool result carries the reason."""
    try:
        from .. import log as memlog
    except ImportError:
        import log as memlog
    memlog.write_event("zola_memory.tool_unavailable", reason="memory_unavailable")


def _turn_id_from_context() -> str:
    try:
        from tools.approval_context import _approval_turn_id
    except ImportError:
        return ""
    return str(_approval_turn_id.get() or "")


def _turn_record(turn_id: str):
    try:
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    turn_context = cross_plugin.resolve_workspace("turn_context", "get_record")
    if turn_context is None or not turn_id:
        return None
    return turn_context.get_record(turn_id)


_CLASS_RANK = {"ordinary": 0, "personal": 1, "sensitive": 2}


def _stored_sensitivity(predicate: str, proposed) -> str:
    """The stricter of the contract class and the proposal. Unknown stays sensitive."""
    # P11-T4: a proposal may raise the class. It cannot lower a health-class predicate.
    if proposed not in vocabulary.SENSITIVITY_VALUES:
        proposed = "sensitive"
    try:
        from . import contracts
    except ImportError:
        from world import contracts
    floor = (contracts.contract(predicate) or {}).get("sensitivity")
    if floor not in vocabulary.SENSITIVITY_VALUES:
        return proposed
    if _CLASS_RANK[floor] > _CLASS_RANK[proposed]:
        return floor
    return proposed


def _identifier_types(channel: str):
    channel = (channel or "").lower()
    if channel in ("email", "mail", "gmail"):
        return ("email",)
    if channel in ("text", "sms", "mms", "phone"):
        return ("phone",)
    return ("phone", "email")


def _hash_is_shared(sender_hash: str, channel: str = "") -> bool:
    """A number or address the contact index gives to more than one person."""
    try:
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    contact_index = cross_plugin.resolve_workspace("contact_index")
    if contact_index is None:
        return False
    index = contact_index.get_index()
    if index is None:
        return False
    for kind in _identifier_types(channel):
        if kind == "phone" and sender_hash in index.shared_number_hashes():
            return True
        if kind == "email" and len(index.by_email_hash(sender_hash)) > 1:
            return True
    return False


def _party_for_hash(conn, sender_hash: str, channel: str = ""):
    """An unshared sender with one active link. A shared or candidate-only hash is nobody."""
    # P11-T4: identity's resolver refuses a number or address that belongs to two people.
    if not sender_hash or sender_hash == "-":
        return None
    if _hash_is_shared(sender_hash, channel):
        return None
    try:
        from .. import identity as identity_mod
    except ImportError:
        import identity as identity_mod
    matched = None
    for kind in _identifier_types(channel):
        if identity_mod._resolve_unshared(sender_hash, kind) is not None:
            matched = kind
            break
    kinds = (matched,) if matched else _identifier_types(channel)
    found = []
    with store_mod.locked(conn):
        for kind in kinds:
            rows = conn.execute(
                "SELECT entity_id FROM identity_links "
                "WHERE link_kind = 'identifier' AND identifier_type = ? AND value = ? "
                "AND state = 'active'",
                (kind, sender_hash),
            ).fetchall()
            for row in rows:
                entity_id = str(row["entity_id"] or "")
                if entity_id and entity_id not in found:
                    found.append(entity_id)
    if len(found) == 1:
        return found[0]
    matched_person = None
    for kind in _identifier_types(channel):
        person = identity_mod._resolve_unshared(sender_hash, kind)
        if person is not None:
            matched_person = person
            break
    name = str(getattr(matched_person, "display_name", "") or "").strip()
    if not name:
        return None
    found_person = identity_mod.resolve_spoken(conn, name)
    if found_person.get("status") == "one":
        return str(found_person["id"])
    return None


def _held_for_text(session_id: str, text: str):
    try:
        from . import outside
    except ImportError:
        from world import outside
    needle = " ".join(str(text or "").split()).casefold()
    if not needle:
        return None
    for item in outside.turn_sources(session_id):
        body = " ".join(str(item.get("text") or "").split()).casefold()
        if needle and needle in body:
            return item
    return None


def _party_from_held(conn, held) -> str:
    if not held:
        return ""
    sender = str(held.get("sender") or held.get("label") or "").strip()
    if sender.startswith("shown:"):
        sender = sender[len("shown:"):]
    if not sender:
        return ""
    found = identity_mod.resolve_spoken(conn, sender)
    if found.get("status") == "one":
        return str(found["id"])
    return ""


def _sources_from_store(conn, session_id: str, turn_id: str, now: datetime, lineage_key: str = "") -> list:
    # P11-T4: this turn and the one before it. An empty turn id keeps the session's rows.
    stamp = now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if lineage_key == fingerprints.LINEAGE_UNRESOLVED:
        return []
    with store_mod.locked(conn):
        if lineage_key:
            rows = conn.execute(
                "SELECT item_id, channel, sender_hash, turn_id, seen_at, message_date FROM fingerprint_seen "
                "WHERE state = 'present' AND expires_at > ? AND (session_id = ? OR lineage_key = ?) ORDER BY seen_at",
                (stamp, session_id, lineage_key),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT item_id, channel, sender_hash, turn_id, seen_at, message_date FROM fingerprint_seen "
                "WHERE session_id = ? AND state = 'present' AND expires_at > ? ORDER BY seen_at",
                (session_id, stamp),
            ).fetchall()
        rows = [
            {name: row[name] for name in row.keys()}
            for row in rows
        ]
    turn_ids = []
    for row in rows:
        tid = row["turn_id"] or ""
        if tid and tid not in turn_ids:
            turn_ids.append(tid)
    keep = None
    if turn_ids:
        if turn_id and turn_id in turn_ids:
            index = turn_ids.index(turn_id)
            keep = {turn_id}
            if index:
                keep.add(turn_ids[index - 1])
        else:
            keep = {turn_ids[-1]}
    sources = []
    for row in rows:
        tid = row["turn_id"] or ""
        if keep is not None and tid not in keep:
            continue
        built = {
            "item_id": row["item_id"],
            "channel": row["channel"],
            "party_id": _party_for_hash(conn, row["sender_hash"], row["channel"]),
            "observed_at": row["seen_at"],
        }
        message_date = str(row["message_date"] or "")
        if row["channel"] in ("email", "gmail"):
            built["internalDate"] = message_date
        elif row["channel"] in ("text", "sms", "notification", "phone"):
            built["newest_message_timestamp"] = message_date
        else:
            built["source_date"] = message_date
        sources.append(built)
    return sources


def live_context() -> dict:
    """Session, turn, message and seen items. Built here. Caller kwargs are not read."""
    conn = _TEST_CONN if _TEST_CONN is not None else _session_conn()
    turn_id = _turn_id_from_context()
    record = _turn_record(turn_id)
    message = ""
    session_id = ""
    zola_context = False
    if record is not None:
        message = record.user_message or ""
        session_id = getattr(record, "session_id", "") or ""
        zola_context = bool(getattr(record, "zola_context", False))
    try:
        from .. import time_context
    except ImportError:
        import time_context
    now = time_context.capture_now()
    sources = []
    coverage = "unknown"
    generation = None
    lineage = ""
    if conn is not None and session_id:
        tainted = True
        try:
            from . import cross_plugin
        except ImportError:
            from world import cross_plugin
        lineage = fingerprints.resolve_lineage(session_id)
        generation = forget.get_consolidation_generation(conn)
        if lineage == fingerprints.LINEAGE_UNRESOLVED:
            coverage = "unknown"
            sources = []
        else:
            workspace_taint = cross_plugin.resolve_workspace("taint", "is_tainted")
            if workspace_taint is None:
                memlog.write_event("zola_memory.safety_lookup_failed", what="taint")
                tainted = True
            else:
                try:
                    tainted = bool(workspace_taint.is_tainted(session_id))
                except Exception:
                    tainted = True
            coverage = fingerprints.coverage(
                conn, session_id, tainted=tainted, now=now, lineage_key=lineage
            )
            sources = _sources_from_store(conn, session_id, turn_id, now, lineage)
    try:
        from . import heard
    except ImportError:
        from world import heard
    if session_id and message:
        heard.note(session_id, message)
    return {
        "conn": conn,
        "session_id": session_id,
        "turn_id": turn_id,
        "user_message": message,
        "previous_user_message": heard.previous(session_id) if session_id else "",
        "zola_context": zola_context,
        "sources": sources,
        "coverage": coverage,
        "prepared_generation": generation,
        "now": now,
        "lineage_key": lineage if conn is not None and session_id else "",
    }


def propose(
    conn,
    *,
    session_id: str,
    turn_id: str,
    user_message: str,
    claims,
    sources,
    coverage: str,
    prepared_generation: int,
    zola_context: bool = False,
    now: datetime | None = None,
    writer: str = "claim_writer",
    lineage_key: str = "",
) -> dict:
    """Save a batch or refuse it. status is saved only after commit."""
    try:
        from .. import time_context
    except ImportError:
        import time_context
    stamp = now or time_context.capture_now()
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    texts = [row.get("text", "") for row in sources if row.get("text")]
    if texts:
        decision = decide(user_message, texts, coverage=coverage, zola_context=zola_context)
    else:
        decision = decide_stored(
            conn, session_id, user_message, coverage=coverage, zola_context=zola_context, now=stamp,
            lineage_key=lineage_key,
        )
    if decision["label"] == "not_speaker" and decision["reason"] == "coverage_unknown":
        return _status(False, "not_saved", "coverage_unknown")
    if not claims:
        return _status(False, "not_saved", "empty_batch")
    if len(claims) > CAP or _count_turn(conn, session_id, turn_id) + len(claims) > CAP:
        memlog.write_event("claim_cap", count=len(claims), turn_len=len(turn_id))
        return _status(False, "not_saved", "cap")
    specs = []
    outside_count = 0
    outside_chars = 0
    for index, claim in enumerate(claims):
        value = str(claim.get("value_text") or "")
        if len(value) > vocabulary.L1_TEXT_LIMIT:
            return _status(False, "not_saved", "value_over_l1")
        if _l2(value, [row.get("text", "") for row in sources]):
            return _status(False, "not_saved", "value_over_l2")
        if claim.get("mask_kind") in MASK_KINDS or _sensitive(value):
            return _status(False, "not_saved", "l7")
        if not claim.get("subject_id"):
            return _status(False, "not_saved", "l6")
        predicate = claim.get("predicate")
        if not predicate:
            return _status(False, "not_saved", "missing_predicate")
        span = _supporting_span(value, decision["spans"])
        if span is None:
            return _status(False, "not_saved", "unsupported")
        source = _source_for_span(span, sources)
        if source == "coverage_unknown":
            return _status(False, "not_saved", "coverage_unknown")
        if source == "ambiguous_source":
            return _status(False, "not_saved", "ambiguous_source")
        if source is None:
            return _status(False, "not_saved", "not_speaker")
        speaker = span.get("label") == "speaker"
        held = _held_for_text(session_id, value)
        sent_by_him = str((held or {}).get("direction") or "") == "out"
        if sent_by_him:
            speaker = True
        if speaker:
            source_ref = f"sess/{session_id}/turn/{turn_id}/{index}"
        else:
            source_ref = str(source.get("item_id") or "")
            outside_count += 1
            outside_chars += len(value)
            already = _count_item(conn, source_ref)
            if already + outside_count > L3_CLAIMS or outside_chars > L3_CHARS:
                return _status(False, "not_saved", "l3")
        # A phone identity joins its parts with a separator that str.isspace treats as blank.
        # That separator is part of the id. A space or a line break is not.
        if len(source_ref) > vocabulary.SOURCE_REF_LIMIT or any(ch in " \t\r\n\f\v" for ch in source_ref):
            return _status(False, "not_saved", "l4")
        if sent_by_him:
            party = vocabulary.ANCHOR_PRINCIPAL_ID
            channel = "text"
        else:
            party = vocabulary.ANCHOR_PRINCIPAL_ID if speaker else source.get("party_id")
            channel = "conversation" if speaker else source.get("channel")
        if not speaker and not party:
            party = _party_from_held(conn, held)
        if not party or not channel:
            return _status(False, "not_saved", "not_speaker")
        # P11-T5: the message's own date. Ingest time is not a fallback. A missing date is not distilled.
        if not speaker:
            kind = str(channel or "")
            if kind in ("email", "gmail"):
                source_date = str(source.get("internalDate") or source.get("internal_date") or "")
            elif kind in ("text", "sms", "notification", "phone"):
                source_date = str(source.get("newest_message_timestamp") or "")
            else:
                source_date = str(source.get("source_date") or "")
            if not source_date.strip():
                memlog.write_event("zola_memory.source_date_unusable", reason="missing")
                return _status(False, "not_saved", "source_date_unusable")
            gate = _source_date_gate(source_date, stamp)
            if gate:
                return _status(False, "not_saved", gate)
        rule = None
        try:
            from . import contracts
        except ImportError:
            from world import contracts
        rule = contracts.contract(predicate)
        sensitivity = _stored_sensitivity(predicate, claim.get("sensitivity"))
        object_kind = claim.get("object_kind") or (rule["value_type"] if rule else None)
        specs.append(
            {
                "subject_id": claim["subject_id"],
                "predicate": predicate,
                "claim_kind": claim.get("claim_kind") or "statement",
                "object_kind": object_kind,
                "object_entity_id": claim.get("object_entity_id"),
                "value_text": value,
                "source_party_id": party,
                "channel": channel,
                "source_ref": source_ref,
                "lineage_root": source_ref if not speaker else f"turn/{turn_id}",
                "sensitivity": sensitivity,
                "observed_at": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "valid_from": claim.get("valid_from"),
                "valid_to": claim.get("valid_to"),
                "event_time": claim.get("event_time"),
            }
        )
    try:
        result = claim_engine.write_batch(
            conn,
            writer,
            specs,
            prepared_generation=prepared_generation,
            turn_ref=f"sess/{session_id}/turn/{turn_id}",
        )
    except sqlite3.Error:
        return _status(False, "not_saved", "db_error")
    if not result["ok"]:
        return _status(False, "not_saved", result["reason"])
    return {
        "ok": True,
        "status": "saved",
        "reason": decision["reason"],
        "guidance": GUIDANCE,
        "batch_id": result["batch_id"],
        "claim_ids": result["claim_ids"],
    }


def _content_words(text: str) -> list:
    return [
        word
        for word in fingerprints.tokens(text)
        if len(word) >= 3 and word not in forget._STOPWORDS
    ]


def _supporting_span(value: str, spans):
    # P11-T4: a claim is bound to one clause, not to the whole message.
    words = _content_words(value)
    if not words:
        return None
    for span in spans:
        clause = fingerprints.tokens(span["text"])
        if all(word in clause for word in words):
            return span
    return None


def _source_for_span(span: dict, sources):
    if span.get("reason") == "coverage_unknown":
        return "coverage_unknown"
    if span.get("label") == "speaker":
        return {}
    if span.get("reason") == "reported_speech":
        if len(sources) != 1:
            return "ambiguous_source"
        return sources[0]
    item_id = span.get("item_id")
    if item_id and item_id != "text":
        for source in sources:
            if source.get("item_id") == item_id:
                return source
        return None
    for source in sources:
        if fingerprints.quotes_text(span.get("text") or "", source.get("text", "")):
            return source
    return None


def _source_date_gate(observed: str, now: datetime) -> str:
    text = (observed or "").strip()
    stamp = None
    if text.isdigit():
        raw = int(text)
        seconds = raw / 1000.0 if raw > 10_000_000_000 else float(raw)
        try:
            stamp = datetime.fromtimestamp(seconds, timezone.utc)
        except (OverflowError, OSError, ValueError):
            stamp = None
    if stamp is None:
        try:
            stamp = datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        except ValueError:
            memlog.write_event("zola_memory.source_date_unusable", reason="unparseable")
            return "source_date_unusable"
    if stamp - now > timedelta(days=1):
        memlog.write_event("zola_memory.source_date_unusable", reason="future")
        return "source_date_unusable"
    if now - stamp > timedelta(days=AGE_DAYS):
        return "age_gate"
    return ""


def _too_old(observed: str, now: datetime) -> bool:
    return _source_date_gate(observed, now) == "age_gate"


def _engine_status(result: dict) -> dict:
    if not result.get("ok"):
        return _status(False, "not_saved", result.get("reason") or "refused")
    saved = _status(True, "saved", "saved")
    saved["batch_id"] = result.get("batch_id")
    saved["claim_ids"] = result.get("claim_ids") or []
    return saved


def correct_claim(conn, writer: str, target_id: str, spec: dict, **kwargs) -> dict:
    try:
        return _engine_status(claim_engine.correct(conn, writer, target_id, spec, **kwargs))
    except sqlite3.Error:
        return _status(False, "not_saved", "db_error")


def retract_claim(conn, writer: str, target_id: str, spec: dict, **kwargs) -> dict:
    try:
        return _engine_status(claim_engine.retract(conn, writer, target_id, spec, **kwargs))
    except sqlite3.Error:
        return _status(False, "not_saved", "db_error")


def update_claim(conn, writer: str, target_id: str, spec: dict, **kwargs) -> dict:
    try:
        return _engine_status(claim_engine.update_claim(conn, writer, target_id, spec, **kwargs))
    except sqlite3.Error:
        return _status(False, "not_saved", "db_error")


def end_relationship(conn, writer: str, target_id: str, events, revision: dict, **kwargs) -> dict:
    try:
        return _engine_status(
            claim_engine.end_relationship(conn, writer, target_id, events, revision, **kwargs)
        )
    except sqlite3.Error:
        return _status(False, "not_saved", "db_error")


def record_dispute(conn, writer: str, target_id: str, spec: dict, **kwargs) -> dict:
    try:
        return _engine_status(claim_engine.record_dispute(conn, writer, target_id, spec, **kwargs))
    except sqlite3.Error:
        return _status(False, "not_saved", "db_error")


def confirm_link(conn, link_id: str, by_whom: str) -> dict:
    # P11-T4: the confirmation and its generation bump share one transaction.
    with store_mod.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            confirmed = identity_mod.confirm_link(conn, link_id, by_whom)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    saved = _status(True, "saved", "confirmed")
    saved["link_id"] = confirmed
    return saved


def resolve_mention(conn, mention_id: str, entity_id: str, reason: str, by_whom: str) -> dict:
    with store_mod.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            resolution = identity_mod.resolve_mention(conn, mention_id, entity_id, reason, by_whom)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    saved = _status(True, "saved", "resolved")
    saved["resolution_id"] = resolution
    return saved


def latest_batch_stamp(conn, session_id: str) -> str:
    """When the newest not-yet-undone batch for this session was written."""
    prefix = f"sess/{session_id}/turn/"
    try:
        with store_mod.locked(conn):
            rows = conn.execute(
                "SELECT id, created_at, turn_ref FROM claim_batches "
                "WHERE undone_at IS NULL AND batch_kind != 'undo' ORDER BY created_at DESC"
            ).fetchall()
            for row in rows:
                if str(row["turn_ref"] or "").startswith(prefix):
                    return str(row["created_at"] or "")
                claim = conn.execute(
                    "SELECT 1 FROM claims WHERE batch_id = ? AND source_ref LIKE ? LIMIT 1",
                    (row["id"], prefix + "%"),
                ).fetchone()
                if claim is not None:
                    return str(row["created_at"] or "")
    except sqlite3.Error:
        return ""
    return ""


def undo_latest(conn, *, session_id: str, turn_id: str, party_id: str) -> dict:
    """Undo the latest not-yet-undone batch for this session."""
    prefix = f"sess/{session_id}/turn/%"
    turn_prefix = f"sess/{session_id}/turn/"
    with store_mod.locked(conn):
        rows = conn.execute(
            "SELECT id, turn_ref FROM claim_batches WHERE undone_at IS NULL AND batch_kind != 'undo' "
            "ORDER BY created_at DESC, rowid DESC"
        ).fetchall()
        target = None
        for row in rows:
            if str(row["turn_ref"] or "").startswith(turn_prefix):
                target = row["id"]
                break
            claim = conn.execute(
                "SELECT source_ref FROM claims WHERE batch_id = ? AND source_ref LIKE ? LIMIT 1",
                (row["id"], prefix),
            ).fetchone()
            if claim is not None:
                target = row["id"]
                break
    if target is None:
        return _status(False, "not_undone", "nothing_to_undo")
    try:
        result = claim_engine.undo_batch(
            conn,
            target,
            "claim_writer",
            source_party_id=party_id,
            channel="conversation",
            source_ref=f"sess/{session_id}/turn/{turn_id}/undo",
        )
    except sqlite3.Error:
        return _status(False, "not_undone", "db_error")
    if not result["ok"]:
        return _status(False, "not_undone", result["reason"])
    return _status(True, "undone", "undone")
