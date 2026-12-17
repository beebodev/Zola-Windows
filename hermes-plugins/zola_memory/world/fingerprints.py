"""Session fingerprints. Hashes only. Message text is not stored."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import sqlite3
import threading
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
    if _CAPTURE_HOME is not None:
        return Path(_CAPTURE_HOME)
    env = os.environ.get("HERMES_HOME")
    if env:
        return Path(env)
    return None


def profile_key_path(home: Path) -> Path:
    return Path(home) / store.DB_DIRNAME / _KEY_FILE


def read_profile_key(home: Optional[Path], create: bool = False) -> Optional[bytes]:
    """The per-profile key. It is never logged. A bad file is a missing key."""
    if home is None:
        return None
    path = profile_key_path(home)
    try:
        if path.is_file():
            data = path.read_bytes()
            return data if len(data) == 32 else None
        if not create:
            return None
        path.parent.mkdir(parents=True, exist_ok=True)
        data = os.urandom(32)
        path.write_bytes(data)
        return data
    except OSError:
        return None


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


def key_tag(key: bytes) -> str:
    return hmac.new(key, _KEY_LABEL, hashlib.sha256).hexdigest()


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
    return (seen_at + timedelta(days=RETENTION_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")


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


def capture(conn, session_id: str, channel: str, item_id: str, sender_hash: str, text: str, now: datetime, turn_id: str = "", generation: int = -1, message_date: str = "", lineage_key: str = "", tool_name: str = "", pending_id: str = ""):
    """Write the seen row, then shingles. A shingle failure leaves state seen."""
    seen_at = _stamp(now)
    expires = _expires(now if now.tzinfo else now.replace(tzinfo=timezone.utc))
    with store.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            # P11-T5: the check and the write share this transaction.
            if _drop_for_forget(conn, session_id, item_id, generation):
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
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return "closed"
    with store.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            key = read_profile_key(_profile_home(), create=True)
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
                "UPDATE fingerprint_seen SET state = 'present', signature_blob = ? "
                "WHERE session_id = ? AND channel = ? AND item_id = ?",
                (blob, session_id, channel, item_id),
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
_WORKERS: dict = {}
_QUEUE_LOCK = threading.Lock()


def capture_home() -> Optional[Path]:
    return _CAPTURE_HOME


def set_capture_home(home: Optional[Path]) -> None:
    global _CAPTURE_HOME
    _CAPTURE_HOME = None if home is None else Path(home)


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
) -> None:
    conn = _CAPTURE_CONN
    opened = False
    try:
        if conn is None and _CAPTURE_HOME is not None:
            conn = store.open_store(_CAPTURE_HOME)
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


def _email_hash(address: str) -> str:
    """The bytes contact_index resolves. A display name is never hashed."""
    try:
        import address_hash
    except ImportError:
        return "-"
    try:
        return str(address_hash.address_hash(address))
    except Exception:
        return "-"


def _sender_and_date(body, sender_hash: str) -> tuple:
    sender = sender_hash or "-"
    message_date = ""
    if isinstance(body, dict):
        if body.get("sender_hash"):
            sender = str(body["sender_hash"])
        elif body.get("from_address"):
            sender = _email_hash(str(body["from_address"]))
        elif body.get("phone"):
            try:
                import phone_ids
                sender = str(phone_ids.hash(str(body["phone"])))
            except Exception:
                sender = "-"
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


def _drain(session_id: str) -> None:
    while True:
        with _QUEUE_LOCK:
            queue = _QUEUES.get(session_id) or []
            if not queue:
                _WORKERS.pop(session_id, None)
                return
            job = queue.pop(0)
        args, on_done = job if isinstance(job, tuple) and len(job) == 2 and isinstance(job[0], tuple) else (job, None)
        try:
            ok = _capture_once(*args) in ("present", "closed")
        except Exception:
            ok = False
        if on_done is not None:
            try:
                on_done(ok)
            except Exception:
                pass


def capture_shown(session_id: str, channel: str, item_id: str, text: str, sender_hash: str = "-", message_date: str = "", lineage_key: str = "", tool_name: str = "", pending_id: str = "", on_done=None) -> None:
    """Workspace entry. A failure or a slow store does not change the tool result."""
    # P11-T4: one worker per session. Over the cap, the item is seen and not shingled.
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
    start = False
    worker = None
    with _QUEUE_LOCK:
        queue = _QUEUES.setdefault(session_id, [])
        if len(queue) >= _CAPTURE_CAP:
            over = True
        else:
            queue.append((args, on_done))
            over = False
            worker = _WORKERS.get(session_id)
            if not _HOLD_DRAIN and (worker is None or not worker.is_alive()):
                worker = threading.Thread(target=_drain, args=(session_id,), daemon=True)
                _WORKERS[session_id] = worker
                start = True
    if start and worker is not None:
        try:
            worker.start()
        except Exception:
            pass
    if over:
        try:
            _mark_seen_only(
                session_id, channel, item_id, sender_hash, turn_id, lineage_key=lineage_key
            )
        except Exception:
            pass
        ok = False
        if on_done is not None:
            on_done(ok)


def coverage(conn, session_id: str, *, tainted: bool, now: datetime, lineage_key: str = "") -> str:
    """none, present, or unknown. A store error or a missed lineage is unknown."""
    if lineage_key == LINEAGE_UNRESOLVED:
        return "unknown"
    stamp = _stamp(now)
    try:
        columns = {info[1] for info in conn.execute("PRAGMA table_info(fingerprint_seen)")}
        lineage_col = "lineage_key" in columns
        if lineage_key and lineage_col:
            rows = conn.execute(
                "SELECT session_id, item_id, state, lineage_key, expires_at FROM fingerprint_seen "
                "WHERE session_id = ? OR lineage_key = ?",
                (session_id, lineage_key),
            ).fetchall()
        elif lineage_col:
            rows = conn.execute(
                "SELECT session_id, item_id, state, lineage_key, expires_at FROM fingerprint_seen "
                "WHERE session_id = ?",
                (session_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT session_id, item_id, state, expires_at FROM fingerprint_seen "
                "WHERE session_id = ?",
                (session_id,),
            ).fetchall()
    except sqlite3.Error:
        return "unknown"
    if not rows:
        return "unknown" if tainted else "none"
    if lineage_col:
        for row in rows:
            if row["lineage_key"] == LINEAGE_UNRESOLVED or row["state"] == "gap":
                return "unknown"
    elif any(row["state"] == "gap" for row in rows):
        return "unknown"
    # A closed row never improves coverage. Expired outside content stays unknown.
    open_rows = [row for row in rows if row["state"] != "closed"]
    if not open_rows:
        return "none"
    for row in open_rows:
        if row["expires_at"] <= stamp or row["state"] != "present":
            return "unknown"
    if _legacy_shingles(conn, session_id, lineage_key, stamp):
        return "unknown"
    key = read_profile_key(_profile_home(), create=False)
    if not _key_matches(conn, key):
        return "unknown"
    for row in open_rows:
        blob = conn.execute(
            "SELECT signature_blob FROM fingerprint_seen "
            "WHERE session_id = ? AND item_id = ?",
            (row["session_id"], row["item_id"]),
        ).fetchone()
        if blob is None or not blob["signature_blob"]:
            return "unknown"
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


def _shingle_hit(conn, session_id: str, digest: str, stamp: str, lineage_key: str):
    if lineage_key == LINEAGE_UNRESOLVED:
        raise LookupFailed("lineage unresolved")
    key = read_profile_key(_profile_home(), create=False)
    if not _key_matches(conn, key):
        raise LookupFailed("fingerprint key unavailable")
    if _legacy_shingles(conn, session_id, lineage_key, stamp):
        raise LookupFailed("legacy shingles")
    try:
        if lineage_key:
            rows = conn.execute(
                "SELECT item_id, signature_blob FROM fingerprint_seen "
                "WHERE expires_at > ? AND state = 'present' "
                "AND (session_id = ? OR lineage_key = ?)",
                (stamp, session_id, lineage_key),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT item_id, signature_blob FROM fingerprint_seen "
                "WHERE session_id = ? AND expires_at > ? AND state = 'present'",
                (session_id, stamp),
            ).fetchall()
    except sqlite3.Error as exc:
        if lineage_key:
            raise LookupFailed(str(exc)) from exc
        raise
    for row in rows:
        if blob_contains(row["signature_blob"] or b"", key, digest):
            return row
    return None


def matching_item(conn, session_id: str, message: str, now: datetime, lineage_key: str = ""):
    """Item id whose stored hashes match this text, or None. No source text."""
    # P11-T4: production quotes are hashes scoped to this session and its lineage.
    stamp = _stamp(now)
    wanted = _message_signatures(message)
    if not wanted:
        return None
    for digest in wanted:
        hit = _shingle_hit(conn, session_id, digest, stamp, lineage_key)
        if hit is not None:
            return hit["item_id"]
    return None


def window_stored(conn, session_id: str, words, now: datetime, lineage_key: str = "") -> bool:
    if len(words) < 6:
        return False
    stamp = _stamp(now)
    digest = _digest([_token_hash(word) for word in words])
    hit = _shingle_hit(conn, session_id, digest, stamp, lineage_key)
    return hit is not None


def quotes_stored(conn, session_id: str, message: str, now: datetime, lineage_key: str = "") -> bool:
    stamp = _stamp(now)
    wanted = _message_signatures(message)
    if not wanted:
        return False
    for digest in wanted:
        hit = _shingle_hit(conn, session_id, digest, stamp, lineage_key)
        if hit is not None:
            return True
    return False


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
