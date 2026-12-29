"""Renderer for USER.md and MEMORY.md. Temporary notebook entries until T7."""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    from .. import log as memlog
    from .. import store
except ImportError:
    import log as memlog
    import store

# P11-T6: one header for imported lines. The token notify is not shown.
HEADER = "Kept before 2026-12-14; who said these wasn't recorded."
_WORD = re.compile(r"[a-z0-9']+")
_SENSITIVITY = frozenset({"ordinary", "personal", "sensitive"})
_STATUS_NAME = "memory_status.json"


def _yaml_list_has(raw: str, key: str, item: str) -> bool:
    capture = False
    key_indent = 0
    for line in raw.splitlines():
        stripped = line.split("#", 1)[0].rstrip()
        if not stripped.strip():
            continue
        indent = len(stripped) - len(stripped.lstrip(" "))
        text = stripped.strip().strip("\"'")
        if text.startswith(key + ":"):
            capture = True
            key_indent = indent
            continue
        if capture and indent <= key_indent:
            capture = False
        if capture and text in (f"- {item}", item):
            return True
    return False


def note_builtin_memory_tool(hermes_home: Path) -> None:
    """Startup only. Say so when zola_memory is on and the built-in tool still is."""
    path = Path(hermes_home) / "config.yaml"
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return
    provider = ""
    for line in raw.splitlines():
        stripped = line.split("#", 1)[0].strip()
        if stripped.startswith("provider:"):
            provider = stripped.split(":", 1)[1].strip().strip("\"'")
            break
    if provider != "zola_memory":
        return
    if not _yaml_list_has(raw, "platform_toolsets", "memory"):
        return
    if _yaml_list_has(raw, "disabled_toolsets", "memory"):
        return
    try:
        from .. import log as memlog
    except ImportError:
        import log as memlog
    memlog.write_event("zola_memory.builtin_memory_offered", offered=1)


def cutover_enabled(hermes_home: Path) -> bool:
    """True when this profile's config disables the memory toolset."""
    path = Path(hermes_home) / "config.yaml"
    if not path.is_file():
        return False
    in_agent = False
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    for line in lines:
        if line.startswith("agent:"):
            in_agent = True
            continue
        if in_agent and line and not line.startswith((" ", "\t", "#")):
            in_agent = False
        if not in_agent:
            continue
        stripped = line.strip()
        if stripped.startswith("disabled_toolsets:") and "memory" in stripped:
            return True
        if stripped in ("- memory", "- 'memory'", '- "memory"'):
            return True
    return False


def char_limits(hermes_home: Path) -> Tuple[int, int]:
    """Hermes defaults, replaced by the profile's memory limits when present."""
    user_limit, memory_limit = 1375, 2200
    path = Path(hermes_home) / "config.yaml"
    if not path.is_file():
        return user_limit, memory_limit
    in_memory = False
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return user_limit, memory_limit
    for line in lines:
        if line.startswith("memory:"):
            in_memory = True
            continue
        if in_memory and line and not line.startswith((" ", "\t", "#")):
            break
        if not in_memory or ":" not in line:
            continue
        key, _, raw = line.strip().partition(":")
        try:
            value = int(raw.strip().strip("'\""))
        except ValueError:
            continue
        if key == "user_char_limit":
            user_limit = value
        elif key == "memory_char_limit":
            memory_limit = value
    return user_limit, memory_limit


_SAVED_GUIDANCE = "Describe only what is in stored_text."


def _refused(reason: str, guidance: str, **extra: Any) -> Dict[str, Any]:
    """A refused save names no stored sentence. The guidance says nothing was kept."""
    text = guidance
    if "nothing was kept" not in text.casefold():
        text = text.rstrip() + " Nothing was kept."
    payload = {"ok": False, "state": "refused", "reason": reason, "guidance": text}
    payload.update(extra)
    return payload


def normalize_text(text: str) -> str:
    return " ".join((text or "").split())


def import_key(target: str, text: str) -> str:
    # P11-T6: hash of the file and the normalized line, not a fact-row id.
    norm = normalize_text(text).casefold()
    raw = f"notebook-entry:v1:{target}:{norm}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


# Leading articles are not part of the name. v1 keys stay matchable.
_ARTICLES = ("the", "a", "an", "my", "our", "that", "this")
_ARTICLE_WORDS = frozenset(_ARTICLES)


def _name_words(phrase: str) -> List[str]:
    return _WORD.findall((phrase or "").casefold())


def _without_leading_articles(words: List[str]) -> List[str]:
    index = 0
    while index < len(words) and words[index] in _ARTICLE_WORDS:
        index += 1
    return words[index:]


def _v1_name_key(words: List[str]) -> str:
    raw = f"name-key:v1:{' '.join(words)}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def name_spoken(name: str, text: str) -> bool:
    """True when the name is said as its own words, not as part of another word."""
    wanted = [part for part in _WORD.findall((name or "").casefold()) if part]
    if not wanted:
        return False
    words = _WORD.findall((text or "").casefold())
    width = len(wanted)
    for index in range(0, len(words) - width + 1):
        piece = words[index : index + width]
        if piece[:-1] == wanted[:-1] and (
            piece[-1] == wanted[-1] or piece[-1] == wanted[-1] + "'s"
        ):
            return True
    return False


def name_key(phrase: str) -> str:
    """One key for a suppression, a set-aside, a save match, and a lift."""
    words = _without_leading_articles(_name_words(phrase))
    raw = f"name-key:v2:{' '.join(words)}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def word_runs(text: str) -> List[str]:
    """Every normalized run of one to four words."""
    words = _name_words(text)
    runs: List[str] = []
    for size in range(1, 5):
        for index in range(0, len(words) - size + 1):
            runs.append(" ".join(words[index : index + size]))
    return runs


def run_keys(text: str) -> List[str]:
    keys: List[str] = []
    for run in word_runs(text):
        if not _without_leading_articles(_name_words(run)):
            continue
        keys.append(name_key(run))
    return keys


def match_keys(phrase: str) -> List[str]:
    """New key, plus the old key of every short run with and without a leading article."""
    words = _name_words(phrase)
    seen = set()
    found: List[str] = []

    def add(key: str) -> None:
        if key in seen:
            return
        seen.add(key)
        found.append(key)

    if _without_leading_articles(words):
        add(name_key(phrase))
    for size in range(1, 5):
        for index in range(0, len(words) - size + 1):
            run = words[index : index + size]
            if _without_leading_articles(run):
                add(name_key(" ".join(run)))
            add(_v1_name_key(run))
            if run[0] in _ARTICLE_WORDS and len(run) > 1:
                add(_v1_name_key(run[1:]))
            if run[0] not in _ARTICLE_WORDS:
                for article in _ARTICLES:
                    add(_v1_name_key([article, *run]))
    return found


def match_form(phrase: str, stored_key: str) -> str:
    """new when the stored key is the normalized form. Otherwise it is an old key."""
    if _without_leading_articles(_name_words(phrase)) and stored_key == name_key(phrase):
        return "new"
    if stored_key in run_keys(phrase):
        return "new"
    return "old"


def status_path(hermes_home: Path) -> Path:
    return store.db_path(hermes_home).parent / _STATUS_NAME


def write_status(hermes_home: Path, *, ready: bool, startup_id: str, reason: str) -> None:
    # P11-T6: content-free. The client accepts ready only for this serve process.
    path = status_path(hermes_home)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = (
        '{"ready":%s,"startup_id":"%s","reason":"%s"}\n'
        % ("true" if ready else "false", startup_id, reason)
    )
    tmp = path.with_name(
        "%s.%s.%s.tmp" % (path.name, os.getpid(), threading.get_ident())
    )
    tmp.write_text(body, encoding="utf-8")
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


def read_status(hermes_home: Path) -> Dict[str, Any]:
    path = status_path(hermes_home)
    if not path.is_file():
        return {"ready": False, "startup_id": "", "reason": "missing"}
    try:
        import json

        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"ready": False, "startup_id": "", "reason": "unreadable"}
    if not isinstance(payload, dict):
        return {"ready": False, "startup_id": "", "reason": "unreadable"}
    return {
        "ready": bool(payload.get("ready")),
        "startup_id": str(payload.get("startup_id") or ""),
        "reason": str(payload.get("reason") or ""),
    }


def _archived_ids(conn: sqlite3.Connection) -> set:
    try:
        rows = conn.execute(
            "SELECT entity_id FROM suppression WHERE record_kind = 'archive' "
            "AND lifted_at IS NULL AND entity_id IS NOT NULL"
        ).fetchall()
    except sqlite3.Error:
        return set()
    return {str(row["entity_id"]) for row in rows if row["entity_id"]}


def _blocked_name_keys(conn: sqlite3.Connection) -> set:
    try:
        rows = conn.execute(
            "SELECT name_key FROM suppression WHERE lifted_at IS NULL "
            "AND name_key IS NOT NULL AND name_key != ''"
        ).fetchall()
    except sqlite3.Error:
        return set()
    return {str(row["name_key"]) for row in rows}


def active_entries(conn: sqlite3.Connection) -> List[sqlite3.Row]:
    with store.locked(conn):
        return list(
            conn.execute(
                "SELECT * FROM notebook_entries WHERE record_state = 'active' "
                "ORDER BY indexed_at, import_key"
            ).fetchall()
        )


def rendered_rows(conn: sqlite3.Connection) -> List[sqlite3.Row]:
    """Active, not sensitive, not archived, not name-suppressed."""
    with store.locked(conn):
        return _rendered_rows_locked(conn)


def _rendered_rows_locked(conn: sqlite3.Connection) -> List[sqlite3.Row]:
    archived = _archived_ids(conn)
    blocked = _blocked_name_keys(conn)
    chosen = []
    for row in active_entries(conn):
        if str(row["sensitivity"] or "") == "sensitive":
            continue
        try:
            in_file = row["in_file"]
        except (KeyError, IndexError):
            in_file = 1
        if in_file is not None and int(in_file) == 0:
            continue
        subject = str(row["subject_entity_id"] or "")
        if subject and subject in archived:
            continue
        party = str(row["source_party_id"] or "")
        if party and party in archived:
            continue
        if str(row["name_key"] or "") in blocked:
            continue
        if _shared_name_vehicle_line(conn, str(row["text"] or "")):
            continue
        chosen.append(row)
    return chosen


def _shared_name_vehicle_line(conn: sqlite3.Connection, text: str) -> bool:
    """A car line stays out of the file while that person's name is shared."""
    folded = (text or "").casefold()
    if not folded:
        return False
    shared = [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM entities WHERE status = 'active' AND kind = 'person' "
            "GROUP BY name HAVING COUNT(*) > 1"
        )
        if str(row[0] or "").strip()
    ]
    if not shared:
        return False
    people = [
        str(row[0])
        for row in conn.execute(
            "SELECT id FROM entities WHERE status = 'active' AND kind = 'person' AND name IN (%s)"
            % ",".join("?" for _ in shared),
            shared,
        )
    ]
    heads = []
    for person_id in people:
        for claim in conn.execute(
            "SELECT object_entity_id FROM claims WHERE subject_id = ? "
            "AND predicate IN ('owns', 'uses') AND record_state = 'active' "
            "AND object_entity_id IS NOT NULL",
            (person_id,),
        ):
            name = conn.execute(
                "SELECT name FROM entities WHERE id = ?",
                (str(claim[0]),),
            ).fetchone()
            vehicle = str(name[0] if name else "")
            parts = [
                part for part in vehicle.casefold().split()
                if part not in {"a", "an", "the", "my", "his", "her"}
            ]
            if parts:
                heads.append(parts[-1])
    return any(head and head in folded for head in heads)


def _age_suffix(about_time: str, clock: datetime) -> str:
    if not about_time:
        return ""
    try:
        stamp = datetime.fromisoformat(about_time.replace("Z", "+00:00"))
    except ValueError:
        return ""
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    days = (clock.astimezone(timezone.utc) - stamp.astimezone(timezone.utc)).days
    if days < 0:
        days = 0
    unit = "day" if days == 1 else "days"
    return f" · {days} {unit}"


def _field(row: Any, name: str) -> str:
    try:
        value = row[name]
    except (KeyError, IndexError, TypeError):
        return ""
    return str(value or "")


def said_on(row: Any) -> str:
    """The day he saved his own note. Someone else's line has no such day."""
    if _field(row, "origin_class") != "save":
        return ""
    if _field(row, "source_channel"):
        return ""
    stamp = _field(row, "indexed_at")
    if len(stamp) < 10 or stamp[4] != "-" or stamp[7] != "-":
        return ""
    return "Said %s. " % stamp[:10]


def kept_on(conn: sqlite3.Connection, day: str, include_private: bool = False) -> Dict[str, Any]:
    """Active notes for one local day, oldest first. Forgotten and set-aside rows are omitted."""
    notes = []
    private_count = 0
    with store.locked(conn):
        rows = conn.execute(
            "SELECT * FROM notebook_entries WHERE record_state = 'active' ORDER BY indexed_at, import_key"
        ).fetchall()
    for row in rows:
        stamp = str(row["indexed_at"] or "")
        if _local_day(stamp) != day:
            continue
        if str(row["sensitivity"] or "") == "sensitive" and not include_private:
            private_count += 1
            continue
        channel = str(row["source_channel"] or "")
        label = str(row["source_label"] or "")
        if label.startswith("shown:"):
            label = label[len("shown:"):]
        try:
            from . import bound
        except ImportError:
            from world import bound
        whose = label or channel or bound.speaker_name() or "him"
        came_from = _came_from(channel, label)
        line = recalled_line(row)
        if came_from and came_from not in line.casefold():
            line = "From an %s. %s" % (came_from, line) if came_from == "email" else "From a %s. %s" % (came_from, line)
        notes.append({
            "text": str(row["text"] or ""),
            "whose": whose,
            "from": came_from,
            "line": line,
        })
    private_line = ""
    if private_count == 1:
        private_line = "one private note"
    elif private_count > 1:
        private_line = "%s private notes" % private_count
    if len(notes) > 8:
        guidance = (
            "Say the number of notes. Sum up the main ones. "
            "If you do not read every note, offer the rest. "
            "Do not stop after the summary. Do not read every note. "
            "If a note came from an email or a text, say so. "
            "If private_line is set, say that count and do not read those notes unless he asked for them. "
            "Do not mention any other note."
        )
    else:
        guidance = (
            "Read the notes in order. Say whose words each one was. "
            "If a note came from an email or a text, say so. "
            "If private_line is set, say that count and do not read those notes unless he asked for them. "
            "Do not mention any other note."
        )
    return {
        "ok": True,
        "state": "complete",
        "day": day,
        "count": len(notes),
        "notes": notes,
        "private_count": private_count,
        "private_line": private_line,
        "guidance": guidance,
    }


def _came_from(channel: str, label: str) -> str:
    blob = ("%s %s" % (channel or "", label or "")).casefold()
    if any(word in blob for word in ("gmail", "email", "mail")):
        return "email"
    if any(word in blob for word in ("sms", "text", "imessage", "message")):
        return "text"
    return ""


def _local_day(stamp: str) -> str:
    if not stamp:
        return ""
    try:
        parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return stamp[:10]
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone().date().isoformat()


def recalled_line(row: Any) -> str:
    """How a note is shown. His line keeps the day. Hers keeps who said it."""
    text = str(row["text"] or "")
    label = _field(row, "source_label")
    channel = _field(row, "source_channel")
    shown = label.startswith("shown:")
    if shown:
        label = label[len("shown:"):]
    if label and channel and label != channel:
        if shown:
            return "Kept. %s's %s (name as shown): %s" % (label, channel, text)
        return "Kept. %s's %s: %s" % (label, channel, text)
    if channel:
        return "Kept. %s: %s" % (channel, text)
    return "Kept. " + said_on(row) + text


_AGE_SUFFIX = re.compile(r" · \d+ days?$")


def stored_line(entry: str) -> str:
    """The notebook text inside a rendered line. The date and age are not part of it."""
    text = entry
    if text.startswith("Said ") and len(text) >= 17 and text[15:17] == ". ":
        day = text[5:15]
        if day[4] == "-" and day[7] == "-" and day[:4].isdigit() and day[5:7].isdigit() and day[8:10].isdigit():
            text = text[17:]
    return _AGE_SUFFIX.sub("", text)


def line_for(row: sqlite3.Row, clock: datetime) -> str:
    # P11-T6: no origin token on the line. Age only when the row has an about-time.
    return said_on(row) + str(row["text"] or "") + _age_suffix(str(row["about_time"] or ""), clock)


def body_for(rows: Sequence[sqlite3.Row], target: str, clock: datetime) -> str:
    imported = [row for row in rows if row["target"] == target and row["origin_class"] != "save"]
    saved = [row for row in rows if row["target"] == target and row["origin_class"] == "save"]
    parts: List[str] = []
    if imported:
        parts.append(HEADER)
        parts.extend(line_for(row, clock) for row in imported)
    parts.extend(line_for(row, clock) for row in saved)
    return store.ENTRY_DELIMITER.join(parts)


def _row_stamp(row: Any) -> Tuple[str, str, str]:
    return (
        _field(row, "indexed_at"),
        _field(row, "import_key"),
        _field(row, "id"),
    )


def _entity_name(conn: sqlite3.Connection, entity_id: str) -> str:
    if not entity_id or entity_id == "principal":
        return ""
    try:
        row = conn.execute(
            "SELECT name FROM entities WHERE id = ?", (entity_id,)
        ).fetchone()
    except sqlite3.Error:
        return ""
    if row is None:
        return ""
    return str(row["name"] or "").strip()


def _judged_values(judged) -> list:
    if isinstance(judged, list):
        return judged
    if isinstance(judged, dict):
        return [judged]
    return []


def _family_vehicle_names(conn: sqlite3.Connection) -> set:
    names = set()
    try:
        from . import believed
    except ImportError:
        from world import believed
    try:
        rows = conn.execute("SELECT id, name FROM entities").fetchall()
    except sqlite3.Error:
        return names
    predicates = (
        "parent_of",
        "partner_of",
        "owns",
        "uses",
        "running_state",
        "in_shop",
    )
    for row in rows:
        entity_id = str(row["id"] or "")
        subject = str(row["name"] or "").strip()
        if subject and subject != "principal":
            subject_name = subject
        else:
            subject_name = ""
        for predicate in predicates:
            try:
                judged = believed.believed(conn, entity_id, predicate)
            except Exception:
                continue
            for item in _judged_values(judged):
                if item.get("state") in (None, "unknown") or item.get("reason") == "ended":
                    continue
                if subject_name:
                    names.add(subject_name)
                value = item.get("value")
                object_name = _entity_name(conn, str(value or ""))
                if object_name:
                    names.add(object_name)
    return names


def _identity_or_preference(text: str) -> bool:
    folded = str(text or "").strip().casefold()
    return folded.startswith("[identity]") or folded.startswith("[preference]")


def _family_or_vehicle_line(text: str, names: set) -> bool:
    blob = str(text or "")
    folded = blob.casefold()
    if any(name and name.casefold() in folded for name in names):
        return True
    try:
        from . import bound
    except ImportError:
        from world import bound
    if bound._vehicles(blob):
        return True
    return bool(set(bound.words(blob)) & bound._ROLE)


def _newest_save_id(rows: Sequence[Any], target: str) -> str:
    newest = None
    for row in rows:
        if _field(row, "target") != target or _field(row, "origin_class") != "save":
            continue
        if newest is None or _row_stamp(row) > _row_stamp(newest):
            newest = row
    return _field(newest, "id") if newest is not None else ""


def _drop_band(row: Any, *, newest_id: str, names: set) -> int:
    """Lower drops first. Show-first lines stay until the lower bands are gone."""
    origin = _field(row, "origin_class")
    text = _field(row, "text")
    row_id = _field(row, "id")
    try:
        in_file = row["in_file"]
    except (KeyError, IndexError, TypeError):
        in_file = 1
    if in_file is not None and int(in_file) == 0:
        return 2
    if row_id and row_id == newest_id:
        return 100
    if _identity_or_preference(text):
        return 90
    if _family_or_vehicle_line(text, names):
        return 80
    if origin == "unknown":
        return 0
    if origin == "notify":
        return 1
    return 3


def fitted_rows(
    conn: sqlite3.Connection,
    rows: Sequence[Any],
    target: str,
    limit: int,
    clock: datetime,
) -> List[Any]:
    """Rows for one file that fit the limit. The store is not changed."""
    chosen = [row for row in rows if _field(row, "target") == target]
    if len(body_for(chosen, target, clock)) <= limit:
        return chosen
    names = _family_vehicle_names(conn)
    newest_id = _newest_save_id(chosen, target)
    kept = list(chosen)
    order = sorted(
        kept,
        key=lambda row: (
            _drop_band(row, newest_id=newest_id, names=names),
            _row_stamp(row),
        ),
    )
    for row in order:
        if len(body_for(kept, target, clock)) <= limit:
            break
        kept = [item for item in kept if _field(item, "id") != _field(row, "id")]
    if len(body_for(kept, target, clock)) > limit:
        return []
    return kept


_TEST_HOME: Optional[Path] = None


def set_home_for_tests(home: Optional[Path]) -> None:
    """Tests name the profile. Production uses Hermes' home."""
    global _TEST_HOME
    _TEST_HOME = Path(home) if home is not None else None


def profile_home() -> Path:
    if _TEST_HOME is not None:
        return _TEST_HOME
    from hermes_constants import get_hermes_home

    return Path(get_hermes_home())


def _about_target(about: str):
    token = str(about or "")
    if token == "world":
        return store.TARGET_MEMORY
    try:
        from . import after_save
    except ImportError:
        from world import after_save
    if token in {after_save.speaker_about(), "speaker_or_people"}:
        return store.TARGET_USER
    return None


def save_entry(
    conn: sqlite3.Connection,
    hermes_home: Path,
    text: str,
    sensitivity: str,
    *,
    about: str = "",
    session_id: str = "",
    task_id: str = "",
    turn_id: str = "",
    source_channel: str = "",
    source_label: str = "",
    source_party_id: str = "",
    source_date: str = "",
    topic_tag: str = "",
    in_file: int = 1,
    subject_entity_id: str = "",
    ensure_entity=None,
    check_ran: int = 1,
) -> Dict[str, Any]:
    """One notebook save. Sensitivity is required. A full notebook still keeps the line."""
    # P11-T6: the old save rule runs on this text, then the store, then the renderer.
    cleaned = normalize_text(text)
    if not cleaned:
        return _refused("empty", "Say you did not keep it.")
    if sensitivity not in _SENSITIVITY:
        return _refused(
            "missing_sensitivity",
            "Say you did not keep it. Sensitivity was not one of the three values.",
        )
    try:
        from .. import forget as _forget
    except ImportError:
        import forget as _forget
    # The lock covers the suppression read, the held-row read, the write, and the render.
    # store.locked is re-entrant, so the write and render take it again on this thread.
    with store.locked(conn):
        if _forget.save_name_blocked(conn, cleaned):
            # A name suppression and an archive are both "set aside" here.
            # The save never lifts either one.
            try:
                from . import phrase_scope
            except ImportError:
                from world import phrase_scope
            if phrase_scope._turn_asks_lift(session_id):
                return _refused(
                    "use_bring_back",
                    "He asked to bring it back. Call zola_forget_scope with scope bring_back first.",
                )
            return _refused(
                "suppressed",
                "Say you did not keep it. That name is set aside. "
                "If he asks to bring it back, call zola_forget_scope with scope bring_back "
                "and the same name, then save again only if he asks.",
            )
        held = conn.execute(
            "SELECT record_state FROM notebook_entries WHERE text = ? AND record_state != 'active'",
            (cleaned,),
        ).fetchone()
        if held is None:
            try:
                from . import save_gate
            except ImportError:
                from world import save_gate
            for row in conn.execute(
                "SELECT text, record_state FROM notebook_entries WHERE record_state != 'active'"
            ):
                if save_gate._same_kept_line(cleaned, str(row["text"] or "")):
                    held = row
                    break
        if held is not None:
            try:
                from . import phrase_scope
            except ImportError:
                from world import phrase_scope
            if phrase_scope._turn_asks_lift(session_id):
                return _refused(
                    "use_bring_back",
                    "He asked to bring it back. Call zola_forget_scope with scope bring_back first.",
                )
            return _refused(
                "suppressed",
                "Say you did not keep it. That line is set aside. "
                "If he asks to bring it back, call zola_forget_scope with scope bring_back first.",
            )
        target = _about_target(about)
        if target is None:
            return _refused("missing_about", "Say you did not keep it.")
        key = import_key(target, cleaned)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with store.locked(conn):
            conn.execute("BEGIN IMMEDIATE")
            folded = cleaned.casefold()
            try:
                from . import save_gate
            except ImportError:
                from world import save_gate
            for row in conn.execute(
                "SELECT id, text FROM notebook_entries WHERE record_state = 'active'"
            ):
                existing = normalize_text(str(row["text"] or ""))
                if existing.casefold() == folded or save_gate._same_kept_line(cleaned, existing):
                    conn.commit()
                    return {
                        "ok": True,
                        "state": "complete",
                        "reason": "already",
                        "guidance": _SAVED_GUIDANCE,
                        "stored_text": str(row["text"] or ""),
                    }
            existing = conn.execute(
                "SELECT id, text, record_state FROM notebook_entries WHERE import_key = ?",
                (key,),
            ).fetchone()
            if existing is not None and str(existing["record_state"]) == "active":
                conn.commit()
                return {
                    "ok": True,
                    "state": "complete",
                    "reason": "already",
                    "guidance": _SAVED_GUIDANCE,
                    "stored_text": str(existing["text"] or ""),
                }
            if ensure_entity is not None and not subject_entity_id:
                subject_entity_id = ensure_entity(conn)
            if existing is not None:
                conn.execute(
                    "UPDATE notebook_entries SET import_key = ? WHERE id = ?",
                    (key + "#" + str(existing["id"]), existing["id"]),
                )
            conn.execute(
                "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, sensitivity, "
                "subject_entity_id, name_key, source_item_hash, record_state, supersedes_id, batch_id, "
                "indexed_at, about_time, save_session_id, save_turn_index, generation, "
                "source_channel, source_label, source_party_id, source_date, topic_tag, in_file, check_ran, save_turn_id) "
                "VALUES (?, ?, ?, ?, 'save', ?, ?, NULL, NULL, 'active', NULL, NULL, ?, NULL, ?, NULL, 0, "
                "?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    str(uuid.uuid4()),
                    target,
                    cleaned,
                    key,
                    sensitivity,
                    subject_entity_id or None,
                    now,
                    session_id or None,
                    source_channel or "",
                    source_label or "",
                    source_party_id or None,
                    source_date or "",
                    topic_tag or "",
                    0 if int(in_file) == 0 else 1,
                    0 if int(check_ran) == 0 else 1,
                    turn_id or "",
                ),
            )
            _forget._bump_consolidation_generation(conn)
            conn.commit()
        rendered = render(conn, hermes_home)
        if not rendered.get("ok") and sensitivity != "sensitive":
            return {
                "ok": False,
                "state": "steps_pending",
                "step": "render",
                "reason": rendered.get("status") or "render",
                "guidance": "Do not say the notebook is updated. Memory is not ready.",
                "stored_text": cleaned,
            }
        return {
            "ok": True,
            "state": "complete",
            "reason": "saved",
            "guidance": _SAVED_GUIDANCE,
            "stored_text": cleaned,
            "import_key": key,
        }


def take_back_turn(conn: sqlite3.Connection, hermes_home: Path, session_id: str, turn_id: str) -> Dict[str, Any]:
    """Forget notes first created on that turn. Older notes stay."""
    if not session_id or not turn_id:
        return {"ok": False, "state": "failed", "reason": "no_turn"}
    try:
        from .. import forget as _forget
    except ImportError:
        import forget as _forget
    try:
        with store.locked(conn):
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "UPDATE notebook_entries SET record_state = 'forgotten' "
                "WHERE record_state = 'active' AND save_session_id = ? AND save_turn_id = ?",
                (session_id, turn_id),
            )
            conn.commit()
        dropped = _forget.drop_taken_back_turn(conn, hermes_home, session_id, turn_id)
        if not dropped.get("ok"):
            return {"ok": False, "state": "failed", "reason": dropped.get("reason") or "take_back"}
        rendered = render(conn, hermes_home)
        if not rendered.get("ok"):
            return {"ok": False, "state": "failed", "reason": "render"}
        return {"ok": True, "state": "complete", "reason": "taken_back"}
    except Exception:
        try:
            with store.locked(conn):
                conn.rollback()
        except Exception:
            pass
        return {"ok": False, "state": "failed", "reason": "take_back"}


def latest_note_stamp(conn: sqlite3.Connection, session_id: str) -> str:
    """When the newest active note in this session was saved. Empty when there is none."""
    if not session_id:
        return ""
    with store.locked(conn):
        row = conn.execute(
            "SELECT indexed_at FROM notebook_entries WHERE record_state = 'active' "
            "AND save_session_id = ? ORDER BY indexed_at DESC LIMIT 1",
            (session_id,),
        ).fetchone()
    if row is None or not row["indexed_at"]:
        return ""
    return str(row["indexed_at"])


def hide_from_file(conn: sqlite3.Connection, hermes_home: Path, entry_ids: Sequence[str]) -> int:
    """Hide notes from the notebook file. The rows stay in the store."""
    ids = [str(entry_id) for entry_id in entry_ids if entry_id]
    if not ids:
        return 0
    hidden = 0
    with store.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        for entry_id in ids:
            cur = conn.execute(
                "UPDATE notebook_entries SET in_file = 0 "
                "WHERE id = ? AND record_state = 'active' AND in_file = 1",
                (entry_id,),
            )
            hidden += int(cur.rowcount or 0)
        conn.commit()
    if hidden:
        render(conn, hermes_home)
    return hidden


def drop_session_text(conn: sqlite3.Connection, hermes_home: Path, session_id: str, text: str) -> bool:
    """Take back a note this session just saved. Used when a later word cancels the job."""
    cleaned = normalize_text(text)
    if not session_id or not cleaned:
        return False
    with store.locked(conn):
        row = conn.execute(
            "SELECT id FROM notebook_entries WHERE record_state = 'active' "
            "AND save_session_id = ? AND text = ? ORDER BY indexed_at DESC LIMIT 1",
            (session_id, cleaned),
        ).fetchone()
        if row is None:
            return False
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "UPDATE notebook_entries SET record_state = 'forgotten' WHERE id = ?",
            (row["id"],),
        )
        conn.commit()
        render(conn, hermes_home)
        return True


def undo_last(conn: sqlite3.Connection, hermes_home: Path, session_id: str) -> Optional[Dict[str, Any]]:
    """Undo the newest note from this session. None when there is nothing to undo."""
    if not session_id:
        return None
    with store.locked(conn):
        row = conn.execute(
            "SELECT id FROM notebook_entries WHERE record_state = 'active' "
            "AND save_session_id = ? ORDER BY indexed_at DESC LIMIT 1",
            (session_id,),
        ).fetchone()
        if row is None:
            return None
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "UPDATE notebook_entries SET record_state = 'forgotten' WHERE id = ?",
            (row["id"],),
        )
        conn.commit()
        render(conn, hermes_home)
    return {
        "ok": True,
        "state": "complete",
        "status": "undone",
        "reason": "undone",
        "guidance": "Say the last note from this session was undone.",
    }


def fits(conn: sqlite3.Connection, hermes_home: Path, *, extra: Optional[Any] = None, limits: Optional[Tuple[int, int]] = None, clock: Optional[datetime] = None) -> bool:
    user_limit, memory_limit = limits or char_limits(hermes_home)
    moment = clock or datetime.now(timezone.utc)
    with store.locked(conn):
        rows = list(_rendered_rows_locked(conn))
    if extra is not None:
        rows.append(extra)
    user_body = body_for(rows, store.TARGET_USER, moment)
    memory_body = body_for(rows, store.TARGET_MEMORY, moment)
    return len(user_body) <= user_limit and len(memory_body) <= memory_limit


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(
        "%s.%s.%s.tmp" % (path.name, os.getpid(), threading.get_ident())
    )
    tmp.write_text(text, encoding="utf-8", newline="\n")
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


def _try_clear(path: Path) -> bool:
    try:
        _atomic_write(path, "")
        return True
    except OSError:
        return False


def copy_file_aside(path: Path) -> bool:
    """Keep a copy of a changed notebook file. The log does not record its text."""
    if not path.is_file():
        return True
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    dest = path.with_name("%s.aside.%s.%s" % (path.name, os.getpid(), stamp))
    try:
        dest.write_bytes(path.read_bytes())
    except OSError:
        return False
    return True


def _import_file_lines_before_write(conn: sqlite3.Connection, hermes_home: Path) -> bool | None:
    """Import once, then the store is the authority. The seal is not the marker."""
    if not store.notebook_import_committed(hermes_home):
        try:
            from . import notebook_import
        except ImportError:
            from world import notebook_import
        try:
            result = notebook_import.run_import(conn, hermes_home)
        except sqlite3.Error:
            return False
        if not result or result.get("ok") is False or not store.notebook_import_committed(hermes_home):
            return False
    if store.notebook_import_committed(hermes_home):
        # The files still match the last render. A line the store has since
        # forgotten is waiting for this rewrite, not an outside edit.
        if seal_matches(conn, hermes_home):
            return None
        copied = 0
        for target, name in ((store.TARGET_USER, "USER.md"), (store.TARGET_MEMORY, "MEMORY.md")):
            path = store.memories_dir(hermes_home) / name
            try:
                raw = path.read_text(encoding="utf-8")
            except OSError:
                continue
            try:
                # Any line the store has held, including forgotten, set-aside,
                # and lines the renderer left out, is not an outside edit.
                known = {
                    str(row["text"])
                    for row in conn.execute(
                        "SELECT text FROM notebook_entries WHERE target = ?",
                        (target,),
                    )
                }
            except sqlite3.Error:
                return False
            if any(
                stored_line(text) != HEADER and stored_line(text) not in known
                for text in store.parse_entries(raw)
            ):
                if not copy_file_aside(path):
                    memlog.write_event("zola_memory.notebook_file_aside", files=0, ok=False)
                    return False
                copied += 1
        if copied:
            memlog.write_event("zola_memory.notebook_file_aside", files=copied)
            try:
                from .. import fact_index
            except ImportError:
                import fact_index
            fact_index._set_notice(conn)
        return None
    # The import did not commit a marker. Leave the files.
    return False


def render(
    conn: sqlite3.Connection,
    hermes_home: Path,
    *,
    clock: Optional[datetime] = None,
    limits: Optional[Tuple[int, int]] = None,
    startup_id: str = "",
    block_target: str = "",
) -> Dict[str, Any]:
    """Write both notebook files from the store. Omit lines to fit. Do not change the store."""
    # The lock covers the file check, the rows, both files, the seal row and the seal file.
    # It is re-entrant, so a caller that already holds it is fine.
    with store.locked(conn):
        return _render_locked(
            conn,
            hermes_home,
            clock=clock,
            limits=limits,
            startup_id=startup_id,
            block_target=block_target,
        )


def _render_locked(
    conn: sqlite3.Connection,
    hermes_home: Path,
    *,
    clock: Optional[datetime] = None,
    limits: Optional[Tuple[int, int]] = None,
    startup_id: str = "",
    block_target: str = "",
) -> Dict[str, Any]:
    # P11-T6: the renderer is the only production writer of the two files.
    home = Path(hermes_home)
    kept = _import_file_lines_before_write(conn, home)
    if kept is False:
        write_status(home, ready=False, startup_id=startup_id or str(os.getpid()), reason="lines_not_in_store")
        memlog.write_event("zola_memory.render_refused", reason="lines_not_in_store")
        return {"ok": False, "status": "lines_not_in_store", "ready": False}
    moment = clock or datetime.now(timezone.utc)
    user_limit, memory_limit = limits or char_limits(home)
    rows = _rendered_rows_locked(conn)
    user_rows = fitted_rows(conn, rows, store.TARGET_USER, user_limit, moment)
    memory_rows = fitted_rows(conn, rows, store.TARGET_MEMORY, memory_limit, moment)
    user_body = body_for(user_rows, store.TARGET_USER, moment)
    memory_body = body_for(memory_rows, store.TARGET_MEMORY, moment)
    if len(user_body) > user_limit:
        user_body = ""
    if len(memory_body) > memory_limit:
        memory_body = ""
    mem_dir = store.memories_dir(home)
    user_path = mem_dir / "USER.md"
    memory_path = mem_dir / "MEMORY.md"
    if block_target == "user":
        cleared = _try_clear(user_path)
        write_status(home, ready=not cleared and False or False, startup_id=startup_id or str(os.getpid()), reason="render_blocked" if not cleared else "partial_render")
        if cleared:
            try:
                _atomic_write(memory_path, memory_body)
            except OSError:
                pass
        memlog.write_event("zola_memory.render_failed", reason="render_blocked")
        return {"ok": False, "status": "render_blocked" if not cleared else "partial_render", "ready": False}
    if block_target == "memory":
        try:
            _atomic_write(user_path, user_body)
        except OSError:
            write_status(home, ready=False, startup_id=startup_id or str(os.getpid()), reason="render_blocked")
            return {"ok": False, "status": "render_blocked", "ready": False}
        cleared = _try_clear(memory_path)
        reason = "partial_render" if not cleared else "reduced"
        ready = False if not cleared else True
        if cleared:
            reason = "reduced"
        write_status(
            home,
            ready=cleared,
            startup_id=startup_id or str(os.getpid()),
            reason="partial_render" if not cleared else "reduced",
        )
        memlog.write_event("zola_memory.render_failed", reason=reason)
        return {"ok": cleared, "status": reason, "ready": ready, "reduced": cleared}
    try:
        _atomic_write(user_path, user_body)
    except OSError:
        cleared = _try_clear(memory_path)
        reason = "partial_render" if not cleared else "render_blocked"
        write_status(home, ready=False, startup_id=startup_id or str(os.getpid()), reason=reason)
        memlog.write_event("zola_memory.render_failed", reason=reason)
        return {"ok": False, "status": reason, "ready": False}
    try:
        _atomic_write(memory_path, memory_body)
    except OSError:
        cleared = _try_clear(memory_path)
        reason = "partial_render" if not cleared else "reduced"
        write_status(home, ready=False, startup_id=startup_id or str(os.getpid()), reason="partial_render" if not cleared else "reduced")
        memlog.write_event("zola_memory.render_failed", reason=reason)
        return {"ok": False, "status": reason, "ready": False}
    digest = store.combined_files_sha256(home)
    # P11-T6: the seal row takes the database file lock.
    conn.execute("BEGIN IMMEDIATE")
    store.meta_set(conn, store.META_FILES_SHA256, digest)
    pair = str(uuid.uuid4())
    user_hash = hashlib.sha256(user_body.encode("utf-8")).hexdigest()
    memory_hash = hashlib.sha256(memory_body.encode("utf-8")).hexdigest()
    conn.execute(
        "INSERT INTO render_records (id, pair_id, user_sha256, memory_sha256, clock, generation, status, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            str(uuid.uuid4()),
            pair,
            user_hash,
            memory_hash,
            moment.strftime("%Y-%m-%dT%H:%M:%SZ"),
            0,
            "matched",
            moment.strftime("%Y-%m-%dT%H:%M:%SZ"),
        ),
    )
    conn.commit()
    try:
        store.write_notebook_seal(home, digest)
    except OSError:
        write_status(home, ready=False, startup_id=startup_id or str(os.getpid()), reason="seal")
        memlog.write_event("zola_memory.render_failed", reason="seal")
        return {"ok": False, "status": "seal", "ready": False}
    write_status(home, ready=True, startup_id=startup_id or str(os.getpid()), reason="ok")
    memlog.write_event("zola_memory.render", ok=True, reason="matched")
    _refresh_live_prompt()
    return {
        "ok": True,
        "status": "matched",
        "ready": True,
        "user_chars": len(user_body),
        "memory_chars": len(memory_body),
        "pair_id": pair,
    }


_LIVE_AGENT = None


def note_live_agent(agent) -> None:
    """The open conversation, so a rewritten file is what the next turn reads."""
    global _LIVE_AGENT
    _LIVE_AGENT = agent


def _refresh_live_prompt() -> None:
    agent = _LIVE_AGENT
    if agent is None:
        return
    try:
        from agent.system_prompt import invalidate_system_prompt
    except ImportError:
        return
    try:
        invalidate_system_prompt(agent)
    except Exception:
        return
    session_db = getattr(agent, "_session_db", None)
    session_id = getattr(agent, "session_id", None)
    if session_db is None or not session_id:
        return
    try:
        session_db.update_system_prompt(str(session_id), None)
    except Exception:
        return


def seal_matches(conn: sqlite3.Connection, hermes_home: Path) -> bool:
    with store.locked(conn):
        row = conn.execute(
            "SELECT user_sha256, memory_sha256 FROM render_records ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
    if row is None:
        return False
    mem_dir = store.memories_dir(hermes_home)
    try:
        user_raw = (mem_dir / "USER.md").read_bytes()
        memory_raw = (mem_dir / "MEMORY.md").read_bytes()
    except OSError:
        return False
    return (
        hashlib.sha256(user_raw).hexdigest() == row["user_sha256"]
        and hashlib.sha256(memory_raw).hexdigest() == row["memory_sha256"]
    )


def _query_words(text: str) -> List[str]:
    return [word.replace("ou", "o") for word in _name_words(text)]


def entry_matches_query(text: str, query: str) -> bool:
    if not query or not str(query).strip():
        return False
    held = set()
    words = _query_words(text)
    for size in range(1, 5):
        for index in range(0, len(words) - size + 1):
            run = words[index : index + size]
            if not any(len(word) >= 5 for word in run):
                continue
            held.add(" ".join(run))
    asked = _query_words(query)
    for size in range(1, 5):
        for index in range(0, len(asked) - size + 1):
            run = asked[index : index + size]
            if not any(len(word) >= 5 for word in run):
                continue
            if " ".join(run) in held:
                return True
    return False
