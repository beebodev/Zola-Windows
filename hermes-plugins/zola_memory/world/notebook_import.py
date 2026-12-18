"""One-time import of notebook lines into notebook_entries. Origins are not guessed."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

try:
    from .. import log as memlog
    from .. import store
except ImportError:
    import log as memlog
    import store

try:
    from . import journal
    from . import notebook
except ImportError:
    from world import journal, notebook

_META = "notebook_import_done"


def _origin(source: str) -> str:
    # P11-T6: notify stays notify. Everything else, including a missing row, is unknown.
    if source == store.SOURCE_NOTIFY:
        return "notify"
    return "unknown"


def _write_cutover_marker(home: Path) -> None:
    path = store.db_path(home).parent / "cutover.marker"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text("cutover\n", encoding="utf-8")


def _empty_counts() -> Dict[str, int]:
    return {
        "ok": True,
        "imported": 0,
        "skipped_duplicate": 0,
        "skipped_forgotten": 0,
        "unmapped": 0,
        "notify": 0,
        "unknown": 0,
    }


def run_import(conn: sqlite3.Connection, hermes_home: Path) -> Dict[str, int]:
    # Re-entrant. Render holds this lock and calls import.
    with store.locked(conn):
        return _run_import_locked(conn, hermes_home)


def _run_import_locked(conn: sqlite3.Connection, hermes_home: Path) -> Dict[str, int]:
    home = Path(hermes_home)
    # The seal is not this marker. It is written only after this import commits.
    if store.notebook_import_committed(home):
        _write_cutover_marker(home)
        memlog.write_event("zola_memory.import", ok=True, reason="already", imported=0)
        return _empty_counts()
    skipped_forgotten = 0
    skipped_duplicate = 0
    unmapped = 0
    imported = 0
    counts = {"notify": 0, "unknown": 0}
    journal_path = journal.journal_path(home)
    forgotten_keys = journal.import_keys_to_skip(journal_path)
    mem = store.memories_dir(home)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    # P11-T6: the import rows and the imported marker share one file lock.
    try:
        conn.execute("BEGIN IMMEDIATE")
        forgotten_facts = {
            (str(row["target"]), str(row["text"]))
            for row in conn.execute(
                "SELECT target, text FROM facts WHERE state != ?",
                (store.STATE_ACTIVE,),
            )
        }
        active_facts = [
            (str(row["target"]), str(row["text"]), str(row["source"] or ""))
            for row in conn.execute(
                "SELECT target, text, source FROM facts WHERE state = ?",
                (store.STATE_ACTIVE,),
            )
        ]
        active_pairs = {(target, text) for target, text, _source in active_facts}
        forgotten_facts -= active_pairs
        seen = set()
        for target, name in ((store.TARGET_USER, "USER.md"), (store.TARGET_MEMORY, "MEMORY.md")):
            raw, ok = store.read_memory_file(mem / name)
            if not ok:
                memlog.write_event("zola_memory.import_unmapped", reason="unreadable")
                unmapped += 1
                continue
            for entry in store.parse_entries(raw):
                if entry == notebook.HEADER:
                    continue
                if not notebook.normalize_text(entry):
                    unmapped += 1
                    memlog.write_event("zola_memory.import_unmapped", reason="empty")
                    continue
                key = notebook.import_key(target, entry)
                if key in forgotten_keys or (target, entry) in forgotten_facts:
                    skipped_forgotten += 1
                    continue
                seen.add((target, entry))
                existing = conn.execute(
                    "SELECT id FROM notebook_entries WHERE import_key = ?",
                    (key,),
                ).fetchone()
                if existing is not None:
                    skipped_duplicate += 1
                    continue
                fact = conn.execute(
                    "SELECT source FROM facts WHERE target = ? AND text = ? AND state = ?",
                    (target, entry, store.STATE_ACTIVE),
                ).fetchone()
                origin = _origin(str(fact["source"])) if fact is not None else "unknown"
                counts[origin] = counts.get(origin, 0) + 1
                conn.execute(
                    "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, sensitivity, "
                    "subject_entity_id, name_key, source_item_hash, record_state, supersedes_id, batch_id, "
                    "indexed_at, about_time, save_session_id, save_turn_index, generation) "
                    "VALUES (?, ?, ?, ?, ?, 'ordinary', NULL, NULL, NULL, 'active', NULL, NULL, ?, NULL, NULL, NULL, 0)",
                    (str(uuid.uuid4()), target, entry, key, origin, now),
                )
                imported += 1
        for target, text, source in active_facts:
            if not notebook.normalize_text(text) or text == notebook.HEADER:
                continue
            if (target, text) in seen:
                continue
            key = notebook.import_key(target, text)
            if key in forgotten_keys:
                skipped_forgotten += 1
                continue
            existing = conn.execute(
                "SELECT id FROM notebook_entries WHERE import_key = ?",
                (key,),
            ).fetchone()
            if existing is not None:
                skipped_duplicate += 1
                continue
            origin = _origin(source)
            counts[origin] = counts.get(origin, 0) + 1
            conn.execute(
                "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, sensitivity, "
                "subject_entity_id, name_key, source_item_hash, record_state, supersedes_id, batch_id, "
                "indexed_at, about_time, save_session_id, save_turn_index, generation) "
                "VALUES (?, ?, ?, ?, ?, 'ordinary', NULL, NULL, NULL, 'active', NULL, NULL, ?, NULL, NULL, NULL, 0)",
                (str(uuid.uuid4()), target, text, key, origin, now),
            )
            imported += 1
        store.meta_set(conn, _META, "1")
        conn.commit()
    except sqlite3.Error:
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        failed = _empty_counts()
        failed["ok"] = False
        return failed
    try:
        store.write_notebook_import_marker(home)
    except OSError:
        failed = _empty_counts()
        failed["ok"] = False
        failed["imported"] = imported
        return failed
    memlog.write_event(
        "zola_memory.import",
        ok=True,
        reason="done",
        imported=imported,
        skipped_forgotten=skipped_forgotten,
        skipped_duplicate=skipped_duplicate,
        unmapped=unmapped,
        notify=counts.get("notify", 0),
        unknown=counts.get("unknown", 0),
    )
    _write_cutover_marker(home)
    return {
        "ok": True,
        "imported": imported,
        "skipped_duplicate": skipped_duplicate,
        "skipped_forgotten": skipped_forgotten,
        "unmapped": unmapped,
        "notify": counts.get("notify", 0),
        "unknown": counts.get("unknown", 0),
    }
