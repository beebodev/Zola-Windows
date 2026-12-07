"""Identity tables and the schema v4 migration.

The writer calls land in a later change. This module already owns the v4
statements so the census sees one inserter for the new tables.
"""

from __future__ import annotations

import sqlite3
import uuid

try:
    from . import time_context
    from . import vocabulary
except ImportError:
    import time_context
    import vocabulary

PROVENANCE_MIGRATED = "migrated, merge unverified"
PROVENANCE_ANCHOR = "anchor"
ANCHOR_IDS = frozenset(vocabulary.ANCHOR_IDS)

_ANCHORS = (
    (vocabulary.ANCHOR_SELF_ID, "Zola", "self"),
    (vocabulary.ANCHOR_PRINCIPAL_ID, "Brian", "principal"),
)


def apply_v4(conn: sqlite3.Connection) -> None:
    """Extend entities and add the identity tables. Forward only."""
    _add_entity_columns(conn)
    conn.execute("UPDATE entities SET kind = 'organisation' WHERE kind = 'org'")
    conn.executescript(
        """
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
    )
    _copy_aliases(conn)
    _insert_anchors(conn)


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
