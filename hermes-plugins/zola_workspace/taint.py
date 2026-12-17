"""Persisted Workspace taint — content-free session flags (P8-D09)."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Callable, List, Optional, Set


# P8-CONNECT: content-free taint store under HERMES_HOME — P8-D09
STORE_DIR_NAME = "zola_workspace"
TAINT_FILENAME = "taint.sqlite"
TABLE_NAME = "session_taint"
STATE_DB_NAME = "state.db"
LINEAGE_WALK_CAP = 100


def _loaded_memory_module(tail: str):
    """A memory module this process already loaded. Does not import one."""
    import sys

    found = []
    suffix = "." + tail
    for name, mod in list(sys.modules.items()):
        if not (name == tail or (name.endswith(suffix) and "zola_memory" in name)):
            continue
        parent_name, dot, _leaf = name.rpartition(".")
        parent = sys.modules.get(parent_name) if dot else None
        if parent is not None and getattr(parent, "_BOOT_SPENT", False):
            continue
        found.append(mod)
    if len(found) == 1:
        return found[0]
    return None


def _shared_wall_time() -> float:
    """The memory clock. zola_workspace already imports zola_memory from guards."""
    try:
        from hermes_plugins.zola_memory.time_context import wall_timestamp
    except Exception:
        wall_timestamp = None
    if wall_timestamp is None:
        try:
            from zola_memory.time_context import wall_timestamp  # type: ignore
        except Exception:
            wall_timestamp = None
    if wall_timestamp is None:
        module = _loaded_memory_module("time_context")
        wall_timestamp = getattr(module, "wall_timestamp", None) if module is not None else None
    if wall_timestamp is None:
        return time.time()
    return wall_timestamp()


# Injectable path override for tests
_store_path_override: Optional[Path] = None
# Injectable lineage resolver: session_id -> root (or None if unresolved)
_lineage_root_fn: Optional[Callable[[str], Optional[str]]] = None


class LineageLookupError(Exception):
    """state.db unreadable/locked/query failure, or lineage walk cap hit."""


def set_store_path_for_tests(path: Optional[Path]) -> None:
    global _store_path_override
    _store_path_override = path


def reset_store_path_for_tests() -> None:
    set_store_path_for_tests(None)
    set_lineage_root_fn_for_tests(None)


def set_lineage_root_fn_for_tests(fn: Optional[Callable[[str], Optional[str]]]) -> None:
    global _lineage_root_fn
    _lineage_root_fn = fn


def _store_dir() -> Path:
    from hermes_constants import get_hermes_home

    return get_hermes_home() / STORE_DIR_NAME


def store_path() -> Path:
    if _store_path_override is not None:
        return Path(_store_path_override)
    return _store_dir() / TAINT_FILENAME


def _state_db_path() -> Path:
    from hermes_constants import get_hermes_home

    return get_hermes_home() / STATE_DB_NAME


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=5.0)
    conn.execute(
        f"CREATE TABLE IF NOT EXISTS {TABLE_NAME} ("
        "  session_id TEXT PRIMARY KEY NOT NULL,"
        "  first_tainted_at REAL NOT NULL"
        ")"
    )
    conn.commit()
    return conn


def lineage_root(session_id: str) -> Optional[str]:
    """Walk parent_session_id to compression lineage root.

    Returns:
      - the root session id on a normal walk (including a null parent)
      - None if session_id empty or state.db is absent (non-error)

    Raises:
      LineageLookupError on state.db unreadable/locked/query failure, a missing
      sessions row, or walk-cap hit.
    """
    # P8-CONNECT: task_id is not stable across compression — use lineage root — P8-D09
    sid = str(session_id or "")
    if not sid:
        return None
    if _lineage_root_fn is not None:
        try:
            return _lineage_root_fn(sid)
        except LineageLookupError:
            raise
        except Exception as exc:
            raise LineageLookupError("lineage_resolver_error") from exc
    try:
        db_path = _state_db_path()
        if not db_path.exists():
            # Absent state.db is non-error (fresh home / tests without Hermes DB)
            return None
        # Read-only open — never mutate Hermes state.db
        uri = f"file:{db_path.as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=5.0)
        try:
            current = sid
            seen: Set[str] = set()
            root = sid
            while current and current not in seen:
                if len(seen) >= LINEAGE_WALK_CAP:
                    raise LineageLookupError("lineage_walk_cap")
                seen.add(current)
                root = current
                try:
                    row = conn.execute(
                        "SELECT parent_session_id FROM sessions WHERE id = ?",
                        (current,),
                    ).fetchone()
                except Exception as exc:
                    raise LineageLookupError("lineage_query_error") from exc
                if row is None:
                    # P8-READ: a sessions row is committed before the first hook;
                    # a missing row means the lineage cannot be established — P8-D09
                    raise LineageLookupError("lineage_missing_row")
                parent = row[0]
                if not parent:
                    break
                current = str(parent)
            return root
        finally:
            conn.close()
    except LineageLookupError:
        raise
    except Exception as exc:
        # Unreadable / locked / other open failures — fail closed for readers
        raise LineageLookupError("lineage_state_db_error") from exc


def lineage_sessions(session_id: str) -> List[str]:
    """This session and each parent, root last. A failed walk raises."""
    sid = str(session_id or "")
    if not sid:
        return []
    if _lineage_root_fn is not None:
        root = lineage_root(sid)
        if root and str(root) != sid:
            return [sid, str(root)]
        return [sid]
    db_path = _state_db_path()
    if not db_path.exists():
        return [sid]
    uri = f"file:{db_path.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    try:
        current = sid
        seen: Set[str] = set()
        chain: List[str] = []
        while current and current not in seen:
            if len(seen) >= LINEAGE_WALK_CAP:
                raise LineageLookupError("lineage_walk_cap")
            seen.add(current)
            chain.append(current)
            try:
                row = conn.execute(
                    "SELECT parent_session_id FROM sessions WHERE id = ?",
                    (current,),
                ).fetchone()
            except Exception as exc:
                raise LineageLookupError("lineage_query_error") from exc
            if row is None:
                raise LineageLookupError("lineage_missing_row")
            parent = row[0]
            if not parent:
                break
            current = str(parent)
        return chain
    finally:
        conn.close()


def _safe_lineage_root_for_mark(session_id: str) -> Optional[str]:
    """Resolve root for mark writes; lookup errors skip root (raw ids still marked)."""
    try:
        return lineage_root(session_id)
    except LineageLookupError:
        return None


def _keys_to_mark(session_id: str, task_id: Optional[str] = None) -> Set[str]:
    keys: Set[str] = set()
    sid = str(session_id or "")
    tid = str(task_id or "") if task_id is not None else ""
    if sid:
        keys.add(sid)
        root = _safe_lineage_root_for_mark(sid)
        if root:
            keys.add(root)
    if tid:
        keys.add(tid)
        root = _safe_lineage_root_for_mark(tid)
        if root:
            keys.add(root)
    return keys


def mark_tainted(session_id: str, task_id: Optional[str] = None) -> None:
    """Persist content-free taint marks for session_id, task_id, and lineage roots.

    Raises on write failure for the required session_id key. Lineage-root resolve
    failures are soft (raw ids still marked).
    """
    # P8-CONNECT: mark session_id + task_id + lineage roots before content — P8-D09
    sid = str(session_id or "")
    if not sid:
        raise ValueError("session_id required")
    keys = _keys_to_mark(sid, task_id)
    if not keys:
        raise ValueError("session_id required")
    path = store_path()
    conn = _connect(path)
    try:
        now = _shared_wall_time()
        transition = False
        for key in keys:
            cur = conn.execute(
                f"INSERT INTO {TABLE_NAME} (session_id, first_tainted_at) VALUES (?, ?) "
                f"ON CONFLICT(session_id) DO NOTHING",
                (key, now),
            )
            # One counter for the session row's first insert. A later mark, a
            # task id, and a lineage root do not count again.
            if key == sid and cur.rowcount == 1:
                transition = True
        conn.commit()
    finally:
        conn.close()
    if transition:
        _log_taint_set(sid, now)


def _log_taint_set(session_id: str, stamp: float) -> None:
    try:
        from . import log as wslog
    except ImportError:
        import log as wslog
    try:
        wslog.write_event(
            wslog.LOG_EVENT_TAINT_SET,
            session_id=session_id,
            tool="-",
            decision="set",
            reason="content_seen",
            timestamp=stamp,
        )
    except Exception:
        pass


def _row_marked(conn: sqlite3.Connection, key: str) -> bool:
    row = conn.execute(
        f"SELECT 1 FROM {TABLE_NAME} WHERE session_id = ? LIMIT 1",
        (key,),
    ).fetchone()
    return row is not None


def session_marked(session_id: Optional[str] = None) -> bool:
    """True when this session id already has a taint row.

    A missing sessions row is not a mark. A read error is True, so a lost
    capture still fails closed.
    """
    sid = str(session_id or "")
    if not sid:
        return False
    try:
        path = store_path()
        if not path.exists():
            return False
        conn = _connect(path)
        try:
            return _row_marked(conn, sid)
        finally:
            conn.close()
    except Exception:
        return True


def is_tainted(session_id: Optional[str] = None, task_id: Optional[str] = None) -> bool:
    """True if session_id, task_id, or either lineage root is marked.

    Empty both → False. Read errors or lineage lookup errors → True (fail closed).
    """
    # P8-CONNECT: read error → tainted True; empty both → False — P8-D09
    sid = str(session_id or "")
    tid = str(task_id or "")
    if not sid and not tid:
        return False
    try:
        path = store_path()
        if not path.exists():
            # Still resolve lineage: lookup error → tainted even with no store yet
            for key in (sid, tid):
                if not key:
                    continue
                try:
                    lineage_root(key)
                except LineageLookupError:
                    return True
            return False
        conn = _connect(path)
        try:
            candidates: Set[str] = set()
            if sid:
                candidates.add(sid)
                try:
                    root = lineage_root(sid)
                except LineageLookupError:
                    return True
                if root:
                    candidates.add(root)
            if tid:
                candidates.add(tid)
                try:
                    root = lineage_root(tid)
                except LineageLookupError:
                    return True
                if root:
                    candidates.add(root)
            for key in candidates:
                if _row_marked(conn, key):
                    return True
            return False
        finally:
            conn.close()
    except LineageLookupError:
        return True
    except Exception:
        return True


def is_tainted_ids(session_id: Optional[str], task_id: Optional[str]) -> bool:
    """Helper for guards: True if either id (or lineage) is tainted."""
    return is_tainted(session_id=session_id, task_id=task_id)
