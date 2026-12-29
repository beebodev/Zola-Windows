"""SQLite store, migrations, and connection helpers for zola_memory (P6-D03)."""

from __future__ import annotations

import logging
import os
import re
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Sequence, Tuple

try:
    from . import identity
    from . import log as memlog
    from . import vocabulary
    from .world import claim_schema
except ImportError:  # P6-STORE: flat unittest discover top — P6-D03
    import identity
    import log as memlog
    import vocabulary
    from world import claim_schema

# P6-STORE: locks keyed by id(conn) — Connection rejects attributes / weakrefs — P6-D03
# P11-T0: every connection also shares one process lock. Order is process lock,
# then the per-connection lock. A second forget waits for the marker outside
# both locks. Writers do not wait on the marker; they take the process lock.
_CONN_LOCKS: Dict[int, threading.RLock] = {}
_CONN_LOCKS_GUARD = threading.Lock()
_PROCESS_LOCK = threading.RLock()
_PROCESS_DEPTH = threading.local()
_LOCK_DEPTH = threading.local()
_FORGET_IN_PROGRESS = False
_FORGET_OWNER: Optional[int] = None
_FORGET_CLEARED = threading.Event()
_FORGET_CLEARED.set()
# A memory read that sees a forget in progress waits this long, then gives up.
FORGET_READ_WAIT_SECONDS = 2.0
_NOTED_READ_GENERATION = threading.local()
_LOCK_HOLD_SAMPLES: Optional[List[float]] = None
_MARKER_WAIT_HOOK = None
# Same key as forget.META_CONSOLIDATION_GENERATION. store does not import forget.
_META_CONSOLIDATION_GENERATION = "consolidation_generation"

# P6-STORE: schema and path constants — P6-D03
SCHEMA_VERSION = 15
DB_DIRNAME = "zola_memory"
DB_FILENAME = "zola_memory.db"
META_SCHEMA_VERSION = "schema_version"
META_FILES_SHA256 = "files_sha256"
# MEMFILE-GUARD: one-shot, content-free "tell the speaker" flag. Not a copy of the notebook.
META_NOTEBOOK_NOTICE = "notebook_notice_pending"
# Set once when a new database finds an old seal and we refuse to index the files.
META_NOTEBOOK_REBUILD_HELD = "notebook_rebuild_held"
# Content-free fingerprint beside the database. Survives a database rebuild.
# Not fact text: forget must not delete it, or a wiped index would look like a first import.
SEAL_FILENAME = "notebook.sha256"
# Written only after a notebook import commits. The seal is not this marker:
# builds before the import write the seal too.
IMPORT_MARKER_FILENAME = "notebook.imported"
META_LAST_INTERACTION_AT = "last_interaction_at"
META_PENDING_ERASURES = "pending_erasures"
# P6-EPISODES: cross-process consolidator lease — P6-D04
META_CONSOLIDATE_LEASE_OWNER = "consolidate_lease_owner"
META_CONSOLIDATE_LEASE_EXPIRES_AT = "consolidate_lease_expires_at"
# P6-EPISODES: deferred G-ERASE physical sanitize when TRUNCATE busy — P6-D04
META_SANITIZE_PENDING = "sanitize_pending"
META_FTS_SECURE_DELETE = "fts_secure_delete"
FTS_TABLES = ("facts_fts", "episodes_fts", "entities_fts")

ENTRY_DELIMITER = "\n§\n"
TARGET_USER = "user"
TARGET_MEMORY = "memory"
STATE_ACTIVE = "active"
STATE_SUPERSEDED = "superseded"
SOURCE_NOTIFY = "notify"
SOURCE_FILE_CHECK = "file_check"

_TAG_RE = re.compile(r"^\[([a-z]+)\]\s*")


def db_path(hermes_home: Path) -> Path:
    return Path(hermes_home) / DB_DIRNAME / DB_FILENAME


def fts5_available() -> bool:
    """Return True when this runtime's sqlite3 can create an FTS5 table."""
    try:
        conn = sqlite3.connect(":memory:")
        try:
            conn.execute("CREATE VIRTUAL TABLE _zola_fts_probe USING fts5(x)")
            return True
        finally:
            conn.close()
    except Exception:
        return False


def normalize_entry(text: str) -> str:
    """Match Hermes MemoryStore strip semantics for set membership."""
    return (text or "").strip()


def parse_entries(raw: str) -> list[str]:
    """Split on the full ``\\n§\\n`` delimiter; strip; drop empties."""
    return [e for e in (normalize_entry(x) for x in (raw or "").split(ENTRY_DELIMITER)) if e]


def extract_tag(text: str) -> Optional[str]:
    match = _TAG_RE.match(text or "")
    return match.group(1) if match else None


def open_store(hermes_home: Path) -> sqlite3.Connection:
    path = db_path(hermes_home)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    # P6-EPISODES: G-ERASE — overwrite deleted content on page reuse — P6-D04
    conn.execute("PRAGMA secure_delete=ON")
    secure_row = conn.execute("PRAGMA secure_delete").fetchone()
    secure_val = int(secure_row[0]) if secure_row else -1
    # P6-STORE: one RLock per connection for all DB use — P6-D03
    with _CONN_LOCKS_GUARD:
        _CONN_LOCKS[id(conn)] = threading.RLock()
    with locked(conn):
        migrate(conn)
        fts_sd = enable_fts_secure_delete(conn)
        meta_set(conn, META_FTS_SECURE_DELETE, "1" if fts_sd else "0")
        conn.commit()
    memlog.write_event(
        memlog.LOG_EVENT_STORE_OPEN,
        pid=os.getpid(),
        secure_delete=secure_val,
        sqlite_version=sqlite3.sqlite_version,
        fts_secure_delete=fts_sd,
    )
    return conn


def enable_fts_secure_delete(conn: sqlite3.Connection) -> bool:
    """Enable FTS5 secure-delete on all episode/fact FTS tables (SQLite 3.44+)."""
    for table in FTS_TABLES:
        try:
            conn.execute(
                f"INSERT INTO {table}({table}, rank) VALUES('secure-delete', 1)"
            )
        except sqlite3.Error:
            return False
    return True


def fts_secure_delete_active(conn: sqlite3.Connection) -> bool:
    return (meta_get(conn, META_FTS_SECURE_DELETE) or "") == "1"


def _connection_lock(conn: sqlite3.Connection) -> threading.RLock:
    key = id(conn)
    with _CONN_LOCKS_GUARD:
        lock = _CONN_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _CONN_LOCKS[key] = lock
        return lock


@contextmanager
def _process_held() -> Iterator[None]:
    _PROCESS_LOCK.acquire()
    _PROCESS_DEPTH.n = getattr(_PROCESS_DEPTH, "n", 0) + 1
    try:
        yield
    finally:
        _PROCESS_DEPTH.n -= 1
        _PROCESS_LOCK.release()


def process_lock_held_by_current_thread() -> bool:
    """True while this thread holds the process lock. Race tests read this."""
    return getattr(_PROCESS_DEPTH, "n", 0) > 0


def forget_owned_by_current_thread() -> bool:
    """True on the thread that set the forget-in-progress marker."""
    return _FORGET_OWNER is not None and _FORGET_OWNER == threading.get_ident()


def forget_in_progress() -> bool:
    """True while some thread owns the forget-in-progress marker."""
    with _process_held():
        return _FORGET_IN_PROGRESS


def set_marker_wait_hook_for_tests(hook) -> None:
    """Called on a thread that is about to wait for another forget. None clears it.

    The hook runs outside every lock. It must not take the process lock.
    """
    global _MARKER_WAIT_HOOK
    _MARKER_WAIT_HOOK = hook


def mark_forget_started() -> None:
    """Take the marker. If another thread holds it, wait outside every lock.

    The wait does not overwrite that thread's marker. Forgets run one at a time.
    """
    global _FORGET_IN_PROGRESS, _FORGET_OWNER
    while True:
        with _process_held():
            if not _FORGET_IN_PROGRESS or _FORGET_OWNER == threading.get_ident():
                _FORGET_IN_PROGRESS = True
                _FORGET_OWNER = threading.get_ident()
                _FORGET_CLEARED.clear()
                return
        hook = _MARKER_WAIT_HOOK
        if hook is not None:
            hook()
        _FORGET_CLEARED.wait()


def mark_forget_finished() -> None:
    """Clear the marker. Only the thread that set it can clear it."""
    global _FORGET_IN_PROGRESS, _FORGET_OWNER
    with _process_held():
        if _FORGET_OWNER is not None and _FORGET_OWNER != threading.get_ident():
            return
        _FORGET_IN_PROGRESS = False
        _FORGET_OWNER = None
        _FORGET_CLEARED.set()


def _generation(conn: sqlite3.Connection) -> int:
    """Read consolidation_generation without leaving a transaction open."""
    with locked(conn):
        started = not conn.in_transaction
        try:
            row = conn.execute(
                "SELECT value FROM meta WHERE key = ?",
                (_META_CONSOLIDATION_GENERATION,),
            ).fetchone()
        finally:
            if started and conn.in_transaction:
                conn.rollback()
    if not row or row[0] is None:
        return 0
    try:
        return int(row[0])
    except (TypeError, ValueError):
        return 0


def gate_memory_read(conn: sqlite3.Connection) -> Optional[int]:
    """Generation a read may use, or None when the read must return no memory.

    If a forget is in progress, wait up to FORGET_READ_WAIT_SECONDS. The wait
    does not hold the process lock. After the wait, None means the marker is
    still set or the generation moved.
    """
    with _process_held():
        start = _generation(conn)
        if not _FORGET_IN_PROGRESS:
            return start
    if not _FORGET_CLEARED.wait(FORGET_READ_WAIT_SECONDS):
        return None
    with _process_held():
        if _FORGET_IN_PROGRESS or _generation(conn) != start:
            return None
        return _generation(conn)


def memory_read_stale(conn: sqlite3.Connection, generation: Optional[int]) -> bool:
    """True when a snapshotted read must be discarded."""
    if generation is None:
        return True
    with _process_held():
        if _FORGET_IN_PROGRESS and threading.get_ident() != _FORGET_OWNER:
            return True
        return _generation(conn) != generation


def note_read_generation(generation: Optional[int]) -> None:
    """Remember the generation a read on this thread just used."""
    _NOTED_READ_GENERATION.value = generation


def noted_read_generation() -> Optional[int]:
    return getattr(_NOTED_READ_GENERATION, "value", None)


def set_lock_hold_samples_for_tests(samples: Optional[List[float]]) -> None:
    """Record process-lock hold seconds into samples. None turns it off."""
    global _LOCK_HOLD_SAMPLES
    _LOCK_HOLD_SAMPLES = samples


def _record_hold(seconds: float) -> None:
    samples = _LOCK_HOLD_SAMPLES
    if samples is not None:
        samples.append(seconds)


@contextmanager
def hold_process_lock() -> Iterator[None]:
    """One hold of the process lock. Local work only; never across network."""
    with _process_held():
        started = time.perf_counter()
        try:
            yield
        finally:
            _record_hold(time.perf_counter() - started)


@contextmanager
def locked(
    conn: sqlite3.Connection,
    *,
    respect_forget: bool = True,
) -> Iterator[sqlite3.Connection]:
    """Hold the process lock, then this connection's lock.

    Writers do not wait on the forget marker. Cascade and the notebook sweep
    already share one hold of this lock, so a writer blocks only for that
    hold. respect_forget is accepted so a read can say it uses
    gate_memory_read instead; it does not add a wait. A read that sees the
    marker waits at most FORGET_READ_WAIT_SECONDS inside gate_memory_read.

    The outermost hold finishes a transaction that began during that hold
    before it releases the lock. A nested hold leaves that transaction to
    the outer hold.
    """
    del respect_forget
    conn_lock = _connection_lock(conn)
    with _process_held():
        with conn_lock:
            started = time.perf_counter()
            depth = getattr(_LOCK_DEPTH, "n", 0)
            _LOCK_DEPTH.n = depth + 1
            outer = depth == 0
            started_txn = False
            if outer:
                try:
                    started_txn = not bool(conn.in_transaction)
                except sqlite3.Error:
                    started_txn = False
            try:
                yield conn
            except Exception:
                if outer and started_txn:
                    _finish_outer_transaction(conn, commit=False)
                raise
            else:
                if outer and started_txn:
                    _finish_outer_transaction(conn, commit=True)
            finally:
                _LOCK_DEPTH.n = depth
                _record_hold(time.perf_counter() - started)


def _finish_outer_transaction(conn: sqlite3.Connection, *, commit: bool) -> None:
    """Commit or roll back a transaction that is still open on this hold."""
    try:
        open_txn = bool(conn.in_transaction)
    except sqlite3.Error:
        return
    if not open_txn:
        return
    if commit:
        conn.commit()
    else:
        conn.rollback()


def release_lock(conn: sqlite3.Connection) -> None:
    """Drop the lock entry when a connection is closed."""
    with _CONN_LOCKS_GUARD:
        _CONN_LOCKS.pop(id(conn), None)


def execute_statements(conn: sqlite3.Connection, script: str) -> None:
    """Run each statement inside the caller's transaction.

    sqlite3.executescript commits first, which would publish a half-applied
    migration.
    """
    # P11-T2: a statement ends only when sqlite3.complete_statement says so,
    # so a CASE end or a semicolon in a comment stays inside the statement.
    for statement in _split_sql(script):
        conn.execute(statement)


def _split_sql(script: str) -> list[str]:
    statements: list[str] = []
    buf = ""
    for line in script.splitlines(keepends=True):
        buf += line
        if sqlite3.complete_statement(buf):
            statement = buf.strip()
            if statement:
                statements.append(statement)
            buf = ""
    tail = buf.strip()
    if tail:
        statements.append(tail)
    return statements


def migrate(conn: sqlite3.Connection) -> None:
    """Apply migrations inside BEGIN IMMEDIATE. Fail closed on unknown future version."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS meta ("
            "  key TEXT PRIMARY KEY,"
            "  value TEXT NOT NULL"
            ")"
        )
        row = conn.execute(
            "SELECT value FROM meta WHERE key = ?",
            (META_SCHEMA_VERSION,),
        ).fetchone()
        current = int(row["value"]) if row else 0
        if current > SCHEMA_VERSION:
            raise RuntimeError(
                f"zola_memory schema_version {current} newer than supported {SCHEMA_VERSION}"
            )
        if current < 1:
            _migrate_v1(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "1"),
            )
            conn.execute(
                "INSERT OR IGNORE INTO meta (key, value) VALUES (?, ?)",
                (META_PENDING_ERASURES, "[]"),
            )
            conn.execute(
                "INSERT OR IGNORE INTO meta (key, value) VALUES (?, ?)",
                (META_FILES_SHA256, ""),
            )
            conn.execute(
                "INSERT OR IGNORE INTO meta (key, value) VALUES (?, ?)",
                (META_LAST_INTERACTION_AT, ""),
            )
            current = 1
        if current < 2:
            _migrate_v2(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "2"),
            )
            current = 2
        if current < 3:
            _migrate_v3(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "3"),
            )
            current = 3
        if current < 4:
            identity.apply_v4(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "4"),
            )
            current = 4
        if current < 5:
            # P11-T2: claim tables. Forward only. Callers still use facts until T6.
            claim_schema.apply_v5(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "5"),
            )
            current = 5
        if current < 6:
            # P11-T4: fingerprint hashes. No message text.
            claim_schema.apply_v6(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "6"),
            )
            current = 6
        if current < 7:
            # P11-T5: the turn a fact was saved in. Nullable for facts already stored.
            claim_schema.apply_v7(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "7"),
            )
            current = 7
        if current < 8:
            # P11-T6: notebook entries are a temporary store until T7 converts them.
            claim_schema.apply_v8(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "8"),
            )
            current = 8
        if current < 9:
            # P11-T7: source, topic, and lineage. Nothing is converted.
            claim_schema.apply_v9(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "9"),
            )
            current = 9
        if current < 10:
            # P11-T7: keyed signature blob. Old shingle rows stay until they expire.
            claim_schema.apply_v10(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "10"),
            )
            current = 10
        if current < 11:
            # P11-T7: which key signed each blob. A different key stays unknown.
            claim_schema.apply_v11(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "11"),
            )
            current = 11
        if current < 12:
            # P11-T7: membership recorded at capture. Hashes are not deleted by age.
            claim_schema.apply_v12(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "12"),
            )
            current = 12
        if current < 13:
            # A note kept when the outside check could not run.
            claim_schema.apply_v13(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "13"),
            )
            current = 13
        if current < 14:
            # After-reply save jobs. The words stay on the pending turn.
            conn.execute(
                "CREATE TABLE IF NOT EXISTS after_saves ("
                "  pending_id TEXT PRIMARY KEY,"
                "  session_id TEXT NOT NULL,"
                "  state TEXT NOT NULL,"
                "  attempts INTEGER NOT NULL DEFAULT 0,"
                "  coverage TEXT NOT NULL DEFAULT '',"
                "  lineage_key TEXT NOT NULL DEFAULT '',"
                "  turn_id TEXT NOT NULL DEFAULT ''"
                ")"
            )
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "14"),
            )
            current = 14
        if current < 15:
            # Each note names the turn that first created it.
            claim_schema.apply_v15(conn)
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (META_SCHEMA_VERSION, "15"),
            )
        identity._insert_anchors(conn)
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise


def _migrate_v1(conn: sqlite3.Connection) -> None:
    # P6-STORE: Track 2 schema + empty Track 4–5 tables — P6-D01/D03
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS facts (
            id TEXT PRIMARY KEY,
            target TEXT NOT NULL,
            text TEXT NOT NULL,
            tag TEXT,
            state TEXT NOT NULL,
            learned_at TEXT,
            indexed_at TEXT NOT NULL,
            updated_at TEXT,
            superseded_at TEXT,
            source TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_facts_target_state ON facts(target, state);
        CREATE INDEX IF NOT EXISTS idx_facts_state ON facts(state);
        CREATE UNIQUE INDEX IF NOT EXISTS idx_facts_active_text
            ON facts(target, text) WHERE state = 'active';

        CREATE VIRTUAL TABLE IF NOT EXISTS facts_fts USING fts5(
            fact_id UNINDEXED,
            text
        );

        CREATE TABLE IF NOT EXISTS fact_history (
            id TEXT PRIMARY KEY,
            fact_id TEXT NOT NULL,
            text TEXT NOT NULL,
            superseded_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_fact_history_fact_id ON fact_history(fact_id);

        CREATE TABLE IF NOT EXISTS entities (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_entities_name ON entities(name);

        CREATE TABLE IF NOT EXISTS entity_aliases (
            entity_id TEXT NOT NULL,
            alias TEXT NOT NULL,
            PRIMARY KEY (entity_id, alias)
        );
        CREATE INDEX IF NOT EXISTS idx_entity_aliases_alias ON entity_aliases(alias);

        CREATE TABLE IF NOT EXISTS tombstones (
            id TEXT PRIMARY KEY,
            record_kind TEXT NOT NULL,
            erased_at TEXT NOT NULL,
            counts_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS episodes (
            id TEXT PRIMARY KEY,
            summary TEXT,
            significance TEXT,
            event_time TEXT,
            event_time_basis TEXT,
            event_time_evidence TEXT,
            open_items_json TEXT,
            source_session_id TEXT,
            source_turn_start INTEGER,
            source_turn_end INTEGER,
            recorded_at TEXT
        );

        CREATE TABLE IF NOT EXISTS episode_entities (
            episode_id TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            PRIMARY KEY (episode_id, entity_id)
        );

        CREATE TABLE IF NOT EXISTS episode_fact_refs (
            episode_id TEXT NOT NULL,
            fact_id TEXT NOT NULL,
            PRIMARY KEY (episode_id, fact_id)
        );

        CREATE TABLE IF NOT EXISTS pending_turns (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            turn_index INTEGER NOT NULL,
            user_text TEXT,
            assistant_text TEXT,
            user_time TEXT,
            assistant_time TEXT,
            consolidation_generation INTEGER NOT NULL DEFAULT 0,
            forget_hold INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        """
    )


def _migrate_v2(conn: sqlite3.Connection) -> None:
    # P6-EPISODES: FTS, pending dedupe fingerprint, episode source_user_time — P6-D04
    cols = {
        r["name"]
        for r in conn.execute("PRAGMA table_info(pending_turns)").fetchall()
    }
    if "turn_fingerprint" not in cols:
        conn.execute(
            "ALTER TABLE pending_turns ADD COLUMN turn_fingerprint TEXT NOT NULL DEFAULT ''"
        )
    ep_cols = {
        r["name"] for r in conn.execute("PRAGMA table_info(episodes)").fetchall()
    }
    if "source_user_time" not in ep_cols:
        conn.execute("ALTER TABLE episodes ADD COLUMN source_user_time TEXT")
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_pending_dedupe "
        "ON pending_turns(session_id, ifnull(user_time, ''), turn_fingerprint)"
    )
    conn.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS episodes_fts USING fts5("
        "  episode_id UNINDEXED,"
        "  summary"
        ")"
    )
    conn.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS entities_fts USING fts5("
        "  entity_id UNINDEXED,"
        "  name"
        ")"
    )


def _migrate_v3(conn: sqlite3.Connection) -> None:
    """Kind lookup for the existing entities table. Does not rewrite rows."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS entity_kind (kind TEXT PRIMARY KEY)"
    )
    conn.executemany(
        "INSERT OR IGNORE INTO entity_kind (kind) VALUES (?)",
        [(kind,) for kind in vocabulary.ENTITY_TABLE_KINDS],
    )
    conn.execute(
        "CREATE TRIGGER IF NOT EXISTS entities_kind_insert "
        "BEFORE INSERT ON entities "
        "FOR EACH ROW "
        "WHEN NEW.kind NOT IN (SELECT kind FROM entity_kind) "
        "BEGIN SELECT RAISE(ABORT, 'unknown entity kind'); END"
    )
    conn.execute(
        "CREATE TRIGGER IF NOT EXISTS entities_kind_update "
        "BEFORE UPDATE OF kind ON entities "
        "FOR EACH ROW "
        "WHEN NEW.kind NOT IN (SELECT kind FROM entity_kind) "
        "BEGIN SELECT RAISE(ABORT, 'unknown entity kind'); END"
    )


def sanitize_after_erase(
    conn: sqlite3.Connection,
    *,
    fts_tables_touched: Optional[Sequence[str]] = None,
) -> None:
    """G-ERASE: FTS secure-delete/rebuild + WAL TRUNCATE after committed delete.

    Used after cascade erase, every consolidate commit (episodes or zero), and
    forget requests that match nothing (Phase 7-WAL). Must use the same
    connection only — a second connection TRUNCATE while this writer is still
    locked deadlocks file_check / nested erase callers. Always commit afterward
    so an implicit DML transaction cannot nest into later BEGIN IMMEDIATE
    callers (file_check adds). No silent PASSIVE fallback — busy TRUNCATE
    defers via meta.sanitize_pending.
    """
    with locked(conn):
        t0 = time.perf_counter()
        touched = list(fts_tables_touched) if fts_tables_touched else list(FTS_TABLES)
        fts_mode = "secure-delete" if fts_secure_delete_active(conn) else "rebuild"
        fts_ms = 0
        busy, log_frames, checkpointed = -1, -1, -1
        try:
            t_fts = time.perf_counter()
            if fts_mode == "secure-delete":
                for table in FTS_TABLES:
                    try:
                        conn.execute(f"INSERT INTO {table}({table}) VALUES('optimize')")
                    except sqlite3.Error:
                        pass
            else:
                for table in touched:
                    if table not in FTS_TABLES:
                        continue
                    try:
                        conn.execute(f"INSERT INTO {table}({table}) VALUES('rebuild')")
                    except sqlite3.Error:
                        pass
            # Commit FTS DML before TRUNCATE — an open write txn makes checkpoint busy=1
            # even with no second reader (C1 / long-lived single-conn failure mode).
            try:
                conn.commit()
            except sqlite3.Error:
                pass
            fts_ms = int((time.perf_counter() - t_fts) * 1000)
            busy, log_frames, checkpointed = _checkpoint_truncate_or_defer(conn)
        finally:
            try:
                conn.commit()
            except sqlite3.Error:
                pass
            pending = meta_get(conn, META_SANITIZE_PENDING) or "0"
            try:
                secure_row = conn.execute("PRAGMA secure_delete").fetchone()
                secure_val = int(secure_row[0]) if secure_row else -1
            except sqlite3.Error:
                secure_val = -1
            memlog.write_event(
                memlog.LOG_EVENT_SANITIZE_AFTER_ERASE,
                secure_delete=secure_val,
                fts_mode=fts_mode,
                fts_ms=fts_ms,
                checkpoint_busy=busy,
                checkpoint_log=log_frames,
                checkpoint_frames=checkpointed,
                sanitize_pending=pending,
                ok=(busy == 0),
                elapsed_ms=int((time.perf_counter() - t0) * 1000),
            )
            if busy != 0:
                memlog.write_event(
                    memlog.LOG_EVENT_SANITIZE_RETRY,
                    level=logging.WARNING,
                    trigger="sanitize_after_erase",
                    action="defer",
                    checkpoint_busy=busy,
                    checkpoint_log=log_frames,
                    checkpoint_frames=checkpointed,
                    ok=False,
                )


def _checkpoint_truncate_or_defer(
    conn: sqlite3.Connection,
) -> Tuple[int, int, int]:
    """Run wal_checkpoint(TRUNCATE); on busy set sanitize_pending (no PASSIVE)."""
    busy, log_frames, checkpointed = -1, -1, -1
    try:
        conn.execute("PRAGMA busy_timeout=50")
        row = conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if row is not None:
            busy = int(row[0])
            log_frames = int(row[1])
            checkpointed = int(row[2])
    except sqlite3.Error:
        busy = 1
    try:
        meta_set(conn, META_SANITIZE_PENDING, "0" if busy == 0 else "1")
    except sqlite3.Error:
        pass
    return busy, log_frames, checkpointed


def try_pending_sanitize(conn: sqlite3.Connection, *, trigger: str) -> bool:
    """Retry deferred WAL TRUNCATE when meta.sanitize_pending is set."""
    with locked(conn):
        return _try_pending_sanitize_locked(conn, trigger=trigger)


def _try_pending_sanitize_locked(conn: sqlite3.Connection, *, trigger: str) -> bool:
    pending = meta_get(conn, META_SANITIZE_PENDING) or "0"
    if pending != "1":
        return True
    busy, log_frames, checkpointed = _checkpoint_truncate_or_defer(conn)
    try:
        conn.commit()
    except sqlite3.Error:
        pass
    if busy == 0:
        memlog.write_event(
            memlog.LOG_EVENT_SANITIZE_RETRY,
            trigger=trigger,
            action="success",
            checkpoint_busy=busy,
            checkpoint_log=log_frames,
            checkpoint_frames=checkpointed,
            ok=True,
        )
        return True
    memlog.write_event(
        memlog.LOG_EVENT_SANITIZE_RETRY,
        level=logging.WARNING,
        trigger=trigger,
        action="retry",
        checkpoint_busy=busy,
        checkpoint_log=log_frames,
        checkpoint_frames=checkpointed,
        ok=False,
    )
    return False


def meta_get(conn: sqlite3.Connection, key: str) -> Optional[str]:
    with locked(conn):
        row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None


def meta_set(conn: sqlite3.Connection, key: str, value: str) -> None:
    with locked(conn):
        conn.execute(
            "INSERT INTO meta (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def memories_dir(hermes_home: Path) -> Path:
    return Path(hermes_home) / "memories"


def notebook_seal_path(hermes_home: Path) -> Path:
    return Path(hermes_home) / DB_DIRNAME / SEAL_FILENAME


def notebook_seal_present(hermes_home: Path) -> bool:
    """True when a previous legitimate write left a hash file. The hash is not read here."""
    path = notebook_seal_path(hermes_home)
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def notebook_import_marker_path(hermes_home: Path) -> Path:
    return Path(hermes_home) / DB_DIRNAME / IMPORT_MARKER_FILENAME


def notebook_import_committed(hermes_home: Path) -> bool:
    """True only after an import of the files and the active facts has committed."""
    path = notebook_import_marker_path(hermes_home)
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def write_notebook_import_marker(hermes_home: Path) -> None:
    """Mark the import done. Call this only after that import has committed."""
    path = notebook_import_marker_path(hermes_home)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text("1\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def write_notebook_seal(hermes_home: Path, digest: str) -> None:
    """Store the content-free fingerprint next to the database. No notebook text."""
    path = notebook_seal_path(hermes_home)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(
        "%s.%s.%s.tmp" % (path.name, os.getpid(), threading.get_ident())
    )
    tmp.write_text(digest + "\n", encoding="utf-8", newline="\n")
    last = None
    for attempt in range(8):
        try:
            os.replace(tmp, path)
            return
        except OSError as exc:
            last = exc
            time.sleep(0.01 * (attempt + 1))
    try:
        tmp.unlink()
    except OSError:
        pass
    raise last


def read_memory_file(path: Path) -> Tuple[str, bool]:
    """Return (text, ok). Missing file → ("", True). Read-only."""
    if not path.exists():
        return "", True
    try:
        return path.read_text(encoding="utf-8-sig"), True
    except (OSError, UnicodeDecodeError):
        return "", False


def combined_files_sha256(hermes_home: Path) -> str:
    import hashlib

    mem = memories_dir(hermes_home)
    user_raw, _ = read_memory_file(mem / "USER.md")
    memory_raw, _ = read_memory_file(mem / "MEMORY.md")
    # P6-STORE: hash raw decoded text bytes (utf-8) for cheap drift detection — P6-D01
    h = hashlib.sha256()
    h.update(user_raw.encode("utf-8"))
    h.update(b"\0")
    h.update(memory_raw.encode("utf-8"))
    return h.hexdigest()
