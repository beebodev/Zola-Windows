"""Notify mirror and file-check fact index (P6-D01/D06)."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple  # Any used for optional provider

try:
    from . import forget, log as memlog, store, time_context
except ImportError:  # P6-STORE: flat unittest discover top — P6-D03
    import forget
    import log as memlog
    import store
    import time_context

# P6-STORE: reason strings for erase — P6-D06
REASON_REMOVE = forget.ERASE_REASON_REMOVE
REASON_FORGET_INTENT = forget.ERASE_REASON_FORGET_INTENT
REASON_FILE_CHECK = forget.ERASE_REASON_FILE_CHECK
REASON_PENDING_RETRY = forget.ERASE_REASON_PENDING_RETRY


def _utc_now() -> str:
    return time_context.utc_stamp()


def _find_unique_active(
    conn: sqlite3.Connection, target: str, old_text: str
) -> Tuple[Optional[str], bool]:
    """Return (fact_id, ambiguous) using Hermes substring uniqueness rules."""
    needle = store.normalize_entry(old_text)
    if not needle:
        return None, False
    rows = conn.execute(
        "SELECT id, text FROM facts WHERE target = ? AND state = ?",
        (target, store.STATE_ACTIVE),
    ).fetchall()
    matches = [r for r in rows if needle in r["text"]]
    if not matches:
        return None, False
    distinct = {r["text"] for r in matches}
    if len(distinct) > 1:
        return None, True
    return matches[0]["id"], False


def handle_memory_write(
    conn: sqlite3.Connection,
    hermes_home: Path,
    *,
    action: str,
    target: str,
    content: str,
    metadata: Optional[Dict[str, Any]],
    user_message: str,
    provider: Any = None,
) -> None:
    """Mirror a notified memory-tool write."""
    with store.locked(conn):
        tgt = store.TARGET_USER if target == "user" else store.TARGET_MEMORY
        meta = dict(metadata or {})
        action = (action or "").strip().lower()

        if action == "add":
            _notify_add(
                conn,
                hermes_home,
                tgt,
                content,
                save_session_id=meta.get("save_session_id"),
                save_turn_index=meta.get("save_turn_index"),
            )
        elif action == "replace":
            _notify_replace(
                conn,
                hermes_home,
                tgt,
                content,
                meta.get("old_text"),
                user_message,
                provider=provider,
                save_session_id=meta.get("save_session_id"),
                save_turn_index=meta.get("save_turn_index"),
            )
        elif action == "remove":
            _notify_remove(
                conn,
                hermes_home,
                tgt,
                content,
                meta.get("old_text"),
                provider=provider,
            )
        # Hermes has already written the file. Record that hash now, and if a
        # concurrent check restored over the write, put the index back on disk.
        seal_after_tool_write(conn, hermes_home)


def _notify_add(
    conn: sqlite3.Connection,
    hermes_home: Path,
    target: str,
    content: str,
    *,
    save_session_id: Optional[str] = None,
    save_turn_index: Optional[int] = None,
) -> None:
    text = store.normalize_entry(content)
    if not text:
        return
    now = _utc_now()
    fact_id = forget.new_id()
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "INSERT INTO facts (id, target, text, tag, state, learned_at, indexed_at, "
            "updated_at, superseded_at, source, save_session_id, save_turn_index) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?, ?)",
            (
                fact_id,
                target,
                text,
                store.extract_tag(text),
                store.STATE_ACTIVE,
                now,
                now,
                store.SOURCE_NOTIFY,
                save_session_id or None,
                save_turn_index,
            ),
        )
        conn.execute(
            "INSERT INTO facts_fts (fact_id, text) VALUES (?, ?)",
            (fact_id, text),
        )
        conn.execute("COMMIT")
        memlog.write_event(
            memlog.LOG_EVENT_FACT_ADD,
            fact_id=fact_id,
            target=target,
            source=store.SOURCE_NOTIFY,
        )
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        # P6-STORE: uniqueness/constraint conflict → full file check, no guess — P6-D06
        _unmatched_fallback(conn, hermes_home, event_note="add_conflict")


def _notify_replace(
    conn: sqlite3.Connection,
    hermes_home: Path,
    target: str,
    content: str,
    old_text: Optional[str],
    user_message: str,
    *,
    provider: Any = None,
    save_session_id: Optional[str] = None,
    save_turn_index: Optional[int] = None,
) -> None:
    new_text = store.normalize_entry(content)
    old = store.normalize_entry(old_text or "")
    if not new_text or not old:
        _unmatched_fallback(conn, hermes_home, event_note="replace_empty")
        return

    fact_id, ambiguous = _find_unique_active(conn, target, old)
    if fact_id is None or ambiguous:
        _unmatched_fallback(conn, hermes_home, event_note="replace_unmatched")
        return

    if forget.has_forget_intent(user_message):
        ok = forget.erase_fact(conn, fact_id, reason=REASON_FORGET_INTENT)
        # P6-FORGET: D2 — notify forget path marks the turn; file-check does not — P6-D06
        forget.mark_after_notify_cascade(provider, ok=ok)
        # The new text arrived through the memory tool. The file is that write.
        run_file_check(conn, hermes_home, force=True, adopt=True)
        return

    now = _utc_now()
    hist_id = forget.new_id()
    try:
        conn.execute("BEGIN IMMEDIATE")
        old_row = conn.execute(
            "SELECT text FROM facts WHERE id = ?",
            (fact_id,),
        ).fetchone()
        if old_row is None:
            conn.execute("ROLLBACK")
            _unmatched_fallback(conn, hermes_home, event_note="replace_missing")
            return
        conn.execute(
            "INSERT INTO fact_history (id, fact_id, text, superseded_at) VALUES (?, ?, ?, ?)",
            (hist_id, fact_id, old_row["text"], now),
        )
        # P11-T5: a replace through the memory tool is a new save of this text.
        conn.execute(
            "UPDATE facts SET text = ?, tag = ?, updated_at = ?, source = ?, "
            "save_session_id = ?, save_turn_index = ? WHERE id = ?",
            (
                new_text,
                store.extract_tag(new_text),
                now,
                store.SOURCE_NOTIFY,
                save_session_id or None,
                save_turn_index,
                fact_id,
            ),
        )
        conn.execute("DELETE FROM facts_fts WHERE fact_id = ?", (fact_id,))
        conn.execute(
            "INSERT INTO facts_fts (fact_id, text) VALUES (?, ?)",
            (fact_id, new_text),
        )
        conn.execute("COMMIT")
        memlog.write_event(
            memlog.LOG_EVENT_FACT_REPLACE,
            fact_id=fact_id,
            target=target,
            history=1,
        )
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        _unmatched_fallback(conn, hermes_home, event_note="replace_conflict")


def _notify_remove(
    conn: sqlite3.Connection,
    hermes_home: Path,
    target: str,
    content: str,
    old_text: Optional[str],
    *,
    provider: Any = None,
) -> None:
    needle = store.normalize_entry(old_text or content or "")
    if not needle:
        return
    fact_id, ambiguous = _find_unique_active(conn, target, needle)
    if fact_id is None or ambiguous:
        # P6-STORE: exact-text erase + full file check (fail closed) — P6-D06
        rows = conn.execute(
            "SELECT id FROM facts WHERE target = ? AND state = ? AND text = ?",
            (target, store.STATE_ACTIVE, needle),
        ).fetchall()
        any_ok = False
        for row in rows:
            ok = forget.erase_fact(conn, row["id"], reason=REASON_REMOVE)
            any_ok = any_ok or ok
            if provider is not None:
                forget.end_hold_if_candidate_removed(provider, row["id"])
        # P6-FORGET: D2 — notification remove marks the turn (not file-check) — P6-D06
        forget.mark_after_notify_cascade(provider, ok=any_ok)
        _unmatched_fallback(conn, hermes_home, event_note="remove_unmatched")
        # P6-EPISODES: sanitize even when remove matched nothing — Phase 7-WAL
        if not any_ok:
            try:
                store.sanitize_after_erase(conn)
            except Exception:
                pass
        return
    ok = forget.erase_fact(conn, fact_id, reason=REASON_REMOVE)
    forget.mark_after_notify_cascade(provider, ok=ok)
    if provider is not None:
        forget.end_hold_if_candidate_removed(provider, fact_id)


def _unmatched_fallback(
    conn: sqlite3.Connection, hermes_home: Path, *, event_note: str
) -> None:
    before = _active_ids(conn)
    result = run_file_check(conn, hermes_home, force=True, adopt=True)
    after = _active_ids(conn)
    erased = len(before - after)
    added = len(after - before)
    memlog.write_event(
        memlog.LOG_EVENT_REPLACE_UNMATCHED,
        note=event_note,
        erased=erased,
        added=added,
        drift=result.get("drift", 0),
    )


def _active_ids(conn: sqlite3.Connection) -> Set[str]:
    return {
        r["id"]
        for r in conn.execute(
            "SELECT id FROM facts WHERE state = ?",
            (store.STATE_ACTIVE,),
        ).fetchall()
    }


# MEMFILE-GUARD: a standalone tell-the speaker note. No notebook text. She chooses the words.
NOTEBOOK_NOTICE = (
    "[Tell the speaker this turn. This is not memory and not a quote.]\n"
    "Tell him, in your own words, that the notebook was changed outside "
    "your memory and put back. Do not quote or describe what was removed."
)

# Sessions whose current turn already included the notice. Cleared at turn end.
_notice_delivered: Set[str] = set()
_notice_lock = threading.Lock()


def _index_entries(
    conn: sqlite3.Connection,
) -> Tuple[Dict[str, List[str]], Set[Tuple[str, str]]]:
    """Active facts except ones forget has already queued to erase."""
    pending = set(forget._load_pending(conn))
    rows = conn.execute(
        "SELECT id, target, text FROM facts WHERE state = ? "
        "ORDER BY COALESCE(learned_at, indexed_at), id",
        (store.STATE_ACTIVE,),
    ).fetchall()
    by_target: Dict[str, List[str]] = {store.TARGET_USER: [], store.TARGET_MEMORY: []}
    keys: Set[Tuple[str, str]] = set()
    for row in rows:
        if row["id"] in pending:
            continue
        target = row["target"]
        text = row["text"]
        if (target, text) in keys:
            continue
        keys.add((target, text))
        if target in by_target:
            by_target[target].append(text)
    return by_target, keys


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".memfile.tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _write_notebook(hermes_home: Path, by_target: Dict[str, List[str]]) -> None:
    mem = store.memories_dir(hermes_home)
    for target, name in (
        (store.TARGET_USER, "USER.md"),
        (store.TARGET_MEMORY, "MEMORY.md"),
    ):
        body = store.ENTRY_DELIMITER.join(by_target.get(target) or [])
        _atomic_write(mem / name, body)


def _store_hash(conn: sqlite3.Connection, hermes_home: Path, digest: str) -> None:
    try:
        conn.execute("BEGIN IMMEDIATE")
        store.meta_set(conn, store.META_FILES_SHA256, digest)
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        return
    try:
        store.write_notebook_seal(hermes_home, digest)
    except Exception:
        pass


def _set_notice(conn: sqlite3.Connection) -> None:
    with _notice_lock:
        _notice_delivered.clear()
    try:
        conn.execute("BEGIN IMMEDIATE")
        store.meta_set(conn, store.META_NOTEBOOK_NOTICE, "1")
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass


def pending_notebook_notice(conn: sqlite3.Connection) -> str:
    """The note when one is waiting. Does not clear it."""
    with store.locked(conn):
        flag = store.meta_get(conn, store.META_NOTEBOOK_NOTICE) or ""
    return NOTEBOOK_NOTICE if flag == "1" else ""


def clear_notice_delivered() -> None:
    with _notice_lock:
        _notice_delivered.clear()


def notice_told_to_someone_else(session_id: str) -> bool:
    """True when another conversation already carried this event."""
    sid = str(session_id or "")
    with _notice_lock:
        return any(item != sid for item in _notice_delivered)


def mark_notice_delivered(session_id: str) -> None:
    sid = str(session_id or "")
    if not sid:
        return
    with _notice_lock:
        _notice_delivered.add(sid)


def finish_notebook_notice(
    session_id: str,
    *,
    completed: bool,
    failed: bool,
    interrupted: bool,
    conn: Optional[sqlite3.Connection],
) -> bool:
    """Clear the note only after a the speaker turn that carried it has finished.

    A failed or interrupted turn leaves the flag set. A turn that never
    carried the note does not clear it.
    """
    sid = str(session_id or "")
    delivered_ok = completed and not failed and not interrupted
    with _notice_lock:
        if sid not in _notice_delivered:
            return False
        if not delivered_ok:
            _notice_delivered.discard(sid)
            return False
        if conn is None:
            return False
        _notice_delivered.discard(sid)
    return consume_notebook_notice(conn)


def consume_notebook_notice(conn: sqlite3.Connection) -> bool:
    """True once per queued event. Clears the flag. No notebook text."""
    with store.locked(conn):
        flag = store.meta_get(conn, store.META_NOTEBOOK_NOTICE) or ""
        if flag != "1":
            return False
        try:
            conn.execute("BEGIN IMMEDIATE")
            store.meta_set(conn, store.META_NOTEBOOK_NOTICE, "0")
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            return False
        return True


def seal_after_tool_write(conn: sqlite3.Connection, hermes_home: Path) -> None:
    """Fingerprint a memory-tool write. Caller holds ``store.locked``.

    Hermes writes the file, then this hook runs. If the file already matches
    the index, record its hash so the next check is not a tamper. If a
    concurrent check restored the previous file in the gap before this hook,
    write the index back out and record that hash. Neither path logs a tamper
    event or copies the text.
    """
    by_target, index_keys = _index_entries(conn)
    file_entries, read_ok = _load_file_entry_set(hermes_home)
    if not read_ok:
        return
    if set(file_entries) != index_keys:
        try:
            _write_notebook(hermes_home, by_target)
        except OSError:
            return
    _store_hash(conn, hermes_home, store.combined_files_sha256(hermes_home))


def memory_tool_result_committed(result: Any) -> bool:
    """True when the memory tool committed a write. Staged approvals did not."""
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except Exception:
            return False
    return (
        isinstance(result, dict)
        and result.get("success") is True
        and result.get("staged") is not True
    )


def note_legitimate_tool_write(conn: sqlite3.Connection, hermes_home: Path) -> None:
    """Index a memory-tool write that did not go through ``on_memory_write``.

    Background review runs with ``skip_memory``, so the provider hook never
    fires. ``/memory approve`` replays through ``apply_memory_pending`` and
    also skips the hook. The file is already the tool's write. Match the index
    to it (``source=notify``) and record the hash. Do not log a tamper event.
    """
    with store.locked(conn):
        file_entries, read_ok = _load_file_entry_set(hermes_home)
        if not read_ok:
            return
        _, index_keys = _index_entries(conn)
        file_keys = set(file_entries)
        if file_keys == index_keys:
            _store_hash(conn, hermes_home, store.combined_files_sha256(hermes_home))
            return
        pending = set(forget._load_pending(conn))
        for target, text in file_keys - index_keys:
            _insert_file_check_fact(conn, target, text, source=store.SOURCE_NOTIFY)
        erase_failures = 0
        rows = conn.execute(
            "SELECT id, target, text FROM facts WHERE state = ?",
            (store.STATE_ACTIVE,),
        ).fetchall()
        for row in rows:
            if row["id"] in pending:
                continue
            if (row["target"], row["text"]) not in file_keys:
                if not forget.erase_fact(conn, row["id"], reason=REASON_REMOVE):
                    erase_failures += 1
        if erase_failures == 0:
            _store_hash(conn, hermes_home, store.combined_files_sha256(hermes_home))


def preview_notebook(conn: sqlite3.Connection, hermes_home: Path) -> Dict[str, Any]:
    """Compare the notebook with the index. Writes nothing: no file, no row, no log."""
    with store.locked(conn):
        file_entries, read_ok = _load_file_entry_set(hermes_home)
        _, index_keys = _index_entries(conn)
        if not read_ok:
            return {
                "would_restore": False,
                "removed": 0,
                "put_back": 0,
                "file_entries": 0,
                "index_entries": len(index_keys),
                "read_error": True,
            }
        file_keys = set(file_entries)
        removed = len(file_keys - index_keys)
        put_back = len(index_keys - file_keys)
        return {
            "would_restore": file_keys != index_keys,
            "removed": removed,
            "put_back": put_back,
            "file_entries": len(file_keys),
            "index_entries": len(index_keys),
            "read_error": False,
        }


def _store_has_history(conn: sqlite3.Connection) -> bool:
    """True when this database has ever held a fact, a tombstone, or an episode."""
    for sql in (
        "SELECT 1 FROM facts LIMIT 1",
        "SELECT 1 FROM tombstones LIMIT 1",
        "SELECT 1 FROM episodes LIMIT 1",
    ):
        if conn.execute(sql).fetchone() is not None:
            return True
    return False


def _hold_rebuilt_store(
    conn: sqlite3.Connection,
    hermes_home: Path,
    *,
    t0: float,
) -> Dict[str, Any]:
    """New database, old seal: do not index the notebook and do not wipe it."""
    import time

    file_entries, read_ok = _load_file_entry_set(hermes_home)
    if not read_ok:
        elapsed = int((time.perf_counter() - t0) * 1000)
        memlog.write_event(
            memlog.LOG_EVENT_FILE_CHECK_READ_ERROR,
            elapsed_ms=elapsed,
            active_count=count_active(conn),
        )
        return {
            "ran": False,
            "read_error": True,
            "skipped_hash_match": False,
            "added": 0,
            "erased": 0,
            "drift": 0,
            "restored": False,
        }
    _, index_keys = _index_entries(conn)
    file_keys = set(file_entries)
    removed = len(file_keys - index_keys)
    missing = len(index_keys - file_keys)
    if file_keys != index_keys and (store.meta_get(conn, store.META_NOTEBOOK_REBUILD_HELD) or "") != "1":
        memlog.write_event(
            memlog.LOG_EVENT_NOTEBOOK_UNEXPECTED,
            restored=False,
            removed=removed,
            put_back=missing,
        )
        try:
            conn.execute("BEGIN IMMEDIATE")
            store.meta_set(conn, store.META_NOTEBOOK_REBUILD_HELD, "1")
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
    elapsed = int((time.perf_counter() - t0) * 1000)
    memlog.write_event(
        memlog.LOG_EVENT_FILE_CHECK,
        ran=True,
        drift=0,
        added=0,
        erased=0,
        erase_failures=0,
        skipped_hash_match=False,
        elapsed_ms=elapsed,
    )
    return {
        "ran": True,
        "skipped_hash_match": False,
        "added": 0,
        "erased": 0,
        "drift": 0,
        "restored": False,
    }


def note_legitimate_render(conn: sqlite3.Connection, hermes_home: Path) -> bool:
    """DQ-1 (b) renderer: call after writing the notebook from this index.

    Seals the fingerprint only when the file matches active facts. Does not
    index anything and does not keep a second copy.
    """
    with store.locked(conn):
        _, index_keys = _index_entries(conn)
        file_entries, read_ok = _load_file_entry_set(hermes_home)
        if not read_ok or set(file_entries) != index_keys:
            return False
        _store_hash(conn, hermes_home, store.combined_files_sha256(hermes_home))
        return True


def _retry_pending(conn: sqlite3.Connection) -> Tuple[int, int]:
    erased = 0
    failures = 0
    for fact_id in list(forget._load_pending(conn)):
        row = conn.execute(
            "SELECT id FROM facts WHERE id = ?", (fact_id,)
        ).fetchone()
        if row is None:
            try:
                conn.execute("BEGIN IMMEDIATE")
                forget._remove_pending_erasure(conn, fact_id)
                conn.execute("COMMIT")
            except Exception:
                try:
                    conn.execute("ROLLBACK")
                except Exception:
                    pass
            continue
        if forget.erase_fact(conn, fact_id, reason=REASON_PENDING_RETRY):
            erased += 1
        else:
            failures += 1
    return erased, failures


def _guard_notebook(
    conn: sqlite3.Connection,
    hermes_home: Path,
    *,
    t0: float,
) -> Dict[str, Any]:
    """File differs from the index: put the index back. Do not adopt the file."""
    import time

    erased, erase_failures = _retry_pending(conn)
    by_target, index_keys = _index_entries(conn)
    file_entries, read_ok = _load_file_entry_set(hermes_home)
    if not read_ok:
        elapsed = int((time.perf_counter() - t0) * 1000)
        memlog.write_event(
            memlog.LOG_EVENT_FILE_CHECK_READ_ERROR,
            elapsed_ms=elapsed,
            active_count=count_active(conn),
        )
        return {
            "ran": False,
            "read_error": True,
            "skipped_hash_match": False,
            "added": 0,
            "erased": erased,
            "drift": 0,
        }
    file_keys = set(file_entries)
    removed = len(file_keys - index_keys)
    missing = len(index_keys - file_keys)
    restored = False
    if file_keys != index_keys:
        try:
            _write_notebook(hermes_home, by_target)
            restored = True
        except OSError:
            restored = False
        memlog.write_event(
            memlog.LOG_EVENT_NOTEBOOK_UNEXPECTED,
            restored=restored,
            removed=removed,
            put_back=missing,
        )
        if restored:
            _set_notice(conn)
            if erase_failures == 0:
                _store_hash(conn, hermes_home, store.combined_files_sha256(hermes_home))
    elif erase_failures == 0:
        _store_hash(conn, hermes_home, store.combined_files_sha256(hermes_home))
    elapsed = int((time.perf_counter() - t0) * 1000)
    memlog.write_event(
        memlog.LOG_EVENT_FILE_CHECK,
        ran=True,
        drift=0,
        added=0,
        erased=erased,
        erase_failures=erase_failures,
        skipped_hash_match=False,
        elapsed_ms=elapsed,
    )
    return {
        "ran": True,
        "skipped_hash_match": False,
        "added": 0,
        "erased": erased,
        "erase_failures": erase_failures,
        "drift": 0,
        "restored": restored,
    }


class _RendererOwnsFiles(Exception):
    """The import marker is set. Release the file-check lock, then render."""

    def __init__(self, erased: int = 0) -> None:
        self.erased = erased


def _render_owned(conn: sqlite3.Connection, hermes_home: Path) -> Dict[str, Any]:
    """The notebook store writes the files. The fact index does not."""
    try:
        from .world import notebook as _notebook
    except ImportError:
        from world import notebook as _notebook
    rendered = _notebook.render(conn, hermes_home)
    return {
        "ran": True,
        "skipped_hash_match": False,
        "added": 0,
        "erased": 0,
        "erase_failures": 0,
        "drift": 0,
        "restored": 1 if rendered.get("ok") else 0,
        "ready": bool(rendered.get("ready")),
    }


def run_file_check(
    conn: sqlite3.Connection,
    hermes_home: Path,
    *,
    force: bool = False,
    adopt: bool = False,
) -> Dict[str, Any]:
    """Compare USER.md / MEMORY.md with the fact index.

    ``adopt=True`` is only for a write that just came through the memory tool:
    the file is that write, and the index catches up. Every other caller treats
    a difference as an outside change: the index is written back and nothing in
    the file is indexed.

    File lines and active facts are imported once. The import marker is
    written only after that import commits. The seal is not the marker.
    After the marker exists the store is the authority: an unknown line is
    copied aside and the file is written back from the store. A rebuilt
    database leaves the seal, so it is not a first import.
    """
    # P11-T6: after cutover a file edit is put back. It is not a fact and not a forget.
    try:
        from .world import notebook as _notebook
    except ImportError:
        from world import notebook as _notebook
    if _notebook.cutover_enabled(hermes_home):
        return _render_owned(conn, hermes_home)
    import time

    try:
        with store.locked(conn):
            t0 = time.perf_counter()
            # P6-EPISODES: retry deferred G-ERASE WAL TRUNCATE — P6-D04
            try:
                store.try_pending_sanitize(conn, trigger="file_check")
            except Exception:
                pass

            # P6-STORE: abort on unreadable existing file — no erases/adds/hash — P6-D01
            file_entries, read_ok = _load_file_entry_set(hermes_home)
            if not read_ok:
                elapsed = int((time.perf_counter() - t0) * 1000)
                memlog.write_event(
                    memlog.LOG_EVENT_FILE_CHECK_READ_ERROR,
                    elapsed_ms=elapsed,
                    active_count=count_active(conn),
                )
                return {
                    "ran": False,
                    "read_error": True,
                    "skipped_hash_match": False,
                    "added": 0,
                    "erased": 0,
                    "drift": 0,
                }

            digest = store.combined_files_sha256(hermes_home)
            pending = forget._load_pending(conn)
            had_fingerprint = bool(store.meta_get(conn, store.META_FILES_SHA256) or "")
            # A new database beside an existing seal has nothing to restore from.
            # Do not index the files, and do not wipe them.
            if (
                not adopt
                and not pending
                and count_active(conn) == 0
                and not _store_has_history(conn)
                and store.notebook_seal_present(hermes_home)
            ):
                return _hold_rebuilt_store(conn, hermes_home, t0=t0)
            # First import: never sealed, and no earlier row of any kind.
            if (
                not adopt
                and not pending
                and not had_fingerprint
                and count_active(conn) == 0
                and not _store_has_history(conn)
                and not store.notebook_seal_present(hermes_home)
            ):
                adopt = True
            # Same shortcut for both paths: the stored hash is a fingerprint of a
            # file that already matched the index (or a memory-tool write).
            if not force:
                prev = store.meta_get(conn, store.META_FILES_SHA256) or ""
                if prev and prev == digest and not pending:
                    elapsed = int((time.perf_counter() - t0) * 1000)
                    memlog.write_event(
                        memlog.LOG_EVENT_FILE_CHECK,
                        ran=False,
                        drift=0,
                        added=0,
                        erased=0,
                        skipped_hash_match=True,
                        elapsed_ms=elapsed,
                    )
                    return {
                        "ran": False,
                        "skipped_hash_match": True,
                        "added": 0,
                        "erased": 0,
                        "drift": 0,
                    }
            if not adopt:
                if not store.notebook_import_committed(hermes_home):
                    imported = _import_lines_the_store_never_had(
                        conn, file_entries, had_fingerprint=had_fingerprint
                    )
                    if imported is False or not _commit_notebook_import(conn, hermes_home):
                        return _refuse_lines_not_in_store()
                if store.notebook_import_committed(hermes_home):
                    # The renderer writes the files. A fact erase that already
                    # failed is still retried, and a failure does not render.
                    erased, erase_failures = _retry_pending(conn)
                    if erase_failures:
                        elapsed = int((time.perf_counter() - t0) * 1000)
                        memlog.write_event(
                            memlog.LOG_EVENT_FILE_CHECK,
                            ran=True,
                            drift=erased,
                            added=0,
                            erased=erased,
                            erase_failures=erase_failures,
                            skipped_hash_match=False,
                            elapsed_ms=elapsed,
                        )
                        return {
                            "ran": True,
                            "skipped_hash_match": False,
                            "added": 0,
                            "erased": erased,
                            "erase_failures": erase_failures,
                            "drift": erased,
                        }
                    raise _RendererOwnsFiles(erased)
                return _refuse_lines_not_in_store()
            # P6-STORE: never hash-skip while pending erasures remain — P6-D06
            if not force:
                prev = store.meta_get(conn, store.META_FILES_SHA256) or ""
                if prev and prev == digest and not pending:
                    elapsed = int((time.perf_counter() - t0) * 1000)
                    memlog.write_event(
                        memlog.LOG_EVENT_FILE_CHECK,
                        ran=False,
                        drift=0,
                        added=0,
                        erased=0,
                        skipped_hash_match=True,
                        elapsed_ms=elapsed,
                    )
                    return {
                        "ran": False,
                        "skipped_hash_match": True,
                        "added": 0,
                        "erased": 0,
                        "drift": 0,
                    }

            active = conn.execute(
                "SELECT id, target, text FROM facts WHERE state = ?",
                (store.STATE_ACTIVE,),
            ).fetchall()

            added = 0
            erased = 0
            erase_failures = 0
            file_keys = set(file_entries.keys())
            active_keys = {(r["target"], r["text"]) for r in active}

            for row in active:
                key = (row["target"], row["text"])
                if key not in file_keys:
                    if forget.erase_fact(conn, row["id"], reason=REASON_FILE_CHECK):
                        erased += 1
                    else:
                        erase_failures += 1

            for fact_id in list(forget._load_pending(conn)):
                row = conn.execute(
                    "SELECT id FROM facts WHERE id = ?", (fact_id,)
                ).fetchone()
                if row is None:
                    try:
                        conn.execute("BEGIN IMMEDIATE")
                        forget._remove_pending_erasure(conn, fact_id)
                        conn.execute("COMMIT")
                    except Exception:
                        try:
                            conn.execute("ROLLBACK")
                        except Exception:
                            pass
                    continue
                if forget.erase_fact(conn, fact_id, reason=REASON_PENDING_RETRY):
                    erased += 1
                else:
                    erase_failures += 1

            # Recompute active keys after erases for adds
            still_active = {
                (r["target"], r["text"])
                for r in conn.execute(
                    "SELECT target, text FROM facts WHERE state = ?",
                    (store.STATE_ACTIVE,),
                ).fetchall()
            }
            for target, text in file_keys - still_active:
                if _insert_file_check_fact(conn, target, text):
                    added += 1

            # P6-STORE: do not advance files_sha256 if any erase failed — P6-D06
            # An empty notebook on a store that has never had a fingerprint is not
            # a legitimate write yet. Leaving the hash blank lets the first real
            # population import. A later empty file, after a real write, is sealed
            # by seal_after_tool_write or by the restore path.
            still_empty = count_active(conn) == 0 and added == 0 and erased == 0
            if erase_failures == 0 and not (still_empty and not had_fingerprint):
                if not _commit_notebook_import(conn, hermes_home):
                    return _refuse_lines_not_in_store()
                _store_hash(conn, hermes_home, digest)

            drift = added + erased
            elapsed = int((time.perf_counter() - t0) * 1000)
            memlog.write_event(
                memlog.LOG_EVENT_FILE_CHECK,
                ran=True,
                drift=drift,
                added=added,
                erased=erased,
                erase_failures=erase_failures,
                skipped_hash_match=False,
                elapsed_ms=elapsed,
            )
            return {
                "ran": True,
                "skipped_hash_match": False,
                "added": added,
                "erased": erased,
                "erase_failures": erase_failures,
                "drift": drift,
            }
    except _RendererOwnsFiles as owned:
        result = _render_owned(conn, hermes_home)
        result["erased"] = owned.erased
        return result


def _aside_unknown_files(
    conn: sqlite3.Connection,
    hermes_home: Path,
    file_entries: Dict[Tuple[str, str], str],
) -> bool | None:
    """Copy a sealed notebook file that holds a line the store does not.

    None when every file line is already active. False when the copy fails:
    the caller must leave the files alone.
    """
    try:
        from .world import notebook as _notebook
    except ImportError:
        from world import notebook as _notebook
    active = {
        (row["target"], row["text"])
        for row in conn.execute(
            "SELECT target, text FROM facts WHERE state = ?",
            (store.STATE_ACTIVE,),
        )
    }
    names = {store.TARGET_USER: "USER.md", store.TARGET_MEMORY: "MEMORY.md"}
    targets = {key[0] for key in file_entries if key not in active}
    if not targets:
        return None
    mem = store.memories_dir(hermes_home)
    for target in targets:
        if not _notebook.copy_file_aside(mem / names[target]):
            return False
    return True


def _refuse_lines_not_in_store() -> Dict[str, Any]:
    memlog.write_event("zola_memory.render_refused", reason="lines_not_in_store")
    return {
        "ran": False,
        "read_error": False,
        "skipped_hash_match": False,
        "added": 0,
        "erased": 0,
        "drift": 0,
        "restored": False,
        "refused": True,
    }


def _commit_notebook_import(conn: sqlite3.Connection, hermes_home: Path) -> bool:
    """Import files and active facts. The marker is written only after the commit."""
    if store.notebook_import_committed(hermes_home):
        return True
    try:
        from .world import notebook_import
    except ImportError:
        from world import notebook_import
    try:
        result = notebook_import.run_import(conn, hermes_home)
    except sqlite3.Error:
        return False
    if not result or result.get("ok") is False:
        return False
    return store.notebook_import_committed(hermes_home)


def _import_lines_the_store_never_had(
    conn: sqlite3.Connection,
    file_entries: Dict[Tuple[str, str], str],
    *,
    had_fingerprint: bool,
) -> bool | None:
    """Import file lines that are not already an active or forgotten fact.

    None when there is nothing to import. False when the import cannot be
    done: the caller must leave the files alone and must not write the marker.
    """
    del had_fingerprint
    try:
        active = {
            (row["target"], row["text"])
            for row in conn.execute(
                "SELECT target, text FROM facts WHERE state = ?",
                (store.STATE_ACTIVE,),
            )
        }
        erased = {
            (row["target"], row["text"])
            for row in conn.execute(
                "SELECT target, text FROM facts WHERE state != ?",
                (store.STATE_ACTIVE,),
            )
        }
    except sqlite3.Error:
        return False
    missing = [key for key in file_entries if key not in active and key not in erased]
    if not missing:
        return None
    for key in missing:
        if not _insert_file_check_fact(conn, key[0], file_entries[key]):
            return False
    return True


def _load_file_entry_set(
    hermes_home: Path,
) -> Tuple[Dict[Tuple[str, str], str], bool]:
    """Map (target, normalized_text) → text. Second value False if a file exists but is unreadable."""
    mem = store.memories_dir(hermes_home)
    out: Dict[Tuple[str, str], str] = {}
    for target, name in (
        (store.TARGET_USER, "USER.md"),
        (store.TARGET_MEMORY, "MEMORY.md"),
    ):
        raw, ok = store.read_memory_file(mem / name)
        if not ok:
            return {}, False
        for entry in store.parse_entries(raw):
            out[(target, entry)] = entry
    return out, True


def _insert_file_check_fact(
    conn: sqlite3.Connection,
    target: str,
    text: str,
    *,
    source: str = store.SOURCE_FILE_CHECK,
) -> bool:
    fact_id = forget.new_id()
    now = _utc_now()
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "INSERT INTO facts (id, target, text, tag, state, learned_at, indexed_at, "
            "updated_at, superseded_at, source) VALUES (?, ?, ?, ?, ?, NULL, ?, NULL, NULL, ?)",
            (
                fact_id,
                target,
                text,
                store.extract_tag(text),
                store.STATE_ACTIVE,
                now,
                source,
            ),
        )
        conn.execute(
            "INSERT INTO facts_fts (fact_id, text) VALUES (?, ?)",
            (fact_id, text),
        )
        conn.execute("COMMIT")
        memlog.write_event(
            memlog.LOG_EVENT_FACT_ADD,
            fact_id=fact_id,
            target=target,
            source=source,
        )
        return True
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        return False


def count_active(conn: sqlite3.Connection) -> int:
    with store.locked(conn):
        return int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM facts WHERE state = ?",
                (store.STATE_ACTIVE,),
            ).fetchone()["c"]
        )


def count_learned_null(conn: sqlite3.Connection) -> int:
    with store.locked(conn):
        return int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM facts WHERE state = ? AND learned_at IS NULL",
                (store.STATE_ACTIVE,),
            ).fetchone()["c"]
        )
