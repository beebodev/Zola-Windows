"""Identity tables, schema v4, and the only writer of those tables.

Callers pass a connection already inside the store lock. This module does not
open a transaction. A caller cannot pass a flag that skips a rule.
"""

from __future__ import annotations

import sqlite3
import uuid
from typing import Optional, Sequence, Tuple

try:
    from . import log as memlog
    from . import time_context
    from . import vocabulary
except ImportError:
    import log as memlog
    import time_context
    import vocabulary

PROVENANCE_MIGRATED = "migrated, merge unverified"
PROVENANCE_ANCHOR = "anchor"
PROVENANCE_IDENTITY = "identity"
CREATED_BY_IDENTITY = "identity"
ANCHOR_IDS = frozenset(vocabulary.ANCHOR_IDS)
REASON_SAME_NAME = "same_name"
REASON_SAME_NAME_ANCHOR = "same_name_anchor"
REASON_SAME_NAME_CONTACT = "same_name_contact"
SOURCE_CAME_FROM = "came_from"


def _store_module():
    """The store module, whether this plugin was imported as a package or flat."""
    import sys

    mod = sys.modules.get("zola_memory.store") or sys.modules.get("store")
    if mod is not None:
        return mod
    # P11-T6: the provider copy's store is named under its package, not ``store``.
    found = []
    for name, candidate in list(sys.modules.items()):
        parent_name, dot, leaf = name.rpartition(".")
        if dot != "." or leaf != "store" or "zola_memory" not in parent_name:
            continue
        parent = sys.modules.get(parent_name)
        if parent is None or getattr(parent, "_BOOT_SPENT", False):
            continue
        found.append(candidate)
    if len(found) == 1:
        return found[0]
    try:
        from . import store as store_mod
    except ImportError:
        import store as store_mod
    return store_mod

_Candidate = Tuple[str, str]
_held_ids: dict = {}

_ANCHORS = (
    (vocabulary.ANCHOR_SELF_ID, "Zola", "self"),
    (vocabulary.ANCHOR_PRINCIPAL_ID, "principal", "principal"),
)


_V4_DDL = """
        CREATE TABLE IF NOT EXISTS identity_links (
            id TEXT PRIMARY KEY,
            entity_id TEXT NOT NULL,
            link_kind TEXT NOT NULL CHECK (link_kind IN ('name', 'identifier')),
            identifier_type TEXT NOT NULL,
            value TEXT NOT NULL,
            source TEXT NOT NULL,
            state TEXT NOT NULL CHECK (state IN ('active', 'candidate', 'reversal')),
            created_at TEXT NOT NULL,
            reverses TEXT,
            provenance TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_identity_links_entity
            ON identity_links(entity_id);
        CREATE INDEX IF NOT EXISTS idx_identity_links_value
            ON identity_links(link_kind, value);

        CREATE TABLE IF NOT EXISTS identity_mentions (
            id TEXT PRIMARY KEY,
            subject_entity_id TEXT NOT NULL,
            text_form TEXT NOT NULL,
            state TEXT NOT NULL CHECK (state IN ('open', 'resolved')),
            source TEXT NOT NULL,
            episode_id TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_identity_mentions_subject
            ON identity_mentions(subject_entity_id);

        CREATE TABLE IF NOT EXISTS identity_mention_candidates (
            id TEXT PRIMARY KEY,
            mention_id TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            reason TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_identity_mention_candidates_mention
            ON identity_mention_candidates(mention_id);
        CREATE INDEX IF NOT EXISTS idx_identity_mention_candidates_entity
            ON identity_mention_candidates(entity_id);

        CREATE TABLE IF NOT EXISTS identity_resolutions (
            id TEXT PRIMARY KEY,
            mention_id TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            reason TEXT NOT NULL,
            resolved_by TEXT NOT NULL,
            resolved_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_identity_resolutions_mention
            ON identity_resolutions(mention_id);
        CREATE INDEX IF NOT EXISTS idx_identity_resolutions_entity
            ON identity_resolutions(entity_id);

        CREATE TRIGGER IF NOT EXISTS entities_legacy_kind_insert
        BEFORE INSERT ON entities
        FOR EACH ROW
        WHEN NEW.kind IN ('org', 'other')
        BEGIN SELECT RAISE(ABORT, 'legacy entity kind'); END;

        CREATE TRIGGER IF NOT EXISTS entities_legacy_kind_update
        BEFORE UPDATE OF kind ON entities
        FOR EACH ROW
        WHEN NEW.kind = 'org' OR (NEW.kind = 'other' AND OLD.kind != 'other')
        BEGIN SELECT RAISE(ABORT, 'legacy entity kind'); END;

        CREATE TRIGGER IF NOT EXISTS entities_anchor_delete
        BEFORE DELETE ON entities
        FOR EACH ROW
        WHEN OLD.id IN ('self', 'principal')
        BEGIN SELECT RAISE(ABORT, 'anchor entity'); END;

        CREATE TRIGGER IF NOT EXISTS entities_anchor_update
        BEFORE UPDATE OF id, kind ON entities
        FOR EACH ROW
        WHEN OLD.id IN ('self', 'principal')
        BEGIN SELECT RAISE(ABORT, 'anchor entity'); END;
        """


def apply_v4(conn: sqlite3.Connection) -> None:
    """Extend entities and add the identity tables. Forward only."""
    _add_entity_columns(conn)
    conn.execute("UPDATE entities SET kind = 'organisation' WHERE kind = 'org'")
    # P11-T2: same transaction as migrate. executescript would commit it.
    store_mod = _store_module()
    store_mod.execute_statements(conn, _V4_DDL)
    _copy_aliases(conn)
    _insert_anchors(conn)


def name_surfaces(conn: sqlite3.Connection, entity_id: str) -> list:
    """Active and candidate name-link values for one entity."""
    return [
        row["value"] or ""
        for row in conn.execute(
            "SELECT value FROM identity_links WHERE entity_id = ? "
            "AND link_kind = 'name' AND state IN ('active', 'candidate')",
            (entity_id,),
        )
    ]


def delete_for_entity(conn: sqlite3.Connection, entity_id: str) -> None:
    """Drop links, mentions, and candidates for one entity. The entity row stays."""
    conn.execute(
        "DELETE FROM identity_mention_candidates WHERE entity_id = ?",
        (entity_id,),
    )
    mention_ids = [
        row[0]
        for row in conn.execute(
            "SELECT id FROM identity_mentions WHERE subject_entity_id = ?",
            (entity_id,),
        ).fetchall()
    ]
    for mention_id in mention_ids:
        _delete_mention(conn, mention_id)
    emptied = [
        row[0]
        for row in conn.execute(
            "SELECT id FROM identity_mentions WHERE NOT EXISTS ("
            "  SELECT 1 FROM identity_mention_candidates c"
            "  WHERE c.mention_id = identity_mentions.id"
            ")"
        ).fetchall()
    ]
    for mention_id in emptied:
        _delete_mention(conn, mention_id)
    conn.execute("DELETE FROM identity_links WHERE entity_id = ?", (entity_id,))
    conn.execute(
        "DELETE FROM identity_resolutions WHERE entity_id = ?",
        (entity_id,),
    )


def _delete_mention(conn: sqlite3.Connection, mention_id: str) -> None:
    conn.execute(
        "DELETE FROM identity_mention_candidates WHERE mention_id = ?",
        (mention_id,),
    )
    conn.execute(
        "DELETE FROM identity_resolutions WHERE mention_id = ?",
        (mention_id,),
    )
    conn.execute("DELETE FROM identity_mentions WHERE id = ?", (mention_id,))


def _add_entity_columns(conn: sqlite3.Connection) -> None:
    present = {row[1] for row in conn.execute("PRAGMA table_info(entities)").fetchall()}
    if "status" not in present:
        conn.execute(
            "ALTER TABLE entities ADD COLUMN status TEXT NOT NULL DEFAULT 'active'"
        )
    if "sensitivity" not in present:
        conn.execute(
            "ALTER TABLE entities ADD COLUMN sensitivity TEXT NOT NULL DEFAULT 'ordinary'"
        )
    if "created_by" not in present:
        conn.execute(
            "ALTER TABLE entities ADD COLUMN created_by TEXT NOT NULL DEFAULT 'migration'"
        )
    if "provenance" not in present:
        conn.execute(
            "ALTER TABLE entities ADD COLUMN provenance TEXT NOT NULL "
            "DEFAULT 'migrated, merge unverified'"
        )


def _copy_aliases(conn: sqlite3.Connection) -> None:
    rows = conn.execute(
        "SELECT a.entity_id AS entity_id, a.alias AS alias, e.created_at AS created_at "
        "FROM entity_aliases a JOIN entities e ON e.id = a.entity_id"
    ).fetchall()
    for row in rows:
        already = conn.execute(
            "SELECT 1 FROM identity_links WHERE entity_id = ? AND link_kind = 'name' "
            "AND value = ? AND provenance = 'migrated'",
            (row["entity_id"], row["alias"]),
        ).fetchone()
        if already is not None:
            continue
        conn.execute(
            "INSERT INTO identity_links ("
            "  id, entity_id, link_kind, identifier_type, value, source, state,"
            "  created_at, reverses, provenance"
            ") VALUES (?, ?, 'name', 'alias', ?, 'migration', 'active', ?, NULL, 'migrated')",
            (str(uuid.uuid4()), row["entity_id"], row["alias"], row["created_at"]),
        )


def _insert_anchors(conn: sqlite3.Connection) -> None:
    stamp = time_context.marker_iso(time_context.capture_now())
    for entity_id, name, kind in _ANCHORS:
        found = conn.execute(
            "SELECT id FROM entities WHERE id = ?",
            (entity_id,),
        ).fetchone()
        if found is not None:
            current = conn.execute(
                "SELECT name FROM entities WHERE id = ?",
                (entity_id,),
            ).fetchone()
            if current is not None and str(current["name"] or "") != name:
                conn.execute(
                    "UPDATE entities SET name = ? WHERE id = ?",
                    (name, entity_id),
                )
                conn.execute(
                    "DELETE FROM entities_fts WHERE entity_id = ?",
                    (entity_id,),
                )
                conn.execute(
                    "INSERT INTO entities_fts (entity_id, name) VALUES (?, ?)",
                    (entity_id, name),
                )
            continue
        conn.execute(
            "INSERT INTO entities ("
            "  id, name, kind, created_at, status, sensitivity, created_by, provenance"
            ") VALUES (?, ?, ?, ?, 'active', 'ordinary', 'migration', ?)",
            (entity_id, name, kind, stamp, PROVENANCE_ANCHOR),
        )
        conn.execute(
            "INSERT INTO entities_fts (entity_id, name) VALUES (?, ?)",
            (entity_id, name),
        )


def propose_entity(
    conn: sqlite3.Connection,
    name: str,
    kind: str,
    alias: Optional[str] = None,
    model_id: Optional[str] = None,
    source: str = "proposal",
    mention_reason: str = REASON_SAME_NAME,
    *,
    model_kind: Optional[str] = None,
) -> str:
    """Insert a new entity and return its id. A model id is ignored.

    A same-name match becomes a mention candidate. It does not return the
    existing id, write episode_entities, or link the two entities.
    """
    display = _required_name(name)
    _require_kind(kind)
    provenance = PROVENANCE_IDENTITY
    if model_kind is not None:
        if model_kind != "other":
            raise ValueError("model kind is not recorded")
        provenance = f"{PROVENANCE_IDENTITY}; model_kind={model_kind}"
    entity_id = str(uuid.uuid4())
    stamp = _stamp()
    try:
        from . import store as store_mod
    except ImportError:
        import store as store_mod
    with store_mod.locked(conn):
        return _propose_entity_locked(
            conn, entity_id, display, kind, alias, model_id, source, mention_reason, provenance, stamp
        )


def _propose_entity_locked(
    conn, entity_id, display, kind, alias, model_id, source, mention_reason, provenance, stamp
) -> str:
    conn.execute(
        "INSERT INTO entities ("
        "  id, name, kind, created_at, status, sensitivity, created_by, provenance"
        ") VALUES (?, ?, ?, ?, 'active', 'ordinary', ?, ?)",
        (entity_id, display, kind, stamp, CREATED_BY_IDENTITY, provenance),
    )
    conn.execute(
        "INSERT INTO entities_fts (entity_id, name) VALUES (?, ?)",
        (entity_id, display),
    )
    if alias and alias.strip() and _name_key(alias) != _name_key(display):
        _insert_link(
            conn,
            entity_id,
            "name",
            "alias",
            alias.strip(),
            source,
            "candidate",
            PROVENANCE_IDENTITY,
            None,
        )
        conn.execute(
            "INSERT INTO entities_fts (entity_id, name) VALUES (?, ?)",
            (entity_id, alias.strip()),
        )
    _hold(conn, entity_id)
    matches = _same_name_matches(conn, entity_id, display, kind, mention_reason)
    if matches:
        record_mention(
            conn,
            display,
            None,
            matches,
            entity_id,
            source,
        )
    memlog.write_event(
        "identity_propose",
        entity_id=entity_id,
        kind=kind,
        candidates=len(matches),
        model_id_ignored=model_id is not None,
    )
    return entity_id


def add_identifier(
    conn: sqlite3.Connection,
    entity_id: str,
    identifier_type: str,
    hash_value: str,
    source: str,
) -> str:
    """Identifier link for an entity this writer already returned."""
    _require_held(conn, entity_id)
    try:
        from . import store as store_mod
    except ImportError:
        import store as store_mod
    with store_mod.locked(conn):
        link_id = _insert_link(
            conn,
            entity_id,
            "identifier",
            identifier_type,
            hash_value,
            source,
            "active",
            PROVENANCE_IDENTITY,
            None,
        )
    memlog.write_event(
        "identity_identifier",
        entity_id=entity_id,
        link_id=link_id,
        identifier_type=identifier_type,
        state="active",
    )
    return link_id


def link_sender(
    conn: sqlite3.Connection,
    hash_value: str,
    identifier_type: str,
) -> Optional[str]:
    """Link an unshared phone or email hash. A shared or unknown hash links nobody."""
    person = _resolve_unshared(hash_value, identifier_type)
    if person is None:
        memlog.write_event(
            "identity_link_sender",
            identifier_type=identifier_type,
            linked=False,
            created=False,
        )
        return None
    try:
        from . import store as store_mod
    except ImportError:
        import store as store_mod
    with store_mod.locked(conn):
        existing = conn.execute(
            "SELECT entity_id FROM identity_links "
            "WHERE link_kind = 'identifier' AND identifier_type = ? AND value = ? "
            "AND state = 'active' LIMIT 1",
            (identifier_type, hash_value),
        ).fetchone()
        existing_id = None if existing is None else existing["entity_id"]
    existing = None if existing_id is None else {"entity_id": existing_id}
    if existing is not None:
        entity_id = existing["entity_id"]
        _hold(conn, entity_id)
        memlog.write_event(
            "identity_link_sender",
            entity_id=entity_id,
            identifier_type=identifier_type,
            linked=True,
            created=False,
        )
        return entity_id
    display = (person.display_name or "").strip()
    if not display:
        memlog.write_event(
            "identity_link_sender",
            identifier_type=identifier_type,
            linked=False,
            created=False,
        )
        return None
    entity_id = propose_entity(
        conn,
        display,
        "person",
        None,
        None,
        SOURCE_CAME_FROM,
        REASON_SAME_NAME_CONTACT,
    )
    add_identifier(conn, entity_id, identifier_type, hash_value, SOURCE_CAME_FROM)
    with store_mod.locked(conn):
        _insert_link(
            conn,
            entity_id,
            "identifier",
            "contact_handle",
            person.handle,
            SOURCE_CAME_FROM,
            "active",
            PROVENANCE_IDENTITY,
            None,
        )
    memlog.write_event(
        "identity_link_sender",
        entity_id=entity_id,
        identifier_type=identifier_type,
        linked=True,
        created=True,
    )
    return entity_id


def add_name(
    conn: sqlite3.Connection,
    entity_id: str,
    name: str,
    source: str,
) -> str:
    """Candidate name on an entity this writer already returned. Not a join."""
    _require_held(conn, entity_id)
    display = _required_name(name)
    link_id = _insert_link(
        conn,
        entity_id,
        "name",
        "name",
        display,
        source,
        "candidate",
        PROVENANCE_IDENTITY,
        None,
    )
    conn.execute(
        "INSERT INTO entities_fts (entity_id, name) VALUES (?, ?)",
        (entity_id, display),
    )
    memlog.write_event(
        "identity_add_name",
        entity_id=entity_id,
        link_id=link_id,
        state="candidate",
    )
    return link_id


def record_mention(
    conn: sqlite3.Connection,
    text: str,
    episode_id: Optional[str],
    candidates: Sequence[_Candidate],
    subject_entity_id: str,
    source: str,
) -> str:
    """A mention and its candidates. A candidate is not a link."""
    mention_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO identity_mentions ("
        "  id, subject_entity_id, text_form, state, source, episode_id, created_at"
        ") VALUES (?, ?, ?, 'open', ?, ?, ?)",
        (mention_id, subject_entity_id, text, source, episode_id, _stamp()),
    )
    for entity_id, reason in candidates:
        conn.execute(
            "INSERT INTO identity_mention_candidates ("
            "  id, mention_id, entity_id, reason, created_at"
            ") VALUES (?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), mention_id, entity_id, reason, _stamp()),
        )
    memlog.write_event(
        "identity_mention",
        mention_id=mention_id,
        subject_entity_id=subject_entity_id,
        candidates=len(candidates),
        state="open",
    )
    return mention_id


def confirm_link(conn: sqlite3.Connection, link_id: str, by_whom: str) -> str:
    """Record a confirmation beside the candidate. Deferred to T3. No production caller."""
    row = _link_row(conn, link_id)
    confirmed = _insert_link(
        conn,
        row["entity_id"],
        row["link_kind"],
        row["identifier_type"],
        row["value"],
        "confirm",
        "active",
        by_whom,
        None,
    )
    # P11-T4: a confirmation shares the caller's transaction with the read-generation bump.
    _bump_read_generation(conn)
    memlog.write_event(
        "identity_confirm_link",
        link_id=link_id,
        confirmed_id=confirmed,
        entity_id=row["entity_id"],
        state="active",
    )
    return confirmed


def reverse_link(conn: sqlite3.Connection, link_id: str) -> str:
    """Insert a reversal. The original link and the entity stay."""
    row = _link_row(conn, link_id)
    reversal = _insert_link(
        conn,
        row["entity_id"],
        row["link_kind"],
        row["identifier_type"],
        row["value"],
        row["source"],
        "reversal",
        PROVENANCE_IDENTITY,
        link_id,
    )
    memlog.write_event(
        "identity_reverse_link",
        link_id=link_id,
        reversal_id=reversal,
        entity_id=row["entity_id"],
        state="reversal",
    )
    return reversal


def resolve_mention(
    conn: sqlite3.Connection,
    mention_id: str,
    entity_id: str,
    reason: str,
    by_whom: str,
) -> str:
    """Record a resolution. Deferred to T3. It does not merge entities."""
    found = conn.execute(
        "SELECT id FROM identity_mentions WHERE id = ?",
        (mention_id,),
    ).fetchone()
    if found is None:
        raise ValueError("mention is not one this writer holds")
    resolution_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO identity_resolutions ("
        "  id, mention_id, entity_id, reason, resolved_by, resolved_at"
        ") VALUES (?, ?, ?, ?, ?, ?)",
        (resolution_id, mention_id, entity_id, reason, by_whom, _stamp()),
    )
    conn.execute(
        "UPDATE identity_mentions SET state = 'resolved' WHERE id = ?",
        (mention_id,),
    )
    # P11-T4: a resolution row shares the caller's transaction with the read-generation bump.
    _bump_read_generation(conn)
    memlog.write_event(
        "identity_resolve_mention",
        mention_id=mention_id,
        resolution_id=resolution_id,
        entity_id=entity_id,
        state="resolved",
    )
    return resolution_id


def _same_name_matches(
    conn: sqlite3.Connection,
    entity_id: str,
    name: str,
    kind: str,
    mention_reason: str,
) -> list:
    key = _name_key(name)
    kinds = {}
    for row in conn.execute("SELECT id, name, kind FROM entities"):
        if row["id"] == entity_id or row["kind"] != kind:
            continue
        if _name_key(row["name"]) == key:
            kinds[row["id"]] = row["kind"]
    for row in conn.execute(
        "SELECT l.entity_id AS entity_id, l.value AS value, e.kind AS kind "
        "FROM identity_links l JOIN entities e ON e.id = l.entity_id "
        "WHERE l.link_kind = 'name' AND l.state IN ('active', 'candidate') "
        "AND l.entity_id != ?",
        (entity_id,),
    ):
        if row["kind"] == kind and _name_key(row["value"]) == key:
            kinds[row["entity_id"]] = row["kind"]
    reasons = {}
    for match_id, match_kind in kinds.items():
        if match_id in ANCHOR_IDS or match_kind in ("self", "principal"):
            reasons[match_id] = REASON_SAME_NAME_ANCHOR
        else:
            reasons[match_id] = mention_reason
    _add_anchor_candidate(conn, reasons, key, vocabulary.ANCHOR_PRINCIPAL_ID, kind == "person")
    _add_anchor_candidate(conn, reasons, key, vocabulary.ANCHOR_SELF_ID, True)
    reasons.pop(entity_id, None)
    return [(match_id, reasons[match_id]) for match_id in reasons]


def _add_anchor_candidate(conn, reasons, key, anchor_id, applicable) -> None:
    if not applicable or anchor_id in reasons:
        return
    row = conn.execute(
        "SELECT name FROM entities WHERE id = ?",
        (anchor_id,),
    ).fetchone()
    if row is not None and _name_key(row["name"]) == key:
        reasons[anchor_id] = REASON_SAME_NAME_ANCHOR


def _resolve_unshared(hash_value: str, identifier_type: str):
    try:
        from .world import cross_plugin
    except ImportError:
        from world import cross_plugin
    contact_index = cross_plugin.resolve_workspace("contact_index")
    if contact_index is None:
        return None
    if identifier_type == "phone":
        return contact_index.resolve_person_by_phone_hash(hash_value)
    if identifier_type == "email":
        return contact_index.resolve_person_by_email_hash(hash_value)
    return None


def _bump_read_generation(conn: sqlite3.Connection) -> None:
    try:
        from . import forget
    except ImportError:
        import forget
    forget._bump_consolidation_generation(conn)


def _insert_link(
    conn, entity_id, link_kind, identifier_type, value, source, state, provenance, reverses,
) -> str:
    link_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO identity_links ("
        "  id, entity_id, link_kind, identifier_type, value, source, state,"
        "  created_at, reverses, provenance"
        ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            link_id,
            entity_id,
            link_kind,
            identifier_type,
            value,
            source,
            state,
            _stamp(),
            reverses,
            provenance,
        ),
    )
    return link_id


def _link_row(conn, link_id):
    row = conn.execute(
        "SELECT entity_id, link_kind, identifier_type, value, source FROM identity_links "
        "WHERE id = ?",
        (link_id,),
    ).fetchone()
    if row is None:
        raise ValueError("link is not one this writer holds")
    return row


def _hold(conn, entity_id: str) -> None:
    _held_ids.setdefault(id(conn), set()).add(entity_id)


def _require_held(conn, entity_id: str) -> None:
    if entity_id not in _held_ids.get(id(conn), ()):
        raise ValueError("entity id was not returned by this writer")


def resolve_spoken(conn: sqlite3.Connection, name: str) -> dict:
    """One exact name, or ask, or none. A miss does not insert a row."""
    try:
        from . import store as store_mod
    except ImportError:
        import store as store_mod
    with store_mod.locked(conn):
        return _resolve_spoken_locked(conn, name)


def _resolve_spoken_locked(conn: sqlite3.Connection, name: str) -> dict:
    key = _name_key(name)
    if not key:
        return {"status": "none"}
    matched = [
        row
        for row in conn.execute(
            "SELECT id, name, kind FROM entities WHERE status = 'active'"
        )
        if _name_key(row["name"]) == key
    ]
    if len(matched) == 1:
        return {"status": "one", "id": matched[0]["id"], "kind": matched[0]["kind"]}
    if len(matched) > 1:
        return {"status": "ask", "name": str(name or "").strip()}
    folded = _vehicle_key(name)
    if folded:
        vehicles = [
            row
            for row in conn.execute(
                "SELECT id, name, kind FROM entities WHERE status = 'active' AND kind = 'vehicle'"
            )
            if _vehicle_key(row["name"]) == folded
        ]
        if len(vehicles) == 1:
            return {"status": "one", "id": vehicles[0]["id"], "kind": "vehicle"}
        if len(vehicles) > 1:
            return {"status": "ask", "name": str(name or "").strip()}
        head = folded.split()[-1] if folded and " " not in folded else ""
        if head:
            headed = [
                row
                for row in conn.execute(
                    "SELECT id, name, kind FROM entities WHERE status = 'active' AND kind = 'vehicle'"
                )
                if _vehicle_key(row["name"]).split()[-1:] == [head]
            ]
            if len(headed) == 1:
                return {"status": "one", "id": headed[0]["id"], "kind": "vehicle"}
            if len(headed) > 1:
                return {"status": "ask", "name": str(name or "").strip()}
    return {"status": "none"}


def _require_kind(kind: str) -> None:
    if kind not in vocabulary.CANONICAL_KINDS:
        raise ValueError("kind is not one this writer accepts")


def _required_name(name: str) -> str:
    display = (name or "").strip()
    if not display:
        raise ValueError("name is empty")
    return display


def _name_key(name: str) -> str:
    return " ".join(str(name or "").split()).casefold()


def _vehicle_key(name: str) -> str:
    """A vehicle name without a leading article. People stay on the exact name."""
    words = _name_key(name).split()
    while words and words[0] in {"a", "an", "the", "my", "his", "her", "our", "their"}:
        words = words[1:]
    return " ".join(words)


def _stamp() -> str:
    return time_context.marker_iso(time_context.capture_now())
