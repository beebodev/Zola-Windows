"""Claim writes. Shape checks only. The view judges contradiction."""

from __future__ import annotations

import json
import uuid
from typing import Callable, Optional, Sequence

try:
    from .. import forget
    from .. import log as memlog
    from .. import store
    from .. import time_context
    from .. import vocabulary
    from . import contracts
    from . import stages
except ImportError:
    import forget
    import log as memlog
    import store
    import time_context
    import vocabulary
    from world import contracts
    from world import stages

# P11-T2: undo refusal is a code plus ids. The log line carries neither values nor names.
LOG_BATCH = "zola_memory.claim_batch"
LOG_UNDO = "zola_memory.claim_undo"
LOG_UNDO_REFUSED = "zola_memory.claim_undo_refused"

_COLUMNS = (
    "id",
    "subject_kind",
    "subject_id",
    "predicate",
    "object_kind",
    "object_entity_id",
    "object_mention_id",
    "value_text",
    "value_number",
    "value_date",
    "claim_kind",
    "source_party_id",
    "channel",
    "source_ref",
    "lineage_root",
    "observed_at",
    "event_time",
    "valid_from",
    "valid_to",
    "event_time_basis",
    "valid_from_basis",
    "valid_to_basis",
    "record_state",
    "sensitivity",
    "writer",
    "batch_id",
    "direct_knowledge",
    "independence_evidence",
)

_COPY = tuple(
    name for name in _COLUMNS if name not in ("id", "batch_id", "writer", "record_state")
)


def load_claims_by_ids(conn, claim_ids: Sequence[str]) -> list:
    """The engine's only claim-row read: one row per id."""
    found = []
    with store.locked(conn):
        for claim_id in claim_ids:
            row = conn.execute(
                "SELECT id, subject_kind, subject_id, predicate, object_kind, "
                "object_entity_id, object_mention_id, value_text, value_number, "
                "value_date, claim_kind, source_party_id, channel, source_ref, "
                "lineage_root, observed_at, event_time, valid_from, valid_to, "
                "event_time_basis, valid_from_basis, valid_to_basis, record_state, "
                "sensitivity, writer, batch_id, direct_knowledge, independence_evidence "
                "FROM claims WHERE id = ?",
                (claim_id,),
            ).fetchone()
            if row is not None:
                found.append({key: row[key] for key in row.keys()})
    return found


def links_aimed_at(conn, claim_ids: Sequence[str]) -> list:
    """Links whose to-id or from-id is in the set. Undo uses the to-side to refuse."""
    found = []
    seen = set()
    with store.locked(conn):
        for claim_id in claim_ids:
            queries = []
            for row in conn.execute(
                "SELECT id, from_claim_id, to_claim_id, link_kind, support_role, batch_id "
                "FROM claim_links WHERE to_claim_id = ?",
                (claim_id,),
            ):
                queries.append(row)
            for row in conn.execute(
                "SELECT id, from_claim_id, to_claim_id, link_kind, support_role, batch_id "
                "FROM claim_links WHERE from_claim_id = ?",
                (claim_id,),
            ):
                queries.append(row)
            for row in queries:
                if row["id"] in seen:
                    continue
                seen.add(row["id"])
                found.append({key: row[key] for key in row.keys()})
    return found


def write_batch(
    conn,
    writer: str,
    claims: Sequence[dict],
    *,
    prepared_generation: Optional[int] = None,
    before_commit: Optional[Callable] = None,
    turn_ref: Optional[str] = None,
) -> dict:
    """Insert claims that are well shaped. Does not compare them to other claims."""
    reason = _batch_writer(writer)
    if reason:
        return _refused_write(reason)
    prepared = []
    for spec in claims:
        reason, row = _prepare(conn, spec, writer, check_stage=True)
        if reason:
            return _refused_write(reason)
        prepared.append(row)
    if not prepared:
        return _refused_write("empty_batch")
    return _commit(
        conn,
        writer,
        "write",
        prepared,
        (),
        (),
        prepared_generation=prepared_generation,
        before_commit=before_commit,
        turn_ref=turn_ref,
    )


def update_claim(
    conn,
    writer: str,
    target_id: str,
    spec: dict,
    *,
    prepared_generation: Optional[int] = None,
    before_commit: Optional[Callable] = None,
) -> dict:
    """Same source only. A new row supersedes the target."""
    target, reason = _open_target(conn, target_id, spec, same_subject=True)
    if reason:
        return _refused_write(reason)
    source = spec.get("source_party_id")
    if source != target["source_party_id"]:
        return _refused_write("same_source_required")
    return _revise(
        conn,
        writer,
        target,
        spec,
        "supersedes",
        "superseded",
        prepared_generation=prepared_generation,
        before_commit=before_commit,
    )


def correct(
    conn,
    writer: str,
    target_id: str,
    spec: dict,
    *,
    prepared_generation: Optional[int] = None,
    before_commit: Optional[Callable] = None,
) -> dict:
    """Principal or the same source. The target's source party is not rewritten."""
    # P11-T2: a correction may name a different subject. The predicate stays.
    target, reason = _open_target(conn, target_id, spec, same_subject=False)
    if reason:
        return _refused_write(reason)
    source = spec.get("source_party_id")
    if source != target["source_party_id"] and source != vocabulary.ANCHOR_PRINCIPAL_ID:
        return _refused_write("correct_source_required")
    return _revise(
        conn,
        writer,
        target,
        spec,
        "supersedes",
        "superseded",
        prepared_generation=prepared_generation,
        before_commit=before_commit,
    )


def retract(
    conn,
    writer: str,
    target_id: str,
    spec: dict,
    *,
    prepared_generation: Optional[int] = None,
    before_commit: Optional[Callable] = None,
) -> dict:
    """Same source only. The target becomes retracted."""
    target, reason = _open_target(conn, target_id, spec, same_subject=True)
    if reason:
        return _refused_write(reason)
    if spec.get("source_party_id") != target["source_party_id"]:
        return _refused_write("same_source_required")
    return _revise(
        conn,
        writer,
        target,
        spec,
        "retracts",
        "retracted",
        prepared_generation=prepared_generation,
        before_commit=before_commit,
    )


def end_relationship(
    conn,
    writer: str,
    target_id: str,
    events,
    revision: dict,
    *,
    prepared_generation: Optional[int] = None,
    before_commit: Optional[Callable] = None,
) -> dict:
    """One batch: event claims, plus a revision that supersedes the open claim."""
    target, reason = _open_target(conn, target_id, revision, same_subject=True)
    if reason:
        return _refused_write(reason)
    if revision.get("source_party_id") != target["source_party_id"] and (
        revision.get("source_party_id") != vocabulary.ANCHOR_PRINCIPAL_ID
    ):
        return _refused_write("same_source_required")
    prepared = []
    for spec in list(events) + [revision]:
        reason, row = _prepare(conn, spec, writer, check_stage=True)
        if reason:
            return _refused_write(reason)
        prepared.append(row)
    link = {
        "id": str(uuid.uuid4()),
        "from_claim_id": prepared[-1]["id"],
        "to_claim_id": target_id,
        "link_kind": "supersedes",
        "support_role": None,
    }
    return _commit(
        conn,
        writer,
        "write",
        prepared,
        (link,),
        ((target_id, "superseded"),),
        prepared_generation=prepared_generation,
        before_commit=before_commit,
    )


def record_dispute(
    conn,
    writer: str,
    target_id: str,
    spec: dict,
    *,
    prepared_generation: Optional[int] = None,
    before_commit: Optional[Callable] = None,
) -> dict:
    """A different source. Nothing is superseded."""
    target, reason = _open_target(conn, target_id, spec, same_subject=True)
    if reason:
        return _refused_write(reason)
    if spec.get("source_party_id") == target["source_party_id"]:
        return _refused_write("dispute_requires_other_source")
    reason, row = _prepare(conn, spec, writer, check_stage=True)
    if reason:
        return _refused_write(reason)
    link = {
        "id": str(uuid.uuid4()),
        "from_claim_id": row["id"],
        "to_claim_id": target_id,
        "link_kind": "disputes",
        "support_role": None,
    }
    return _commit(
        conn,
        writer,
        "write",
        (row,),
        (link,),
        (),
        prepared_generation=prepared_generation,
        before_commit=before_commit,
    )


def undo_batch(
    conn,
    batch_id: str,
    writer: str,
    *,
    source_party_id: str,
    channel: str,
    source_ref: str,
    reason: str = "undone_by_speaker",
    prepared_generation: Optional[int] = None,
    before_commit: Optional[Callable] = None,
) -> dict:
    """Reverse a whole write batch, or write nothing."""
    # P11-T2: the undoer is an input. A retraction does not inherit the old source.
    if _batch_writer(writer):
        return _refused_undo(batch_id, "missing_writer", [])
    if not source_party_id:
        return _refused_undo(batch_id, "missing_source_party", [])
    if not channel:
        return _refused_undo(batch_id, "missing_channel", [])
    if channel not in vocabulary.CLAIM_CHANNELS:
        return _refused_undo(batch_id, "unknown_channel", [])
    if not source_ref:
        return _refused_undo(batch_id, "missing_source_ref", [])
    if not reason or any(ch not in "abcdefghijklmnopqrstuvwxyz0123456789_" for ch in reason):
        return _refused_undo(batch_id, "undo_refused_reason", [])
    with store.locked(conn):
        batch = conn.execute(
            "SELECT id, writer, batch_kind, undone_at, claim_ids FROM claim_batches WHERE id = ?",
            (batch_id,),
        ).fetchone()
        if batch is None:
            return _refused_undo(batch_id, "undo_refused_missing", [])
        if batch["batch_kind"] == "undo":
            return _refused_undo(batch_id, "undo_refused_undo_batch", [])
        if batch["undone_at"]:
            return _refused_undo(batch_id, "undo_refused_already_undone", [])
        claim_ids = json.loads(batch["claim_ids"])
        # P11-T5: a forget that already took a claim in this batch writes nothing.
        touched = [
            claim_id
            for claim_id in claim_ids
            if conn.execute(
                "SELECT 1 FROM forgotten_claim_ids WHERE id = ?",
                (claim_id,),
            ).fetchone()
            is not None
        ]
    if touched:
        return _refused_undo(batch_id, "batch_touched_by_forget", touched)
    rows = load_claims_by_ids(conn, claim_ids)
    found = {row["id"] for row in rows}
    missing = [claim_id for claim_id in claim_ids if claim_id not in found]
    if missing:
        return _refused_undo(batch_id, "undo_refused_forgotten", missing)
    links = links_aimed_at(conn, claim_ids)
    blocking = []
    for link in links:
        if link["link_kind"] not in ("supersedes", "retracts"):
            continue
        if link["to_claim_id"] not in found or link["from_claim_id"] in found:
            continue
        blocking.append(link["from_claim_id"])
    if blocking:
        return _refused_undo(batch_id, "undo_refused_later_revision", blocking)
    by_id = {row["id"]: row for row in rows}
    superseded = {
        link["from_claim_id"]: link["to_claim_id"]
        for link in links
        if link["link_kind"] == "supersedes" and link["from_claim_id"] in found
    }
    originals = {
        row["id"]: row
        for row in load_claims_by_ids(conn, list(superseded.values()))
    }
    prepared = []
    new_links = []
    updates = []
    for claim_id in claim_ids:
        if claim_id in superseded:
            original = originals.get(superseded[claim_id])
            if original is None:
                return _refused_undo(batch_id, "undo_refused_forgotten", [superseded[claim_id]])
            # P11-T2: undo may supersede only a row this batch wrote.
            if claim_id not in found:
                return _refused_undo(batch_id, "undo_refused_later_revision", [claim_id])
            copied = _copy(original, writer)
            prepared.append(copied)
            new_links.append(
                {
                    "id": str(uuid.uuid4()),
                    "from_claim_id": copied["id"],
                    "to_claim_id": claim_id,
                    "link_kind": "supersedes",
                    "support_role": None,
                }
            )
            updates.append((claim_id, "superseded"))
            continue
        copied = _copy(by_id[claim_id], writer)
        copied["source_party_id"] = source_party_id
        copied["channel"] = channel
        copied["source_ref"] = source_ref
        prepared.append(copied)
        new_links.append(
            {
                "id": str(uuid.uuid4()),
                "from_claim_id": copied["id"],
                "to_claim_id": claim_id,
                "link_kind": "retracts",
                "support_role": None,
            }
        )
        updates.append((claim_id, "retracted"))
    for link in new_links:
        if link["link_kind"] == "supersedes" and link["to_claim_id"] not in found:
            return _refused_undo(batch_id, "undo_refused_later_revision", [link["to_claim_id"]])
    result = _commit(
        conn,
        writer,
        "undo",
        prepared,
        new_links,
        updates,
        mark_undone=(batch_id, reason),
        prepared_generation=prepared_generation,
        before_commit=before_commit,
    )
    if not result["ok"]:
        return result
    memlog.write_event(
        LOG_UNDO,
        ok=True,
        batch_id=batch_id,
        undo_batch_id=result["batch_id"],
        count=len(prepared),
        reason=reason,
    )
    result["undo_of"] = batch_id
    return result


def _revise(
    conn,
    writer,
    target,
    spec,
    link_kind,
    new_state,
    *,
    prepared_generation: Optional[int] = None,
    before_commit: Optional[Callable] = None,
) -> dict:
    reason, row = _prepare(conn, spec, writer, check_stage=True)
    if reason:
        return _refused_write(reason)
    link = {
        "id": str(uuid.uuid4()),
        "from_claim_id": row["id"],
        "to_claim_id": target["id"],
        "link_kind": link_kind,
        "support_role": spec.get("support_role"),
    }
    return _commit(
        conn,
        writer,
        "write",
        (row,),
        (link,),
        ((target["id"], new_state),),
        prepared_generation=prepared_generation,
        before_commit=before_commit,
    )


def _target(conn, target_id: str):
    rows = load_claims_by_ids(conn, [target_id])
    if not rows:
        return None, "missing_target"
    return rows[0], None


def _open_target(conn, target_id: str, spec: dict, *, same_subject: bool):
    """An active assertion with the target's predicate. A retraction is not a target."""
    target, reason = _target(conn, target_id)
    if reason:
        return None, reason
    if target["record_state"] != "active" or _is_retraction(conn, target["id"]):
        return None, "target_not_active"
    if spec.get("predicate") != target["predicate"]:
        return None, "revision_target_mismatch"
    if same_subject and spec.get("subject_id") != target["subject_id"]:
        return None, "revision_target_mismatch"
    return target, None


def _is_retraction(conn, claim_id: str) -> bool:
    return any(
        link["link_kind"] == "retracts" and link["from_claim_id"] == claim_id
        for link in links_aimed_at(conn, [claim_id])
    )


def _copy(row: dict, writer: str) -> dict:
    copied = {name: row[name] for name in _COPY}
    copied["id"] = str(uuid.uuid4())
    copied["writer"] = writer
    copied["record_state"] = "active"
    return copied


def _prepare(conn, spec: dict, writer: str, *, check_stage: bool):
    # P11-T2: a caller-supplied id could carry content. The engine mints every id.
    if spec.get("id"):
        return "caller_id_refused", None
    claim_writer = spec.get("writer") or writer
    if not claim_writer:
        return "missing_writer", None
    source = spec.get("source_party_id")
    channel = spec.get("channel")
    if not source:
        return "missing_source_party", None
    if not channel:
        return "missing_channel", None
    if channel not in vocabulary.CLAIM_CHANNELS:
        return "unknown_channel", None
    if not spec.get("source_ref"):
        return "missing_source_ref", None
    if not spec.get("lineage_root"):
        return "missing_lineage", None
    if spec.get("claim_kind") not in vocabulary.CLAIM_KINDS:
        return "unknown_claim_kind", None
    if spec.get("sensitivity") not in vocabulary.SENSITIVITY_VALUES:
        return "missing_sensitivity", None
    predicate = spec.get("predicate")
    if predicate in vocabulary.DERIVED_TOKENS:
        return "derived_predicate", None
    rule = contracts.contract(predicate)
    if rule is None:
        return "unknown_predicate", None
    if check_stage and not stages.allows(predicate):
        return "stage_off", None
    subject_kind = spec.get("subject_kind") or "entity"
    if subject_kind == "mention":
        return "mention_subject_deferred", None
    if subject_kind != "entity":
        return "bad_subject_kind", None
    object_kind = spec.get("object_kind")
    if object_kind == "mention":
        return "mention_object_deferred", None
    if object_kind != rule["value_type"]:
        return "contract_shape", None
    direct = int(spec.get("direct_knowledge") or 0)
    if direct not in (0, 1):
        return "direct_knowledge_refused", None
    if direct == 1 and source != vocabulary.ANCHOR_PRINCIPAL_ID:
        return "direct_knowledge_refused", None
    evidence = spec.get("independence_evidence")
    if evidence is not None and evidence not in vocabulary.INDEPENDENCE_EVIDENCE:
        return "bad_independence_evidence", None
    text = spec.get("value_text")
    if object_kind == "text":
        if not isinstance(text, str) or not text or len(text) > vocabulary.L1_TEXT_LIMIT:
            return "value_over_l1" if isinstance(text, str) and len(text) > vocabulary.L1_TEXT_LIMIT else "contract_shape", None
    with store.locked(conn):
        party = conn.execute(
            "SELECT id FROM entities WHERE id = ?",
            (source,),
        ).fetchone()
        if party is None:
            return "unknown_source_party", None
        subject = conn.execute(
            "SELECT kind FROM entities WHERE id = ?",
            (spec.get("subject_id"),),
        ).fetchone()
        if subject is None:
            return "unknown_subject", None
        subject_kind = subject["kind"]
        object_entity = spec.get("object_entity_id")
        obj_kind = None
        if object_kind in ("entity", "place"):
            obj = conn.execute(
                "SELECT kind FROM entities WHERE id = ?",
                (object_entity,),
            ).fetchone()
            obj_kind = None if obj is None else obj["kind"]
        same_entity = bool(object_entity) and str(spec.get("subject_id") or "") == str(object_entity)
    if subject_kind not in rule["subject_kinds"]:
        return "contract_shape", None
    if object_kind in ("entity", "place"):
        if obj_kind is None or obj_kind not in rule["object_kinds"]:
            return "contract_shape", None
    if same_entity:
        return "same_entity", None
    row = {
        "id": spec.get("id") or str(uuid.uuid4()),
        "subject_kind": "entity",
        "subject_id": spec.get("subject_id"),
        "predicate": predicate,
        "object_kind": object_kind,
        "object_entity_id": object_entity if object_kind in ("entity", "place") else None,
        "object_mention_id": None,
        "value_text": text if object_kind == "text" else None,
        "value_number": spec.get("value_number") if object_kind == "number" else None,
        "value_date": spec.get("value_date") if object_kind == "date" else None,
        "claim_kind": spec.get("claim_kind"),
        "source_party_id": source,
        "channel": channel,
        "source_ref": spec.get("source_ref"),
        "lineage_root": spec.get("lineage_root"),
        "observed_at": spec.get("observed_at") or time_context.utc_stamp(),
        "event_time": spec.get("event_time"),
        "valid_from": spec.get("valid_from"),
        "valid_to": spec.get("valid_to"),
        "event_time_basis": spec.get("event_time_basis") or "unknown",
        "valid_from_basis": spec.get("valid_from_basis") or "unknown",
        "valid_to_basis": spec.get("valid_to_basis") or "unknown",
        "record_state": "active",
        "sensitivity": spec.get("sensitivity"),
        "writer": claim_writer,
        "direct_knowledge": direct,
        "independence_evidence": evidence,
    }
    if row["source_ref"] and len(str(row["source_ref"])) > vocabulary.SOURCE_REF_LIMIT:
        return "contract_shape", None
    if len(str(row["lineage_root"])) > vocabulary.SOURCE_REF_LIMIT:
        return "contract_shape", None
    return None, row


def _commit(
    conn,
    writer,
    batch_kind,
    claims,
    links,
    updates,
    mark_undone=None,
    *,
    prepared_generation: Optional[int] = None,
    before_commit: Optional[Callable] = None,
    turn_ref: Optional[str] = None,
) -> dict:
    batch_id = str(uuid.uuid4())
    claim_ids = [row["id"] for row in claims]
    stamp = time_context.utc_stamp()
    # P11-T4: process lock then this connection, then the claim change and the
    # generation bump commit together. A hook that raises rolls both back.
    with store.locked(conn):
        return _commit_locked(
            conn,
            writer,
            batch_kind,
            claims,
            links,
            updates,
            mark_undone,
            batch_id,
            claim_ids,
            stamp,
            prepared_generation=prepared_generation,
            before_commit=before_commit,
            turn_ref=turn_ref,
        )


def _commit_locked(
    conn,
    writer,
    batch_kind,
    claims,
    links,
    updates,
    mark_undone,
    batch_id,
    claim_ids,
    stamp,
    *,
    prepared_generation: Optional[int] = None,
    before_commit: Optional[Callable] = None,
    turn_ref: Optional[str] = None,
) -> dict:
    conn.execute("BEGIN IMMEDIATE")
    try:
        if prepared_generation is not None:
            current = forget.get_consolidation_generation(conn)
            if current != int(prepared_generation):
                conn.execute("ROLLBACK")
                return _refused_write("forgotten_since_proposal")
        for row in claims:
            blocked = forget.proposal_blocked(
                conn,
                subject_id=str(row.get("subject_id") or ""),
                predicate=str(row.get("predicate") or ""),
                sensitivity=str(row.get("sensitivity") or ""),
                source_party_id=str(row.get("source_party_id") or ""),
                object_entity_id=str(row.get("object_entity_id") or ""),
            )
            if blocked:
                conn.execute("ROLLBACK")
                memlog.write_event("zola_memory.suppression_refused", reason=blocked)
                return _refused_write("suppressed")
        conn.execute(
            "INSERT INTO claim_batches (id, writer, created_at, undone_at, undo_reason, "
            "batch_kind, claim_ids, turn_ref) VALUES (?, ?, ?, NULL, NULL, ?, ?, ?)",
            (batch_id, writer, stamp, batch_kind, json.dumps(claim_ids), turn_ref),
        )
        for row in claims:
            conn.execute(
                "INSERT INTO claims ("
                "id, subject_kind, subject_id, predicate, object_kind, "
                "object_entity_id, object_mention_id, value_text, value_number, "
                "value_date, claim_kind, source_party_id, channel, source_ref, "
                "lineage_root, observed_at, event_time, valid_from, valid_to, "
                "event_time_basis, valid_from_basis, valid_to_basis, record_state, "
                "sensitivity, writer, batch_id, direct_knowledge, independence_evidence"
                ") VALUES ("
                "?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                "?, ?, ?, ?, ?, ?)",
                (
                    row["id"],
                    row["subject_kind"],
                    row["subject_id"],
                    row["predicate"],
                    row["object_kind"],
                    row["object_entity_id"],
                    row["object_mention_id"],
                    row["value_text"],
                    row["value_number"],
                    row["value_date"],
                    row["claim_kind"],
                    row["source_party_id"],
                    row["channel"],
                    row["source_ref"],
                    row["lineage_root"],
                    row["observed_at"],
                    row["event_time"],
                    row["valid_from"],
                    row["valid_to"],
                    row["event_time_basis"],
                    row["valid_from_basis"],
                    row["valid_to_basis"],
                    row["record_state"],
                    row["sensitivity"],
                    row["writer"],
                    batch_id,
                    row["direct_knowledge"],
                    row["independence_evidence"],
                ),
            )
        for link in links:
            conn.execute(
                "INSERT INTO claim_links (id, from_claim_id, to_claim_id, link_kind, "
                "support_role, batch_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    link["id"],
                    link["from_claim_id"],
                    link["to_claim_id"],
                    link["link_kind"],
                    link.get("support_role"),
                    batch_id,
                    stamp,
                ),
            )
        for claim_id, state in updates:
            conn.execute(
                "UPDATE claims SET record_state = ? WHERE id = ?",
                (state, claim_id),
            )
        if mark_undone is not None:
            undone_id, undo_reason = mark_undone
            conn.execute(
                "UPDATE claim_batches SET undone_at = ?, undo_reason = ? "
                "WHERE id = ? AND undone_at IS NULL",
                (stamp, undo_reason, undone_id),
            )
        forget._bump_consolidation_generation(conn)
        if before_commit is not None:
            before_commit(conn)
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    memlog.write_event(
        LOG_BATCH,
        ok=True,
        batch_id=batch_id,
        count=len(claim_ids),
        batch_kind=batch_kind,
    )
    return {
        "ok": True,
        "reason": None,
        "batch_id": batch_id,
        "claim_ids": claim_ids,
        "blocking_ids": [],
    }


def _batch_writer(writer: Optional[str]):
    if not writer:
        return "missing_writer"
    return None


def _refused_write(reason: str) -> dict:
    memlog.write_event(LOG_BATCH, ok=False, reason=reason, batch_id="-", count=0)
    return {
        "ok": False,
        "reason": reason,
        "batch_id": None,
        "claim_ids": [],
        "blocking_ids": [],
    }


def _refused_undo(batch_id: str, reason: str, blocking_ids) -> dict:
    memlog.write_event(
        LOG_UNDO_REFUSED,
        ok=False,
        reason=reason,
        batch_id=batch_id,
        blocking=",".join(blocking_ids) if blocking_ids else "-",
    )
    return {
        "ok": False,
        "reason": reason,
        "batch_id": None,
        "claim_ids": [],
        "blocking_ids": list(blocking_ids),
    }
