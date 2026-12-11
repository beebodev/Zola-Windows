"""Session fingerprints. Hashes only. Message text is not stored."""

from __future__ import annotations

import hashlib
import re
import sqlite3
from datetime import datetime, timedelta, timezone

try:
    from .. import forget
    from .. import store
except ImportError:
    import forget
    import store

RETENTION_DAYS = 7
_LETTERS = "abcdefghijklmnopqrstuvwxyz"
_CLAUSE = re.compile(r"[.;]|\b(?:and|but|though)\b", re.IGNORECASE)


def tokens(text: str) -> list:
    folded = forget.normalize_apostrophes(text or "").casefold()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", folded)
    return [part for part in cleaned.split() if part]


def clauses(text: str) -> list:
    parts = []
    for piece in _CLAUSE.split(text or ""):
        row = tokens(piece)
        if row:
            parts.append(row)
    return parts


def _edit1(token: str):
    if not token.isalpha() or not 1 <= len(token) <= 12:
        return ()
    found = []
    for index in range(len(token)):
        found.append(token[:index] + token[index + 1 :])
        for letter in _LETTERS:
            if letter != token[index]:
                found.append(token[:index] + letter + token[index + 1 :])
    for index in range(len(token) + 1):
        for letter in _LETTERS:
            found.append(token[:index] + letter + token[index:])
    return found


def _digest(words) -> str:
    return hashlib.sha256(" ".join(words).encode("utf-8")).hexdigest()


def shingle_hashes(text: str) -> list:
    """Hashes of source windows. One token in a window may be edit-distance 1."""
    # P11-T4: the quote rule is a 6-token run or a whole clause of at least 4 tokens.
    found = []
    seen = set()

    def _add(words) -> None:
        if len(words) < 4:
            return
        digest = _digest(words)
        if digest not in seen:
            seen.add(digest)
            found.append(digest)

    whole = tokens(text)
    for start in range(0, max(0, len(whole) - 5)):
        window = whole[start : start + 6]
        _add(window)
        for pos, token in enumerate(window):
            for variant in _edit1(token):
                edited = list(window)
                edited[pos] = variant
                _add(edited)
    for clause in clauses(text):
        if len(clause) < 4:
            continue
        _add(clause)
        for pos, token in enumerate(clause):
            for variant in _edit1(token):
                edited = list(clause)
                edited[pos] = variant
                _add(edited)
    return found


def message_windows(text: str) -> list:
    whole = tokens(text)
    windows = []
    for start in range(0, max(0, len(whole) - 5)):
        windows.append(whole[start : start + 6])
    for clause in clauses(text):
        if len(clause) >= 4:
            windows.append(clause)
        for length in range(4, len(clause) + 1):
            for start in range(0, len(clause) - length + 1):
                windows.append(clause[start : start + length])
    return windows


def quotes_text(message: str, *sources: str) -> bool:
    """True when the message contains a source window under the quote rule."""
    wanted = {_digest(window) for window in message_windows(message)}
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


def capture(conn, session_id: str, channel: str, item_id: str, sender_hash: str, text: str, now: datetime):
    """Write the seen row, then shingles. A shingle failure leaves state seen."""
    seen_at = _stamp(now)
    expires = _expires(now if now.tzinfo else now.replace(tzinfo=timezone.utc))
    with store.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(
                "INSERT INTO fingerprint_seen ("
                "session_id, item_id, channel, sender_hash, state, seen_at, expires_at"
                ") VALUES (?, ?, ?, ?, 'seen', ?, ?) "
                "ON CONFLICT(session_id, channel, item_id) DO UPDATE SET "
                "sender_hash = excluded.sender_hash, state = 'seen', "
                "seen_at = excluded.seen_at, expires_at = excluded.expires_at",
                (session_id, item_id, channel, sender_hash, seen_at, expires),
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    try:
        hashes = shingle_hashes(text)
    except Exception:
        return "seen"
    with store.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(
                "DELETE FROM fingerprint_shingles WHERE session_id = ? AND item_id = ?",
                (session_id, item_id),
            )
            for digest in hashes:
                conn.execute(
                    "INSERT INTO fingerprint_shingles ("
                    "session_id, item_id, shingle_hash, expires_at"
                    ") VALUES (?, ?, ?, ?)",
                    (session_id, item_id, digest, expires),
                )
            conn.execute(
                "UPDATE fingerprint_seen SET state = 'present' "
                "WHERE session_id = ? AND channel = ? AND item_id = ?",
                (session_id, channel, item_id),
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return "present"


def coverage(conn, session_id: str, *, tainted: bool, now: datetime) -> str:
    """none, present, or unknown. A store error is unknown."""
    stamp = _stamp(now)
    try:
        rows = conn.execute(
            "SELECT item_id, state FROM fingerprint_seen "
            "WHERE session_id = ? AND expires_at > ?",
            (session_id, stamp),
        ).fetchall()
    except sqlite3.Error:
        return "unknown"
    if not rows:
        return "unknown" if tainted else "none"
    for row in rows:
        if row["state"] != "present":
            return "unknown"
        live = conn.execute(
            "SELECT 1 FROM fingerprint_shingles "
            "WHERE session_id = ? AND item_id = ? AND expires_at > ? LIMIT 1",
            (session_id, row["item_id"], stamp),
        ).fetchone()
        if live is None:
            return "unknown"
    return "present"


def quotes_stored(conn, session_id: str, message: str, now: datetime) -> bool:
    stamp = _stamp(now)
    wanted = [_digest(window) for window in message_windows(message)]
    if not wanted:
        return False
    for digest in wanted:
        hit = conn.execute(
            "SELECT 1 FROM fingerprint_shingles "
            "WHERE session_id = ? AND shingle_hash = ? AND expires_at > ? LIMIT 1",
            (session_id, digest, stamp),
        ).fetchone()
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
