"""Claim tables, migration v5. Forward only.

The lookup is seeded from the vocabulary. A derived predicate is absent, so
the insert trigger rejects it.
"""

from __future__ import annotations

import sqlite3

try:
    from .. import vocabulary
except ImportError:
    import vocabulary


_seed_fails = False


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
        from .. import store as store_mod
    except ImportError:
        import store as store_mod
    return store_mod


def set_seed_failure_for_tests(enabled: bool) -> None:
    """Raise from the v5 seed. Migration tests use this and then turn it off."""
    global _seed_fails
    _seed_fails = enabled


_V5_DDL = """
        CREATE TABLE IF NOT EXISTS claim_predicate (
            predicate TEXT PRIMARY KEY,
            stored INTEGER NOT NULL CHECK (stored IN (0, 1)),
            class TEXT NOT NULL CHECK (class IN ('relation', 'condition'))
        );
        CREATE TABLE IF NOT EXISTS claim_kind (
            kind TEXT PRIMARY KEY
        );
        CREATE TABLE IF NOT EXISTS claim_channel (
            channel TEXT PRIMARY KEY
        );
        CREATE TABLE IF NOT EXISTS claim_evidence (
            code TEXT PRIMARY KEY
        );
        CREATE TABLE IF NOT EXISTS claim_batches (
            id TEXT PRIMARY KEY,
            writer TEXT NOT NULL,
            created_at TEXT NOT NULL,
            undone_at TEXT,
            undo_reason TEXT,
            batch_kind TEXT NOT NULL CHECK (batch_kind IN ('write', 'undo')),
            claim_ids TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS claims (
            id TEXT PRIMARY KEY,
            subject_kind TEXT NOT NULL CHECK (subject_kind IN ('entity', 'mention')),
            subject_id TEXT NOT NULL,
            predicate TEXT NOT NULL,
            object_kind TEXT NOT NULL CHECK (
                object_kind IN ('entity', 'mention', 'text', 'number', 'date', 'place')
            ),
            object_entity_id TEXT,
            object_mention_id TEXT,
            value_text TEXT,
            value_number REAL,
            value_date TEXT,
            claim_kind TEXT NOT NULL,
            source_party_id TEXT NOT NULL,
            channel TEXT NOT NULL,
            source_ref TEXT NOT NULL CHECK (
                length(source_ref) BETWEEN 1 AND 128
            ),
            lineage_root TEXT NOT NULL CHECK (
                length(lineage_root) BETWEEN 1 AND 128
            ),
            observed_at TEXT NOT NULL,
            event_time TEXT,
            valid_from TEXT,
            valid_to TEXT,
            event_time_basis TEXT NOT NULL CHECK (
                event_time_basis IN ('stated', 'inferred', 'unknown')
            ),
            valid_from_basis TEXT NOT NULL CHECK (
                valid_from_basis IN ('stated', 'inferred', 'unknown')
            ),
            valid_to_basis TEXT NOT NULL CHECK (
                valid_to_basis IN ('stated', 'inferred', 'unknown')
            ),
            record_state TEXT NOT NULL CHECK (
                record_state IN ('active', 'superseded', 'retracted', 'forgotten')
            ),
            sensitivity TEXT NOT NULL CHECK (
                sensitivity IN ('ordinary', 'personal', 'sensitive')
            ),
            writer TEXT NOT NULL,
            batch_id TEXT NOT NULL,
            direct_knowledge INTEGER NOT NULL DEFAULT 0 CHECK (
                direct_knowledge IN (0, 1)
            ),
            independence_evidence TEXT,
            CHECK (
                (
                    object_kind = 'entity'
                    AND object_entity_id IS NOT NULL
                    AND object_mention_id IS NULL
                    AND value_text IS NULL
                    AND value_number IS NULL
                    AND value_date IS NULL
                )
                OR (
                    object_kind = 'place'
                    AND object_entity_id IS NOT NULL
                    AND object_mention_id IS NULL
                    AND value_text IS NULL
                    AND value_number IS NULL
                    AND value_date IS NULL
                )
                OR (
                    object_kind = 'mention'
                    AND object_mention_id IS NOT NULL
                    AND object_entity_id IS NULL
                    AND value_text IS NULL
                    AND value_number IS NULL
                    AND value_date IS NULL
                )
                OR (
                    object_kind = 'text'
                    AND value_text IS NOT NULL
                    AND length(value_text) <= 300
                    AND object_entity_id IS NULL
                    AND object_mention_id IS NULL
                    AND value_number IS NULL
                    AND value_date IS NULL
                )
                OR (
                    object_kind = 'number'
                    AND value_number IS NOT NULL
                    AND object_entity_id IS NULL
                    AND object_mention_id IS NULL
                    AND value_text IS NULL
                    AND value_date IS NULL
                )
                OR (
                    object_kind = 'date'
                    AND value_date IS NOT NULL
                    AND object_entity_id IS NULL
                    AND object_mention_id IS NULL
                    AND value_text IS NULL
                    AND value_number IS NULL
                )
            )
        );
        CREATE TABLE IF NOT EXISTS claim_links (
            id TEXT PRIMARY KEY,
            from_claim_id TEXT NOT NULL,
            to_claim_id TEXT NOT NULL,
            link_kind TEXT NOT NULL CHECK (
                link_kind IN (
                    'supersedes', 'retracts', 'disputes', 'supports', 'derived_from'
                )
            ),
            support_role TEXT CHECK (
                support_role IS NULL
                OR support_role IN ('evidence', 'confirmation', 'echo')
            ),
            batch_id TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_claims_subject
            ON claims(subject_id, predicate, record_state);
        CREATE INDEX IF NOT EXISTS idx_claims_object
            ON claims(object_entity_id);
        CREATE INDEX IF NOT EXISTS idx_claims_batch
            ON claims(batch_id);
        CREATE INDEX IF NOT EXISTS idx_claims_source
            ON claims(source_party_id);
        CREATE INDEX IF NOT EXISTS idx_claim_links_from
            ON claim_links(from_claim_id, link_kind);
        CREATE INDEX IF NOT EXISTS idx_claim_links_to
            ON claim_links(to_claim_id, link_kind);

        CREATE TRIGGER IF NOT EXISTS claims_predicate_insert
        BEFORE INSERT ON claims
        FOR EACH ROW
        WHEN NEW.predicate NOT IN (
            SELECT predicate FROM claim_predicate WHERE stored = 1
        )
        BEGIN SELECT RAISE(ABORT, 'predicate'); END;

        CREATE TRIGGER IF NOT EXISTS claims_predicate_update
        BEFORE UPDATE OF predicate ON claims
        FOR EACH ROW
        WHEN NEW.predicate NOT IN (
            SELECT predicate FROM claim_predicate WHERE stored = 1
        )
        BEGIN SELECT RAISE(ABORT, 'predicate'); END;

        CREATE TRIGGER IF NOT EXISTS claims_kind_insert
        BEFORE INSERT ON claims
        FOR EACH ROW
        WHEN NEW.claim_kind NOT IN (SELECT kind FROM claim_kind)
        BEGIN SELECT RAISE(ABORT, 'claim kind'); END;

        CREATE TRIGGER IF NOT EXISTS claims_kind_update
        BEFORE UPDATE OF claim_kind ON claims
        FOR EACH ROW
        WHEN NEW.claim_kind NOT IN (SELECT kind FROM claim_kind)
        BEGIN SELECT RAISE(ABORT, 'claim kind'); END;

        CREATE TRIGGER IF NOT EXISTS claims_channel_insert
        BEFORE INSERT ON claims
        FOR EACH ROW
        WHEN NEW.channel NOT IN (SELECT channel FROM claim_channel)
        BEGIN SELECT RAISE(ABORT, 'channel'); END;

        CREATE TRIGGER IF NOT EXISTS claims_channel_update
        BEFORE UPDATE OF channel ON claims
        FOR EACH ROW
        WHEN NEW.channel NOT IN (SELECT channel FROM claim_channel)
        BEGIN SELECT RAISE(ABORT, 'channel'); END;

        CREATE TRIGGER IF NOT EXISTS claims_evidence_insert
        BEFORE INSERT ON claims
        FOR EACH ROW
        WHEN NEW.independence_evidence IS NOT NULL
        AND NEW.independence_evidence NOT IN (SELECT code FROM claim_evidence)
        BEGIN SELECT RAISE(ABORT, 'independence evidence'); END;

        CREATE TRIGGER IF NOT EXISTS claims_evidence_update
        BEFORE UPDATE OF independence_evidence ON claims
        FOR EACH ROW
        WHEN NEW.independence_evidence IS NOT NULL
        AND NEW.independence_evidence NOT IN (SELECT code FROM claim_evidence)
        BEGIN SELECT RAISE(ABORT, 'independence evidence'); END;

        CREATE TRIGGER IF NOT EXISTS claims_direct_insert
        BEFORE INSERT ON claims
        FOR EACH ROW
        WHEN NEW.direct_knowledge = 1 AND NEW.source_party_id != 'principal'
        BEGIN SELECT RAISE(ABORT, 'direct knowledge'); END;

        CREATE TRIGGER IF NOT EXISTS claims_direct_update
        BEFORE UPDATE OF direct_knowledge, source_party_id ON claims
        FOR EACH ROW
        WHEN NEW.direct_knowledge = 1 AND NEW.source_party_id != 'principal'
        BEGIN SELECT RAISE(ABORT, 'direct knowledge'); END;
        """


_V6_DDL = """
CREATE TABLE IF NOT EXISTS fingerprint_seen (
    session_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    channel TEXT NOT NULL,
    sender_hash TEXT NOT NULL,
    turn_id TEXT NOT NULL DEFAULT '',
    state TEXT NOT NULL,
    seen_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    message_date TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (session_id, channel, item_id)
);

CREATE TABLE IF NOT EXISTS fingerprint_shingles (
    session_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    shingle_hash TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    PRIMARY KEY (session_id, item_id, shingle_hash)
);

CREATE INDEX IF NOT EXISTS idx_fingerprint_seen_expires
    ON fingerprint_seen (expires_at);

CREATE INDEX IF NOT EXISTS idx_fingerprint_shingles_hash
    ON fingerprint_shingles (shingle_hash);

CREATE TABLE IF NOT EXISTS episode_attribution (
    id TEXT NOT NULL PRIMARY KEY,
    episode_id TEXT NOT NULL,
    tainted INTEGER NOT NULL,
    source_channel TEXT,
    source_ref TEXT
);

CREATE INDEX IF NOT EXISTS idx_episode_attribution_episode
    ON episode_attribution (episode_id);

CREATE INDEX IF NOT EXISTS idx_episode_attribution_source
    ON episode_attribution (source_ref);
"""


_V7_DDL = """
CREATE TABLE IF NOT EXISTS suppression (
    id TEXT PRIMARY KEY,
    entity_id TEXT,
    predicate_group TEXT,
    sensitivity_class TEXT,
    record_kind TEXT NOT NULL,
    created_at TEXT NOT NULL,
    lifted_at TEXT
);

CREATE TABLE IF NOT EXISTS forget_recovery (
    id TEXT PRIMARY KEY,
    scope_kind TEXT NOT NULL,
    state TEXT NOT NULL,
    step TEXT NOT NULL,
    generation INTEGER NOT NULL,
    source_key_hash TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    item_hash TEXT,
    session_hash TEXT,
    payload_json TEXT,
    attempts INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS audit_tombstones (
    id TEXT PRIMARY KEY,
    scope_kind TEXT NOT NULL,
    generation INTEGER NOT NULL,
    counts_json TEXT NOT NULL,
    erased_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS forgotten_claim_ids (
    id TEXT PRIMARY KEY
);
"""


def apply_v7(conn: sqlite3.Connection) -> None:
    """Save-turn columns, plus archive, recovery, and count-only audit rows."""
    # P11-T5: pre-T5 facts have no link. Forget uses the link only when it is present.
    cols = {row[1] for row in conn.execute("PRAGMA table_info(facts)")}
    if "save_session_id" not in cols:
        conn.execute("ALTER TABLE facts ADD COLUMN save_session_id TEXT")
    if "save_turn_index" not in cols:
        conn.execute("ALTER TABLE facts ADD COLUMN save_turn_index INTEGER")
    store_mod = _store_module()
    store_mod.execute_statements(conn, _V7_DDL)
    recovery_cols = {row[1] for row in conn.execute("PRAGMA table_info(forget_recovery)")}
    if "item_hash" not in recovery_cols:
        conn.execute("ALTER TABLE forget_recovery ADD COLUMN item_hash TEXT")
    if "session_hash" not in recovery_cols:
        conn.execute("ALTER TABLE forget_recovery ADD COLUMN session_hash TEXT")
    if "payload_json" not in recovery_cols:
        conn.execute("ALTER TABLE forget_recovery ADD COLUMN payload_json TEXT")
    if "attempts" not in recovery_cols:
        conn.execute(
            "ALTER TABLE forget_recovery ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0"
        )
    seen_cols = {row[1] for row in conn.execute("PRAGMA table_info(fingerprint_seen)")}
    if "message_date" not in seen_cols:
        conn.execute(
            "ALTER TABLE fingerprint_seen ADD COLUMN message_date TEXT NOT NULL DEFAULT ''"
        )


_V8_DDL = """
CREATE TABLE IF NOT EXISTS notebook_entries (
    id TEXT PRIMARY KEY,
    target TEXT NOT NULL,
    text TEXT NOT NULL,
    import_key TEXT NOT NULL UNIQUE,
    origin_class TEXT NOT NULL,
    sensitivity TEXT NOT NULL,
    subject_entity_id TEXT,
    name_key TEXT,
    source_item_hash TEXT,
    record_state TEXT NOT NULL,
    supersedes_id TEXT,
    batch_id TEXT,
    indexed_at TEXT NOT NULL,
    about_time TEXT,
    save_session_id TEXT,
    save_turn_index INTEGER,
    generation INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS render_records (
    id TEXT PRIMARY KEY,
    pair_id TEXT NOT NULL,
    user_sha256 TEXT NOT NULL,
    memory_sha256 TEXT NOT NULL,
    clock TEXT NOT NULL,
    generation INTEGER NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pending_confirms (
    id TEXT PRIMARY KEY,
    scope_kind TEXT NOT NULL,
    session_hash TEXT,
    generation INTEGER NOT NULL,
    target_ids_json TEXT NOT NULL,
    source_key_hash TEXT,
    import_keys_json TEXT,
    question_kind TEXT NOT NULL,
    name_hint TEXT,
    note_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
"""


def apply_v9(conn: sqlite3.Connection) -> None:
    """Source, topic, file bit, and fingerprint lineage. No row is converted."""
    # P11-T7: existing notebook rows stay in the file. Outside notes set in_file to 0.
    note_cols = {row[1] for row in conn.execute("PRAGMA table_info(notebook_entries)")}
    if "source_channel" not in note_cols:
        conn.execute("ALTER TABLE notebook_entries ADD COLUMN source_channel TEXT NOT NULL DEFAULT ''")
    if "source_party_id" not in note_cols:
        conn.execute("ALTER TABLE notebook_entries ADD COLUMN source_party_id TEXT")
    if "source_label" not in note_cols:
        conn.execute("ALTER TABLE notebook_entries ADD COLUMN source_label TEXT NOT NULL DEFAULT ''")
    if "source_date" not in note_cols:
        conn.execute("ALTER TABLE notebook_entries ADD COLUMN source_date TEXT NOT NULL DEFAULT ''")
    if "topic_tag" not in note_cols:
        conn.execute("ALTER TABLE notebook_entries ADD COLUMN topic_tag TEXT NOT NULL DEFAULT ''")
    if "in_file" not in note_cols:
        conn.execute("ALTER TABLE notebook_entries ADD COLUMN in_file INTEGER NOT NULL DEFAULT 1")
    seen_cols = {row[1] for row in conn.execute("PRAGMA table_info(fingerprint_seen)")}
    if "lineage_key" not in seen_cols:
        conn.execute(
            "ALTER TABLE fingerprint_seen ADD COLUMN lineage_key TEXT NOT NULL DEFAULT ''"
        )
    if "tool_name" not in seen_cols:
        conn.execute(
            "ALTER TABLE fingerprint_seen ADD COLUMN tool_name TEXT NOT NULL DEFAULT ''"
        )
    conn.execute("INSERT OR IGNORE INTO claim_channel (channel) VALUES ('web')")


def apply_v15(conn: sqlite3.Connection) -> None:
    """The turn that first created the note. Older rows stay blank."""
    note_cols = {row[1] for row in conn.execute("PRAGMA table_info(notebook_entries)")}
    if "save_turn_id" not in note_cols:
        conn.execute(
            "ALTER TABLE notebook_entries ADD COLUMN save_turn_id TEXT NOT NULL DEFAULT ''"
        )


def apply_v13(conn: sqlite3.Connection) -> None:
    """Whether the outside check ran for this note. Old rows count as checked."""
    note_cols = {row[1] for row in conn.execute("PRAGMA table_info(notebook_entries)")}
    if "check_ran" not in note_cols:
        conn.execute(
            "ALTER TABLE notebook_entries ADD COLUMN check_ran INTEGER NOT NULL DEFAULT 1"
        )


def apply_v12(conn: sqlite3.Connection) -> None:
    """Which sessions shared a lineage when the hash was captured.

    root_at_capture is not rewritten when a later read sees a different parent.
    """
    conn.execute(
        "CREATE TABLE IF NOT EXISTS fingerprint_membership ("
        "session_id TEXT PRIMARY KEY, "
        "root_at_capture TEXT NOT NULL, "
        "captured_at TEXT NOT NULL)"
    )


def apply_v11(conn: sqlite3.Connection) -> None:
    """The key id that signed each blob. Old rows are not re-signed."""
    seen_cols = {row[1] for row in conn.execute("PRAGMA table_info(fingerprint_seen)")}
    if "key_id" not in seen_cols:
        conn.execute("ALTER TABLE fingerprint_seen ADD COLUMN key_id TEXT NOT NULL DEFAULT ''")


def apply_v10(conn: sqlite3.Connection) -> None:
    """One keyed signature blob per fingerprint. Old shingle rows are not converted."""
    seen_cols = {row[1] for row in conn.execute("PRAGMA table_info(fingerprint_seen)")}
    if "signature_blob" not in seen_cols:
        conn.execute("ALTER TABLE fingerprint_seen ADD COLUMN signature_blob BLOB")


def apply_v8(conn: sqlite3.Connection) -> None:
    """Notebook entries, render pairs, and bound confirms. Temporary until T7."""
    # P11-T6: notebook text stays in the store until T7 decides the leftovers.
    store_mod = _store_module()
    store_mod.execute_statements(conn, _V8_DDL)
    cols = {row[1] for row in conn.execute("PRAGMA table_info(suppression)")}
    if "name_key" not in cols:
        conn.execute("ALTER TABLE suppression ADD COLUMN name_key TEXT")


def apply_v6(conn: sqlite3.Connection) -> None:
    """Fingerprint tables. Hashes only. Does not copy message text."""
    # P11-T4: seen row and shingle hashes. Text is not a column.
    store_mod = _store_module()
    store_mod.execute_statements(conn, _V6_DDL)
    seen_cols = {row[1] for row in conn.execute("PRAGMA table_info(fingerprint_seen)")}
    if "turn_id" not in seen_cols:
        conn.execute("ALTER TABLE fingerprint_seen ADD COLUMN turn_id TEXT NOT NULL DEFAULT ''")
    batch_cols = {row[1] for row in conn.execute("PRAGMA table_info(claim_batches)")}
    if "turn_ref" not in batch_cols:
        conn.execute("ALTER TABLE claim_batches ADD COLUMN turn_ref TEXT")


def apply_v5(conn: sqlite3.Connection) -> None:
    """Add the claim tables. Does not read or copy facts."""
    # P11-T2: one claim row per record. Record state is the only field later code updates.
    store_mod = _store_module()
    store_mod.execute_statements(conn, _V5_DDL)
    _seed(conn)


def _seed(conn: sqlite3.Connection) -> None:
    if _seed_fails:
        raise RuntimeError("v5 seed failed")
    # P11-T2: relations and conditions stay separate tuples and share one lookup.
    for predicate in vocabulary.STORED_PREDICATES:
        conn.execute(
            "INSERT OR IGNORE INTO claim_predicate (predicate, stored, class) "
            "VALUES (?, 1, 'relation')",
            (predicate,),
        )
    for predicate in vocabulary.CONDITIONS:
        conn.execute(
            "INSERT OR IGNORE INTO claim_predicate (predicate, stored, class) "
            "VALUES (?, 1, 'condition')",
            (predicate,),
        )
    for kind in vocabulary.CLAIM_KINDS:
        conn.execute(
            "INSERT OR IGNORE INTO claim_kind (kind) VALUES (?)",
            (kind,),
        )
    for channel in vocabulary.CLAIM_CHANNELS:
        conn.execute(
            "INSERT OR IGNORE INTO claim_channel (channel) VALUES (?)",
            (channel,),
        )
    for code in vocabulary.INDEPENDENCE_EVIDENCE:
        conn.execute(
            "INSERT OR IGNORE INTO claim_evidence (code) VALUES (?)",
            (code,),
        )
