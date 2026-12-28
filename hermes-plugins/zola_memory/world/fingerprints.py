"""Session fingerprints. Hashes only. Message text is not stored."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

try:
    from .. import forget
    from .. import store
except ImportError:
    import forget
    import store

RETENTION_DAYS = 7
# Raw content stays at RETENTION_DAYS. A fingerprint hash stays while any
# session in its capture membership can still be resumed.
HASH_KEPT_UNTIL = "9999-12-31T00:00:00Z"
# Hermes writes the session row separately from the capture. A conversation can
# be captured and the process can exit before that row exists. Twenty-four
# hours covers a restart the same day. Inside that window the conversation
# might still be reopened, so the pass deletes nothing for it.
RESUME_GRACE = timedelta(hours=24)
TOKEN_CAP = 20000
_KEY_FILE = "fingerprint.key"
_KEY_TAG = "fingerprint_key_tag"
_KEY_LABEL = b"zola-fingerprint-key-v1"
_CLAUSE = re.compile(r"[.;]|\b(?:and|but|though)\b", re.IGNORECASE)


def tokens(text: str) -> list:
    folded = forget.normalize_apostrophes(text or "").casefold().replace("'", "")
    cleaned = re.sub(r"[^a-z0-9\s]", " ", folded)
    return [part for part in cleaned.split() if part]


def clauses(text: str) -> list:
    parts = []
    for piece in _CLAUSE.split(text or ""):
        row = tokens(piece)
        if row:
            parts.append(row)
    return parts


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]


def _digest(parts) -> str:
    return hashlib.sha256(" ".join(parts).encode("utf-8")).hexdigest()


def _signatures(words) -> list:
    """Exact window hash, plus one hash per omitted token."""
    # P11-T4: a quote is a 6-token run or a clause of at least 4, and one token may differ.
    if len(words) < 4:
        return []
    parts = [_token_hash(word) for word in words]
    found = [_digest(parts)]
    for index in range(len(parts)):
        omitted = parts[:index] + ["*"] + parts[index + 1 :]
        found.append(_digest(omitted))
    return found


def shingle_hashes(text: str) -> list:
    found = []
    seen = set()
    whole = tokens(text)
    windows = [whole[start : start + 6] for start in range(0, max(0, len(whole) - 5))]
    windows.extend(clause for clause in clauses(text) if len(clause) >= 4)
    for window in windows:
        for digest in _signatures(window):
            if digest not in seen:
                seen.add(digest)
                found.append(digest)
    return found


def _profile_home() -> Optional[Path]:
    """The profile that owns the key. A stale capture home does not outlive its directory."""
    env = os.environ.get("HERMES_HOME")
    env_path = Path(env) if env else None
    if _CAPTURE_HOME is not None:
        home = Path(_CAPTURE_HOME)
        if home.is_dir() and (env_path is None or home == env_path):
            return home
    return env_path


def profile_key_path(home: Path) -> Path:
    return Path(home) / store.DB_DIRNAME / _KEY_FILE


class KeyUnreadable(Exception):
    """The key file is there and could not be read. That is not a missing key."""


def _read_settled_key(path: Path) -> Optional[bytes]:
    """32 bytes, or None when the file is still empty or the wrong length.

    A read error is KeyUnreadable. The caller must not treat that as absence.
    """
    for _ in range(40):
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise KeyUnreadable("key file could not be read") from exc
        if len(data) == 32:
            return data
        if len(data) != 0:
            return None
        time.sleep(0.005)
    return None


def _set_aside_key(path: Path) -> None:
    """Move a short key aside. The original path is not overwritten."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    dest = path.with_name("%s.aside.%s.%s" % (path.name, os.getpid(), stamp))
    try:
        os.replace(str(path), str(dest))
    except OSError as exc:
        raise KeyUnreadable("key file could not be set aside") from exc


def _note_replaced_key(conn, *, aside: bool) -> None:
    """One content-free event when a lost or unusable key is replaced."""
    try:
        from .. import log as memlog
    except ImportError:
        import log as memlog
    if conn is None or not _keyed_rows_exist(conn):
        if not aside:
            return
    memlog.write_event("fingerprint_key", reason="aside" if aside else "missing")


def _create_key_file(path: Path) -> tuple:
    """Return (key, created_here). The loser of a race reads the winner."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = os.urandom(32)
    temporary = path.with_name(
        path.name + ".%s.%s.tmp" % (os.getpid(), threading.get_ident())
    )
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    created = False
    try:
        fd = os.open(str(temporary), flags, 0o600)
    except FileExistsError:
        found = _read_settled_key(path) if path.is_file() else None
        return found, False
    try:
        os.write(fd, data)
    finally:
        os.close(fd)
    try:
        try:
            os.link(str(temporary), str(path))
            created = True
        except FileExistsError:
            data = _read_settled_key(path)
            created = False
        except OSError:
            data = _read_settled_key(path) if path.is_file() else None
            created = False
    finally:
        try:
            os.unlink(str(temporary))
        except OSError:
            pass
    if not isinstance(data, bytes) or len(data) != 32:
        return None, False
    return data, created


def _read_profile_key_once(path: Path, create: bool, conn) -> Optional[bytes]:
    aside = False
    try:
        if path.is_file():
            data = _read_settled_key(path)
            if isinstance(data, bytes) and len(data) == 32:
                return data
            if not create or not path.is_file():
                return None
            _set_aside_key(path)
            aside = True
        elif not create:
            return None
        data, created = _create_key_file(path)
    except KeyUnreadable:
        raise
    except OSError:
        return None
    if created and isinstance(data, bytes):
        _note_replaced_key(conn, aside=aside)
    return data if isinstance(data, bytes) and len(data) == 32 else None


def read_profile_key(home: Optional[Path], create: bool = False, conn=None) -> Optional[bytes]:
    """The per-profile key. It is never logged.

    A missing file is created, including after older blobs exist. A short file
    is moved aside and never overwritten. A failed read of a file that exists
    raises KeyUnreadable and does not create a replacement. Two creators at
    once share the one file that won.
    """
    if home is None:
        return None
    path = profile_key_path(home)
    attempts = 8 if create else 1
    last = None
    for _attempt in range(attempts):
        last = _read_profile_key_once(path, create, conn)
        if isinstance(last, bytes) and len(last) == 32:
            return last
        if not create:
            return last
        time.sleep(0.005)
    return last


def keyed_digest(key: bytes, digest: str) -> bytes:
    return hmac.new(key, digest.encode("ascii"), hashlib.sha256).digest()[:8]


def pack_blob(key: bytes, digests) -> bytes:
    return b"".join(sorted(keyed_digest(key, item) for item in digests))


def blob_contains(blob: bytes, key: bytes, digest: str) -> bool:
    if not blob or len(blob) % 8:
        return False
    wanted = keyed_digest(key, digest)
    count = len(blob) // 8
    lo = 0
    hi = count
    while lo < hi:
        mid = (lo + hi) // 2
        piece = blob[mid * 8:(mid + 1) * 8]
        if piece == wanted:
            return True
        if piece < wanted:
            lo = mid + 1
        else:
            hi = mid
    return False


def key_id(key: bytes) -> str:
    return hashlib.sha256(key).hexdigest()[:16]


def key_tag(key: bytes) -> str:
    return hmac.new(key, _KEY_LABEL, hashlib.sha256).hexdigest()


def _keyed_rows_exist(conn) -> bool:
    try:
        with store.locked(conn):
            blob = conn.execute(
                "SELECT 1 FROM fingerprint_seen WHERE signature_blob IS NOT NULL LIMIT 1"
            ).fetchone()
            if blob is not None:
                return True
            tag = conn.execute(
                "SELECT 1 FROM meta WHERE key = ?",
                (_KEY_TAG,),
            ).fetchone()
            return tag is not None
    except sqlite3.Error:
        return True


def message_windows(text: str) -> list:
    whole = tokens(text)
    windows = [whole[start : start + 6] for start in range(0, max(0, len(whole) - 5))]
    for clause in clauses(text):
        for length in range(4, len(clause) + 1):
            for start in range(0, len(clause) - length + 1):
                windows.append(clause[start : start + length])
    return windows


def _message_signatures(message: str) -> set:
    found = set()
    for window in message_windows(message):
        found.update(_signatures(window))
    return found


def window_exact(words, sources) -> bool:
    """True when this token list itself matches a stored source window."""
    if len(words) < 6:
        return False
    digest = _digest([_token_hash(word) for word in words])
    for source in sources:
        if digest in shingle_hashes(source):
            return True
    return False


def quotes_exact(message: str, *sources: str) -> bool:
    """True when a window matches a source window with no token changed."""
    wanted = set()
    for window in message_windows(message):
        parts = [_token_hash(word) for word in window]
        if len(parts) >= 4:
            wanted.add(_digest(parts))
    if not wanted:
        return False
    for source in sources:
        for digest in shingle_hashes(source):
            if digest in wanted:
                return True
    return False


def quotes_text(message: str, *sources: str) -> bool:
    """True when the message contains a source window under the quote rule."""
    wanted = _message_signatures(message)
    if not wanted:
        return False
    for source in sources:
        if wanted.intersection(shingle_hashes(source)):
            return True
    return False


def _expires(seen_at: datetime) -> str:
    del seen_at
    return HASH_KEPT_UNTIL


def _stamp(now: datetime) -> str:
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _drop_for_forget(conn, session_id: str, item_id: str, generation: int) -> bool:
    if generation < 0:
        return False
    try:
        from .. import forget
    except ImportError:
        import forget
    return forget.forget_touches(conn, item_id, session_id, generation)


def _item_forgotten(conn, item_id: str) -> bool:
    """True when forget already named this item. A later shingle must not revive it."""
    item_id = str(item_id or "")
    if not item_id:
        return False
    try:
        digest = forget._plain_hash(item_id)
        with store.locked(conn):
            row = conn.execute(
                "SELECT 1 FROM forget_recovery WHERE item_hash = ? LIMIT 1",
                (digest,),
            ).fetchone()
            if row is not None:
                return True
            row = conn.execute(
                "SELECT state FROM fingerprint_seen WHERE item_id = ? AND state = 'forgotten' LIMIT 1",
                (item_id,),
            ).fetchone()
            return row is not None
    except sqlite3.Error:
        return True


def capture(conn, session_id: str, channel: str, item_id: str, sender_hash: str, text: str, now: datetime, turn_id: str = "", generation: int = -1, message_date: str = "", lineage_key: str = "", tool_name: str = "", pending_id: str = "", key_home: Optional[Path] = None):
    """Write the seen row, then shingles. A shingle failure leaves state seen."""
    seen_at = _stamp(now)
    expires = _expires(now if now.tzinfo else now.replace(tzinfo=timezone.utc))
    with store.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            # P11-T5: the check and the write share this transaction.
            if _item_forgotten(conn, item_id) or _drop_for_forget(conn, session_id, item_id, generation):
                conn.execute(
                    "UPDATE fingerprint_seen SET state = 'unknown' WHERE session_id = ?",
                    (session_id,),
                )
                conn.execute(
                    "INSERT INTO fingerprint_seen ("
                    "session_id, item_id, channel, sender_hash, turn_id, state, seen_at, expires_at, message_date"
                    ") VALUES (?, ?, ?, ?, ?, 'unknown', ?, ?, ?) "
                    "ON CONFLICT(session_id, channel, item_id) DO UPDATE SET state = 'unknown'",
                    (session_id, item_id, channel, sender_hash, turn_id or "", seen_at, expires, message_date or ""),
                )
                conn.execute("COMMIT")
                try:
                    from .. import log as memlog
                except ImportError:
                    import log as memlog
                memlog.write_event("zola_memory.capture_generation_stale", reason="forget_touches")
                return "unknown"
            conn.execute(
                "INSERT INTO fingerprint_seen ("
                "session_id, item_id, channel, sender_hash, turn_id, state, seen_at, expires_at, message_date"
                ") VALUES (?, ?, ?, ?, ?, 'seen', ?, ?, ?) "
                "ON CONFLICT(session_id, channel, item_id) DO UPDATE SET "
                "sender_hash = excluded.sender_hash, turn_id = excluded.turn_id, state = 'seen', "
                "seen_at = excluded.seen_at, expires_at = excluded.expires_at, "
                "message_date = excluded.message_date",
                (session_id, item_id, channel, sender_hash, turn_id or "", seen_at, expires, message_date or ""),
            )
            columns = {info[1] for info in conn.execute("PRAGMA table_info(fingerprint_seen)")}
            if lineage_key and "lineage_key" in columns:
                conn.execute(
                    "UPDATE fingerprint_seen SET lineage_key = ? "
                    "WHERE session_id = ? AND channel = ? AND item_id = ?",
                    (lineage_key, session_id, channel, item_id),
                )
            if tool_name and "tool_name" in columns:
                conn.execute(
                    "UPDATE fingerprint_seen SET tool_name = ? "
                    "WHERE session_id = ? AND channel = ? AND item_id = ?",
                    (tool_name, session_id, channel, item_id),
                )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    plain = "\n".join(str(part) for part in text) if isinstance(text, list) else str(text or "")
    if len(tokens(plain)) > TOKEN_CAP:
        with store.locked(conn):
            conn.execute("BEGIN IMMEDIATE")
            try:
                _insert_gap(conn, session_id, lineage_key)
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return "unknown"
    try:
        hashes = _collect_hashes(text)
    except Exception:
        return "seen"
    if not hashes:
        with store.locked(conn):
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute(
                    "UPDATE fingerprint_seen SET state = 'closed' "
                    "WHERE session_id = ? AND channel = ? AND item_id = ?",
                    (session_id, channel, item_id),
                )
                if pending_id and pending_id != item_id:
                    conn.execute(
                        "DELETE FROM fingerprint_seen WHERE session_id = ? AND channel = ? "
                        "AND item_id = ? AND state = 'pending'",
                        (session_id, channel, pending_id),
                    )
                _remember_member(conn, session_id, lineage_key, _stamp(now))
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return "closed"
    with store.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            try:
                key = read_profile_key(key_home or _profile_home(), create=True, conn=conn)
            except KeyUnreadable:
                conn.execute("ROLLBACK")
                return "unknown"
            if key is None:
                _insert_gap(conn, session_id, lineage_key)
                conn.execute("COMMIT")
                return "unknown"
            blob = pack_blob(key, hashes)
            conn.execute(
                "DELETE FROM fingerprint_shingles WHERE session_id = ? AND item_id = ?",
                (session_id, item_id),
            )
            conn.execute(
                "UPDATE fingerprint_seen SET state = 'present', signature_blob = ?, key_id = ? "
                "WHERE session_id = ? AND channel = ? AND item_id = ?",
                (blob, key_id(key), session_id, channel, item_id),
            )
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (_KEY_TAG, key_tag(key)),
            )
            if pending_id and pending_id != item_id:
                conn.execute(
                    "DELETE FROM fingerprint_seen WHERE session_id = ? AND channel = ? "
                    "AND item_id = ? AND state = 'pending'",
                    (session_id, channel, pending_id),
                )
            _remember_member(conn, session_id, lineage_key, seen_at)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return "present"


TOOL_CHANNEL = {
    "gmail_search": "email",
    "gmail_read": "email",
    "gmail_draft": "email",
    "gmail_send_draft": "email",
    "phone_read_texts": "text",
    "phone_read_notifications": "notification",
    "web_search": "web",
    "web_extract": "web",
    "drive_search": "tool_result",
    "drive_read": "tool_result",
    "calendar_query": "calendar",
    "contacts_lookup": "contacts",
    "session_search": "conversation",
}


CHANNEL_NAMES = frozenset(
    {
        "email",
        "text",
        "notification",
        "web",
        "tool_result",
        "calendar",
        "contacts",
        "conversation",
    }
)

# A lookup that failed. Coverage stays unknown; it is not the same as "no parent".
LINEAGE_UNRESOLVED = "lineage-unresolved"


def canonical_channel(name: str) -> str:
    """One map for the pending row and the capture. Unknown tools are tool_result."""
    if name in TOOL_CHANNEL:
        return TOOL_CHANNEL[name]
    if name in CHANNEL_NAMES:
        return name
    return "tool_result"


def resolve_lineage(session_id: str) -> str:
    """The conversation's root. A failed lookup is LINEAGE_UNRESOLVED, never blank."""
    try:
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    workspace_taint = cross_plugin.resolve_workspace("taint", "lineage_root")
    if workspace_taint is None or not hasattr(workspace_taint, "lineage_root"):
        return LINEAGE_UNRESOLVED
    try:
        root = workspace_taint.lineage_root(session_id)
    except Exception:
        return LINEAGE_UNRESOLVED
    if root is None:
        return str(session_id or "") or LINEAGE_UNRESOLVED
    text = str(root).strip()
    if not text:
        return LINEAGE_UNRESOLVED
    return text


def unwrap_tool_result(payload):
    """Hermes passes a JSON string. Workspace wraps that string in a frame."""
    if not isinstance(payload, str):
        return payload
    text = payload.strip()
    if text.startswith("<untrusted_tool_result"):
        end = text.rfind("</untrusted_tool_result>")
        start = text.find("\n\n")
        if start != -1 and end > start:
            text = text[start + 2:end].strip()
    if text[:1] in "{[":
        try:
            return json.loads(text)
        except Exception:
            return text
    return text


_SKIP_FIELDS = frozenset(
    {
        "id",
        "thread_id",
        "message_id",
        "item_id",
        "handle",
        "tool_call_id",
        "session_id",
        "link",
        "timestamp",
        "match_message_id",
        "parent_session_id",
        "query",
        "q",
        "sender_hash",
        "from_address",
    }
)


def _outside_strings(value, key: str = "") -> list:
    """Every outside string, as itself. JSON text is not a substitute."""
    if isinstance(value, str):
        if key in _SKIP_FIELDS or not value.strip():
            return []
        return [value]
    if isinstance(value, dict):
        found = []
        for name, item in value.items():
            found.extend(_outside_strings(item, str(name)))
        return found
    if isinstance(value, (list, tuple)):
        found = []
        for item in value:
            found.extend(_outside_strings(item, key))
        return found
    return []


def _collect_hashes(text) -> list:
    pieces = _outside_strings(text)
    found = []
    seen = set()
    for piece in pieces:
        for digest in shingle_hashes(piece):
            if digest not in seen:
                seen.add(digest)
                found.append(digest)
    return found


_CAPTURE_HOME: Optional[Path] = None
_CAPTURE_CONN = None
_CAPTURE_CAP = 8
_HOLD_DRAIN = False
_QUEUES: dict = {}
_DEFERRED: dict = {}
_CAPPED: dict = {}
_WORKERS: dict = {}
_QUEUE_LOCK = threading.Lock()
# P11-T7-PROMOTE: homes whose last provider shut down start no new capture worker.
_CLOSED_HOMES: set = set()
_STOPPING: set = set()
_MAINTAIN: dict = {}
_MAINTAIN_THREAD_NAME = "zola_fingerprint_maintain"


def capture_home() -> Optional[Path]:
    return _CAPTURE_HOME


def set_capture_home(home: Optional[Path]) -> None:
    global _CAPTURE_HOME
    with _QUEUE_LOCK:
        _CAPTURE_HOME = None if home is None else Path(home)
        if _CAPTURE_HOME is not None:
            _CLOSED_HOMES.discard(_CAPTURE_HOME)


def workers_closed(home: Optional[Path] = None) -> bool:
    target = _CAPTURE_HOME if home is None else home
    if target is None:
        return False
    with _QUEUE_LOCK:
        return Path(target) in _CLOSED_HOMES


def _new_worker(session_id: str, home: Optional[Path]) -> threading.Thread:
    """Start this session's drain. Caller holds _QUEUE_LOCK."""
    worker = threading.Thread(target=_drain, args=(session_id,), name="zola-capture", daemon=True)
    worker._zola_home = None if home is None else Path(home)
    _WORKERS[session_id] = worker
    try:
        worker.start()
    except Exception:
        pass
    return worker


def _worker_home(session_id: str, worker: threading.Thread) -> Optional[Path]:
    home = getattr(worker, "_zola_home", None)
    if home is not None:
        return home
    for job in (_QUEUES.get(session_id) or []) + (_DEFERRED.get(session_id) or []):
        bound = _job_parts(job)[2]
        if bound is not None:
            return Path(bound)
    return _CAPTURE_HOME


def _drop_jobs(session_id: str, home: Path) -> list:
    """Remove queued jobs for this home. Caller holds _QUEUE_LOCK."""
    dropped = []
    for table in (_QUEUES, _DEFERRED):
        jobs = table.get(session_id)
        if not jobs:
            continue
        kept = []
        for job in jobs:
            _args, on_done, bound = _job_parts(job)
            if Path(bound if bound is not None else (_CAPTURE_HOME or home)) == home:
                dropped.append(on_done)
            else:
                kept.append(job)
        table[session_id] = kept
    return dropped


def stop_workers(home: Path, deadline: float) -> None:
    """Close this home to new capture and wait, until deadline, for its workers.

    Work already queued finishes inside the bound. Past it, the worker leaves
    after its current item and the rest stay pending in the store.
    """
    home = Path(home)
    me = threading.current_thread()
    with _QUEUE_LOCK:
        for old in [old for old in _CLOSED_HOMES if not old.is_dir()]:
            _CLOSED_HOMES.discard(old)
        _CLOSED_HOMES.add(home)
        drains = [
            (session_id, worker)
            for session_id, worker in _WORKERS.items()
            if worker is not None and worker is not me and worker.is_alive()
            and _worker_home(session_id, worker) == home
        ]
        maintain = [thread for thread, where in _MAINTAIN.items() if where == home and thread is not me]
    for thread in [worker for _sid, worker in drains] + maintain:
        thread.join(max(0.0, deadline - time.monotonic()))
    dropped = []
    with _QUEUE_LOCK:
        for session_id, worker in drains:
            if worker.is_alive():
                _STOPPING.add(worker)
                dropped.extend(_drop_jobs(session_id, home))
    for on_done in dropped:
        if on_done is not None:
            try:
                on_done(False)
            except Exception:
                pass


def set_capture_connection_for_tests(conn) -> None:
    global _CAPTURE_CONN
    _CAPTURE_CONN = conn


def set_capture_cap_for_tests(cap: int) -> None:
    global _CAPTURE_CAP
    _CAPTURE_CAP = cap


def set_capture_hold_for_tests(hold: bool) -> None:
    global _HOLD_DRAIN
    _HOLD_DRAIN = hold


def _capture_once(
    session_id: str,
    channel: str,
    item_id: str,
    text: str,
    sender_hash: str,
    turn_id: str = "",
    generation: int = -1,
    message_date: str = "",
    lineage_key: str = "",
    tool_name: str = "",
    pending_id: str = "",
    bound_home: Optional[Path] = None,
) -> None:
    conn = None if bound_home is not None else _CAPTURE_CONN
    opened = False
    home = Path(bound_home) if bound_home is not None else _CAPTURE_HOME
    try:
        if conn is None and home is not None:
            conn = store.open_store(home)
            opened = True
        if conn is None:
            return "seen"
        try:
            from .. import time_context
        except ImportError:
            import time_context
        return capture(
            conn,
            session_id,
            channel,
            item_id,
            sender_hash or "-",
            text,
            time_context.capture_now(),
            turn_id,
            generation,
            message_date,
            lineage_key,
            tool_name,
            pending_id,
            key_home=home,
        )
    finally:
        if opened and conn is not None:
            conn.close()


def _current_turn_id() -> str:
    try:
        from tools.approval_context import _approval_turn_id
    except ImportError:
        return ""
    return str(_approval_turn_id.get() or "")


def stable_item_id(body) -> str:
    """A real id, or a content hash. Never the tool name."""
    # P11-T4: two messages in one session must not share a fingerprint row.
    if isinstance(body, dict):
        for key in ("id", "message_id", "item_id"):
            if body.get(key):
                return str(body[key])
    raw = json.dumps(body, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def _workspace_attr(module_tail: str, attr: str):
    try:
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    module = cross_plugin.resolve_workspace(module_tail, attr)
    if module is None:
        return None
    return getattr(module, attr, None)


def _email_hash(address: str) -> str:
    """The bytes contact_index resolves. A display name is never hashed."""
    fn = _workspace_attr("address_hash", "address_hash")
    if not callable(fn):
        return "-"
    try:
        return str(fn(address))
    except Exception:
        return "-"


def _phone_hash(number: str) -> str:
    fn = _workspace_attr("phone_ids", "hash")
    if not callable(fn):
        return "-"
    try:
        return str(fn(number))
    except Exception:
        return "-"


def _sender_and_date(body, sender_hash: str) -> tuple:
    sender = sender_hash or "-"
    message_date = ""
    if isinstance(body, dict):
        side = None
        if body.get("id"):
            fn = _workspace_attr("phone_tools", "sender_hash_for")
            if callable(fn):
                try:
                    side = fn(str(body.get("id")))
                except Exception:
                    side = None
        if side:
            sender = str(side)
        elif body.get("sender_hash"):
            sender = str(body["sender_hash"])
        elif body.get("sender_address_hash"):
            sender = str(body["sender_address_hash"])
        elif body.get("from_address"):
            sender = _email_hash(str(body["from_address"]))
        elif body.get("phone"):
            sender = _phone_hash(str(body["phone"]))
        if body.get("when_ms") not in (None, ""):
            message_date = str(body["when_ms"])
        else:
            for key in ("date", "message_date", "internalDate"):
                if body.get(key):
                    message_date = str(body[key])
                    break
    return sender, message_date


def capture_payload(session_id: str, channel: str, payload, sender_hash: str = "-", lineage_key: str = "", pending_id: str = "") -> None:
    tool_name = channel if channel in TOOL_CHANNEL else ""
    channel = canonical_channel(channel)
    payload = unwrap_tool_result(payload)
    bodies = [payload]
    if isinstance(payload, dict):
        consumed = ""
        for key in ("messages", "items", "emails"):
            rows = payload.get(key)
            if isinstance(rows, list) and rows:
                bodies = list(rows)
                consumed = key
                break
        if consumed:
            sibling = []
            for key, value in payload.items():
                if key == consumed or key in _SKIP_FIELDS:
                    continue
                sibling.extend(_outside_strings(value, key))
            if sibling:
                bodies.append({"id": (pending_id or "sibling") + ":note", "text": "\n".join(sibling)})
    if not bodies:
        if pending_id:
            close_pending(session_id, channel, pending_id)
        return True
    state = {"left": len(bodies), "ok": True}
    lock = threading.Lock()

    def on_done(ok: bool) -> None:
        with lock:
            state["ok"] = state["ok"] and bool(ok)
            state["left"] -= 1
            if state["left"] > 0:
                return
            finished = state["ok"]
        if finished and pending_id:
            delete_pending(session_id, channel, pending_id)

    for body in bodies:
        text = _outside_strings(body)
        sender, message_date = _sender_and_date(body, sender_hash)
        capture_shown(
            session_id, channel, stable_item_id(body), text, sender, message_date,
            lineage_key=lineage_key, tool_name=tool_name, on_done=on_done,
        )
    if state["left"] > 0:
        return True
    return state["ok"]


def _open_capture():
    conn = _CAPTURE_CONN
    if conn is not None:
        return conn, False
    if _CAPTURE_HOME is None:
        return None, False
    return store.open_store(_CAPTURE_HOME), True


def mark_pending(session_id: str, channel: str, item_id: str, lineage_key: str = "") -> None:
    """A row that is not present. Coverage stays unknown until capture finishes."""
    conn, opened = _open_capture()
    if conn is None:
        raise RuntimeError("capture store is not open")
    try:
        try:
            from .. import time_context
        except ImportError:
            import time_context
        now = time_context.capture_now()
        seen_at = _stamp(now)
        expires = _expires(now if now.tzinfo else now.replace(tzinfo=timezone.utc))
        with store.locked(conn):
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT INTO fingerprint_seen ("
                "session_id, item_id, channel, sender_hash, turn_id, state, seen_at, expires_at"
                ") VALUES (?, ?, ?, '-', '', 'pending', ?, ?) "
                "ON CONFLICT(session_id, channel, item_id) DO UPDATE SET state = 'pending'",
                (session_id, item_id, channel, seen_at, expires),
            )
            columns = {info[1] for info in conn.execute("PRAGMA table_info(fingerprint_seen)")}
            if lineage_key and "lineage_key" in columns:
                conn.execute(
                    "UPDATE fingerprint_seen SET lineage_key = ? "
                    "WHERE session_id = ? AND channel = ? AND item_id = ?",
                    (lineage_key, session_id, channel, item_id),
                )
            conn.execute("COMMIT")
    finally:
        if opened and conn is not None:
            conn.close()


_GAP_ITEM = "coverage-gap"
_GAP_CHANNEL = "gap"
_GAP_EXPIRES = "9999-12-31T00:00:00Z"


def _gap_home(session_id: str, lineage_key: str) -> str:
    if lineage_key and lineage_key != LINEAGE_UNRESOLVED:
        return lineage_key
    return str(session_id or "")


def _insert_gap(conn, session_id: str, lineage_key: str) -> None:
    home = _gap_home(session_id, lineage_key)
    if not home:
        raise RuntimeError("coverage flag needs a lineage")
    try:
        from .. import time_context
    except ImportError:
        import time_context
    seen_at = _stamp(time_context.capture_now())
    with store.locked(conn):
        conn.execute(
            "INSERT INTO fingerprint_seen ("
            "session_id, item_id, channel, sender_hash, turn_id, state, seen_at, expires_at"
            ") VALUES (?, ?, ?, '-', '', 'gap', ?, ?) "
            "ON CONFLICT(session_id, channel, item_id) DO UPDATE SET state = 'gap'",
            (home, _GAP_ITEM, _GAP_CHANNEL, seen_at, _GAP_EXPIRES),
        )
        columns = {info[1] for info in conn.execute("PRAGMA table_info(fingerprint_seen)")}
        if "lineage_key" in columns:
            conn.execute(
                "UPDATE fingerprint_seen SET lineage_key = ? "
                "WHERE session_id = ? AND channel = ? AND item_id = ?",
                (home, home, _GAP_CHANNEL, _GAP_ITEM),
            )


def note_gap(session_id: str, lineage_key: str, reason: str = "") -> bool:
    """Taint we cannot account for. A later closed call does not clear it."""
    conn, opened = _open_capture()
    if conn is None:
        return False
    try:
        with store.locked(conn):
            conn.execute("BEGIN IMMEDIATE")
            try:
                _insert_gap(conn, session_id, lineage_key)
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                return False
        return True
    finally:
        if opened and conn is not None:
            conn.close()


def has_accounted_call(session_id: str, lineage_key: str) -> bool:
    """True when this build already has a fingerprint row for the lineage.

    Pending counts: the open call can still be recorded. A gap row does not.
    """
    conn, opened = _open_capture()
    if conn is None:
        return False
    try:
        with store.locked(conn):
            columns = {info[1] for info in conn.execute("PRAGMA table_info(fingerprint_seen)")}
            home = _gap_home(session_id, lineage_key)
            if lineage_key and "lineage_key" in columns:
                row = conn.execute(
                    "SELECT 1 FROM fingerprint_seen WHERE state != 'gap' "
                    "AND (session_id = ? OR lineage_key = ? OR session_id = ?) LIMIT 1",
                    (session_id, lineage_key, home),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT 1 FROM fingerprint_seen WHERE state != 'gap' "
                    "AND session_id = ? LIMIT 1",
                    (session_id,),
                ).fetchone()
            return row is not None
    except sqlite3.Error:
        return False
    finally:
        if opened and conn is not None:
            conn.close()


def _remember_member(conn, session_id: str, lineage_key: str, seen_at: str) -> None:
    """Record the root seen at this capture. A real root is not replaced later."""
    session_id = str(session_id or "")
    if not session_id:
        return
    root = str(lineage_key or "") or session_id
    try:
        with store.locked(conn):
            conn.execute(
                "INSERT INTO fingerprint_membership (session_id, root_at_capture, captured_at) "
                "VALUES (?, ?, ?) ON CONFLICT(session_id) DO NOTHING",
                (session_id, root, seen_at),
            )
            if root != LINEAGE_UNRESOLVED:
                conn.execute(
                    "UPDATE fingerprint_membership SET root_at_capture = ? "
                    "WHERE session_id = ? AND root_at_capture = ?",
                    (root, session_id, LINEAGE_UNRESOLVED),
                )
    except sqlite3.OperationalError:
        return


def _active_session_ids() -> set:
    try:
        from .. import registry
    except ImportError:
        import registry
    return set(registry.session_ids())


def _open_state_readonly(state_db: Path):
    """Open state.db so this pass cannot write it. Missing or unreadable raises."""
    path = Path(state_db)
    if not path.is_file():
        raise OSError("state.db is not a file")
    uri = path.resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(uri, uri=True, timeout=0.2)


def _within_grace(captured_at: str, now: datetime) -> bool:
    """True when the capture is recent, or the timestamp cannot be read."""
    try:
        seen = datetime.strptime(str(captured_at or ""), "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc
        )
    except ValueError:
        return True
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now - seen < RESUME_GRACE


def note_continued(conn, child_id: str, parent_id: str, now: datetime) -> None:
    """A child of a tainted lineage keeps the parent's membership.

    Capture is not the only time a session joins. A compression child that
    stored nothing still has to keep the parent's hashes while it can be resumed.
    """
    child_id = str(child_id or "")
    parent_id = str(parent_id or "")
    if conn is None or not child_id or not parent_id:
        return
    with store.locked(conn):
        _note_continued_locked(conn, child_id, parent_id, now)


def _note_continued_locked(conn, child_id: str, parent_id: str, now: datetime) -> None:
    outer = conn.in_transaction
    try:
        try:
            row = conn.execute(
                "SELECT root_at_capture FROM fingerprint_membership WHERE session_id = ?",
                (parent_id,),
            ).fetchone()
            seen = conn.execute(
                "SELECT 1 FROM fingerprint_seen WHERE session_id = ? OR lineage_key = ? LIMIT 1",
                (parent_id, parent_id),
            ).fetchone()
        except sqlite3.Error:
            return
        tainted = seen is not None or row is not None
        if not tainted:
            fn = _workspace_attr("taint", "is_tainted")
            if callable(fn):
                try:
                    tainted = bool(fn(parent_id))
                except Exception:
                    tainted = True
        if not tainted:
            return
        root = parent_id
        if row is not None and str(row["root_at_capture"] or "") not in ("", LINEAGE_UNRESOLVED):
            root = str(row["root_at_capture"])
        _remember_member(conn, child_id, root, _stamp(now))
    finally:
        if not outer and conn.in_transaction:
            conn.commit()


def release_unresumable(conn, state_db: Path, now: Optional[datetime] = None) -> str:
    """Delete hashes only when every session in the membership is gone.

    A session row with ended_at still set can be resumed, so it keeps the hashes.
    An active session in this process, or one captured inside RESUME_GRACE, is
    kept even when state.db has no row yet. state.db is opened read-only.
    Anything unreadable deletes nothing.
    """
    stamp_now = now or datetime.now(timezone.utc)
    try:
        active = _active_session_ids()
    except Exception:
        return "unreadable"
    try:
        source = _open_state_readonly(state_db)
        try:
            live = {str(row[0]) for row in source.execute("SELECT id FROM sessions")}
        finally:
            source.close()
    except (sqlite3.Error, OSError):
        return "unreadable"
    try:
        with store.locked(conn):
            members = conn.execute(
                "SELECT session_id, root_at_capture, captured_at FROM fingerprint_membership"
            ).fetchall()
            members = [
                {
                    "session_id": row["session_id"],
                    "root_at_capture": row["root_at_capture"],
                    "captured_at": row["captured_at"],
                }
                for row in members
            ]
    except sqlite3.Error:
        return "unreadable"
    grouped: dict = {}
    for row in members:
        grouped.setdefault(str(row["root_at_capture"]), []).append(
            (str(row["session_id"]), str(row["captured_at"] or ""))
        )
    with store.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            for root, sessions in grouped.items():
                ids = [sid for sid, _seen in sessions]
                keepers = list(ids)
                if root and root != LINEAGE_UNRESOLVED:
                    keepers.append(root)
                if any(sid in live or sid in active for sid in keepers):
                    continue
                if any(_within_grace(seen, stamp_now) for _sid, seen in sessions):
                    continue
                gone = list(ids)
                if root and root != LINEAGE_UNRESOLVED:
                    gone.append(root)
                for sid in gone:
                    conn.execute("DELETE FROM fingerprint_shingles WHERE session_id = ?", (sid,))
                    conn.execute("DELETE FROM fingerprint_seen WHERE session_id = ?", (sid,))
                for sid in ids:
                    conn.execute(
                        "DELETE FROM fingerprint_membership WHERE session_id = ?",
                        (sid,),
                    )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return "released"


def maintain_off_turn(now: Optional[datetime] = None) -> None:
    """Sweep expired rows and release finished conversations. Off the turn path."""
    try:
        from .. import log as memlog
    except ImportError:
        import log as memlog
    conn = None
    opened = False
    me = threading.current_thread()
    try:
        home = _profile_home()
        if home is None:
            memlog.write_event("fingerprint_maintain", reason="no_home")
            return
        if me.name == _MAINTAIN_THREAD_NAME:
            with _QUEUE_LOCK:
                if Path(home) in _CLOSED_HOMES:
                    return
                _MAINTAIN[me] = Path(home)
        conn = store.open_store(home)
        opened = True
        stamp = now or datetime.now(timezone.utc)
        sweep_expired(conn, stamp)
        released = release_unresumable(conn, Path(home) / "state.db", now=stamp)
        memlog.write_event("fingerprint_maintain", released=released)
    except Exception:
        memlog.write_event("fingerprint_maintain", reason="failed")
    finally:
        if opened and conn is not None:
            conn.close()
        with _QUEUE_LOCK:
            _MAINTAIN.pop(me, None)


def forget_fingerprint(conn, item_id: str) -> str:
    """Keep the blob as forgotten, or report that the hash is already gone.

    A kept row holds the blob, key id, lineage, and state forgotten. The sender
    hash, message date, and every link to the content are removed. Returns
    "kept" or "missing". Does not open its own transaction.
    """
    item_id = str(item_id or "")
    if not item_id:
        return "missing"
    with store.locked(conn):
        try:
            rows = conn.execute(
                "SELECT session_id, channel, signature_blob, state FROM fingerprint_seen WHERE item_id = ?",
                (item_id,),
            ).fetchall()
        except sqlite3.Error:
            return "missing"
        try:
            conn.execute("DELETE FROM fingerprint_shingles WHERE item_id = ?", (item_id,))
        except sqlite3.Error:
            return "missing"
        if not rows:
            return "missing"
        columns = {info[1] for info in conn.execute("PRAGMA table_info(fingerprint_seen)")}
        opaque = "forgotten:" + hashlib.sha256(item_id.encode("utf-8")).hexdigest()[:16]
        kept = False
        bare_open = False
        for row in rows:
            if not row["signature_blob"]:
                # Only a closed row may disappear without a gap. A seen or failed row is a lost hash.
                if str(row["state"] or "") != "closed":
                    bare_open = True
                continue
            kept = True
            conn.execute(
                "UPDATE fingerprint_seen SET item_id = ?, state = 'forgotten', "
                "sender_hash = '-', turn_id = '' "
                "WHERE session_id = ? AND channel = ? AND item_id = ?",
                (opaque, row["session_id"], row["channel"], item_id),
            )
            if "message_date" in columns:
                conn.execute(
                    "UPDATE fingerprint_seen SET message_date = '' "
                    "WHERE session_id = ? AND channel = ? AND item_id = ?",
                    (row["session_id"], row["channel"], opaque),
                )
            if "tool_name" in columns:
                conn.execute(
                    "UPDATE fingerprint_seen SET tool_name = '' "
                    "WHERE session_id = ? AND channel = ? AND item_id = ?",
                    (row["session_id"], row["channel"], opaque),
                )
        conn.execute("DELETE FROM fingerprint_seen WHERE item_id = ?", (item_id,))
        if bare_open:
            return "missing"
        return "kept" if kept else "empty"


def sweep_expired(conn, now: datetime) -> None:
    """Drop expired fingerprint rows. A swept outside row leaves the durable flag."""
    stamp = _stamp(now)
    with store.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            columns = {info[1] for info in conn.execute("PRAGMA table_info(fingerprint_seen)")}
            if "lineage_key" in columns:
                rows = conn.execute(
                    "SELECT session_id, lineage_key, state FROM fingerprint_seen "
                    "WHERE expires_at <= ? AND state != 'gap'",
                    (stamp,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT session_id, state FROM fingerprint_seen "
                    "WHERE expires_at <= ? AND state != 'gap'",
                    (stamp,),
                ).fetchall()
            for row in rows:
                if row["state"] == "closed":
                    continue
                lineage = row["lineage_key"] if "lineage_key" in row.keys() else ""
                _insert_gap(conn, row["session_id"], lineage)
            conn.execute(
                "DELETE FROM fingerprint_shingles WHERE expires_at <= ?",
                (stamp,),
            )
            conn.execute(
                "DELETE FROM fingerprint_seen WHERE expires_at <= ? AND state != 'gap'",
                (stamp,),
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise


def has_pending(session_id: str, channel: str, item_id: str) -> bool:
    """True when this call still has the pending row before_tool wrote."""
    conn, opened = _open_capture()
    if conn is None:
        return False
    try:
        with store.locked(conn):
            row = conn.execute(
                "SELECT 1 FROM fingerprint_seen WHERE session_id = ? AND channel = ? "
                "AND item_id = ? AND state = 'pending'",
                (session_id, channel, item_id),
            ).fetchone()
            return row is not None
    finally:
        if opened and conn is not None:
            conn.close()


def close_pending(session_id: str, channel: str, item_id: str) -> None:
    """Nothing quotable. The call is finished and does not block his words."""
    conn, opened = _open_capture()
    if conn is None:
        return
    try:
        with store.locked(conn):
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "UPDATE fingerprint_seen SET state = 'closed' "
                "WHERE session_id = ? AND channel = ? AND item_id = ? AND state = 'pending'",
                (session_id, channel, item_id),
            )
            conn.execute("COMMIT")
    finally:
        if opened and conn is not None:
            conn.close()


def delete_pending(session_id: str, channel: str, item_id: str) -> None:
    conn, opened = _open_capture()
    if conn is None:
        return
    try:
        with store.locked(conn):
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "DELETE FROM fingerprint_seen WHERE session_id = ? AND channel = ? "
                "AND item_id = ? AND state = 'pending'",
                (session_id, channel, item_id),
            )
            conn.execute("COMMIT")
    finally:
        if opened and conn is not None:
            conn.close()


def _mark_seen_only(session_id: str, channel: str, item_id: str, sender_hash: str, turn_id: str = "", lineage_key: str = "") -> None:
    conn = _CAPTURE_CONN
    opened = False
    try:
        if conn is None and _CAPTURE_HOME is not None:
            conn = store.open_store(_CAPTURE_HOME)
            opened = True
        if conn is None:
            return
        try:
            from .. import time_context
        except ImportError:
            import time_context
        now = time_context.capture_now()
        seen_at = _stamp(now)
        expires = _expires(now if now.tzinfo else now.replace(tzinfo=timezone.utc))
        with store.locked(conn):
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT INTO fingerprint_seen ("
                "session_id, item_id, channel, sender_hash, turn_id, state, seen_at, expires_at"
                ") VALUES (?, ?, ?, ?, ?, 'seen', ?, ?) "
                "ON CONFLICT(session_id, channel, item_id) DO UPDATE SET state = 'seen'",
                (session_id, item_id, channel, sender_hash or "-", turn_id or "", seen_at, expires),
            )
            columns = {info[1] for info in conn.execute("PRAGMA table_info(fingerprint_seen)")}
            if lineage_key and "lineage_key" in columns:
                conn.execute(
                    "UPDATE fingerprint_seen SET lineage_key = ? "
                    "WHERE session_id = ? AND channel = ? AND item_id = ?",
                    (lineage_key, session_id, channel, item_id),
                )
            conn.execute("COMMIT")
        try:
            from .. import log as memlog
        except ImportError:
            import log as memlog
        memlog.write_event("capture_capped", count=_CAPTURE_CAP)
    finally:
        if opened and conn is not None:
            conn.close()


def capture_idle(session_id: str) -> bool:
    """True when this session has no queued, deferred, or still-marking capture left."""
    with _QUEUE_LOCK:
        if _QUEUES.get(session_id) or _DEFERRED.get(session_id) or _CAPPED.get(session_id):
            return False
        worker = _WORKERS.get(session_id)
        if worker is not None and worker.is_alive() and worker is not threading.current_thread():
            return False
        return True


def _job_parts(job):
    if isinstance(job, tuple) and len(job) == 3 and isinstance(job[0], tuple):
        args, on_done, bound_home = job
    elif isinstance(job, tuple) and len(job) == 2 and isinstance(job[0], tuple):
        args, on_done = job
        bound_home = None
    else:
        args, on_done, bound_home = job, None, None
    return args, on_done, bound_home


def _deferred_gone(args) -> bool:
    """A deferred item whose seen row was forgotten is not shingled back."""
    session_id = args[0]
    item_id = args[2]
    conn, opened = _open_capture()
    if conn is None:
        return True
    try:
        if _item_forgotten(conn, item_id):
            return True
        with store.locked(conn):
            row = conn.execute(
                "SELECT state FROM fingerprint_seen WHERE session_id = ? AND item_id = ?",
                (session_id, item_id),
            ).fetchone()
            return row is None or str(row["state"] or "") != "seen"
    except sqlite3.Error:
        return True
    finally:
        if opened and conn is not None:
            conn.close()


def _drain(session_id: str) -> None:
    while True:
        deferred = False
        with _QUEUE_LOCK:
            me = threading.current_thread()
            if me in _STOPPING:
                _STOPPING.discard(me)
                if _WORKERS.get(session_id) is me:
                    _WORKERS.pop(session_id, None)
                    left = (_QUEUES.get(session_id) or []) + (_DEFERRED.get(session_id) or [])
                    if left and not _HOLD_DRAIN:
                        bound = _job_parts(left[0])[2]
                        _new_worker(session_id, bound if bound is not None else _CAPTURE_HOME)
                return
            queue = _QUEUES.get(session_id) or []
            waiting = _DEFERRED.get(session_id) or []
            if queue:
                job = queue.pop(0)
            elif waiting:
                job = waiting.pop(0)
                deferred = True
            else:
                _WORKERS.pop(session_id, None)
                return
        args, on_done, bound_home = _job_parts(job)
        try:
            if deferred and _deferred_gone(args):
                ok = False
            else:
                ok = _capture_once(*args, bound_home=bound_home) in ("present", "closed")
        except Exception:
            ok = False
        if on_done is not None:
            try:
                on_done(ok)
            except Exception:
                pass


def capture_shown(session_id: str, channel: str, item_id: str, text: str, sender_hash: str = "-", message_date: str = "", lineage_key: str = "", tool_name: str = "", pending_id: str = "", on_done=None) -> None:
    """Workspace entry. A failure or a slow store does not change the tool result."""
    # P11-T4: one worker per session. The cap bounds the queue. Over the cap, the item is seen now and shingled after the queue drains.
    # P11-T4: read the turn id here. The worker thread does not see the tool context.
    turn_id = _current_turn_id()
    generation = -1
    try:
        from .. import forget
    except ImportError:
        import forget
    probe = _CAPTURE_CONN
    if probe is not None:
        try:
            generation = int(forget.get_consolidation_generation(probe))
        except Exception:
            generation = -1
    args = (
        session_id, channel, item_id, text, sender_hash, turn_id, generation,
        message_date, lineage_key, tool_name, pending_id,
    )
    if _CAPTURE_CONN is not None:
        try:
            ok = _capture_once(*args) in ("present", "closed")
        except Exception:
            ok = False
        if on_done is not None:
            on_done(ok)
        return
    if _CAPTURE_HOME is None:
        if on_done is not None:
            on_done(False)
        return
    refused = False
    over = False
    with _QUEUE_LOCK:
        home = _CAPTURE_HOME
        if home is None or home in _CLOSED_HOMES:
            refused = True
        else:
            queue = _QUEUES.setdefault(session_id, [])
            if len(queue) >= _CAPTURE_CAP:
                over = True
                _CAPPED[session_id] = int(_CAPPED.get(session_id) or 0) + 1
            else:
                queue.append((args, on_done, home))
                worker = _WORKERS.get(session_id)
                if not _HOLD_DRAIN and (worker is None or not worker.is_alive()):
                    _new_worker(session_id, home)
    if over:
        try:
            _mark_seen_only(
                session_id, channel, item_id, sender_hash, turn_id, lineage_key=lineage_key
            )
        except Exception:
            pass
        with _QUEUE_LOCK:
            left = int(_CAPPED.get(session_id) or 0) - 1
            if left <= 0:
                _CAPPED.pop(session_id, None)
            else:
                _CAPPED[session_id] = left
            if home in _CLOSED_HOMES:
                refused = True
            else:
                _DEFERRED.setdefault(session_id, []).append((args, on_done, home))
                worker = _WORKERS.get(session_id)
                if not _HOLD_DRAIN and (worker is None or not worker.is_alive()):
                    _new_worker(session_id, home)
    if refused and on_done is not None:
        on_done(False)


def _related_ids(session_id: str, lineage_key: str):
    """Sessions whose rows belong to this conversation. None when the walk fails."""
    ids = []
    if session_id:
        ids.append(session_id)
    if lineage_key and lineage_key not in ids and lineage_key != LINEAGE_UNRESOLVED:
        ids.append(lineage_key)
    fn = _workspace_attr("taint", "lineage_sessions")
    if not callable(fn):
        return ids
    try:
        for sid in fn(session_id) or []:
            if sid and sid not in ids:
                ids.append(str(sid))
    except Exception:
        return None
    return ids


def _membership_roots(conn, session_id: str):
    """Roots recorded at capture. Empty when the table is absent."""
    try:
        rows = conn.execute(
            "SELECT root_at_capture FROM fingerprint_membership WHERE session_id = ?",
            (session_id,),
        ).fetchall()
    except sqlite3.Error:
        return []
    return [
        str(row[0]) for row in rows
        if row[0] and str(row[0]) != LINEAGE_UNRESOLVED
    ]


def _load_rows(conn, session_id: str, lineage_key: str):
    ids = _related_ids(session_id, lineage_key)
    if ids is None:
        return None
    roots = []
    for sid in list(ids):
        for root in _membership_roots(conn, sid):
            if root not in roots:
                roots.append(root)
    if lineage_key and lineage_key != LINEAGE_UNRESOLVED and lineage_key not in roots:
        roots.append(lineage_key)
    try:
        columns = {info[1] for info in conn.execute("PRAGMA table_info(fingerprint_seen)")}
        found = {}
        if "lineage_key" in columns and "key_id" in columns:
            for sid in ids:
                for row in conn.execute(
                    "SELECT session_id, item_id, state, lineage_key, expires_at, key_id, signature_blob "
                    "FROM fingerprint_seen WHERE session_id = ?",
                    (sid,),
                ):
                    found[(row["session_id"], row["item_id"])] = {name: row[name] for name in row.keys()}
            for root in roots:
                for row in conn.execute(
                    "SELECT session_id, item_id, state, lineage_key, expires_at, key_id, signature_blob "
                    "FROM fingerprint_seen WHERE lineage_key = ?",
                    (root,),
                ):
                    found[(row["session_id"], row["item_id"])] = {name: row[name] for name in row.keys()}
        elif "lineage_key" in columns:
            for sid in ids:
                for row in conn.execute(
                    "SELECT session_id, item_id, state, lineage_key, expires_at "
                    "FROM fingerprint_seen WHERE session_id = ?",
                    (sid,),
                ):
                    item = {name: row[name] for name in row.keys()}
                    item["key_id"] = ""
                    item["signature_blob"] = None
                    found[(row["session_id"], row["item_id"])] = item
        else:
            for row in conn.execute(
                "SELECT session_id, item_id, state, expires_at FROM fingerprint_seen WHERE session_id = ?",
                (session_id,),
            ):
                item = {name: row[name] for name in row.keys()}
                item["lineage_key"] = ""
                item["key_id"] = ""
                item["signature_blob"] = None
                found[(row["session_id"], row["item_id"])] = item
    except sqlite3.Error:
        return None
    rows = list(found.values())
    for row in rows:
        if row.get("lineage_key") != LINEAGE_UNRESOLVED:
            continue
        again = resolve_lineage(row["session_id"])
        if again == LINEAGE_UNRESOLVED:
            continue
        try:
            with store.locked(conn):
                conn.execute(
                    "UPDATE fingerprint_seen SET lineage_key = ? WHERE session_id = ? AND item_id = ?",
                    (again, row["session_id"], row["item_id"]),
                )
                conn.commit()
        except sqlite3.Error:
            return None
        row["lineage_key"] = again
    return rows


def coverage(conn, session_id: str, *, tainted: bool, now: datetime, lineage_key: str = "") -> str:
    """none, present, or unknown. A store error or a missed lineage is unknown."""
    with store.locked(conn):
        return _coverage_locked(
            conn, session_id, tainted=tainted, now=now, lineage_key=lineage_key
        )


def _coverage_locked(conn, session_id: str, *, tainted: bool, now: datetime, lineage_key: str = "") -> str:
    if lineage_key == LINEAGE_UNRESOLVED:
        return "unknown"
    stamp = _stamp(now)
    rows = _load_rows(conn, session_id, lineage_key)
    if rows is None:
        return "unknown"
    if not rows:
        return "unknown" if tainted else "none"
    for row in rows:
        if row.get("lineage_key") == LINEAGE_UNRESOLVED or row["state"] == "gap":
            return "unknown"
    # A closed row never improves coverage. Expired outside content stays unknown.
    # A forgotten row blocks quotes while its key still matches. It does not
    # by itself make the conversation unknown. A different key does.
    open_rows = [row for row in rows if row["state"] not in ("closed", "forgotten")]
    forgotten = [
        row for row in rows
        if row["state"] == "forgotten" and row["expires_at"] > stamp
    ]
    for row in open_rows:
        if row["expires_at"] <= stamp or row["state"] != "present":
            return "unknown"
    if not open_rows and not forgotten:
        return "none"
    if _legacy_shingles(conn, session_id, lineage_key, stamp):
        return "unknown"
    try:
        key = read_profile_key(_profile_home(), create=False)
    except KeyUnreadable:
        return "unknown"
    if not _key_matches(conn, key):
        return "unknown"
    current = key_id(key)
    for row in open_rows:
        if str(row.get("key_id") or "") != current or not row.get("signature_blob"):
            return "unknown"
    for row in forgotten:
        if str(row.get("key_id") or "") != current or not row.get("signature_blob"):
            return "unknown"
    if not open_rows:
        return "none"
    return "present"


def _legacy_shingles(conn, session_id: str, lineage_key: str, stamp: str) -> bool:
    """Old one-hash rows cannot be re-keyed. The conversation stays unknown."""
    try:
        if lineage_key:
            row = conn.execute(
                "SELECT 1 FROM fingerprint_shingles s "
                "JOIN fingerprint_seen f ON f.session_id = s.session_id AND f.item_id = s.item_id "
                "WHERE s.expires_at > ? AND (f.session_id = ? OR f.lineage_key = ?) LIMIT 1",
                (stamp, session_id, lineage_key),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT 1 FROM fingerprint_shingles "
                "WHERE session_id = ? AND expires_at > ? LIMIT 1",
                (session_id, stamp),
            ).fetchone()
    except sqlite3.Error:
        return True
    return row is not None


def _key_matches(conn, key: Optional[bytes]) -> bool:
    if key is None:
        return False
    try:
        row = conn.execute(
            "SELECT value FROM meta WHERE key = ?",
            (_KEY_TAG,),
        ).fetchone()
    except sqlite3.Error:
        return False
    if row is None:
        return False
    return hmac.compare_digest(str(row["value"]), key_tag(key))


class LookupFailed(sqlite3.Error):
    """A lineage read failed. Callers treat that as unknown, never as his words."""


class _DecisionIndex:
    """One load of the key and the blobs for a single coverage decision."""

    def __init__(self, pieces: dict, key: Optional[bytes], failed: str = ""):
        self.pieces = pieces
        self.key = key
        self.failed = failed
        self._hmac = {}

    def hit(self, digest: str):
        if self.failed:
            raise LookupFailed(self.failed)
        if not self.pieces or self.key is None:
            return None
        piece = self._hmac.get(digest)
        if piece is None:
            piece = keyed_digest(self.key, digest)
            self._hmac[digest] = piece
        return self.pieces.get(piece)


_BOUND_INDEX = threading.local()


def _build_index(conn, session_id: str, lineage_key: str, stamp: str) -> _DecisionIndex:
    with store.locked(conn):
        return _build_index_locked(conn, session_id, lineage_key, stamp)


def _build_index_locked(conn, session_id: str, lineage_key: str, stamp: str) -> _DecisionIndex:
    if lineage_key == LINEAGE_UNRESOLVED:
        return _DecisionIndex({}, None, "lineage unresolved")
    rows = _load_rows(conn, session_id, lineage_key)
    if rows is None:
        return _DecisionIndex({}, None, "store")
    # Nothing was stored. A missing key is not outside content.
    if not rows:
        if _legacy_shingles(conn, session_id, lineage_key, stamp):
            return _DecisionIndex({}, None, "legacy shingles")
        return _DecisionIndex({}, None)
    if any(row.get("lineage_key") == LINEAGE_UNRESOLVED for row in rows):
        return _DecisionIndex({}, None, "lineage unresolved")
    try:
        key = read_profile_key(_profile_home(), create=False)
    except KeyUnreadable:
        return _DecisionIndex({}, None, "fingerprint key unavailable")
    if not _key_matches(conn, key):
        return _DecisionIndex({}, None, "fingerprint key unavailable")
    if _legacy_shingles(conn, session_id, lineage_key, stamp):
        return _DecisionIndex({}, None, "legacy shingles")
    current = key_id(key)
    pieces = {}
    for row in rows:
        if row["expires_at"] <= stamp or row["state"] not in ("present", "forgotten"):
            continue
        if str(row.get("key_id") or "") != current:
            return _DecisionIndex({}, None, "other key")
    for row in rows:
        if row["expires_at"] <= stamp or row["state"] not in ("present", "forgotten"):
            continue
        if str(row.get("key_id") or "") != current:
            continue
        blob = row.get("signature_blob") or b""
        for offset in range(0, len(blob) - (len(blob) % 8), 8):
            pieces.setdefault(blob[offset:offset + 8], (row["state"], row["item_id"]))
    return _DecisionIndex(pieces, key)


def bind_decision(conn, session_id: str, now: datetime, lineage_key: str = "") -> None:
    """Load the blobs once for every quote check in this decision."""
    stamp = _stamp(now)
    _BOUND_INDEX.value = (
        (id(conn), session_id, lineage_key, stamp),
        _build_index(conn, session_id, lineage_key, stamp),
    )


def release_decision() -> None:
    _BOUND_INDEX.value = None


def _index_for(conn, session_id: str, lineage_key: str, stamp: str) -> _DecisionIndex:
    bound = getattr(_BOUND_INDEX, "value", None)
    if bound is not None and bound[0] == (id(conn), session_id, lineage_key, stamp):
        return bound[1]
    return _build_index(conn, session_id, lineage_key, stamp)


def matching_item(conn, session_id: str, message: str, now: datetime, lineage_key: str = ""):
    """Item id whose stored hashes match this text, or None. No source text."""
    # P11-T4: production quotes are hashes scoped to this session and its lineage.
    stamp = _stamp(now)
    wanted = _message_signatures(message)
    if not wanted:
        return None
    index = _index_for(conn, session_id, lineage_key, stamp)
    for digest in wanted:
        hit = index.hit(digest)
        if hit is not None and hit[0] == "present":
            return hit[1]
    return None


def quote_kind(conn, session_id: str, message: str, now: datetime, lineage_key: str = "") -> str:
    """present, forgotten, or empty. A forgotten hit is not a source id."""
    stamp = _stamp(now)
    wanted = _message_signatures(message)
    if not wanted:
        return ""
    index = _index_for(conn, session_id, lineage_key, stamp)
    found = set()
    for digest in wanted:
        hit = index.hit(digest)
        if hit is not None:
            found.add(hit[0])
    if "present" in found:
        return "present"
    if "forgotten" in found:
        return "forgotten"
    return ""


def window_stored(conn, session_id: str, words, now: datetime, lineage_key: str = "") -> bool:
    if len(words) < 6:
        return False
    stamp = _stamp(now)
    digest = _digest([_token_hash(word) for word in words])
    return _index_for(conn, session_id, lineage_key, stamp).hit(digest) is not None


def quotes_stored(conn, session_id: str, message: str, now: datetime, lineage_key: str = "") -> bool:
    stamp = _stamp(now)
    wanted = _message_signatures(message)
    if not wanted:
        return False
    index = _index_for(conn, session_id, lineage_key, stamp)
    for digest in wanted:
        if index.hit(digest) is not None:
            return True
    return False


def mark_unaccounted(conn, session_id: str, lineage_key: str) -> None:
    """The caller's transaction records taint that no longer has a blob."""
    _insert_gap(conn, session_id, lineage_key)


def forget_item(conn, item_id: str) -> None:
    # P11-T4: forgetting a source item removes its hashes. No text is logged.
    with store.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute("DELETE FROM fingerprint_shingles WHERE item_id = ?", (item_id,))
            conn.execute("DELETE FROM fingerprint_seen WHERE item_id = ?", (item_id,))
            conn.execute(
                "UPDATE episode_attribution SET source_ref = NULL WHERE source_ref = ?",
                (item_id,),
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise


def forget_session(conn, session_id: str) -> None:
    with store.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(
                "DELETE FROM fingerprint_shingles WHERE session_id = ?",
                (session_id,),
            )
            conn.execute(
                "DELETE FROM fingerprint_seen WHERE session_id = ?",
                (session_id,),
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
