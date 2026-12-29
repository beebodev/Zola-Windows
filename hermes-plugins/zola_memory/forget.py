"""Forget-intent, cascade erase, disposition, hold, and forget_memory tool (P6-D06)."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import secrets
import sqlite3
import threading
import time
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

try:
    from . import log as memlog
except ImportError:  # P6-STORE: flat unittest discover top — P6-D03
    import log as memlog

# P6-STORE: forget-intent phrases — escalation only — P6-D06
FORGET_INTENT_PHRASES = (
    "forget",
    "don't remember",
    "do not remember",
    "don't keep",
    "do not keep",
    "stop remembering",
    "delete",
    "erase",
    "remove that",
    "get rid of",
    "no longer remember",
)

# P6-STORE: bare "forget" cancelled inside these phrases — P6-D06
FORGET_INTENT_EXCLUSIONS = (
    "don't forget",
    "do not forget",
    "never forget",
    "won't forget",
    "not forget",
)

RECORD_KIND_FACT = "fact"
RECORD_KIND_EPISODE = "episode"
RECORD_KIND_PENDING = "pending_turn"
KIND_NOTEBOOK_FACT = "notebook_fact"
KIND_PERSON = "person"

ERASE_REASON_REMOVE = "remove"
ERASE_REASON_FORGET_INTENT = "forget_intent"
ERASE_REASON_FILE_CHECK = "file_check"
ERASE_REASON_PENDING_RETRY = "pending_retry"
ERASE_REASON_TOOL = "tool"
ERASE_REASON_HOLD_EXECUTE = "hold_execute"

META_PENDING_ERASURES = "pending_erasures"
META_CONSOLIDATION_GENERATION = "consolidation_generation"
META_FORGET_HOLD = "forget_hold"
# P9-STORE: proactive.db cannot share this transaction, so the retry token lives here — P9-D06
META_PENDING_PROACTIVE = "pending_proactive_forget"
MSG_PROACTIVE_UNMAPPED = (
    "I couldn't link that to one person, so I did not change your pending list."
)
MSG_PROACTIVE_PARTIAL = (
    "I forgot it in memory, but I could not finish the pending list. "
    "I will retry. It is not fully forgotten yet."
)
MSG_PROACTIVE_INCLUDED = " The pending list was included."
RECORD_KIND_ENTITY = "entity"

# P6-FORGET: hold / disposition tunables — P6-D06
FORGET_HOLD_MAX_MINUTES = 30
DISPOSITION_ENTRY_TTL_MINUTES = 30
HOLD_MAX_TURNS = 3

# P6-FORGET: same the speaker-conversation predicate as time_context — P6-D06
USER_TURN_PLATFORMS = frozenset({"tui"})

TOOL_NAME = "forget_memory"
MEMORY_TOOL_NAME = "memory"
# P9-STORE: execution-args key; stripped if the model supplies it — P8-D02
_ORIGIN_TOKEN_KEY = "_zola_origin_token"
_TOKEN_TTL_SECONDS = 60.0
_tokens: Dict[str, Tuple[str, str, str, str, float]] = {}
_token_lock = threading.Lock()

# P6-EPISODES: G3 confirm=false / ask_speaker=true + confirm=true guard block — P6-D04
MSG_ASK_BRIAN_MULTI = (
    "These look like different things. Ask the speaker which one he means before calling "
    "confirm=true. Do not use the memory tool to remove or replace anything until he "
    "answers — those calls are blocked until then."
)
# P6-EPISODES: G2 memory remove/replace block while ask pending — P6-D04
MSG_ASK_BRIAN_MEMORY_BLOCK = (
    "the speaker hasn't said which one yet — ask him which he means before removing anything."
)
MSG_NOTHING_CHANGED = "I didn't change anything."
MSG_NO_NUMBER = (
    "No number was found in what you said. You must not say that nothing is left."
)
MSG_NOTHING_HELD_FOR_NUMBER = "A number was found. Nothing is held for it."
MSG_PERSON_FORGET_MEMORY_BLOCK = (
    "This is a person forget. forget_memory removes the notes that name them. Nothing was removed."
)

TOOL_DESCRIPTION = (
    "Erase what the speaker asked to forget. One person is one candidate and one question: their "
    "contact numbers and emails, the matching memory entity, the episodes, the pending turns, "
    "and the notebook facts in USER.md and MEMORY.md that name them. Those notebook facts are "
    "removed inside this tool, through the memory tool's remove action. Do not call the memory "
    "tool yourself on a person-forget turn. Two steps: confirm=false to list candidates; "
    "confirm=true with the target_ids the speaker chose. If candidates are different subjects, ask "
    "him which one before confirming. When the result includes must_tell, convey each fact in "
    "your own words. Do not recite a set sentence. Notifications are matched by display name "
    "only, so some may remain. When he has a number, the texts are still on the phone. "
    "When status is no_number, no number was found in his words. You must not say that "
    "nothing is left. When status is nothing_held, a number was found and nothing is held for it."
)

FORGET_MEMORY_SCHEMA: Dict[str, Any] = {
    "name": TOOL_NAME,
    "description": TOOL_DESCRIPTION,
    "parameters": {
        "type": "object",
        "properties": {
            "description": {
                "type": "string",
                "description": "What the speaker wants forgotten (his words or a short paraphrase).",
            },
            "confirm": {
                "type": "boolean",
                "description": (
                    "false = search and return candidates only; "
                    "true = erase target_ids from the last candidate list."
                ),
            },
            "target_ids": {
                "type": "array",
                "items": {"type": "string"},
                "description": "IDs from the latest confirm=false result. Required when confirm=true.",
            },
        },
        "required": ["description", "confirm"],
    },
}

# P6-FORGET: matcher stopwords / always-present — P6-D06
_STOPWORDS = frozenset(
    {
        "the",
        "a",
        "an",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "to",
        "of",
        "and",
        "or",
        "in",
        "on",
        "at",
        "for",
        "with",
        "from",
        "that",
        "this",
        "it",
        "as",
        "by",
        "he",
        "she",
        "they",
        "we",
        "you",
        "i",
        "my",
        "his",
        "her",
        "their",
        "our",
        "about",
        "into",
        "than",
        "then",
        "so",
        "if",
        "but",
        "not",
        "no",
        "yes",
        "just",
        "have",
        "has",
        "had",
        "do",
        "does",
        "did",
        "will",
        "would",
        "can",
        "could",
        "should",
        "speaker",
        "zola",
        "forget",
        "delete",
        "remove",
        "remember",
        "please",
        "mon",
        "tue",
        "wed",
        "thu",
        "fri",
        "sat",
        "sun",
        "jan",
        "feb",
        "mar",
        "apr",
        "may",
        "jun",
        "jul",
        "aug",
        "sep",
        "oct",
        "nov",
        "dec",
    }
)

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+", re.UNICODE)

# P6-STORE: test hook to simulate mid-erase failure — P6-D06
_erase_failure_hook: Optional[Callable[[], None]] = None


def set_erase_failure_hook(hook: Optional[Callable[[], None]]) -> None:
    global _erase_failure_hook
    _erase_failure_hook = hook


def _clock():
    try:
        from . import time_context
    except ImportError:
        import time_context
    return time_context


def _utc_now() -> str:
    return _clock().utc_stamp()


def _wall_now() -> float:
    return _clock().wall_timestamp()


def _mentions_number(text: str) -> bool:
    raw = str(text or "").casefold()
    if re.search(r"\bnumber\b", raw):
        return True
    return any(len(group) >= 7 for group in re.findall(r"(?<![a-z])\d+", raw))


def normalize_apostrophes(message: str) -> str:
    # P6-STORE: curly quotes → ASCII before phrase match — P6-D06
    return (message or "").replace("\u2019", "'").replace("\u2018", "'")


_DONT_KEEP_WHOLE = (
    "don't keep that",
    "dont keep that",
    "do not keep that",
    "don't save that",
    "dont save that",
    "do not save that",
    "don't write that down",
    "dont write that down",
    "do not write that down",
)


def _longer_dont_keep_sentence(message: str) -> bool:
    """A sentence that only starts like the request is ordinary speech."""
    lower = normalize_apostrophes(message).lower()
    cleaned = []
    for char in lower:
        cleaned.append(char if char.isalnum() or char in "'-" else " ")
    words = " ".join("".join(cleaned).split())
    return any(words.startswith(phrase + " ") for phrase in _DONT_KEEP_WHOLE)


def has_forget_intent(message: str) -> bool:
    """True when the current user message matches a forget phrase (exclusions applied)."""
    if not message:
        return False
    lower = normalize_apostrophes(message).lower()
    exclusion_spans = []
    for excl in FORGET_INTENT_EXCLUSIONS:
        for match in re.finditer(re.escape(excl), lower):
            exclusion_spans.append((match.start(), match.end()))

    def _inside_exclusion(start: int, end: int) -> bool:
        return any(es <= start and end <= ee for es, ee in exclusion_spans)

    longer = _longer_dont_keep_sentence(message)
    for phrase in FORGET_INTENT_PHRASES:
        pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
        for match in re.finditer(pattern, lower):
            if phrase == "forget" and _inside_exclusion(match.start(), match.end()):
                continue
            if phrase in {"don't keep", "do not keep"} and longer:
                continue
            return True
    return False


def _drop_notebook_for_entity(conn: sqlite3.Connection, entity_id: str) -> None:
    """An erased entity takes the notebook lines that were linked to it."""
    # P11-T6: the entry text is personal. Erase removes the linked rows.
    try:
        conn.execute(
            "DELETE FROM notebook_entries WHERE subject_entity_id = ?",
            (entity_id,),
        )
    except sqlite3.Error:
        pass


def new_id() -> str:
    return str(uuid.uuid4())


def is_speaker_conversation(platform: Optional[str], parent_session_id: Optional[str]) -> bool:
    # P6-FORGET: tui + empty parent only — P6-D06
    return (platform or "").lower() in USER_TURN_PLATFORMS and not (parent_session_id or "")


# P9-FIX-ARM: tests that build a the speaker turn set this; production reads the workspace ticket — P8-D02
_origin_override: Optional[bool] = None
_origin_mod: Any = None

MSG_ORIGIN_REFUSE = (
    "This turn was not sent from the speaker's app, so memory changes and forget_memory are refused."
)


def set_client_origin_override_for_tests(value: Optional[bool]) -> None:
    global _origin_override, _origin_mod
    _origin_override = value
    if value is None:
        _origin_mod = None


def _origin_module() -> Any:
    global _origin_mod
    if _origin_mod is not None:
        return _origin_mod
    import sys

    for mod in list(sys.modules.values()):
        if getattr(mod, "ORIGIN_MODULE_MARKER", None) == "p9-fix-arm":
            _origin_mod = mod
            return mod
    return None


def origin_allows(turn_id: str = "", **kwargs: Any) -> bool:
    """A bound turn_id passes. The thread flag is used only when no turn_id exists.

    Callers pass turn_id. The pre_llm ContextVar is not on this thread, so it
    is not read. The thread flag is last, and only when kwargs and the approval
    context are both empty.
    """
    if _origin_override is not None:
        return bool(_origin_override)
    tid = str(turn_id or kwargs.get("turn_id") or "")
    if not tid:
        try:
            from tools.approval_context import _approval_turn_id

            tid = str(_approval_turn_id.get() or "")
        except Exception:
            tid = ""
    mod = _origin_module()
    if mod is None:
        return False
    try:
        if tid:
            return bool(mod.turn_is_bound(tid))
        # P9-FIX-ARM: tool call with no turn_id anywhere; flag dies at turn end — P8-D02
        return bool(mod.thread_turn_is_client())
    except Exception:
        return False


def _turn_context_module() -> Any:
    import sys

    for mod in list(sys.modules.values()):
        if getattr(mod, "PLATFORM_TUI", None) == "tui" and callable(
            getattr(mod, "resolve_turn_from_permit", None)
        ):
            return mod
    return None


def origin_allows_recall(
    *,
    query: str,
    platform: str = "",
    parent_session_id: str = "",
    turn_id: str = "",
    background_judgment: bool = False,
) -> bool:
    """P8-D02 ticket: bound speaker turn_id or exactly one permit match."""
    if background_judgment:
        return True
    if not is_speaker_conversation(platform, parent_session_id):
        return False
    if _origin_override is not None:
        return bool(_origin_override)
    tc = _turn_context_module()
    if tc is None:
        return False
    tid = str(turn_id or "")
    if tid and callable(getattr(tc, "is_user_turn", None)) and tc.is_user_turn(tid):
        return True
    return bool(tc.resolve_turn_from_permit(query or ""))


def _log_origin_unresolved(path: str, reason: str) -> None:
    tc = _turn_context_module()
    if tc is not None and callable(getattr(tc, "log_origin_unresolved", None)):
        tc.log_origin_unresolved(path, reason)
        return
    logging.getLogger("zola_workspace").warning(
        "origin_unresolved path=%s reason=%s", path, reason
    )


def _canonical_args_hash(args: Dict[str, Any]) -> str:
    clean = {key: value for key, value in args.items() if key != _ORIGIN_TOKEN_KEY}
    payload = json.dumps(clean, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _purge_tokens_locked(now: float) -> None:
    expired = [key for key, row in _tokens.items() if row[4] <= now]
    for key in expired:
        _tokens.pop(key, None)


def clear_origin_tokens_for_tests() -> None:
    with _token_lock:
        _tokens.clear()


def _strip_model_token(args: Any) -> None:
    if isinstance(args, dict):
        args.pop(_ORIGIN_TOKEN_KEY, None)


def _log_origin_token(action: str, reason: str = "") -> None:
    # P9-STORE: the token value is never a log field — P8-D02
    fields: Dict[str, Any] = {"action": action}
    if reason:
        fields["reason"] = reason
    memlog.write_event(memlog.LOG_EVENT_ORIGIN_TOKEN, **fields)


def _mint_origin_token(turn_id: str, tool_call_id: str, args: Dict[str, Any]) -> str:
    token = secrets.token_urlsafe(32)
    expiry = time.monotonic() + _TOKEN_TTL_SECONDS
    row = (
        str(turn_id or ""),
        str(tool_call_id or ""),
        TOOL_NAME,
        _canonical_args_hash(args),
        expiry,
    )
    now = time.monotonic()
    with _token_lock:
        _purge_tokens_locked(now)
        _tokens[token] = row
    _log_origin_token("minted")
    return token


def _permit_turn_ids(message: str) -> List[str]:
    mod = _origin_module()
    if mod is None or not callable(getattr(mod, "unexpired_sync_turn_ids", None)):
        return []
    try:
        return [str(item) for item in mod.unexpired_sync_turn_ids(message)]
    except Exception:
        return []


def _take_origin_token(args: Dict[str, Any], provider: Any) -> bool:
    """Pop the token and require one match. The row is deleted on every outcome."""
    # P9-STORE: the handler never receives turn_id; the token is the map key — P8-D02
    raw = args.pop(_ORIGIN_TOKEN_KEY, None)
    token = raw if isinstance(raw, str) and raw else ""
    now = time.monotonic()
    with _token_lock:
        row = _tokens.pop(token, None) if token else None
        _purge_tokens_locked(now)
    if row is None:
        reason = "unknown" if token else "absent"
        _log_origin_token("refused", reason)
        message = getattr(provider, "_current_user_message", "") or ""
        if _permit_turn_ids(message if isinstance(message, str) else ""):
            _log_origin_unresolved("forget_memory", reason)
        return False
    turn_id, _call_id, name, digest, expiry = row
    if expiry <= now:
        reason = "expired"
    elif name != TOOL_NAME:
        reason = "name"
    elif digest != _canonical_args_hash(args):
        reason = "args"
    else:
        tc = _turn_context_module()
        try:
            still_speaker = bool(tc is not None and tc.is_user_turn(turn_id))
        except Exception:
            still_speaker = False
        if still_speaker:
            setattr(provider, "_forget_turn_id", turn_id)
            _log_origin_token("consumed")
            return True
        reason = "not_speaker"
    _log_origin_token("refused", reason)
    _log_origin_unresolved("forget_memory", reason)
    return False


def _mint_modify(kwargs: Dict[str, Any], args: Any) -> Optional[Dict[str, str]]:
    if not isinstance(args, dict):
        return None
    tid = str(kwargs.get("turn_id") or "")
    tc = _turn_context_module()
    try:
        speaker = bool(tc is not None and tc.is_user_turn(tid))
    except Exception:
        speaker = False
    if not speaker:
        mod = _origin_module()
        try:
            bound = bool(tid and mod is not None and mod.turn_is_bound(tid))
        except Exception:
            bound = False
        if bound:
            _log_origin_unresolved("forget_memory", "not_speaker")
        return None
    token = _mint_origin_token(tid, str(kwargs.get("tool_call_id") or ""), args)
    return {"action": "modify", "args": {_ORIGIN_TOKEN_KEY: token}}


def sync_turn_allowed(user_content: str) -> bool:
    """One pending-row write when this text matches a consumed turn. Tests use the override."""
    if _origin_override is not None:
        return bool(_origin_override)
    mod = _origin_module()
    if mod is None:
        return False
    try:
        return bool(mod.take_sync_for_text(user_content))
    except Exception:
        return False


def normalize_disposition_key(text: str) -> str:
    """Normalize user text for disposition keys (skill-strip best-effort + casefold)."""
    raw = text if isinstance(text, str) else ""
    try:
        from agent.memory_manager import MemoryManager

        stripped = MemoryManager._strip_skill_scaffolding(raw) or ""
    except Exception:
        stripped = raw
    collapsed = " ".join(unicodedata.normalize("NFKC", stripped).split())
    return collapsed.casefold()


# --- pending erasures / generation -------------------------------------------------


def _load_pending(conn: sqlite3.Connection) -> list[str]:
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        return _load_pending_locked(conn)


def _load_pending_locked(conn: sqlite3.Connection) -> list[str]:
    found: list[str] = []
    try:
        rows = conn.execute(
            "SELECT item_hash FROM forget_recovery WHERE scope_kind = 'fact' AND state = 'steps_pending'"
        ).fetchall()
        found = [str(row[0]) for row in rows if row[0]]
    except sqlite3.Error:
        found = []
    row = conn.execute(
        "SELECT value FROM meta WHERE key = ?",
        (META_PENDING_ERASURES,),
    ).fetchone()
    if not row or not row[0]:
        return found
    try:
        data = json.loads(row[0])
        legacy = [str(x) for x in data] if isinstance(data, list) else []
    except Exception:
        legacy = []
    for fact_id in legacy:
        if fact_id not in found:
            found.append(fact_id)
    return found


def _save_pending(conn: sqlite3.Connection, ids: list[str]) -> None:
    conn.execute(
        "INSERT INTO meta (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (META_PENDING_ERASURES, json.dumps(ids, separators=(",", ":"))),
    )


def _mark_pending_erasure(conn: sqlite3.Connection, fact_id: str) -> None:
    ok = False
    try:
        conn.execute("BEGIN IMMEDIATE")
        _recovery(conn, "fact", "steps_pending", "memory", item_hash=fact_id)
        conn.execute("COMMIT")
        ok = True
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
    memlog.write_event(memlog.LOG_EVENT_PENDING_ERASURE_MARK, fact_id=fact_id, ok=ok)


def _remove_pending_erasure(conn: sqlite3.Connection, fact_id: str) -> None:
    try:
        conn.execute(
            "UPDATE forget_recovery SET state = 'complete', step = 'done', updated_at = ? "
            "WHERE scope_kind = 'fact' AND item_hash = ? AND state = 'steps_pending'",
            (_now_stamp(), fact_id),
        )
    except sqlite3.Error:
        pass


def get_consolidation_generation(conn: sqlite3.Connection) -> int:
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        return _get_consolidation_generation_locked(conn)


def _get_consolidation_generation_locked(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT value FROM meta WHERE key = ?",
        (META_CONSOLIDATION_GENERATION,),
    ).fetchone()
    if not row:
        return 0
    try:
        return int(row[0])
    except Exception:
        return 0


def _bump_consolidation_generation(conn: sqlite3.Connection) -> None:
    """Bump generation; caller may be inside or outside a txn."""
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        gen = _get_consolidation_generation_locked(conn) + 1
        conn.execute(
            "INSERT INTO meta (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (META_CONSOLIDATION_GENERATION, str(gen)),
        )


def bump_consolidation_generation_best_effort(conn: sqlite3.Connection) -> None:
    # P6-FORGET: failed cascade still bumps generation in a separate txn — P6-D06
    try:
        from . import store as _store
    except ImportError:
        import store as _store

    with _store.locked(conn):
        try:
            conn.execute("BEGIN IMMEDIATE")
            _bump_consolidation_generation(conn)
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass


def begin_consolidation(conn: sqlite3.Connection) -> Dict[str, Any]:
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        pending_ids = sorted(
            str(r["id"])
            for r in conn.execute("SELECT id FROM pending_turns").fetchall()
        )
        return {
            "generation": _get_consolidation_generation_locked(conn),
            "pending_ids": pending_ids,
        }


def can_commit(conn: sqlite3.Connection, token: Dict[str, Any]) -> bool:
    # P6-FORGET: cannot commit while pending_erasures non-empty — P6-D06
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        return _can_commit_locked(conn, token)


def _can_commit_locked(conn: sqlite3.Connection, token: Dict[str, Any]) -> bool:
    if _load_pending_locked(conn):
        return False
    current = sorted(
        str(r["id"])
        for r in conn.execute("SELECT id FROM pending_turns").fetchall()
    )
    started = list(token.get("pending_ids") or [])
    if not set(started) <= set(current):
        return False
    generation_same = _get_consolidation_generation_locked(conn) == int(token.get("generation", -1))
    if generation_same and current == started:
        return True
    # A later turn may arrive while this run is in flight. Keep the earlier rows.
    if set(current) > set(started):
        return True
    return False


def is_suppressed(conn: sqlite3.Connection, record_ids: Sequence[str]) -> Set[str]:
    pending = set(_load_pending(conn))
    return {str(x) for x in record_ids if str(x) in pending}


# --- matcher ----------------------------------------------------------------------


def _tokenize_with_spans(text: str) -> List[Tuple[str, int, bool]]:
    """Return (token_lower, start_index, is_capitalized_original)."""
    out: List[Tuple[str, int, bool]] = []
    for m in _TOKEN_RE.finditer(text or ""):
        raw = m.group(0)
        capped = (raw[:1].isupper() and raw[1:].islower()) or (
            raw.isupper() and len(raw) > 1
        )
        out.append((raw.lower(), m.start(), capped))
    return out


def _is_sentence_initial(text: str, start: int) -> bool:
    if start <= 0:
        return True
    i = start - 1
    while i >= 0 and text[i].isspace():
        i -= 1
    if i < 0:
        return True
    return text[i] in ".!?"


def derive_terms(texts: Sequence[str]) -> Tuple[Set[str], Set[str]]:
    """Return (strong_terms, ordinary_distinctive) from source texts."""
    strong: Set[str] = set()
    ordinary: Set[str] = set()
    for text in texts:
        tokens = _tokenize_with_spans(text or "")
        for tok, start, capitalized in tokens:
            if len(tok) < 3 or tok in _STOPWORDS:
                continue
            has_digit = any(ch.isdigit() for ch in tok)
            # P6-FORGET: proper name = capitalized, not sentence-initial, not stopword — P6-D06
            is_proper = capitalized and not _is_sentence_initial(text, start)
            if has_digit or is_proper:
                strong.add(tok)
            else:
                ordinary.add(tok)
    ordinary -= strong
    return strong, ordinary


def row_matches_terms(
    row_text: str,
    *,
    strong: Set[str],
    ordinary: Set[str],
    fact_ids: Set[str],
    row_fact_refs: Set[str],
) -> bool:
    if row_fact_refs & fact_ids:
        return True
    blob = (row_text or "").lower()
    if any(re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", blob) for t in strong):
        return True
    hits = sum(
        1
        for t in ordinary
        if re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", blob)
    )
    return hits >= 2


def derive_search_terms(description: str) -> Set[str]:
    """Recall-oriented terms for candidate search (D3) — not the cascade matcher.

    Any distinctive token (stopwords / command words excluded). Capitalized tokens
    count as names regardless of sentence position. Match is later ANY-term.
    """
    terms: Set[str] = set()
    # P6-FORGET: search does not apply sentence-initial proper-name exclusion — P6-D06
    for tok, _start, _capitalized in _tokenize_with_spans(description or ""):
        if len(tok) < 3 or tok in _STOPWORDS:
            continue
        terms.add(tok)
    return terms


def row_matches_search(row_text: str, terms: Set[str]) -> bool:
    """True if the row contains any distinctive search term (recall-oriented)."""
    if not terms:
        return False
    blob = (row_text or "").lower()
    return any(
        re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", blob) for t in terms
    )


def _episode_blob(row: sqlite3.Row) -> str:
    parts = [
        row["summary"] or "",
        row["significance"] or "",
        row["open_items_json"] or "",
        row["event_time_evidence"] or "",
    ]
    return "\n".join(parts)


def _pending_blob(row: sqlite3.Row) -> str:
    return f"{row['user_text'] or ''}\n{row['assistant_text'] or ''}"


# --- cascade ----------------------------------------------------------------------


def forget_cascade(
    conn: sqlite3.Connection,
    targets: Sequence[Dict[str, str]],
    *,
    reason: str,
    terms_source: Optional[str] = None,
) -> Tuple[bool, Dict[str, int]]:
    """Erase targets + linked/matched copies in one IMMEDIATE txn. Returns (ok, counts)."""
    global _forget_block_reason
    _forget_block_reason = ""
    _set_forget_result(False, "nothing_committed")
    try:
        from . import store as _store
    except ImportError:
        import store as _store

    zero = {
        "fact_rows": 0,
        "history_rows": 0,
        "fts_rows": 0,
        "episode_rows": 0,
        "pending_rows": 0,
        "link_rows": 0,
        "entity_rows": 0,
    }
    t0 = time.perf_counter()
    fact_ids = [t["id"] for t in targets if t.get("kind") == RECORD_KIND_FACT]
    episode_ids = {t["id"] for t in targets if t.get("kind") == RECORD_KIND_EPISODE}
    pending_ids = {t["id"] for t in targets if t.get("kind") == RECORD_KIND_PENDING}

    with _store.locked(conn):
        try:
            conn.execute("BEGIN IMMEDIATE")
            source_texts: List[str] = []
            if terms_source:
                source_texts.append(terms_source)

            counts = dict(zero)
            fts_tables_touched: List[str] = []
            save_links: List[Tuple[str, int]] = []
            for fact_id in list(fact_ids):
                row = conn.execute(
                    "SELECT id, text, target, save_session_id, save_turn_index FROM facts WHERE id = ?",
                    (fact_id,),
                ).fetchone()
                if row is None:
                    continue
                source_texts.append(row["text"] or "")
                conn.execute(
                    "UPDATE notebook_entries SET record_state = 'forgotten' "
                    "WHERE target = ? AND text = ? AND origin_class != 'save' "
                    "AND record_state = 'active'",
                    (row["target"], row["text"]),
                )
                # P11-T5: facts saved before the link existed have both columns null.
                if row["save_session_id"] and row["save_turn_index"] is not None:
                    save_links.append((str(row["save_session_id"]), int(row["save_turn_index"])))
                hist = conn.execute(
                    "SELECT COUNT(*) FROM fact_history WHERE fact_id = ?",
                    (fact_id,),
                ).fetchone()[0]
                fts = conn.execute(
                    "SELECT COUNT(*) FROM facts_fts WHERE fact_id = ?",
                    (fact_id,),
                ).fetchone()[0]
                conn.execute("DELETE FROM fact_history WHERE fact_id = ?", (fact_id,))
                conn.execute("DELETE FROM facts_fts WHERE fact_id = ?", (fact_id,))
                conn.execute("DELETE FROM facts WHERE id = ?", (fact_id,))
                counts["fact_rows"] += 1
                counts["history_rows"] += int(hist)
                counts["fts_rows"] += int(fts)
                if int(fts) > 0 and "facts_fts" not in fts_tables_touched:
                    fts_tables_touched.append("facts_fts")
                _remove_pending_erasure(conn, fact_id)

            if _erase_failure_hook is not None and counts["fact_rows"]:
                _erase_failure_hook()

            strong, ordinary = derive_terms(source_texts)
            fact_id_set = set(fact_ids)

            # Episodes via fact refs
            for fid in fact_id_set:
                for r in conn.execute(
                    "SELECT episode_id FROM episode_fact_refs WHERE fact_id = ?",
                    (fid,),
                ):
                    episode_ids.add(r["episode_id"])

            # P11-T5: a consolidated episode is removed by the saving turn's recorded range.
            # Word match does not select episodes. A session episode with no turn range
            # is left in place. The fact and every linked row still go.
            unlinked_episode = False
            for session_id, turn_index in save_links:
                covered = conn.execute(
                    "SELECT id FROM episodes WHERE source_session_id = ? "
                    "AND source_turn_start IS NOT NULL AND source_turn_end IS NOT NULL "
                    "AND source_turn_start <= ? AND source_turn_end >= ?",
                    (session_id, turn_index, turn_index),
                ).fetchall()
                for r in covered:
                    episode_ids.add(r["id"])
                pending_here = conn.execute(
                    "SELECT id FROM pending_turns WHERE session_id = ? AND turn_index = ?",
                    (session_id, turn_index),
                ).fetchone()
                if pending_here is None and not covered:
                    unlinked = conn.execute(
                        "SELECT id FROM episodes WHERE source_session_id = ? "
                        "AND (source_turn_start IS NULL OR source_turn_end IS NULL)",
                        (session_id,),
                    ).fetchone()
                    if unlinked is not None:
                        # P11-T5: leave the unlinked episode. Do not word-match it.
                        unlinked_episode = True

            touched_entities: Set[str] = set()
            for eid in list(episode_ids):
                for link in conn.execute(
                    "SELECT entity_id FROM episode_entities WHERE episode_id = ?",
                    (eid,),
                ):
                    touched_entities.add(link["entity_id"])

            for eid in list(episode_ids):
                links = conn.execute(
                    "SELECT COUNT(*) FROM episode_entities WHERE episode_id = ?",
                    (eid,),
                ).fetchone()[0]
                refs_n = conn.execute(
                    "SELECT COUNT(*) FROM episode_fact_refs WHERE episode_id = ?",
                    (eid,),
                ).fetchone()[0]
                fts_n = 0
                try:
                    fts_n = conn.execute(
                        "SELECT COUNT(*) FROM episodes_fts WHERE episode_id = ?",
                        (eid,),
                    ).fetchone()[0]
                    conn.execute(
                        "DELETE FROM episodes_fts WHERE episode_id = ?", (eid,)
                    )
                    if int(fts_n) > 0 and "episodes_fts" not in fts_tables_touched:
                        fts_tables_touched.append("episodes_fts")
                except Exception:
                    pass
                conn.execute("DELETE FROM episode_entities WHERE episode_id = ?", (eid,))
                conn.execute("DELETE FROM episode_fact_refs WHERE episode_id = ?", (eid,))
                conn.execute("DELETE FROM episode_attribution WHERE episode_id = ?", (eid,))
                conn.execute("DELETE FROM episodes WHERE id = ?", (eid,))
                counts["episode_rows"] += 1
                counts["link_rows"] += int(links) + int(refs_n)
                counts["fts_rows"] += int(fts_n)

            # P11-T5: the saving turn, then word match on pending turns only.
            # Bounded exception to G-NARROW: this is the only delete that uses words.
            for session_id, turn_index in save_links:
                for r in conn.execute(
                    "SELECT id FROM pending_turns WHERE session_id = ? AND turn_index = ?",
                    (session_id, turn_index),
                ):
                    pending_ids.add(r["id"])
            for r in conn.execute("SELECT * FROM pending_turns"):
                if r["id"] in pending_ids or row_matches_terms(
                    _pending_blob(r),
                    strong=strong,
                    ordinary=ordinary,
                    fact_ids=fact_id_set,
                    row_fact_refs=set(),
                ):
                    pending_ids.add(r["id"])

            for pid in list(pending_ids):
                cur = conn.execute("DELETE FROM pending_turns WHERE id = ?", (pid,))
                counts["pending_rows"] += cur.rowcount

            # P11-T5: only an entity whose last episode link this forget removed, and only
            # when no claim, name, identifier, link, mention, or episode reference remains.
            for entity_id in touched_entities:
                if _is_anchor(entity_id):
                    continue
                if _entity_still_referenced(conn, entity_id):
                    continue
                _delete_claims_for_entity(conn, entity_id)
                _drop_identity_for(conn, entity_id)
                try:
                    fts_n = conn.execute(
                        "SELECT COUNT(*) FROM entities_fts WHERE entity_id = ?",
                        (entity_id,),
                    ).fetchone()[0]
                    conn.execute(
                        "DELETE FROM entities_fts WHERE entity_id = ?",
                        (entity_id,),
                    )
                    counts["fts_rows"] += int(fts_n)
                    if int(fts_n) > 0 and "entities_fts" not in fts_tables_touched:
                        fts_tables_touched.append("entities_fts")
                except Exception:
                    pass
                conn.execute(
                    "DELETE FROM entity_aliases WHERE entity_id = ?",
                    (entity_id,),
                )
                _drop_notebook_for_entity(conn, entity_id); conn.execute("DELETE FROM entities WHERE id = ?", (entity_id,))
                counts["entity_rows"] += 1

            tomb_id = fact_ids[0] if fact_ids else (next(iter(episode_ids), None) or new_id())
            conn.execute(
                "INSERT OR REPLACE INTO tombstones (id, record_kind, erased_at, counts_json) "
                "VALUES (?, ?, ?, ?)",
                (
                    tomb_id,
                    RECORD_KIND_FACT if fact_ids else RECORD_KIND_EPISODE,
                    _utc_now(),
                    json.dumps(counts, separators=(",", ":")),
                ),
            )
            _bump_consolidation_generation(conn)
            conn.execute("COMMIT")
            _set_forget_result(True, "complete", unlinked_episode)
            if unlinked_episode:
                # P11-T5: one content-free event. The fact is gone; the summary may remain.
                memlog.write_event(
                    memlog.LOG_EVENT_FACT_EPISODE_UNLINKED,
                    reason="no_turn_range",
                )
            memlog.write_event(
                memlog.LOG_EVENT_FORGET_CASCADE,
                reason=reason,
                **counts,
                ok=True,
                elapsed_ms=int((time.perf_counter() - t0) * 1000),
            )
            if fact_ids:
                memlog.write_event(
                    memlog.LOG_EVENT_FACT_ERASE,
                    fact_id=fact_ids[0],
                    reason=reason,
                    history_rows=counts["history_rows"],
                    ok=True,
                )
            # P6-EPISODES: G-ERASE sanitize after commit, outside txn — P6-D04
            try:
                _store.sanitize_after_erase(
                    conn, fts_tables_touched=fts_tables_touched or list(_store.FTS_TABLES)
                )
            except Exception:
                pass
            return True, counts
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            memlog.write_event(
                memlog.LOG_EVENT_ERASE_ROLLBACK,
                fact_id=fact_ids[0] if fact_ids else "-",
            )
            for fid in fact_ids:
                _mark_pending_erasure(conn, fid)
            # P11-T5: exception to G-LOCK-GEN. A failed forget bumps the generation
            # so in-flight saves re-check. Rows are unchanged. test (g) stays.
            bump_consolidation_generation_best_effort(conn)
            memlog.write_event(
                memlog.LOG_EVENT_FORGET_CASCADE,
                reason=reason,
                **zero,
                ok=False,
                elapsed_ms=int((time.perf_counter() - t0) * 1000),
            )
            if fact_ids:
                memlog.write_event(
                    memlog.LOG_EVENT_FACT_ERASE,
                    fact_id=fact_ids[0],
                    reason=reason,
                    history_rows=0,
                    ok=False,
                )
            return False, zero


def erase_fact(
    conn: sqlite3.Connection,
    fact_id: str,
    *,
    reason: str,
) -> bool:
    """Track-2 compatible wrapper: cascade a single fact target."""
    ok, _counts = forget_cascade(
        conn,
        [{"id": fact_id, "kind": RECORD_KIND_FACT}],
        reason=reason,
        terms_source=None,
    )
    return ok


# --- disposition / hold (process memory) ------------------------------------------


@dataclass
class ForgetSessionState:
    """Per-provider process memory for disposition, hold, and candidates."""

    disposition_drops: Dict[str, float] = field(default_factory=dict)
    forget_in_session: bool = False
    hold_user_texts: List[str] = field(default_factory=list)
    hold_started_at: Optional[float] = None
    hold_turn_count: int = 0
    candidate_ids: Set[str] = field(default_factory=set)
    candidate_meta: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    # The contact resolved for this candidate list. The yes uses it as stored.
    bound_contact: Optional[Dict[str, Any]] = None
    # P6-EPISODES: multi-group ask unresolved — gates memory remove/replace + confirm=true — P6-D04
    ask_speaker_pending: bool = False

    def clear_hold_process(self) -> None:
        self.hold_user_texts.clear()
        self.hold_started_at = None
        self.hold_turn_count = 0
        self.candidate_ids.clear()
        self.candidate_meta.clear()
        self.bound_contact = None
        self.ask_speaker_pending = False

    def clear_on_shutdown(self) -> None:
        self.disposition_drops.clear()
        self.forget_in_session = False
        self.clear_hold_process()


def mark_drop(state: ForgetSessionState, user_text: str) -> None:
    key = normalize_disposition_key(user_text)
    deadline = _wall_now() + DISPOSITION_ENTRY_TTL_MINUTES * 60
    state.disposition_drops[key] = deadline


def mark_after_notify_cascade(provider: Any, *, ok: bool) -> None:
    """D2: committed remove / replace-with-forget-intent marks the current turn (P6-D06)."""
    if not ok or provider is None:
        return
    state: ForgetSessionState = provider._forget_state
    state.forget_in_session = True
    mark_drop(state, getattr(provider, "_current_user_message", "") or "")


def expire_disposition_drops(state: ForgetSessionState) -> None:
    now = _wall_now()
    dead = [k for k, exp in state.disposition_drops.items() if exp <= now]
    for k in dead:
        del state.disposition_drops[k]


def turn_disposition(state: ForgetSessionState, user_content: str) -> Tuple[str, str]:
    """Return (keep|drop, reason). Cleared only by consumption / TTL / shutdown (E1).

    Drop when any of: (a) exact normalized key match; (b) a marked key is contained in
    the normalized sync content (Hermes active-turn redirect wraps the original); (c)
    has_forget_intent(user_content). Consume the matched key on (a)/(b) only.
    """
    expire_disposition_drops(state)
    key = normalize_disposition_key(user_content)
    if key in state.disposition_drops:
        del state.disposition_drops[key]
        return "drop", "marked"
    # (b) redirect-augmented sync: marked original is a substring of sync content
    for marked in list(state.disposition_drops):
        if marked and marked in key:
            del state.disposition_drops[marked]
            return "drop", "marked_contained"
    if has_forget_intent(user_content or ""):
        return "drop", "forget_intent"
    if state.forget_in_session and key == "":
        return "drop", "uncertain_after_forget"
    return "keep", "ordinary"


def hold_active(state: ForgetSessionState) -> bool:
    return state.hold_started_at is not None


def hold_expired_wall(state: ForgetSessionState) -> bool:
    if state.hold_started_at is None:
        return False
    return (_wall_now() - state.hold_started_at) >= FORGET_HOLD_MAX_MINUTES * 60


def set_hold_meta(conn: sqlite3.Connection, session_id: str) -> None:
    payload = json.dumps(
        {"session_id": session_id or "", "started_at": _utc_now()},
        separators=(",", ":"),
    )
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        conn.execute(
            "INSERT INTO meta (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (META_FORGET_HOLD, payload),
        )


def clear_hold_meta(conn: sqlite3.Connection) -> None:
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        conn.execute("DELETE FROM meta WHERE key = ?", (META_FORGET_HOLD,))


def load_hold_meta(conn: sqlite3.Connection) -> Optional[Dict[str, Any]]:
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        row = conn.execute(
            "SELECT value FROM meta WHERE key = ?",
            (META_FORGET_HOLD,),
        ).fetchone()
    if not row:
        return None
    try:
        data = json.loads(row[0])
        return data if isinstance(data, dict) else None
    except Exception:
        return None


# --- tool search / handle ---------------------------------------------------------


def _short_label(
    text: str,
    *,
    matched_terms: Optional[Set[str]] = None,
    limit: int = 40,
) -> str:
    """Minimal disambiguator; never logged. Rank: names/digits, then search hits, then others."""
    matched = matched_terms or set()
    ranked: List[Tuple[int, int, int, str]] = []
    for i, (tok, _start, capitalized) in enumerate(_tokenize_with_spans(text or "")):
        if len(tok) < 3 or tok in _STOPWORDS:
            continue
        has_digit = any(ch.isdigit() for ch in tok)
        # P6-FORGET: names (capitalized, any position) + digits first; prefer search hits — P6-D06
        if has_digit or capitalized:
            tier = 0
        elif tok in matched:
            tier = 1
        else:
            tier = 2
        # Within a tier, prefer terms that matched the description (e.g. Nimbus over Talked)
        hit = 0 if tok in matched else 1
        ranked.append((tier, hit, i, tok))
    ranked.sort(key=lambda x: (x[0], x[1], x[2]))
    ordered: List[str] = []
    seen: Set[str] = set()
    for _tier, _hit, _i, tok in ranked:
        if tok in seen:
            continue
        seen.add(tok)
        ordered.append(tok)
        if len(ordered) >= 2:
            break
    if not ordered:
        return "note"
    return ", ".join(ordered)[:limit]


def search_candidates(
    conn: sqlite3.Connection,
    description: str,
) -> List[Dict[str, Any]]:
    """Return candidate dicts for confirm=false (may include notebook_fact).

    The scan holds the process lock. A forget that commits during the scan,
    or a forget already in progress, returns no candidates.
    """
    try:
        from . import store as _store
    except ImportError:
        import store as _store

    generation = _store.gate_memory_read(conn)
    if generation is None:
        return []
    with _store.locked(conn, respect_forget=False):
        found = _search_candidates_unlocked(conn, description)
        if _store.memory_read_stale(conn, generation):
            return []
        return found


def _search_candidates_unlocked(
    conn: sqlite3.Connection,
    description: str,
) -> List[Dict[str, Any]]:
    """Return candidate dicts for confirm=false (may include notebook_fact).

    P6-FORGET: D3 recall-oriented search (any distinctive term); cascade matcher
    unchanged and unused here — P6-D06.
    """
    terms = derive_search_terms(description or "")
    out: List[Dict[str, Any]] = []

    for r in conn.execute(
        "SELECT id, text, target, learned_at, updated_at FROM facts WHERE state = 'active'"
    ):
        text = r["text"] or ""
        if row_matches_search(text, terms):
            out.append(
                {
                    "id": r["id"],
                    "kind": KIND_NOTEBOOK_FACT,
                    "action": "use memory remove",
                    "date": (r["updated_at"] or r["learned_at"] or "")[:10],
                    "label": _short_label(text, matched_terms=terms),
                    "_text": text,
                }
            )

    for r in conn.execute("SELECT * FROM episodes"):
        blob = _episode_blob(r)
        if row_matches_search(blob, terms):
            out.append(
                {
                    "id": r["id"],
                    "kind": RECORD_KIND_EPISODE,
                    "date": (r["recorded_at"] or r["event_time"] or "")[:10],
                    "label": _short_label(blob, matched_terms=terms),
                    "_text": blob,
                }
            )

    for r in conn.execute("SELECT * FROM pending_turns"):
        blob = _pending_blob(r)
        if row_matches_search(blob, terms):
            out.append(
                {
                    "id": r["id"],
                    "kind": RECORD_KIND_PENDING,
                    "date": (r["created_at"] or "")[:10],
                    "label": _short_label(blob, matched_terms=terms),
                    "_text": blob,
                }
            )
    return out


def group_candidates(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Group by label (full disambiguator); mark ask_speaker when >1 group."""
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for c in candidates:
        # P6-FORGET: full label keeps same-name subjects distinguishable (e.g. Mara) — P6-D06
        key = (c.get("label") or "note").strip().lower() or "note"
        groups.setdefault(key, []).append(c)
    ask = len(groups) > 1
    result = []
    for i, (key, items) in enumerate(groups.items(), start=1):
        clean = [
            {
                "id": x["id"],
                "kind": x["kind"],
                **({"action": x["action"]} if "action" in x else {}),
                "date": x.get("date") or "",
                "label": x.get("label") or "note",
            }
            for x in items
        ]
        result.append(
            {
                "subject_key": f"g{i}",
                "ask_speaker": ask,
                "candidates": clean,
            }
        )
    return result


def _proactive_module() -> Any:
    # P9-STORE: same marker scan as the origin ticket, so this plugin does not import workspace at load — P9-D06
    import sys

    for mod in list(sys.modules.values()):
        if getattr(mod, "PROACTIVE_STORE_MARKER", None) == "p9-store":
            return mod
    return None


def _spoken_person(description: str) -> str:
    """A short name after 'forget'. A longer or numbered request is not one."""
    text = " ".join(str(description or "").split())
    if not text.casefold().startswith("forget "):
        return ""
    rest = text.split(" ", 1)[1].strip(" .")
    words = rest.split(" ")
    blocked = {"everything", "about", "the", "a", "all", "number", "this", "that"}
    if not words or len(words) > 3 or any(word.casefold() in blocked for word in words):
        return ""
    if any(ch.isdigit() for ch in rest):
        return ""
    return rest


def _identity_module():
    try:
        from . import identity
    except ImportError:
        import identity
    return identity


def _is_anchor(entity_id: str) -> bool:
    return entity_id in _identity_module().ANCHOR_IDS


def _entity_still_referenced(conn: sqlite3.Connection, entity_id: str) -> bool:
    """True when anything but the entity row itself still points at this id."""
    # P11-T5: a name, identifier, link, mention, or episode reference keeps the entity.
    if conn.execute(
        "SELECT 1 FROM episode_entities WHERE entity_id = ?", (entity_id,)
    ).fetchone() is not None:
        return True
    if conn.execute(
        "SELECT 1 FROM identity_links WHERE entity_id = ?", (entity_id,)
    ).fetchone() is not None:
        return True
    if conn.execute(
        "SELECT 1 FROM identity_mentions WHERE subject_entity_id = ?", (entity_id,)
    ).fetchone() is not None:
        return True
    if conn.execute(
        "SELECT 1 FROM identity_mention_candidates WHERE entity_id = ?", (entity_id,)
    ).fetchone() is not None:
        return True
    if conn.execute(
        "SELECT 1 FROM identity_resolutions WHERE entity_id = ?", (entity_id,)
    ).fetchone() is not None:
        return True
    if conn.execute(
        "SELECT 1 FROM entity_aliases WHERE entity_id = ?", (entity_id,)
    ).fetchone() is not None:
        return True
    ready = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'claims'"
    ).fetchone()
    if ready is None:
        return False
    row = conn.execute(
        "SELECT 1 FROM claims WHERE (subject_kind = 'entity' AND subject_id = ?) "
        "OR object_entity_id = ?",
        (entity_id, entity_id),
    ).fetchone()
    return row is not None


_forget_block_reason = ""

DISCLOSURE_UNLINKED = (
    "The fact is forgotten, but an older conversation summary may still mention it."
)
_last_forget_result: Dict[str, Any] = {
    "ok": False,
    "state": "nothing_committed",
    "disclosure": "",
}


def _set_forget_result(ok: bool, state: str, unlinked: bool = False) -> None:
    global _last_forget_result
    _last_forget_result = {
        "ok": ok,
        "state": state,
        "disclosure": DISCLOSURE_UNLINKED if unlinked else "",
    }


def last_forget_result() -> Dict[str, Any]:
    """What the last forget through this process told her. Content-free except the disclosure sentence."""
    return dict(_last_forget_result)


_NOTICES: Dict[str, Dict[str, str]] = {}
_STANDING = (
    "Earlier in this conversation you asked her to forget something. "
    "Don't use it again. The words are still in this conversation."
)
_TRANSCRIPT_LINE = (
    "Some things the speaker asked you to forget may still appear in old conversation transcripts. "
    "Forget removes what you know, not the transcripts. "
    "Say so when you search past chats, or when it is relevant, and not otherwise."
)
_NOTICE_SESSION = ""


def same_turn_notice(name: str, extra: str = "") -> str:
    shown = (name or "that").strip() or "that"
    line = f"{shown}. Don't use it again. The words are still in this conversation."
    if extra and extra not in line:
        line = line + " " + extra
    return line


def clear_tool_notice() -> None:
    row = _NOTICES.get(_NOTICE_SESSION)
    if row is not None:
        row["same_turn"] = ""


def note_forget(session_id: str, same_turn: str = "") -> None:
    """Process memory only. A restart drops it. The standing line does not repeat the words."""
    global _NOTICE_SESSION
    if not session_id:
        return
    _NOTICE_SESSION = session_id
    _NOTICES[session_id] = {"same_turn": same_turn or "", "standing": _STANDING}


def standing_notice(session_id: str) -> str:
    row = _NOTICES.get(session_id or "")
    if not row:
        return ""
    return row.get("standing") or ""


def past_chat_context_line(conn) -> str:
    """One content-free line while any audit tombstone is inside its year.

    The adapter puts this on the per-turn context. It names nothing he forgot.
    """
    if conn is None:
        return ""
    try:
        row = conn.execute(
            "SELECT 1 FROM audit_tombstones WHERE erased_at >= ? LIMIT 1",
            (_audit_cutoff(),),
        ).fetchone()
    except Exception:
        return ""
    if not row:
        return ""
    return _TRANSCRIPT_LINE


def transform_tool_result_hook(*, tool_name: str = "", result: Any = None, **kwargs: Any) -> Optional[str]:
    """Same-turn disclosure once, and a past-chat sentence after a forget. No transcript delete."""
    # P11-T5: the forgotten words are named once, on this result, then only the standing line remains.
    text = result if isinstance(result, str) else ""
    name = str(tool_name or "")
    session_id = str(kwargs.get("session_id") or _NOTICE_SESSION or "")
    if name in ("memory", "forget_memory"):
        row = _NOTICES.get(session_id)
        pending = str((row or {}).get("same_turn") or "")
        if pending and pending not in text:
            if row is not None:
                row["same_turn"] = ""
            return (text + "\n" + pending).strip()
    # P11-T6: session_search runs inline and never reaches this hook.
    # The past-chat line is on the adapter's per-turn context instead.
    return None


_SEARCH_HIDES = "search_hides"


def _hide_phrases(conn: sqlite3.Connection) -> List[str]:
    found: List[str] = []
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    raw = _store.meta_get(conn, _SEARCH_HIDES) or "[]"
    try:
        stored = json.loads(raw)
    except Exception:
        stored = []
    if isinstance(stored, list):
        for item in stored:
            text = " ".join(str(item or "").split())
            if text and text not in found:
                found.append(text)
    try:
        with _store.locked(conn):
            archived = list(
                conn.execute(
                    "SELECT e.name FROM suppression s JOIN entities e ON e.id = s.entity_id "
                    "WHERE s.record_kind = 'archive' AND s.lifted_at IS NULL"
                )
            )
            hidden_notes = list(
                conn.execute(
                    "SELECT text FROM notebook_entries WHERE record_state IN ('forgotten', 'set_aside')"
                )
            )
            archived = [str(row[0] or "") for row in archived]
            hidden_notes = [str(row[0] or "") for row in hidden_notes]
        for name in archived:
            text = " ".join(name.split())
            if text and text not in found:
                found.append(text)
        for note in hidden_notes:
            text = " ".join(note.split())
            if text and text not in found:
                found.append(text)
    except sqlite3.Error:
        pass
    found.sort(key=len, reverse=True)
    return found


def remember_search_hides(conn: sqlite3.Connection, phrases: Sequence[str]) -> None:
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    current = _hide_phrases(conn)
    for phrase in phrases:
        text = " ".join(str(phrase or "").split())
        if len(text) < 3:
            continue
        if text not in current:
            current.append(text)
    _store.meta_set(conn, _SEARCH_HIDES, json.dumps(current, ensure_ascii=False))


def hide_forgotten_search(result: Any) -> Any:
    """Drop forgotten names and lines from a session_search result. Transcripts stay."""
    if not isinstance(result, str) or not result:
        return result
    home = os.environ.get("HERMES_HOME") or ""
    if not home:
        return result
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    conn = None
    try:
        conn = _store.open_store(Path(home))
        needles = _hide_phrases(conn)
    except Exception:
        return result
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    try:
        payload = json.loads(result)
    except Exception:
        payload = None
    if isinstance(payload, dict):
        query = str(payload.get("query") or "")
        if query and any(query.casefold() in needle.casefold() or needle.casefold() in query.casefold() for needle in needles):
            payload["query"] = ""
        kept = []
        for item in payload.get("results") or []:
            blob = json.dumps(item, ensure_ascii=False).replace(">>>", "").replace("<<<", "")
            if any(needle.casefold() in blob.casefold() for needle in needles if len(needle) >= 3):
                continue
            kept.append(item)
        if "results" in payload:
            payload["results"] = kept
            payload["count"] = len(kept)
        hidden = json.dumps(payload, ensure_ascii=False)
    else:
        hidden = result
    for needle in needles:
        if len(needle) < 3:
            continue
        hidden = re.sub(re.escape(needle), "", hidden, flags=re.IGNORECASE)
    return hidden


def _source_hide_phrases(conn: sqlite3.Connection, item_id: str, item_hash: str) -> List[str]:
    found: List[str] = []
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    try:
        with _store.locked(conn):
            claim_rows = [
                (str(row["source_ref"] or ""), str(row["value_text"] or ""))
                for row in conn.execute("SELECT source_ref, value_text FROM claims")
            ]
        for ref, value_text in claim_rows:
            if ref and _plain_hash(ref) == item_hash:
                text = " ".join(value_text.split())
                if text:
                    found.append(text)
    except sqlite3.Error:
        pass
    proactive = _open_proactive()
    if proactive is not None:
        try:
            for row in proactive.execute("SELECT idempotency_key, subject, body FROM items"):
                key = str(row["idempotency_key"] or "")
                if key and (_plain_hash(key) == item_hash or key == item_id or key.endswith(item_id)):
                    for field in ("subject", "body"):
                        text = " ".join(str(row[field] or "").split())
                        if text:
                            found.append(text)
        except Exception:
            pass
        finally:
            try:
                proactive.close()
            except Exception:
                pass
    return found


def _audit_cutoff() -> str:
    from datetime import datetime, timedelta, timezone

    moment = datetime.now(timezone.utc) - timedelta(days=365)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def last_forget_block_reason() -> str:
    """Kept for callers that still read it. An unlinked episode no longer refuses the forget."""
    return _forget_block_reason


def _delete_claims_for_entity(conn: sqlite3.Connection, entity_id: str) -> None:
    """Drop claims that name this entity, then a batch whose claims are all gone."""
    # P11-T2: forget deletes claim rows. The view is not asked what they mean.
    ready = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'claims'"
    ).fetchone()
    if ready is None:
        return
    claim_ids = [
        row[0]
        for row in conn.execute(
            "SELECT id FROM claims WHERE (subject_kind = 'entity' AND subject_id = ?) "
            "OR object_entity_id = ?",
            (entity_id, entity_id),
        )
    ]
    mention_ids = [
        row[0]
        for row in conn.execute(
            "SELECT id FROM identity_mentions WHERE subject_entity_id = ?",
            (entity_id,),
        )
    ]
    for mention_id in mention_ids:
        for row in conn.execute(
            "SELECT id FROM claims WHERE (subject_kind = 'mention' AND subject_id = ?) "
            "OR object_mention_id = ?",
            (mention_id, mention_id),
        ):
            claim_ids.append(row[0])
    seen = set()
    for claim_id in claim_ids:
        if claim_id in seen:
            continue
        seen.add(claim_id)
        conn.execute(
            "DELETE FROM claim_links WHERE from_claim_id = ? OR to_claim_id = ?",
            (claim_id, claim_id),
        )
        conn.execute("DELETE FROM claims WHERE id = ?", (claim_id,))
    conn.execute(
        "DELETE FROM claim_batches WHERE NOT EXISTS ("
        "  SELECT 1 FROM claims WHERE claims.batch_id = claim_batches.id"
        ")"
    )


def _drop_identity_for(conn: sqlite3.Connection, entity_id: str) -> None:
    _delete_claims_for_entity(conn, entity_id)
    _identity_module().delete_for_entity(conn, entity_id)


def entities_matching(conn: sqlite3.Connection, description: str) -> List[Dict[str, str]]:
    """Entities whose name or alias appears in the description. Empty when none match."""
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        return _entities_matching_locked(conn, description)


def _entities_matching_locked(conn: sqlite3.Connection, description: str) -> List[Dict[str, str]]:
    text = description or ""
    found: List[Dict[str, str]] = []
    seen: Set[str] = set()
    for entity in conn.execute("SELECT id, name FROM entities"):
        # Anchors are named Zola and the speaker. Those words occur in ordinary
        # turns, and a match here starts a forget hold. The row stays anyway.
        if _is_anchor(entity["id"]):
            continue
        surfaces = [entity["name"] or ""]
        for alias in conn.execute(
            "SELECT alias FROM entity_aliases WHERE entity_id = ?",
            (entity["id"],),
        ):
            surfaces.append(alias["alias"] or "")
        surfaces.extend(_identity_module().name_surfaces(conn, entity["id"]))
        if any(_surface_in_text(surface, text) for surface in surfaces):
            if entity["id"] in seen:
                continue
            seen.add(entity["id"])
            found.append({"id": entity["id"], "name": entity["name"] or ""})
    return found


def _surface_in_text(surface: str, text: str) -> bool:
    token = (surface or "").strip().casefold()
    if len(token) < 3:
        return False
    if token in (text or "").casefold():
        return True
    try:
        from . import retrieve as _retrieve
    except ImportError:
        import retrieve as _retrieve
    return bool(_retrieve.surface_matches_text(surface, text))


def _alias_hashes(conn: sqlite3.Connection, entity_id: str) -> List[str]:
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    mod = _proactive_module()
    hashes: List[str] = []
    with _store.locked(conn):
        aliases = list(
            conn.execute(
                "SELECT alias FROM entity_aliases WHERE entity_id = ?",
                (entity_id,),
            )
        )
    for alias in aliases:
        value = alias["alias"] or ""
        if "@" not in value or mod is None:
            continue
        hashes.append(mod.address_hash(value))
    return hashes


def _write_pending_and_delete_entity(
    conn: sqlite3.Connection,
    entity_id: str,
    payload: Dict[str, Any],
) -> bool:
    """Delete one entity and record the proactive retry in the same transaction."""
    try:
        from . import store as _store
    except ImportError:
        import store as _store

    with _store.locked(conn):
        try:
            conn.execute("BEGIN IMMEDIATE")
            if _is_anchor(entity_id):
                _drop_identity_for(conn, entity_id)
                _store.meta_set(conn, META_PENDING_PROACTIVE, json.dumps(payload, separators=(",", ":")))
                conn.execute("COMMIT")
                return True
            _drop_identity_for(conn, entity_id)
            conn.execute("DELETE FROM entity_aliases WHERE entity_id = ?", (entity_id,))
            try:
                conn.execute("DELETE FROM entities_fts WHERE entity_id = ?", (entity_id,))
            except sqlite3.Error:
                pass
            conn.execute("DELETE FROM episode_entities WHERE entity_id = ?", (entity_id,))
            _drop_notebook_for_entity(conn, entity_id); conn.execute("DELETE FROM entities WHERE id = ?", (entity_id,))
            _store.meta_set(conn, META_PENDING_PROACTIVE, json.dumps(payload, separators=(",", ":")))
            conn.execute("COMMIT")
            return True
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            return False


def _clear_pending_proactive(conn: sqlite3.Connection) -> None:
    try:
        from . import store as _store
    except ImportError:
        import store as _store

    with _store.locked(conn):
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("DELETE FROM meta WHERE key = ?", (META_PENDING_PROACTIVE,))
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass


def retry_pending_proactive(conn: sqlite3.Connection) -> Dict[str, Any]:
    """Run a proactive forget left behind by a crash or a lock. Idempotent."""
    try:
        from . import store as _store
    except ImportError:
        import store as _store

    raw = _store.meta_get(conn, META_PENDING_PROACTIVE)
    if not raw:
        return {"ok": True, "retried": False}
    mod = _proactive_module()
    if mod is None:
        return {"ok": False, "refused_reason": "missing", "retried": False}
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return {"ok": False, "refused_reason": "error", "retried": False}
    path = mod.profile_db_path()
    if path is None or not path.exists():
        return {"ok": False, "refused_reason": "missing", "retried": False}
    try:
        proactive = mod.connect(path, retry=False)
    except Exception:
        return {"ok": False, "refused_reason": "locked", "retried": False}
    try:
        result = mod.retry_pending_forget(conn, proactive)
    finally:
        proactive.close()
    return result


def _contact_address_hashes(name: str) -> Tuple[List[str], bool]:
    """Number and email hashes for one contact with this name. Empty when unnamed.

    A loaded index is used as it is. A cold index gets one bounded fetch so a person
    forget does not run before Contacts can be checked. No fetch starts when an index
    is already installed.
    """
    mod = _proactive_module()
    if mod is None or not name or not hasattr(mod, "contact_plan"):
        return [], False
    try:
        from .world import cross_plugin
    except ImportError:
        from world import cross_plugin
    contact_index = cross_plugin.resolve_workspace("contact_index", "index_loaded")
    if contact_index is None:
        return [], False
    if not contact_index.index_loaded():
        contact_index.refresh_bounded(8)
    if contact_index.contacts_unavailable():
        return [], False
    plan = mod.contact_plan(name)
    if plan.get("state") not in ("exact", "token", "fuzzy"):
        return [], False
    hashes = list(plan.get("number_hashes") or []) + list(plan.get("email_hashes") or [])
    return hashes, bool(plan.get("has_number"))


def _confirmation_snapshot(
    state: ForgetSessionState,
    targets: List[Dict[str, str]],
    conn: sqlite3.Connection,
) -> Dict[str, Any]:
    """Contact numbers and emails captured before any erase.

    The confirm word is not searched again. A yes uses the plan stored with
    this candidate list, plus the entity id that was confirmed.
    """
    hashes: List[str] = []
    names: List[str] = []
    entity_ids: List[str] = []
    display = ""
    has_number = False
    plan_state = ""
    in_contacts = False
    bound_name = ""

    def _take(plan: Dict[str, Any]) -> None:
        nonlocal display, has_number, plan_state, in_contacts, bound_name
        if not plan:
            return
        quality = str(plan.get("state") or "")
        if quality in ("exact", "token", "fuzzy"):
            in_contacts = True
        if quality and not plan_state:
            plan_state = quality
        if plan.get("bound") and not bound_name:
            bound_name = str(plan.get("bound") or "")
        if plan.get("display_name") and not display:
            display = str(plan.get("display_name") or "")
        has_number = has_number or bool(plan.get("has_number"))
        for digest in list(plan.get("number_hashes") or []) + list(plan.get("email_hashes") or []):
            if digest and digest not in hashes:
                hashes.append(digest)

    bound = state.bound_contact or {}
    bound_ids = set(bound.get("ids") or [])
    if bound_ids and any(target["id"] in bound_ids for target in targets):
        _take(bound.get("plan") or {})
    for target in targets:
        meta = state.candidate_meta.get(target["id"]) or {}
        if target["kind"] in (RECORD_KIND_ENTITY, "contact", KIND_PERSON):
            _take(meta.get("_plan") or {})
        if target["kind"] == KIND_PERSON:
            for entity_id in meta.get("_entity_ids") or []:
                if entity_id not in entity_ids:
                    entity_ids.append(entity_id)
            for entity_id in entity_ids:
                for digest in _alias_hashes(conn, entity_id):
                    if digest not in hashes:
                        hashes.append(digest)
            if not display:
                display = str(meta.get("_text") or meta.get("label") or "")
        if target["kind"] == RECORD_KIND_ENTITY:
            entity_ids.append(target["id"])
            name = str(meta.get("_text") or meta.get("label") or "")
            if name and name not in names:
                names.append(name)
            if not display:
                display = name
            for digest in _alias_hashes(conn, target["id"]):
                if digest not in hashes:
                    hashes.append(digest)
        if target["kind"] in ("contact", KIND_PERSON) and not display:
            display = str(meta.get("_text") or meta.get("label") or "")
    active = bool(
        in_contacts
        or entity_ids
        or any(target["kind"] in ("contact", KIND_PERSON) for target in targets)
    )
    return {
        "hashes": hashes,
        "names": names,
        "entity_ids": entity_ids,
        "display_name": display,
        "has_number": has_number,
        "state": plan_state,
        "bound": bound_name,
        "in_contacts": in_contacts,
        "active": active,
    }


def _contact_partial_message(
    *,
    name: str,
    memory_attempted: bool,
    memory_ok: bool,
    has_number: bool,
) -> str:
    """What the yes finished and what it did not. No memory-only line."""
    del has_number
    who = name or "that person"
    if memory_attempted and memory_ok:
        return (
            "I removed the memory I was holding for "
            + who
            + ". I could not remove the texts, email, or watches."
        )
    if memory_attempted:
        return (
            "I could not remove the memory I was holding for "
            + who
            + ". I did not change the texts, email, or watches."
        )
    return "I could not remove the texts, email, or watches for " + who + "."


def _record_pending_forget(
    conn: sqlite3.Connection,
    entity_ids: List[str],
    payload: Dict[str, Any],
) -> bool:
    """Write the proactive retry. Delete an entity row only if it is still there."""
    try:
        from . import store as _store
    except ImportError:
        import store as _store

    with _store.locked(conn):
        try:
            conn.execute("BEGIN IMMEDIATE")
            for entity_id in entity_ids:
                row = conn.execute(
                    "SELECT id FROM entities WHERE id = ?",
                    (entity_id,),
                ).fetchone()
                if row is None:
                    continue
                if _is_anchor(entity_id):
                    _drop_identity_for(conn, entity_id)
                    continue
                _drop_identity_for(conn, entity_id)
                conn.execute("DELETE FROM entity_aliases WHERE entity_id = ?", (entity_id,))
                try:
                    conn.execute("DELETE FROM entities_fts WHERE entity_id = ?", (entity_id,))
                except sqlite3.Error:
                    pass
                conn.execute("DELETE FROM episode_entities WHERE entity_id = ?", (entity_id,))
                _drop_notebook_for_entity(conn, entity_id); conn.execute("DELETE FROM entities WHERE id = ?", (entity_id,))
            _store.meta_set(
                conn,
                META_PENDING_PROACTIVE,
                json.dumps(payload, separators=(",", ":")),
            )
            conn.execute("COMMIT")
            return True
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            return False


def _run_bound_proactive(
    conn: sqlite3.Connection,
    snapshot: Dict[str, Any],
    turn_id: str = "",
) -> Dict[str, Any]:
    """Phone, email, and watches. Memory rows stay until this returns ok."""
    mod = _proactive_module()
    if mod is None:
        return {"ok": False, "refused_reason": "missing"}
    entity_ids = list(snapshot.get("entity_ids") or [])
    payload = {
        "entity_id": entity_ids[0] if len(entity_ids) == 1 else "",
        "address_hashes": list(snapshot.get("hashes") or []),
        "source_ids": [],
        "display_names": [snapshot["display_name"]] if snapshot.get("display_name") else [],
    }
    if len(entity_ids) == 1:
        path = mod.profile_db_path()
        if path is not None and path.exists():
            try:
                proactive = mod.connect(path, retry=False)
                try:
                    payload["source_ids"] = mod.source_ids_for(
                        proactive,
                        entity_id=entity_ids[0],
                        address_hashes=payload["address_hashes"],
                    )
                finally:
                    proactive.close()
            except Exception:
                payload["source_ids"] = []
    return mod.forget_subject_from_profile(
        payload,
        names=list(snapshot.get("names") or []),
        turn_id=turn_id or None,
    )


def apply_entity_proactive_forget(
    conn: sqlite3.Connection,
    entity_id: str,
    *,
    name: str = "",
    hashes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Memory commit first, then proactive. A proactive failure leaves the pending row."""
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        row = conn.execute("SELECT name FROM entities WHERE id = ?", (entity_id,)).fetchone()
    if row is not None and not name:
        name = row["name"] or ""
    if hashes is None:
        hashes = _alias_hashes(conn, entity_id)
    if row is None:
        hashes = list(hashes)
    contact_hashes, has_number = _contact_address_hashes(name)
    for digest in contact_hashes:
        if digest not in hashes:
            hashes.append(digest)
    source_ids: List[str] = []
    mod = _proactive_module()
    if mod is not None:
        path = mod.profile_db_path()
        if path is not None and path.exists():
            try:
                proactive = mod.connect(path, retry=False)
                try:
                    source_ids = mod.source_ids_for(
                        proactive,
                        entity_id=entity_id,
                        address_hashes=hashes,
                    )
                finally:
                    proactive.close()
            except Exception:
                source_ids = []
    payload = {
        "entity_id": entity_id,
        "address_hashes": hashes,
        "source_ids": source_ids,
    }
    if row is not None and not _write_pending_and_delete_entity(conn, entity_id, payload):
        return {"ok": False, "refused_reason": "error"}
    if mod is None:
        return {"ok": False, "refused_reason": "missing"}
    result = mod.forget_subject_from_profile(payload, names=[name] if name else None)
    if result.get("ok"):
        _clear_pending_proactive(conn)
        if has_number:
            result["has_number"] = True
    return result


def _names_person(text: str, name: str) -> bool:
    """True when name is its own word in text. A possessive counts. Short names do not match."""
    try:
        from .world import cross_plugin
    except ImportError:
        from world import cross_plugin
    contact_index = cross_plugin.resolve_workspace("contact_index", "_speech_form")
    if contact_index is None:
        return False
    spoken = contact_index._speech_form(name)
    if len(spoken) < 3:
        return False
    # A straight or curly apostrophe-s is the name, not a longer word.
    plain = re.sub(r"'s(?!\w)", " ", normalize_apostrophes(text or ""), flags=re.IGNORECASE)
    return (" " + spoken + " ") in (" " + contact_index._speech_form(plain) + " ")


def _plan_for_forget(provider: Any, description: str) -> Tuple[Optional[Dict[str, Any]], str]:
    """Contact plan from his message, then from the tool description.

    A cold index waits up to 2 seconds inside contact_plan_waiting. At that
    bound the plan state is unavailable.
    """
    mod = _proactive_module()
    message = str(getattr(provider, "_current_user_message", "") or "").strip()
    query = message or description
    if mod is None or not hasattr(mod, "contact_plan_waiting"):
        return None, query
    person_shaped = bool(_spoken_person(query) or (description and _spoken_person(description)))
    if not person_shaped:
        try:
            from .world import cross_plugin
        except ImportError:
            from world import cross_plugin
        contact_index = cross_plugin.resolve_workspace("contact_index", "index_loaded")
        loaded = contact_index is not None and contact_index.index_loaded()
        if loaded and hasattr(mod, "contact_plan"):
            plan = mod.contact_plan(query)
            if plan.get("state") in ("exact", "token", "fuzzy", "which"):
                return plan, query
        return {"state": "missing"}, query
    plan = mod.contact_plan_waiting(query)
    matched = ("exact", "token", "fuzzy", "which")
    if plan.get("state") in matched:
        return plan, query
    if description and description.strip() and description.strip() != query and hasattr(mod, "contact_plan"):
        alt = mod.contact_plan(description)
        if alt.get("state") in matched:
            return alt, description
    return plan, query


def _message_names_a_person(message: str) -> bool:
    """True when this turn's words are a forget of one named person."""
    if _spoken_person(message):
        return True
    if not has_forget_intent(message):
        return False
    mod = _proactive_module()
    if mod is None or not hasattr(mod, "contact_plan"):
        return False
    try:
        from .world import cross_plugin
    except ImportError:
        from world import cross_plugin
    contact_index = cross_plugin.resolve_workspace("contact_index", "index_loaded")
    if contact_index is None or not contact_index.index_loaded():
        return False
    plan = mod.contact_plan(message)
    return plan.get("state") in ("exact", "token", "fuzzy")


def _absorb_person(
    conn: sqlite3.Connection,
    cands: List[Dict[str, Any]],
    plan: Optional[Dict[str, Any]],
    query: str,
) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """One contact match becomes one person candidate. Episodes fold into it."""
    if not plan:
        return cands, None
    state_name = str(plan.get("state") or "")
    if state_name == "which":
        return cands, None
    if state_name not in ("exact", "token", "fuzzy", "unavailable"):
        return cands, None
    display = str(plan.get("display_name") or "")
    if state_name == "unavailable":
        mod = _proactive_module()
        named = mod.forget_watches_named(query) if mod is not None and hasattr(mod, "forget_watches_named") else {}
        names = [str(item) for item in (named.get("names") or []) if item]
        spoken = names[0] if len(names) == 1 else _spoken_person(query)
        matched_entities = [
            entity
            for entity in entities_matching(conn, query)
            if spoken and _names_person(entity.get("name") or "", spoken)
        ]
        # No contact, no stored watch, and no memory entity: leave the old
        # episode and notebook candidates alone.
        if not names and not matched_entities:
            return cands, None
        display = spoken or (names[0] if names else "person")
        plan = {
            "state": "unavailable",
            "bound": str(plan.get("bound") or "unavailable"),
            "display_name": display,
            "handle": "",
            "number_hashes": list(named.get("hashes") or []),
            "email_hashes": [],
            "has_number": bool(named.get("hashes")),
        }
    name = display
    if state_name in ("exact", "token", "fuzzy") and name:
        seen = {cand["id"] for cand in cands}
        for extra in search_candidates(conn, name):
            if extra["id"] not in seen:
                cands.append(extra)
                seen.add(extra["id"])
    entity_ids: List[str] = []
    seen_entities: Set[str] = set()
    for source in (name, query):
        for entity in entities_matching(conn, source):
            if entity["id"] in seen_entities:
                continue
            if _names_person(entity.get("name") or "", name) or _names_person(name, entity.get("name") or ""):
                seen_entities.add(entity["id"])
                entity_ids.append(entity["id"])
    episode_ids: List[str] = []
    pending_ids: List[str] = []
    kept: List[Dict[str, Any]] = []
    for cand in cands:
        text = str(cand.get("_text") or "")
        if _names_person(text, name) and cand.get("kind") == RECORD_KIND_EPISODE:
            episode_ids.append(cand["id"])
            continue
        if _names_person(text, name) and cand.get("kind") == RECORD_KIND_PENDING:
            pending_ids.append(cand["id"])
            continue
        if _names_person(text, name) and cand.get("kind") == KIND_NOTEBOOK_FACT:
            continue
        if cand.get("kind") == RECORD_KIND_ENTITY and cand.get("id") in entity_ids:
            continue
        kept.append(cand)
    handle = str(plan.get("handle") or "")
    person = {
        "id": "person:" + (handle or "unavailable"),
        "kind": KIND_PERSON,
        "date": "",
        "label": display or "person",
        "_text": display or "",
        "_plan": plan,
        "_entity_ids": entity_ids,
        "_episode_ids": episode_ids,
        "_pending_ids": pending_ids,
    }
    return kept + [person], person


def _delete_named_entities(conn: sqlite3.Connection, entity_ids: List[str]) -> None:
    """Delete these entities once no episode still points at them."""
    if not entity_ids:
        return
    try:
        from . import store as _store
    except ImportError:
        import store as _store

    with _store.locked(conn):
        try:
            conn.execute("BEGIN IMMEDIATE")
            for entity_id in entity_ids:
                if _is_anchor(entity_id):
                    _drop_identity_for(conn, entity_id)
                    continue
                linked = conn.execute(
                    "SELECT COUNT(*) FROM episode_entities WHERE entity_id = ?",
                    (entity_id,),
                ).fetchone()[0]
                if linked:
                    continue
                _drop_identity_for(conn, entity_id)
                try:
                    conn.execute("DELETE FROM entities_fts WHERE entity_id = ?", (entity_id,))
                except sqlite3.Error:
                    pass
                conn.execute("DELETE FROM entity_aliases WHERE entity_id = ?", (entity_id,))
                _drop_notebook_for_entity(conn, entity_id); conn.execute("DELETE FROM entities WHERE id = ?", (entity_id,))
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass


def _facts_naming(conn: sqlite3.Connection, name: str) -> List[Dict[str, str]]:
    if not _names_person(name, name):
        return []
    found: List[Dict[str, str]] = []
    for row in conn.execute(
        "SELECT id, target, text FROM facts WHERE state = 'active'"
    ):
        text = row["text"] or ""
        if _names_person(text, name):
            found.append({"id": row["id"], "target": row["target"] or "memory", "text": text})
    return found


def _mirror_notebook_remove(provider: Any, target: str, old_text: str) -> None:
    """The same mirror Hermes runs after a committed memory-tool remove."""
    if hasattr(provider, "on_memory_write"):
        provider.on_memory_write("remove", target, "", metadata={"old_text": old_text})
        return
    try:
        from . import fact_index
    except ImportError:
        import fact_index
    home = getattr(provider, "_hermes_home", None)
    if home is None:
        home = Path(os.environ.get("HERMES_HOME") or "")
    fact_index.handle_memory_write(
        provider._conn,
        home,
        action="remove",
        target=target,
        content="",
        metadata={"old_text": old_text},
        user_message=getattr(provider, "_current_user_message", "") or "",
        provider=provider,
    )


def _sweep_notebook(provider: Any, name: str) -> Dict[str, Any]:
    """Remove USER.md/MEMORY.md entries that name the person, via memory_tool.

    memory_tool is Hermes's writer. It locks, rereads, and saves. This function
    does not write those files itself. After a committed remove it calls the
    provider mirror Hermes uses, on_memory_write.
    """
    facts = _facts_naming(provider._conn, name)
    if not facts:
        return {"ok": True, "removed": 0, "failed": 0}
    try:
        from tools.memory_tool import load_on_disk_store, memory_tool
    except Exception:
        return {"ok": False, "removed": 0, "failed": len(facts), "reason": "no_memory_tool"}
    disk = load_on_disk_store()
    removed = 0
    failed = 0
    for fact in facts:
        target = "user" if fact["target"] == "user" else "memory"
        try:
            raw = memory_tool(action="remove", target=target, old_text=fact["text"], store=disk)
            parsed = json.loads(raw) if isinstance(raw, str) else {}
        except Exception:
            parsed = {}
        if parsed.get("success") is True and parsed.get("staged") is not True:
            try:
                _mirror_notebook_remove(provider, target, fact["text"])
            except Exception:
                failed += 1
                continue
            removed += 1
        else:
            failed += 1
    return {"ok": failed == 0, "removed": removed, "failed": failed}


def handle_forget_memory(
    provider: Any,
    args: Dict[str, Any],
    **kwargs: Any,
) -> str:
    """Dispatch forget_memory for a provider instance. Returns JSON string."""
    t0 = time.perf_counter()
    state: ForgetSessionState = provider._forget_state
    conn = provider._conn

    def _done(payload: Dict[str, Any], *, refused: str = "-") -> str:
        memlog.write_event(
            memlog.LOG_EVENT_FORGET_TOOL,
            confirm=bool(args.get("confirm")),
            candidate_count=int(payload.get("_cand_count", 0)),
            group_count=int(payload.get("_group_count", 0)),
            refused_reason=refused,
            ok=bool(payload.get("ok")),
            elapsed_ms=int((time.perf_counter() - t0) * 1000),
        )
        payload.pop("_cand_count", None)
        payload.pop("_group_count", None)
        if (
            payload.get("ok")
            and payload.get("confirm") is True
            and not payload.get("refused_reason")
        ):
            spoken = str(args.get("description") or "that")
            note_forget(
                str(getattr(provider, "_session_id", "") or ""),
                same_turn_notice(spoken),
            )
        return json.dumps(payload, separators=(",", ":"))

    if not is_speaker_conversation(provider._platform, provider._parent_session_id):
        return _done(
            {
                "ok": False,
                "refused_reason": "platform",
                "message": "Forget is only available in the speaker's interactive conversation.",
            },
            refused="platform",
        )
    # P9-FIX-ARM: platform tui is not a ticket; refuse instead of running the tool — P8-D02
    # P9-STORE: production has no turn_id here; the pre_tool token is the ticket — P8-D02
    if _origin_override is not None:
        _strip_model_token(args)
        origin_ok = origin_allows(**kwargs)
    else:
        origin_ok = _take_origin_token(args, provider)
    if not origin_ok:
        return _done(
            {
                "ok": False,
                "refused_reason": "origin",
                "message": MSG_ORIGIN_REFUSE,
            },
            refused="origin",
        )

    if conn is None:
        return _done(
            {"ok": False, "refused_reason": "no_conn", "message": "Memory store is not open."},
            refused="no_conn",
        )
    try:
        from .world import after_save as _after_save
    except ImportError:
        from world import after_save as _after_save
    _after_save.cancel_conn(
        conn, str(getattr(provider, "_session_id", "") or ""), "forget"
    )

    expire_orphan_hold_on_restart(provider)
    # P9-STORE: a crash between the two databases finishes on the next ticket turn — P9-D06
    try:
        retry_pending_proactive(conn)
    except Exception:
        pass

    try:
        from . import store as _store
    except ImportError:
        import store as _store

    confirm = bool(args.get("confirm"))
    description = str(args.get("description") or "")

    if not confirm:
        message_text = str(provider._current_user_message or "")
        cands = search_candidates(conn, description)
        plan, query = _plan_for_forget(provider, description)
        # His message names the person and the tool description left it out.
        if (
            plan
            and plan.get("state") in ("exact", "token", "fuzzy")
            and query.strip()
            and query.strip() != description.strip()
        ):
            seen_ids = {cand["id"] for cand in cands}
            for extra in search_candidates(conn, query):
                if extra["id"] not in seen_ids:
                    cands.append(extra)
                    seen_ids.add(extra["id"])
        # One contact match is one person, covering the entity and the episodes.
        cands, person = _absorb_person(conn, cands, plan, query)
        if person is None:
            # P9-STORE: a unique entity is a confirmable candidate so forget can take that path — P9-D06
            matched_entities = entities_matching(conn, query)
            if description and description.strip() != query:
                for entity in entities_matching(conn, description):
                    if all(entity["id"] != have["id"] for have in matched_entities):
                        matched_entities.append(entity)
            for entity in matched_entities:
                cands.append(
                    {
                        "id": entity["id"],
                        "kind": RECORD_KIND_ENTITY,
                        "date": "",
                        "label": entity["name"] or "person",
                        "_text": entity["name"] or "",
                    }
                )
        number_mod = _proactive_module()
        number_plan = (
            number_mod.number_forget_plan(query)
            if number_mod is not None and hasattr(number_mod, "number_forget_plan")
            else None
        )
        if (
            (not number_plan or not number_plan.get("hash"))
            and description
            and description.strip() != query
            and number_mod is not None
        ):
            number_plan = number_mod.number_forget_plan(description)
        number_status = ""
        asked_for_number = _mentions_number(description) or _mentions_number(query)
        if number_plan and number_plan.get("state") in ("number", "unavailable") and number_plan.get("hash"):
            held = (
                number_mod.held_for_number(str(number_plan.get("hash")))
                if hasattr(number_mod, "held_for_number")
                else None
            )
            if held == 0:
                number_status = "nothing_held"
            else:
                cands.append(
                    {
                        "id": "number:" + str(number_plan.get("hash")),
                        "kind": "number",
                        "date": "",
                        "label": "a number",
                        "_text": "",
                        "_plan": number_plan,
                    }
                )
        elif asked_for_number and number_plan and number_plan.get("status") == "no_number":
            number_status = "no_number"
        if person is not None:
            state.bound_contact = {"ids": {person["id"]}, "plan": person.get("_plan") or {}}
        else:
            state.bound_contact = None
        # P6-FORGET: all listed IDs (incl. notebook_fact) for hold-end; confirm=true refuses notebook — P6-D06
        state.candidate_ids = {c["id"] for c in cands}
        state.candidate_meta = {c["id"]: c for c in cands}
        groups = group_candidates(cands)
        if cands:
            state.hold_started_at = _wall_now()
            state.hold_turn_count = 0
            mark_drop(state, provider._current_user_message or "")
            if provider._current_user_message:
                key = normalize_disposition_key(provider._current_user_message)
                if key not in state.hold_user_texts:
                    state.hold_user_texts.append(key)
            with _store.locked(conn):
                try:
                    conn.execute("BEGIN IMMEDIATE")
                    set_hold_meta(conn, provider._session_id or "")
                    conn.execute("COMMIT")
                except Exception:
                    try:
                        conn.execute("ROLLBACK")
                    except Exception:
                        pass
            memlog.write_event(
                memlog.LOG_EVENT_FORGET_HOLD,
                action="set",
                held_count=len(state.hold_user_texts),
                ok=True,
            )
        ask_speaker = bool(groups) and any(g.get("ask_speaker") for g in groups)
        if ask_speaker:
            state.ask_speaker_pending = True
            msg = MSG_ASK_BRIAN_MULTI
        elif cands:
            state.ask_speaker_pending = False
            msg = "One match. Ask the speaker to confirm before erasing."
        elif number_status == "nothing_held":
            state.ask_speaker_pending = False
            msg = MSG_NOTHING_HELD_FOR_NUMBER
        elif number_status == "no_number":
            state.ask_speaker_pending = False
            msg = MSG_NO_NUMBER
        else:
            state.ask_speaker_pending = False
            msg = "No matches."
        missing_name = (
            _spoken_person(query)
            if plan is not None and plan.get("state") == "missing" and not cands
            else ""
        )
        if missing_name:
            mod = _proactive_module()
            msg = (
                mod.forget_person_message(name=missing_name, state="missing")
                if mod is not None and hasattr(mod, "forget_person_message")
                else msg
            )
        # P9-STORE: no mapped person means the pending list is untouched — P9-D06
        elif not ask_speaker and not entities_matching(conn, query) and not any(
            c.get("kind") in ("contact", KIND_PERSON) for c in cands
        ):
            msg = msg + " " + MSG_PROACTIVE_UNMAPPED
        # P6-EPISODES: sanitize on every confirm=false (incl. no matches) — Phase 7-WAL
        try:
            _store.sanitize_after_erase(conn)
        except Exception:
            pass
        # Strip private _text before return
        for g in groups:
            for c in g["candidates"]:
                c.pop("_text", None)
        payload = {
            "ok": True,
            "confirm": False,
            "groups": groups,
            "message": msg,
            "_cand_count": len(cands),
            "_group_count": len(groups),
        }
        if number_status:
            payload["status"] = number_status
        return _done(payload)

    # confirm=true
    turn_id = str(getattr(provider, "_forget_turn_id", "") or "")
    widen_mod = _proactive_module()
    if widen_mod is not None and hasattr(widen_mod, "take_forget_widen"):
        widened = widen_mod.take_forget_widen(provider._session_id or "", description)
        if widened and widened.get("ok"):
            _store.mark_forget_started()
            try:
                proactive_result = widen_mod.forget_subject_from_profile(
                    {
                        "entity_id": "",
                        "address_hashes": list(widened.get("hashes") or []),
                        "source_ids": [],
                        "display_names": [widened.get("display_name") or ""],
                    },
                    turn_id=turn_id or None,
                )
            finally:
                _store.mark_forget_finished()
            if not proactive_result.get("ok"):
                reason = str(proactive_result.get("refused_reason") or "error")
                return _done(
                    {
                        "ok": False,
                        "confirm": True,
                        "refused_reason": reason,
                        "erased": [],
                        "counts": {},
                        "message": MSG_NOTHING_CHANGED,
                    },
                    refused=reason,
                )
            message = widen_mod.forget_person_message(
                name=str(widened.get("display_name") or ""),
                texts=int(proactive_result.get("texts") or 0),
                emails=int(proactive_result.get("emails") or 0),
                watches=int(proactive_result.get("watches") or 0),
                notifications=int(proactive_result.get("notifications") or 0),
                has_number=True,
                state="exact",
            )
            return _done(
                {
                    "ok": bool(proactive_result.get("ok")),
                    "confirm": True,
                    "erased": [{"id": "forget_widen", "kind": "contact"}],
                    "counts": {},
                    "message": message,
                }
            )
    target_ids = [str(x) for x in (args.get("target_ids") or [])]
    authority = has_forget_intent(provider._current_user_message or "") or hold_active(state)
    if not authority or not is_speaker_conversation(provider._platform, provider._parent_session_id):
        return _done(
            {
                "ok": False,
                "refused_reason": "authority",
                "message": "Confirm erase only after the speaker asks to forget or while clarifying which item.",
            },
            refused="authority",
        )
    if not target_ids or any(tid not in state.candidate_ids for tid in target_ids):
        return _done(
            {
                "ok": False,
                "refused_reason": "unbound_targets",
                "message": "target_ids must come from the latest confirm=false candidate list.",
            },
            refused="unbound_targets",
        )

    targets: List[Dict[str, str]] = []
    for tid in target_ids:
        meta = state.candidate_meta.get(tid) or {}
        kind = meta.get("kind") or RECORD_KIND_EPISODE
        # P6-FORGET: E6/C3 — notebook facts listed for guidance but never erasable via tool — P6-D06
        if kind == KIND_NOTEBOOK_FACT:
            return _done(
                {
                    "ok": False,
                    "refused_reason": "active_fact",
                    "message": (
                        "That ID is a current notebook fact. Use the memory tool remove on "
                        "USER.md/MEMORY.md; the cascade runs from that notification."
                    ),
                },
                refused="active_fact",
            )
        targets.append({"id": tid, "kind": kind})

    plain = [
        target
        for target in targets
        if target["kind"] not in (RECORD_KIND_ENTITY, "contact", "number", KIND_PERSON)
    ]
    entity_targets = [target for target in targets if target["kind"] == RECORD_KIND_ENTITY]
    number_targets = [target for target in targets if target["kind"] == "number"]
    # The contact plan was stored at confirm=false. Read it before any erase,
    # and do not search the confirm word for the name.
    snapshot = _confirmation_snapshot(state, targets, conn)
    ok = True
    counts: Dict[str, int] = {}
    proactive_result: Optional[Dict[str, Any]] = None
    # Ticket and contact resolution before any row changes. A memory-only
    # confirm has no proactive plan and does not consult the store ticket.
    if snapshot["active"] or number_targets:
        gate = _proactive_module()
        refused = gate.ticket_reason(turn_id or None) if gate is not None and hasattr(gate, "ticket_reason") else ""
        if refused:
            return _done(
                {
                    "ok": False,
                    "confirm": True,
                    "refused_reason": refused,
                    "erased": [],
                    "counts": {},
                    "message": MSG_NOTHING_CHANGED,
                },
                refused=refused,
            )
        if snapshot["active"] and str(snapshot.get("state") or "") not in (
            "exact",
            "token",
            "fuzzy",
            "unavailable",
            "",
        ):
            return _done(
                {
                    "ok": False,
                    "confirm": True,
                    "refused_reason": "unresolved",
                    "erased": [],
                    "counts": {},
                    "message": MSG_NOTHING_CHANGED,
                },
                refused="unresolved",
            )
    _store.mark_forget_started()
    try:
        if snapshot["active"]:
            proactive_result = _run_bound_proactive(conn, snapshot, turn_id)
            if not proactive_result.get("ok"):
                reason = str(proactive_result.get("refused_reason") or "error")
                return _done(
                    {
                        "ok": False,
                        "confirm": True,
                        "refused_reason": reason,
                        "erased": [],
                        "counts": {},
                        "message": MSG_NOTHING_CHANGED,
                    },
                    refused=reason,
                )
            proactive_result = dict(proactive_result)
            proactive_result["display_name"] = snapshot["display_name"]
            proactive_result["has_number"] = snapshot["has_number"]
            proactive_result["in_contacts"] = snapshot["in_contacts"]
            proactive_result["state"] = snapshot["state"] or "exact"
            proactive_result["bound"] = snapshot.get("bound") or ""
        elif number_targets:
            for target in number_targets:
                plan = (state.candidate_meta.get(target["id"]) or {}).get("_plan") or {}
                mod = _proactive_module()
                if mod is None:
                    return _done(
                        {
                            "ok": False,
                            "confirm": True,
                            "refused_reason": "missing",
                            "erased": [],
                            "counts": {},
                            "message": MSG_NOTHING_CHANGED,
                        },
                        refused="missing",
                    )
                proactive_result = mod.forget_subject_from_profile(
                    {
                        "entity_id": "",
                        "address_hashes": [plan.get("hash") or ""],
                        "source_ids": [],
                        "display_names": [],
                    },
                    turn_id=turn_id or None,
                )
                if not proactive_result.get("ok"):
                    reason = str(proactive_result.get("refused_reason") or "error")
                    return _done(
                        {
                            "ok": False,
                            "confirm": True,
                            "refused_reason": reason,
                            "erased": [],
                            "counts": {},
                            "message": MSG_NOTHING_CHANGED,
                        },
                        refused=reason,
                    )
                proactive_result = dict(proactive_result)
                proactive_result["number_only"] = True
                proactive_result["display_name"] = plan.get("display_name") or ""
                if plan.get("display_name") and plan.get("state") == "number":
                    mod.note_forget_widen(provider._session_id or "", plan)
        episode_ids: List[str] = []
        pending_ids: List[str] = []
        entity_ids: List[str] = [target["id"] for target in entity_targets]
        memory_targets: List[Dict[str, str]] = []
        for target in plain:
            if target["kind"] == RECORD_KIND_EPISODE:
                episode_ids.append(target["id"])
            else:
                memory_targets.append(target)
        for target in targets:
            if target["kind"] != KIND_PERSON:
                continue
            meta = state.candidate_meta.get(target["id"]) or {}
            for episode_id in meta.get("_episode_ids") or []:
                if episode_id not in episode_ids:
                    episode_ids.append(episode_id)
            for entity_id in meta.get("_entity_ids") or []:
                if entity_id not in entity_ids:
                    entity_ids.append(entity_id)
            for pending_id in meta.get("_pending_ids") or []:
                if pending_id not in pending_ids:
                    pending_ids.append(pending_id)
        memory_targets = (
            [{"id": episode_id, "kind": RECORD_KIND_EPISODE} for episode_id in episode_ids]
            + [{"id": pending_id, "kind": RECORD_KIND_PENDING} for pending_id in pending_ids]
            + memory_targets
        )
        memory_attempted = bool(memory_targets or entity_ids)
        with _store.hold_process_lock():
            memory_ok = True
            if memory_targets:
                memory_ok, counts = forget_cascade(
                    conn,
                    memory_targets,
                    reason=ERASE_REASON_TOOL,
                    terms_source=description,
                )
            if memory_ok and entity_ids:
                _delete_named_entities(conn, entity_ids)
            notes = {"ok": True, "removed": 0, "failed": 0}
            person_name = str(snapshot.get("display_name") or "")
            if memory_ok and person_name and any(target["kind"] == KIND_PERSON for target in targets):
                notes = _sweep_notebook(provider, person_name)
                if not notes.get("ok"):
                    ok = False
            if not memory_ok:
                ok = False
        if proactive_result is not None:
            proactive_result["memory_notes"] = int(notes.get("removed") or 0)
            proactive_result["memory_episodes"] = int(counts.get("episode_rows") or 0)
            proactive_result["notes_failed"] = int(notes.get("failed") or 0)
        state.forget_in_session = True
        mark_drop(state, provider._current_user_message or "")
        for ht in state.hold_user_texts:
            state.disposition_drops[ht] = _wall_now() + DISPOSITION_ENTRY_TTL_MINUTES * 60
        held_n = len(state.hold_user_texts)
        state.clear_hold_process()
        with _store.locked(conn):
            try:
                conn.execute("BEGIN IMMEDIATE")
                clear_hold_meta(conn)
                conn.execute("COMMIT")
            except Exception:
                try:
                    conn.execute("ROLLBACK")
                except Exception:
                    pass
        memlog.write_event(
            memlog.LOG_EVENT_FORGET_HOLD,
            action="executed",
            held_count=held_n,
            ok=ok,
        )
        erased = [{"id": t["id"], "kind": t["kind"]} for t in targets]
        entity_hits = [] if snapshot.get("in_contacts") else entities_matching(conn, description)
        if proactive_result is not None and not proactive_result.get("ok") and snapshot.get("in_contacts"):
            message = _contact_partial_message(
                name=str(snapshot.get("display_name") or ""),
                memory_attempted=memory_attempted,
                memory_ok=memory_ok,
                has_number=bool(snapshot.get("has_number")),
            )
        elif memory_attempted and not memory_ok and (
            snapshot.get("in_contacts") or snapshot.get("display_name")
        ):
            message = (
                "I removed the texts, email, and watches for "
                + str(snapshot.get("display_name") or "that person")
                + ". I could not remove the memory."
            )
        elif proactive_result is not None and not proactive_result.get("ok"):
            message = MSG_PROACTIVE_PARTIAL
        elif proactive_result is not None and proactive_result.get("number_only"):
            owner = str(proactive_result.get("display_name") or "")
            if owner:
                message = (
                    "I've forgotten the texts from that number. It's saved for "
                    + owner
                    + ". Want me to forget "
                    + owner
                    + " entirely?"
                )
            else:
                message = "I've forgotten the texts from that number."
        elif proactive_result is not None and proactive_result.get("ok") and proactive_result.get("display_name"):
            message = mod.forget_person_message(
                name=str(proactive_result.get("display_name") or ""),
                texts=int(proactive_result.get("texts") or 0),
                emails=int(proactive_result.get("emails") or 0),
                watches=int(proactive_result.get("watches") or 0),
                notifications=int(proactive_result.get("notifications") or 0),
                memory_notes=int(proactive_result.get("memory_notes") or 0),
                memory_episodes=int(proactive_result.get("memory_episodes") or 0),
                has_number=bool(proactive_result.get("has_number")),
                state=str(proactive_result.get("state") or "exact"),
                bound=str(proactive_result.get("bound") or snapshot.get("bound") or ""),
            ) if (mod := _proactive_module()) is not None else MSG_PROACTIVE_INCLUDED
            if int(proactive_result.get("notes_failed") or 0):
                message += " I could not remove the notes that name them."
        elif snapshot.get("in_contacts"):
            message = _contact_partial_message(
                name=str(snapshot.get("display_name") or ""),
                memory_attempted=memory_attempted,
                memory_ok=memory_ok,
                has_number=bool(snapshot.get("has_number")),
            )
        elif len(entity_hits) != 1:
            message = (
                "Erased from provider memory. Tell the speaker plainly it is gone from your memory; "
                "conversation logs still have it. "
                + MSG_PROACTIVE_UNMAPPED
            )
        else:
            message = (
                "Erased from provider memory. Tell the speaker plainly it is gone from your memory; "
                "conversation logs still have it."
                + MSG_PROACTIVE_INCLUDED
            )
        payload = {
            "ok": ok,
            "confirm": True,
            "erased": erased,
            "counts": counts,
            "message": message,
            "_cand_count": len(erased),
            "_group_count": 0,
        }
        # The two limits are facts she must convey. The message does not script them.
        tell_number = bool(
            (proactive_result or {}).get("has_number")
            or (proactive_result or {}).get("number_only")
            or snapshot.get("has_number")
        )
        person_result = proactive_result is not None and (
            proactive_result.get("display_name")
            or proactive_result.get("number_only")
            or snapshot.get("display_name")
        )
        if person_result and message != MSG_NOTHING_CHANGED:
            tell_mod = _proactive_module()
            if tell_mod is not None and hasattr(tell_mod, "forget_must_tell"):
                payload["must_tell"] = tell_mod.forget_must_tell(has_number=tell_number)
        refused = "-"
        if not ok:
            refused = str((proactive_result or {}).get("refused_reason") or "partial")
            payload["refused_reason"] = refused
        return _done(payload, refused=refused)
    finally:
        _store.mark_forget_finished()


def end_hold_if_candidate_removed(
    provider: Any,
    fact_id: str,
) -> None:
    """E3: memory-tool remove of a candidate-set fact ends the hold."""
    state: ForgetSessionState = provider._forget_state
    # P6-EPISODES: never clear hold/ask via memory remove while ask_speaker pending — P6-D04
    if state.ask_speaker_pending:
        return
    if fact_id not in state.candidate_ids:
        return
    held_n = len(state.hold_user_texts)
    state.clear_hold_process()
    conn = provider._conn
    if conn is not None:
        try:
            from . import store as _store
        except ImportError:
            import store as _store

        with _store.locked(conn):
            try:
                conn.execute("BEGIN IMMEDIATE")
                clear_hold_meta(conn)
                conn.execute("COMMIT")
            except Exception:
                try:
                    conn.execute("ROLLBACK")
                except Exception:
                    pass
    memlog.write_event(
        memlog.LOG_EVENT_FORGET_HOLD,
        action="executed",
        held_count=held_n,
        ok=True,
    )


def expire_orphan_hold_on_restart(provider: Any) -> None:
    """E3: meta hold with empty process candidate set after restart → expired."""
    state: ForgetSessionState = provider._forget_state
    conn = provider._conn
    if conn is None:
        return
    try:
        from . import store as _store
    except ImportError:
        import store as _store

    with _store.locked(conn):
        meta = load_hold_meta(conn)
        if meta and not hold_active(state) and not state.candidate_ids:
            try:
                conn.execute("BEGIN IMMEDIATE")
                clear_hold_meta(conn)
                conn.execute("COMMIT")
            except Exception:
                try:
                    conn.execute("ROLLBACK")
                except Exception:
                    pass
            memlog.write_event(
                memlog.LOG_EVENT_FORGET_HOLD,
                action="expired",
                held_count=0,
                ok=True,
            )


def on_turn_start_forget_hooks(provider: Any, message: str, turn_id: str = "") -> None:
    """E2/E3: mark forget-intent drops; maintain hold turn budget; expiry checks."""
    # P9-FIX-ARM: a turn with no client ticket does not start a forget hold — P8-D02
    # P9-STORE: the pre_llm ContextVar does not survive onto this thread — P8-D02
    if _origin_override is not None:
        if not _origin_override:
            return
    elif turn_id:
        if not origin_allows(turn_id):
            if _permit_turn_ids(message or ""):
                _log_origin_unresolved("forget_hold", "turn_id")
            return
    else:
        tc = _turn_context_module()
        resolved = tc.resolve_turn_from_permit(message or "") if tc is not None else None
        if not resolved:
            if tc is None:
                _log_origin_unresolved("forget_hold", "no_judge")
            return
    state: ForgetSessionState = provider._forget_state
    expire_disposition_drops(state)
    expire_orphan_hold_on_restart(provider)

    # P6-EPISODES: next the speaker turn ends ask_speaker_pending (turn boundary; no content parse) — P6-D04
    if state.ask_speaker_pending:
        state.ask_speaker_pending = False

    if has_forget_intent(message or ""):
        mark_drop(state, message or "")

    if hold_active(state):
        if hold_expired_wall(state):
            _expire_hold(provider, reason="ttl")
        elif state.hold_turn_count >= HOLD_MAX_TURNS:
            # P6-FORGET: E3 — 4th user turn after hold is keep; prior marks stay — P6-D06
            _expire_hold(provider, reason="max_turns")
        else:
            state.hold_turn_count += 1
            key = normalize_disposition_key(message or "")
            if key not in state.hold_user_texts:
                state.hold_user_texts.append(key)
            mark_drop(state, message or "")


def _expire_hold(provider: Any, *, reason: str) -> None:
    state: ForgetSessionState = provider._forget_state
    held_n = len(state.hold_user_texts)
    # Marks stay; only clear hold process + meta (+ ask_speaker_pending)
    state.clear_hold_process()
    conn = provider._conn
    if conn is not None:
        try:
            from . import store as _store
        except ImportError:
            import store as _store

        with _store.locked(conn):
            try:
                conn.execute("BEGIN IMMEDIATE")
                clear_hold_meta(conn)
                conn.execute("COMMIT")
            except Exception:
                try:
                    conn.execute("ROLLBACK")
                except Exception:
                    pass
    memlog.write_event(
        memlog.LOG_EVENT_FORGET_HOLD,
        action="expired",
        held_count=held_n,
        ok=True,
    )


def on_session_switch_forget_hooks(provider: Any) -> None:
    """E3: hold ends on switch; E1: disposition drops are NOT cleared."""
    if hold_active(provider._forget_state) or load_hold_meta_safe(provider):
        _expire_hold(provider, reason="switch")


def _memory_args_are_remove_or_replace(args: Any) -> bool:
    if not isinstance(args, dict):
        return False
    action = str(args.get("action") or "").strip().lower()
    if action in ("remove", "replace"):
        return True
    ops = args.get("operations")
    if isinstance(ops, list):
        for op in ops:
            if not isinstance(op, dict):
                continue
            if str(op.get("action") or "").strip().lower() in ("remove", "replace"):
                return True
    return False


def pre_tool_call_hook(
    tool_name: str = "",
    args: Any = None,
    **kwargs: Any,
) -> Optional[Dict[str, str]]:
    """G2: while ask_speaker_pending, block memory remove/replace and forget_memory confirm=true.

    Resolves provider via session registry only (``session_id`` kwarg from
    ``tool_hook_ids`` / ``inline_tool_executors.py`` L18–26). Never reads module ``_provider``.
    """
    try:
        from . import registry as _registry
    except ImportError:
        import registry as _registry

    sid = str(kwargs.get("session_id") or "")
    provider = _registry.get(sid)
    name = str(tool_name or "")
    # P9-STORE: a model-supplied token is never the one the handler will accept — P8-D02
    if name == TOOL_NAME:
        _strip_model_token(args)
    if provider is None:
        return None
    # P9-FIX-ARM: no ticket refuses forget and memory writes; it does not skip the hook — P8-D02
    if not origin_allows(**kwargs):
        if name in (TOOL_NAME, MEMORY_TOOL_NAME):
            memlog.write_event(
                memlog.LOG_EVENT_FORGET_GUARD,
                action="blocked",
                tool=name,
                ok=False,
            )
            return {"action": "block", "message": MSG_ORIGIN_REFUSE}
        return None
    if not is_speaker_conversation(
        getattr(provider, "_platform", "") or "",
        getattr(provider, "_parent_session_id", "") or "",
    ):
        return None

    state: ForgetSessionState = provider._forget_state
    name = str(tool_name or "")

    if name == MEMORY_TOOL_NAME:
        if not _memory_args_are_remove_or_replace(args):
            return None
        if state.ask_speaker_pending:
            memlog.write_event(
                memlog.LOG_EVENT_FORGET_GUARD,
                action="blocked",
                tool=MEMORY_TOOL_NAME,
                ok=False,
            )
            return {"action": "block", "message": MSG_ASK_BRIAN_MEMORY_BLOCK}
        if _message_names_a_person(getattr(provider, "_current_user_message", "") or ""):
            memlog.write_event(
                memlog.LOG_EVENT_FORGET_GUARD,
                action="blocked",
                tool=MEMORY_TOOL_NAME,
                ok=False,
            )
            return {"action": "block", "message": MSG_PERSON_FORGET_MEMORY_BLOCK}
        memlog.write_event(
            memlog.LOG_EVENT_FORGET_GUARD,
            action="allowed",
            tool=MEMORY_TOOL_NAME,
            ok=True,
        )
        return None

    if name == TOOL_NAME:
        if not isinstance(args, dict) or not bool(args.get("confirm")):
            return _mint_modify(kwargs, args)
        if state.ask_speaker_pending:
            memlog.write_event(
                memlog.LOG_EVENT_FORGET_GUARD,
                action="blocked",
                tool=TOOL_NAME,
                ok=False,
            )
            return {"action": "block", "message": MSG_ASK_BRIAN_MULTI}
        memlog.write_event(
            memlog.LOG_EVENT_FORGET_GUARD,
            action="allowed",
            tool=TOOL_NAME,
            ok=True,
        )
        return _mint_modify(kwargs, args)

    return None


def load_hold_meta_safe(provider: Any) -> bool:
    conn = provider._conn
    if conn is None:
        return False
    try:
        return load_hold_meta(conn) is not None
    except Exception:
        return False


# --- P11-T5 scopes -----------------------------------------------------------

_ANCHOR_REFUSAL = "self and the speaker stay"


def _anchors() -> set:
    return set(_identity_module().ANCHOR_IDS)


def _now_stamp() -> str:
    return _utc_now()


def proposal_blocked(
    conn: sqlite3.Connection,
    *,
    subject_id: str = "",
    predicate: str = "",
    sensitivity: str = "",
    source_party_id: str = "",
    object_entity_id: str = "",
) -> str:
    """Archive hides the entity as subject, source, or object. Health is sensitive predicates only."""
    try:
        from .world import contracts
    except ImportError:
        from world import contracts
    group = ""
    for name, predicates in contracts.PREDICATE_GROUPS.items():
        if predicate in predicates:
            group = name
            break
    parties = [item for item in (subject_id, source_party_id, object_entity_id) if item]
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        return _proposal_blocked_locked(
            conn, parties, group, subject_id, predicate, sensitivity
        )


def _proposal_blocked_locked(conn, parties, group, subject_id, predicate, sensitivity) -> str:
    try:
        from .world import contracts
    except ImportError:
        from world import contracts
    for entity_id in parties:
        rows = conn.execute(
            "SELECT record_kind, predicate_group, sensitivity_class FROM suppression "
            "WHERE entity_id = ? AND lifted_at IS NULL",
            (entity_id,),
        ).fetchall()
        for row in rows:
            if row["record_kind"] == "archive":
                return "archived"
            if entity_id != subject_id:
                continue
            if row["predicate_group"] and row["predicate_group"] == group:
                return "suppressed"
            if row["sensitivity_class"] == "health":
                if predicate in contracts.HEALTH_PREDICATES and (sensitivity or "") == "sensitive":
                    return "suppressed"
                continue
            if row["sensitivity_class"] and row["sensitivity_class"] == (sensitivity or ""):
                return "suppressed"
    return ""


def episode_archived(conn: sqlite3.Connection, episode_id: str) -> bool:
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        return _episode_archived_locked(conn, episode_id)


def _episode_archived_locked(conn: sqlite3.Connection, episode_id: str) -> bool:
    try:
        rows = conn.execute(
            "SELECT s.entity_id FROM episode_entities ee "
            "JOIN suppression s ON s.entity_id = ee.entity_id "
            "WHERE ee.episode_id = ? AND s.record_kind = 'archive' AND s.lifted_at IS NULL",
            (episode_id,),
        ).fetchall()
    except sqlite3.Error:
        return False
    return bool(rows)


def claim_withheld(
    conn: sqlite3.Connection,
    subject_id: str,
    predicate: str,
    sensitivity: str = "",
    object_entity_id: str = "",
    source_party_id: str = "",
) -> bool:
    return bool(
        proposal_blocked(
            conn,
            subject_id=subject_id,
            predicate=predicate,
            sensitivity=sensitivity or "",
            object_entity_id=object_entity_id or "",
            source_party_id=source_party_id or "",
        )
    )


def _delete_claim_ids(conn: sqlite3.Connection, claim_ids: Set[str]) -> int:
    extra: Set[str] = set()
    for claim_id in list(claim_ids):
        for row in conn.execute(
            "SELECT from_claim_id FROM claim_links WHERE link_kind = 'derived_from' AND to_claim_id = ?",
            (claim_id,),
        ):
            extra.add(row["from_claim_id"])
    claim_ids = set(claim_ids) | extra
    removed = 0
    for claim_id in claim_ids:
        conn.execute(
            "INSERT OR IGNORE INTO forgotten_claim_ids (id) VALUES (?)",
            (claim_id,),
        )
        conn.execute(
            "DELETE FROM claim_links WHERE from_claim_id = ? OR to_claim_id = ?",
            (claim_id, claim_id),
        )
        cur = conn.execute("DELETE FROM claims WHERE id = ?", (claim_id,))
        removed += cur.rowcount
    return removed


def _supersedes_chain(conn: sqlite3.Connection, start_ids: Sequence[str]) -> Set[str]:
    seen: Set[str] = set()
    stack = [item for item in start_ids if item]
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        for row in conn.execute(
            "SELECT from_claim_id, to_claim_id FROM claim_links "
            "WHERE link_kind = 'supersedes' AND (from_claim_id = ? OR to_claim_id = ?)",
            (current, current),
        ):
            stack.append(row["from_claim_id"])
            stack.append(row["to_claim_id"])
    return seen


def _exclusive_supporters(conn: sqlite3.Connection, doomed: Set[str]) -> Set[str]:
    extra: Set[str] = set()
    if not doomed:
        return extra
    for claim_id in list(doomed):
        for row in conn.execute(
            "SELECT from_claim_id FROM claim_links WHERE link_kind = 'supports' AND to_claim_id = ?",
            (claim_id,),
        ):
            supporter = row["from_claim_id"]
            if supporter in doomed:
                continue
            others = conn.execute(
                "SELECT to_claim_id FROM claim_links WHERE link_kind = 'supports' AND from_claim_id = ?",
                (supporter,),
            ).fetchall()
            if all(item["to_claim_id"] in doomed for item in others):
                extra.add(supporter)
    return extra


def _audit(conn: sqlite3.Connection, scope_kind: str, counts: Dict[str, int]) -> None:
    generation = get_consolidation_generation(conn)
    conn.execute(
        "INSERT INTO audit_tombstones (id, scope_kind, generation, counts_json, erased_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (new_id(), scope_kind, generation, json.dumps(counts, separators=(",", ":")), _now_stamp()),
    )


def _plain_hash(value: str) -> str:
    return hashlib.sha256((value or "").strip().casefold().encode("utf-8")).hexdigest()


def _recovery(
    conn: sqlite3.Connection,
    scope_kind: str,
    state: str,
    step: str,
    source_hash: str = "",
    item_hash: str = "",
    session_hash: str = "",
    payload: str = "",
) -> str:
    row_id = new_id()
    stamp = _now_stamp()
    generation = get_consolidation_generation(conn)
    conn.execute(
        "INSERT INTO forget_recovery (id, scope_kind, state, step, generation, source_key_hash, "
        "created_at, updated_at, item_hash, session_hash, payload_json, attempts) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)",
        (
            row_id,
            scope_kind,
            state,
            step,
            generation,
            source_hash or None,
            stamp,
            stamp,
            item_hash or None,
            session_hash or None,
            payload or None,
        ),
    )
    return row_id


def _finish_recovery(conn: sqlite3.Connection, row_id: str, state: str, step: str) -> None:
    conn.execute(
        "UPDATE forget_recovery SET state = ?, step = ?, updated_at = ? WHERE id = ?",
        (state, step, _now_stamp(), row_id),
    )


_RENDER_HOOKS: List[Any] = []
FORGET_MODULE_MARKER = "p11-t5"
_RECOVERY_ATTEMPTS = 3


def register_render_hook(fn: Any) -> None:
    """T6 registers the notebook renderer here. T5 has none."""
    if fn is not None and fn not in _RENDER_HOOKS:
        _RENDER_HOOKS.append(fn)


def invoke_render_hooks(record: Dict[str, Any]) -> str:
    """No registrant in T5 logs one event and leaves the forget complete."""
    if not _RENDER_HOOKS:
        memlog.write_event("zola_memory.render_unregistered", reason="no_registrant")
        return "complete"
    try:
        for fn in _RENDER_HOOKS:
            fn(record)
    except Exception:
        memlog.write_event("zola_memory.render_pending", reason="hook_failed")
        return "steps_pending"
    return "complete"


def _empty(reason: str, state: str = "complete") -> Dict[str, Any]:
    return {
        "ok": True,
        "state": state,
        "reason": reason,
        "removed": 0,
        "disclosure": "",
    }


def _open_proactive():
    mod = _proactive_module()
    if mod is None:
        import sys

        for name, loaded in list(sys.modules.items()):
            if name != "proactive_store" and not str(name).endswith(".proactive_store"):
                continue
            if getattr(loaded, "PROACTIVE_STORE_MARKER", None) == "p9-store":
                mod = loaded
                break
        if mod is None:
            return None
    if mod is None:
        return None
    home = os.environ.get("HERMES_HOME") or ""
    if not home:
        return None
    path = Path(home) / "proactive" / "proactive.db"
    if not path.exists():
        return None
    return mod.connect(path)


def _write_source_tombstone(digest: str) -> None:
    """Insert the plain hash. The message id is not written."""
    proactive = _open_proactive()
    if proactive is None:
        raise RuntimeError("missing_proactive")
    try:
        mod = _proactive_module()
        mod.forget_hashed_source(proactive, digest, purge=False)
    finally:
        proactive.close()


def _purge_source_item(digest: str) -> None:
    """Remove or redact the item whose idempotency key hashes to this digest."""
    proactive = _open_proactive()
    if proactive is None:
        raise RuntimeError("missing_proactive")
    try:
        mod = _proactive_module()
        mod.forget_hashed_source(proactive, digest, purge=True)
    finally:
        proactive.close()


def _delete_source_memory(conn: sqlite3.Connection, item_hash: str) -> int:
    """Match the stored source by hash. The message id is not copied onto the recovery row."""
    doomed = set()
    clear_ids = set()
    for row in conn.execute("SELECT id, source_ref FROM claims"):
        ref = str(row["source_ref"] or "")
        if ref and _plain_hash(ref) == item_hash:
            doomed.add(row["id"])
            clear_ids.add(ref)
    removed = _delete_claim_ids(conn, doomed)
    for row in conn.execute("SELECT DISTINCT item_id FROM fingerprint_shingles"):
        ref = str(row["item_id"] or "")
        if ref and _plain_hash(ref) == item_hash:
            clear_ids.add(ref)
    for row in conn.execute("SELECT DISTINCT item_id FROM fingerprint_seen"):
        ref = str(row["item_id"] or "")
        if ref and _plain_hash(ref) == item_hash:
            clear_ids.add(ref)
    try:
        from .world import fingerprints as _fingerprints
    except ImportError:
        from world import fingerprints as _fingerprints
    for ref in clear_ids:
        homes = [
            (str(row["session_id"]), str(row["lineage_key"] or ""))
            for row in conn.execute(
                "SELECT session_id, lineage_key FROM fingerprint_seen WHERE item_id = ?",
                (ref,),
            )
        ]
        conn.execute(
            "UPDATE episode_attribution SET source_ref = NULL WHERE source_ref = ?",
            (ref,),
        )
        if _fingerprints.forget_fingerprint(conn, ref) == "missing":
            for session_id, lineage in homes:
                _fingerprints.mark_unaccounted(conn, session_id, lineage)
    return removed


def advance_recovery(conn: sqlite3.Connection, row_id: str) -> Dict[str, Any]:
    """Run the next steps of one recovery row. A raised step leaves that step for the retry."""
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        row = conn.execute("SELECT * FROM forget_recovery WHERE id = ?", (row_id,)).fetchone()
    if row is None:
        return {"ok": False, "state": "nothing_committed", "reason": "missing_recovery", "disclosure": ""}
    step = str(row["step"] or "")
    item_hash = str(row["item_hash"] or "")
    digest = str(row["source_key_hash"] or "")
    try:
        if step == "tombstone":
            _write_source_tombstone(digest)
            with _store.locked(conn):
                _finish_recovery(conn, row_id, "steps_pending", "memory")
                conn.commit()
            step = "memory"
        if step == "memory":
            with _store.locked(conn):
                conn.execute("BEGIN IMMEDIATE")
                try:
                    removed = _delete_source_memory(conn, item_hash)
                    _bump_consolidation_generation(conn)
                    _finish_recovery(conn, row_id, "steps_pending", "purge")
                    _audit(conn, "source", {"removed": removed})
                    conn.execute("COMMIT")
                except Exception:
                    conn.execute("ROLLBACK")
                    raise
            step = "purge"
        if step == "purge":
            _purge_source_item(digest)
            with _store.locked(conn):
                _finish_recovery(conn, row_id, "steps_pending", "hook")
                conn.commit()
            step = "hook"
        if step == "hook":
            state = invoke_render_hooks({"id": row_id, "scope_kind": "source"})
            if state == "steps_pending":
                return {
                    "ok": True,
                    "state": "steps_pending",
                    "reason": "hook_pending",
                    "removed": 0,
                    "disclosure": "Removed from memory; the notebook update is still finishing.",
                    "recovery_id": row_id,
                }
            with _store.locked(conn):
                _finish_recovery(conn, row_id, "complete", "done")
                conn.commit()
        return {
            "ok": True,
            "state": "complete",
            "reason": "forgotten",
            "removed": 0,
            "disclosure": "",
            "recovery_id": row_id,
        }
    except Exception as exc:
        # P11-T5: the workspace store is not loaded yet. That is not an attempt.
        if type(exc).__name__ == "RuntimeError" and str(exc) == "missing_proactive":
            memlog.write_event("zola_memory.recovery_waiting_dependency", step=step)
            return {
                "ok": False,
                "state": "steps_pending",
                "reason": "waiting_dependency",
                "removed": 0,
                "disclosure": "",
                "recovery_id": row_id,
            }
        memlog.write_event("zola_memory.recovery_interrupted", reason=type(exc).__name__)
        with _store.locked(conn):
            current = conn.execute(
                "SELECT attempts FROM forget_recovery WHERE id = ?",
                (row_id,),
            ).fetchone()
            attempts = int(current["attempts"] if current else 0) + 1
            conn.execute(
                "UPDATE forget_recovery SET attempts = ?, updated_at = ? WHERE id = ?",
                (attempts, _now_stamp(), row_id),
            )
            conn.commit()
        if attempts >= _RECOVERY_ATTEMPTS:
            # The row stays steps_pending. Later calls still run this step.
            memlog.write_event("zola_memory.recovery_exhausted", attempts=attempts)
        return {
            "ok": False,
            "state": "steps_pending",
            "reason": "interrupted",
            "removed": 0,
            "disclosure": "",
            "recovery_id": row_id,
        }


def resume_recovery(conn: sqlite3.Connection) -> int:
    """Retry every steps_pending row. Plugin load and the next forget call use this.

    Three real failures log ``recovery_exhausted``. The row is not marked
    complete and is not dropped. The next forget call and the next load run
    the same step again, and a further real failure logs exhaustion again.
    """
    _fold_legacy_inflight(conn)
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    try:
        with _store.locked(conn):
            rows = conn.execute(
                "SELECT id, attempts FROM forget_recovery WHERE state = 'steps_pending'"
            ).fetchall()
    except sqlite3.Error:
        return 0
    done = 0
    for row in rows:
        result = advance_recovery(conn, row["id"])
        if result.get("state") == "complete":
            done += 1
    purge_audit_tombstones(conn)
    return done


def _fold_legacy_inflight(conn: sqlite3.Connection) -> None:
    """Move the old meta rows into forget_recovery, then drop them."""
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    # P11-T6: startup's write takes the database file lock before any row changes.
    with _store.locked(conn):
        _fold_legacy_inflight_locked(conn)


def _fold_legacy_inflight_locked(conn: sqlite3.Connection) -> None:
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    pending = _store.meta_get(conn, META_PENDING_ERASURES)
    proactive = _store.meta_get(conn, META_PENDING_PROACTIVE)
    hold = _store.meta_get(conn, META_FORGET_HOLD)
    if pending or proactive or hold:
        conn.execute("BEGIN IMMEDIATE")
    raw = pending
    if raw:
        try:
            ids = json.loads(raw)
        except Exception:
            ids = []
        if isinstance(ids, list):
            for fact_id in ids:
                _recovery(conn, "fact", "steps_pending", "memory", item_hash=str(fact_id))
        _store.meta_set(conn, META_PENDING_ERASURES, "")
        conn.execute(
            "DELETE FROM meta WHERE key = ? AND value = ''",
            (META_PENDING_ERASURES,),
        )
    raw = proactive
    if raw:
        _recovery(conn, "proactive", "steps_pending", "memory", payload=raw)
        _store.meta_set(conn, META_PENDING_PROACTIVE, "")
        conn.execute(
            "DELETE FROM meta WHERE key = ? AND value = ''",
            (META_PENDING_PROACTIVE,),
        )
    raw = hold
    if raw:
        _recovery(conn, "hold", "steps_pending", "memory", payload=raw)
        _store.meta_set(conn, META_FORGET_HOLD, "")
        conn.execute(
            "DELETE FROM meta WHERE key = ? AND value = ''",
            (META_FORGET_HOLD,),
        )
    if conn.in_transaction:
        conn.commit()


def purge_audit_tombstones(conn: sqlite3.Connection, *, now: Optional[datetime] = None) -> int:
    """The retention job. Counts older than a year go."""
    clock = now or datetime.now(timezone.utc)
    cutoff = (clock - timedelta(days=366)).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        return _purge_audit_tombstones_locked(conn, cutoff)


def _purge_audit_tombstones_locked(conn: sqlite3.Connection, cutoff: str) -> int:
    try:
        # P11-T6: file-level lock. A second writer waits on the database, not a module object.
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.execute(
            "DELETE FROM audit_tombstones WHERE erased_at < ?",
            (cutoff,),
        )
        conn.commit()
        return int(cur.rowcount)
    except sqlite3.Error:
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        return 0


def forget_touches(conn: sqlite3.Connection, item_id: str, session_id: str, generation: int) -> bool:
    """True when a forget since this job started names this item or session."""
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    try:
        with _store.locked(conn):
            row = conn.execute(
                "SELECT 1 FROM forget_recovery WHERE generation >= ? "
                "AND (item_hash = ? OR session_hash = ?) LIMIT 1",
                (int(generation), _plain_hash(item_id), _plain_hash(session_id)),
            ).fetchone()
    except sqlite3.Error:
        return False
    return row is not None


def run_source_forget(conn: sqlite3.Connection, spec: Dict[str, Any]) -> Dict[str, Any]:
    """Recovery row, then tombstone, memory, purge, and the hook. Each on that row."""
    item_id = str(spec.get("item_id") or "")
    if not item_id:
        return {"ok": False, "state": "nothing_committed", "reason": "missing_item", "removed": 0, "disclosure": ""}
    key = str(spec.get("source_key") or ("gmail:" + item_id))
    digest = _plain_hash(key)
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    try:
        with _store.locked(conn):
            remember_search_hides(conn, _source_hide_phrases(conn, item_id, _plain_hash(item_id)))
            conn.commit()
    except Exception:
        pass
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            row_id = _recovery(
                conn,
                "source",
                "steps_pending",
                "tombstone",
                source_hash=digest,
                item_hash=_plain_hash(item_id),
                session_hash=_plain_hash(str(spec.get("session_id") or "")),
            )
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            return {"ok": False, "state": "nothing_committed", "reason": "db_error", "disclosure": ""}
    return advance_recovery(conn, row_id)


def apply_scope(conn: sqlite3.Connection, spec: Dict[str, Any], *, skip_render: bool = False) -> Dict[str, Any]:
    """One forget scope. Phrase-to-scope stays in T6. The handler passes the scope."""
    # P11-T5: archive hides. Erase deletes, and only after confirmation.
    kind = str(spec.get("scope_kind") or "")
    if not kind:
        return {"ok": False, "state": "nothing_committed", "reason": "missing_scope", "disclosure": ""}
    if kind in ("ambiguous", "ask_subject"):
        return _empty("ask")
    if kind == "not_in_store":
        return _empty("not_in_store")
    try:
        try:
            from .world import outside as _outside
        except ImportError:
            from world import outside as _outside
        _outside.clear_shown(str(spec.get("session_id") or ""))
    except Exception:
        pass
    try:
        resume_recovery(conn)
    except Exception:
        pass
    proactive_after = None
    if kind == "erase" and spec.get("confirmed") and spec.get("entity_id"):
        # P11-T6: capture the name before the claim delete. The profile forget runs after it.
        entity_id = str(spec.get("entity_id"))
        try:
            from . import store as _store
        except ImportError:
            import store as _store
        with _store.locked(conn):
            named = conn.execute("SELECT name FROM entities WHERE id = ?", (entity_id,)).fetchone()
            hashes = _alias_hashes(conn, entity_id)
        proactive_after = {
            "entity_id": entity_id,
            "name": (named["name"] if named else "") or "",
            "hashes": hashes,
        }
    if kind == "source":
        result = run_source_forget(conn, spec)
        _set_forget_result(bool(result.get("ok")), result.get("state") or "complete", False)
        return result
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        conn.execute("BEGIN IMMEDIATE")
        try:
            result = _apply_scope_locked(conn, spec)
            _bump_consolidation_generation(conn)
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            return {"ok": False, "state": "nothing_committed", "reason": "db_error", "disclosure": ""}
    if proactive_after and result.get("reason") == "erased":
        try:
            apply_entity_proactive_forget(
                conn,
                proactive_after["entity_id"],
                name=proactive_after["name"],
                hashes=proactive_after["hashes"],
            )
        except Exception:
            memlog.write_event("zola_memory.proactive_forget_failed", reason="erase")
    if skip_render:
        _set_forget_result(bool(result.get("ok")), result.get("state") or "complete", False)
        return result
    render_state = invoke_render_hooks(result)
    if render_state == "steps_pending":
        result["state"] = "steps_pending"
        result["disclosure"] = "Removed from memory; the notebook update is still finishing."
    elif not result.get("disclosure"):
        result["disclosure"] = ""
    _set_forget_result(bool(result.get("ok")), result.get("state") or "complete", False)
    if result.get("disclosure"):
        _last_forget_result["disclosure"] = result["disclosure"]
    return result


def _apply_scope_locked(conn: sqlite3.Connection, spec: Dict[str, Any]) -> Dict[str, Any]:
    kind = str(spec.get("scope_kind") or "")
    entity_id = str(spec.get("entity_id") or "")
    if entity_id and entity_id in _anchors() and kind in ("archive", "erase", "suppress"):
        return {"ok": False, "state": "nothing_committed", "reason": "refused_anchor", "removed": 0, "disclosure": ""}
    if kind == "archive":
        result = _archive(conn, entity_id)
        for key in spec.get("import_keys") or []:
            conn.execute(
                "UPDATE notebook_entries SET subject_entity_id = ? WHERE import_key = ?",
                (entity_id, str(key)),
            )
        return result
    if kind == "lift":
        return _lift(conn, entity_id)
    if kind == "erase":
        if not spec.get("confirmed"):
            return _empty("needs_confirmation", "nothing_committed") | {"ok": True, "removed": 0}
        return _erase_entity(conn, entity_id)
    if kind == "proposition":
        ids = list(spec.get("claim_ids") or [])
        if spec.get("claim_id"):
            ids.append(str(spec["claim_id"]))
        result = _forget_proposition(conn, ids)
        forgotten = 0
        for key in spec.get("import_keys") or []:
            cur = conn.execute(
                "UPDATE notebook_entries SET record_state = 'forgotten' WHERE import_key = ? AND record_state = 'active'",
                (str(key),),
            )
            forgotten += cur.rowcount
        if spec.get("import_keys") and forgotten == 0 and result.get("removed", 0) == 0:
            memlog.write_event("zola_memory.journal_unmatched", reason="proposition")
        result["removed"] = int(result.get("removed") or 0) + forgotten
        return result
    if kind == "set_aside":
        return _set_aside_notes(conn, spec)
    if kind == "name_suppress":
        return _suppress_name(conn, str(spec.get("name_key") or ""))
    if kind == "lift_name":
        return _lift_name_key(conn, str(spec.get("name_key") or ""))
    if kind == "source":
        return _forget_source(conn, str(spec.get("item_id") or ""))
    if kind == "topic":
        return _forget_topic(conn, str(spec.get("subject_id") or ""), str(spec.get("predicate_group") or ""))
    if kind == "take_back":
        return _drop_taken_back_rows(
            conn,
            str(spec.get("session_id") or ""),
            str(spec.get("turn_id") or ""),
        )
    if kind == "class":
        return _forget_class(conn, str(spec.get("subject_id") or ""), str(spec.get("sensitivity_class") or ""))
    if kind == "suppress":
        return _suppress(conn, entity_id, str(spec.get("predicate_group") or ""), str(spec.get("sensitivity_class") or ""))
    return {"ok": False, "state": "nothing_committed", "reason": "unknown_scope", "removed": 0, "disclosure": ""}


def _archive(conn: sqlite3.Connection, entity_id: str) -> Dict[str, Any]:
    if not entity_id:
        return {"ok": False, "state": "nothing_committed", "reason": "missing_entity", "removed": 0, "disclosure": ""}
    existing = conn.execute(
        "SELECT id FROM suppression WHERE entity_id = ? AND record_kind = 'archive' AND lifted_at IS NULL",
        (entity_id,),
    ).fetchone()
    if existing is None:
        conn.execute(
            "INSERT INTO suppression (id, entity_id, predicate_group, sensitivity_class, record_kind, created_at, lifted_at) "
            "VALUES (?, ?, NULL, NULL, 'archive', ?, NULL)",
            (new_id(), entity_id, _now_stamp()),
        )
    named = conn.execute("SELECT name FROM entities WHERE id = ?", (entity_id,)).fetchone()
    hides = [str(named[0] or "")] if named is not None else []
    if named is not None and named[0]:
        for row in conn.execute(
            "SELECT text, source_party_id, source_label FROM notebook_entries WHERE record_state = 'active'"
        ):
            text = str(row[0] or "")
            party = str(row[1] or "")
            label = str(row[2] or "")
            if label.startswith("shown:"):
                label = label[len("shown:"):]
            if str(named[0]).casefold() in text.casefold() or party == entity_id or label.casefold() == str(named[0]).casefold():
                hides.append(text)
    for row in conn.execute(
        "SELECT value_text FROM claims WHERE source_party_id = ? AND record_state = 'active'",
        (entity_id,),
    ):
        if row[0]:
            hides.append(str(row[0]))
    remember_search_hides(conn, hides)
    _recovery(conn, "archive", "complete", "done")
    _audit(conn, "archive", {"removed": 0})
    return {
        "ok": True,
        "state": "complete",
        "reason": "archived",
        "removed": 0,
        "disclosure": (
            "Set aside. Nothing was deleted. She can bring them back. "
            "Notebook lines can still name them until the notebook renderer lands."
        ),
    }


def _lift(conn: sqlite3.Connection, entity_id: str) -> Dict[str, Any]:
    conn.execute(
        "UPDATE suppression SET lifted_at = ? WHERE entity_id = ? AND record_kind = 'archive' AND lifted_at IS NULL",
        (_now_stamp(), entity_id),
    )
    return {"ok": True, "state": "complete", "reason": "lifted", "removed": 0, "disclosure": "Brought back."}


def _suppress(conn: sqlite3.Connection, entity_id: str, group: str, sensitivity: str) -> Dict[str, Any]:
    stored = sensitivity or ""
    conn.execute(
        "INSERT INTO suppression (id, entity_id, predicate_group, sensitivity_class, record_kind, created_at, lifted_at) "
        "VALUES (?, ?, ?, ?, 'suppress', ?, NULL)",
        (new_id(), entity_id or None, group or None, stored or None, _now_stamp()),
    )
    return {
        "ok": True,
        "state": "complete",
        "reason": "suppressed",
        "removed": 0,
        "disclosure": "She will not keep anything new about that. Conversation summaries may still mention it.",
    }


def _erase_entity(conn: sqlite3.Connection, entity_id: str) -> Dict[str, Any]:
    claim_ids = {
        row["id"]
        for row in conn.execute(
            "SELECT id FROM claims WHERE subject_id = ? OR object_entity_id = ? OR source_party_id = ?",
            (entity_id, entity_id, entity_id),
        )
    }
    source_refs = [
        str(row["source_ref"] or "")
        for row in conn.execute(
            "SELECT source_ref FROM claims WHERE subject_id = ? OR object_entity_id = ? OR source_party_id = ?",
            (entity_id, entity_id, entity_id),
        )
        if row["source_ref"]
    ]
    removed = _delete_claim_ids(conn, claim_ids)
    try:
        from .world import fingerprints as _fingerprints
    except ImportError:
        from world import fingerprints as _fingerprints
    for ref in source_refs:
        homes = [
            (str(row["session_id"]), str(row["lineage_key"] or ""))
            for row in conn.execute(
                "SELECT session_id, lineage_key FROM fingerprint_seen WHERE item_id = ?",
                (ref,),
            )
        ]
        conn.execute(
            "UPDATE episode_attribution SET source_ref = NULL WHERE source_ref = ?",
            (ref,),
        )
        if _fingerprints.forget_fingerprint(conn, ref) == "missing":
            for session_id, lineage in homes:
                _fingerprints.mark_unaccounted(conn, session_id, lineage)
    episode_ids = [
        row["episode_id"]
        for row in conn.execute(
            "SELECT episode_id FROM episode_entities WHERE entity_id = ?",
            (entity_id,),
        )
    ]
    # Today's by-entity delete drops the link. The episode stays. forget.py 1622.
    for episode_id in episode_ids:
        conn.execute(
            "DELETE FROM episode_entities WHERE episode_id = ? AND entity_id = ?",
            (episode_id, entity_id),
        )
    _drop_identity_for(conn, entity_id)
    try:
        conn.execute("DELETE FROM entities_fts WHERE entity_id = ?", (entity_id,))
    except sqlite3.Error:
        pass
    conn.execute("DELETE FROM entity_aliases WHERE entity_id = ?", (entity_id,))
    _drop_notebook_for_entity(conn, entity_id); conn.execute("DELETE FROM entities WHERE id = ?", (entity_id,))
    _audit(conn, "erase", {"removed": removed, "episodes": len(episode_ids)})
    return {"ok": True, "state": "complete", "reason": "erased", "removed": removed, "disclosure": "Erased after confirmation."}


def _forget_proposition(conn: sqlite3.Connection, claim_ids: Sequence[str]) -> Dict[str, Any]:
    doomed = _supersedes_chain(conn, claim_ids)
    doomed |= _exclusive_supporters(conn, doomed)
    removed = _delete_claim_ids(conn, doomed)
    _audit(conn, "proposition", {"removed": removed})
    return {"ok": True, "state": "complete", "reason": "forgotten", "removed": removed, "disclosure": ""}


def _forget_source(conn: sqlite3.Connection, item_id: str) -> Dict[str, Any]:
    if not item_id:
        return {"ok": False, "state": "nothing_committed", "reason": "missing_item", "removed": 0, "disclosure": ""}
    recovery_id = _recovery(conn, "source", "steps_pending", "memory", item_id)
    doomed = {
        row["id"]
        for row in conn.execute("SELECT id FROM claims WHERE source_ref = ?", (item_id,))
    }
    removed = _delete_claim_ids(conn, doomed)
    homes = [
        (str(row["session_id"]), str(row["lineage_key"] or ""))
        for row in conn.execute(
            "SELECT session_id, lineage_key FROM fingerprint_seen WHERE item_id = ?",
            (item_id,),
        )
    ]
    try:
        from .world import fingerprints as _fingerprints
    except ImportError:
        from world import fingerprints as _fingerprints
    if _fingerprints.forget_fingerprint(conn, item_id) == "missing":
        for session_id, lineage in homes:
            _fingerprints.mark_unaccounted(conn, session_id, lineage)
    _finish_recovery(conn, recovery_id, "steps_pending", "fingerprints")
    _audit(conn, "source", {"removed": removed})
    return {"ok": True, "state": "complete", "reason": "forgotten", "removed": removed, "disclosure": ""}


def _forget_topic(conn: sqlite3.Connection, subject_id: str, group: str) -> Dict[str, Any]:
    try:
        from .world import contracts
    except ImportError:
        from world import contracts
    predicates = contracts.PREDICATE_GROUPS.get(group) or ()
    subjects = {subject_id}
    if group == "vehicle_condition" and subject_id:
        for row in conn.execute(
            "SELECT object_entity_id FROM claims WHERE subject_id = ? "
            "AND predicate IN ('owns', 'uses', 'leases') AND object_entity_id IS NOT NULL",
            (subject_id,),
        ):
            subjects.add(row["object_entity_id"])
    doomed: Set[str] = set()
    hides: List[str] = []
    conditions: List[str] = []
    for predicate in predicates:
        for owner in subjects:
            for row in conn.execute(
                "SELECT c.id, c.value_text, COALESCE(obj.name, '') FROM claims c "
                "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
                "WHERE c.subject_id = ? AND c.predicate = ?",
                (owner, predicate),
            ):
                doomed.add(row[0])
                if row[1]:
                    hides.append(str(row[1]))
                    conditions.append(str(row[1]))
                if row[2]:
                    hides.append(str(row[2]))
                    head = str(row[2]).split()[-1]
                    if head:
                        hides.append(head)
    remember_search_hides(conn, hides)
    condition_keys = {item.casefold() for item in conditions if item}
    if condition_keys:
        for note in conn.execute(
            "SELECT id, text FROM notebook_entries WHERE record_state = 'active'"
        ):
            folded = str(note["text"] or "").casefold()
            if folded in condition_keys or any(key and key in folded for key in condition_keys):
                conn.execute(
                    "UPDATE notebook_entries SET record_state = 'set_aside' WHERE id = ?",
                    (note["id"],),
                )
    removed = _delete_claim_ids(conn, doomed)
    _audit(conn, "topic", {"removed": removed})
    return {"ok": True, "state": "complete", "reason": "forgotten", "removed": removed, "disclosure": ""}


def _set_aside_notes(conn: sqlite3.Connection, spec: Dict[str, Any]) -> Dict[str, Any]:
    """Hide the notes. Reversible. A name suppression is separate, and only when asked."""
    link = str(spec.get("name_key") or "")
    for key in spec.get("import_keys") or []:
        conn.execute(
            "UPDATE notebook_entries SET record_state = 'set_aside', name_key = ? "
            "WHERE import_key = ? AND record_state = 'active'",
            (link, str(key)),
        )
    if spec.get("also_suppress") and link:
        _suppress_name(conn, link)
    return {
        "ok": True,
        "state": "complete",
        "reason": "set_aside",
        "removed": 0,
        "disclosure": "Set aside. Nothing was deleted.",
    }


def _lift_name_key(conn: sqlite3.Connection, name_key: str) -> Dict[str, Any]:
    if not name_key:
        return {"ok": False, "state": "nothing_committed", "reason": "missing_name", "removed": 0, "disclosure": ""}
    cur = conn.execute(
        "UPDATE suppression SET lifted_at = ? WHERE name_key = ? AND lifted_at IS NULL",
        (_now_stamp(), name_key),
    )
    restored = conn.execute(
        "UPDATE notebook_entries SET record_state = 'active', name_key = '' "
        "WHERE record_state = 'set_aside' AND name_key = ?",
        (name_key,),
    )
    lifted = int(cur.rowcount)
    brought = int(restored.rowcount)
    if lifted == 0 and brought == 0:
        return {
            "ok": False,
            "state": "refused",
            "reason": "not_in_store",
            "removed": 0,
            "lifted": 0,
            "restored": 0,
            "disclosure": "",
        }
    return {
        "ok": True,
        "state": "complete",
        "reason": "lifted",
        "removed": 0,
        "lifted": lifted,
        "restored": brought,
        "disclosure": "Brought back.",
    }


def _suppress_name(conn: sqlite3.Connection, name_key: str) -> Dict[str, Any]:
    if not name_key:
        return {"ok": False, "state": "refused", "reason": "missing_name", "removed": 0, "disclosure": ""}
    existing = conn.execute(
        "SELECT id FROM suppression WHERE name_key = ? AND lifted_at IS NULL",
        (name_key,),
    ).fetchone()
    if existing is None:
        conn.execute(
            "INSERT INTO suppression (id, entity_id, predicate_group, sensitivity_class, record_kind, created_at, lifted_at, name_key) "
            "VALUES (?, NULL, NULL, NULL, 'suppress', ?, NULL, ?)",
            (new_id(), _now_stamp(), name_key),
        )
    return {
        "ok": True,
        "state": "complete",
        "reason": "suppressed",
        "removed": 0,
        "disclosure": (
            "Say you won't keep anything new that mentions it. "
            "Say you haven't removed anything you already have."
        ),
    }


def _forget_class(conn: sqlite3.Connection, subject_id: str, sensitivity: str) -> Dict[str, Any]:
    try:
        from .world import contracts
    except ImportError:
        from world import contracts
    if sensitivity == "health":
        doomed = set()
        for predicate in contracts.HEALTH_PREDICATES:
            for row in conn.execute(
                "SELECT id FROM claims WHERE subject_id = ? AND predicate = ? AND sensitivity = 'sensitive'",
                (subject_id, predicate),
            ):
                doomed.add(row["id"])
    else:
        doomed = {
            row["id"]
            for row in conn.execute(
                "SELECT id FROM claims WHERE subject_id = ? AND sensitivity = ?",
                (subject_id, sensitivity),
            )
        }
    removed = _delete_claim_ids(conn, doomed)
    _audit(conn, "class", {"removed": removed})
    return {"ok": True, "state": "complete", "reason": "forgotten", "removed": removed, "disclosure": ""}


_JOURNAL_CRASH = ""


def set_journal_crash_for_tests(point: str) -> None:
    """Test-only. Empty string disables the crash points."""
    global _JOURNAL_CRASH
    _JOURNAL_CRASH = point or ""


def _journal_append(hermes_home: Path, record: Dict[str, Any]) -> bool:
    if _JOURNAL_CRASH == "cancel_fail" and record.get("marker") == "cancelled":
        memlog.write_event("zola_memory.journal_failed", reason="cancel")
        return False
    try:
        from .world import journal as _journal
    except ImportError:
        from world import journal as _journal
    ok = _journal.append_record(_journal.journal_path(hermes_home), record)
    marker = str(record.get("marker") or "")
    if ok and _JOURNAL_CRASH == "after_" + marker:
        raise RuntimeError("journal_crash")
    return ok


def _intent_fields(spec: Dict[str, Any], forget_id: str) -> Dict[str, Any]:
    # P11-T6: the intent is content-free and is written before the store commit.
    fields = {
        "marker": "intent",
        "forget_id": forget_id,
        "scope_kind": str(spec.get("scope_kind") or ""),
        "entity_id": str(spec.get("entity_id") or ""),
        "item_id": str(spec.get("item_id") or ""),
        "name_key": str(spec.get("name_key") or ""),
        "source_key_hash": str(spec.get("source_key_hash") or ""),
        "import_keys": [str(key) for key in (spec.get("import_keys") or [])],
        "claim_ids": [str(key) for key in (spec.get("claim_ids") or [])],
        "generation": int(spec.get("generation") or 0),
        "session_id": str(spec.get("session_id") or ""),
        "turn_id": str(spec.get("turn_id") or ""),
    }
    if spec.get("also_suppress"):
        fields["also_suppress"] = True
    return fields


def drop_taken_back_turn(
    conn: sqlite3.Connection, hermes_home: Path, session_id: str, turn_id: str
) -> Dict[str, Any]:
    """Journal, then drop that turn's pending row and episodes. Replay finishes an open intent."""
    return journaled_apply(
        conn,
        {"scope_kind": "take_back", "session_id": session_id, "turn_id": turn_id},
        hermes_home,
    )


def _drop_taken_back_rows(conn: sqlite3.Connection, session_id: str, turn_id: str) -> Dict[str, Any]:
    """Delete the pending row and episodes for one saved turn. Idempotent."""
    if not session_id or not turn_id:
        return {"ok": False, "state": "nothing_committed", "reason": "no_turn", "removed": 0, "disclosure": ""}
    pending_ids = [
        str(row["pending_id"])
        for row in conn.execute(
            "SELECT pending_id FROM after_saves WHERE session_id = ? AND turn_id = ?",
            (session_id, turn_id),
        )
    ]
    indexes = set()
    pending_removed = 0
    for pending_id in pending_ids:
        row = conn.execute(
            "SELECT turn_index FROM pending_turns WHERE id = ?",
            (pending_id,),
        ).fetchone()
        if row is not None and row["turn_index"] is not None:
            indexes.add(int(row["turn_index"]))
        cur = conn.execute("DELETE FROM pending_turns WHERE id = ?", (pending_id,))
        pending_removed += int(cur.rowcount)
    episode_ids = set()
    for index in indexes:
        for row in conn.execute(
            "SELECT id FROM episodes WHERE source_session_id = ? "
            "AND source_turn_start = ? AND source_turn_end = ?",
            (session_id, index, index),
        ):
            episode_ids.add(str(row["id"]))
    episode_removed = 0
    for episode_id in episode_ids:
        try:
            conn.execute("DELETE FROM episodes_fts WHERE episode_id = ?", (episode_id,))
        except sqlite3.Error:
            pass
        conn.execute("DELETE FROM episode_entities WHERE episode_id = ?", (episode_id,))
        conn.execute("DELETE FROM episode_fact_refs WHERE episode_id = ?", (episode_id,))
        conn.execute("DELETE FROM episode_attribution WHERE episode_id = ?", (episode_id,))
        cur = conn.execute("DELETE FROM episodes WHERE id = ?", (episode_id,))
        episode_removed += int(cur.rowcount)
    removed = pending_removed + episode_removed
    if removed:
        tomb_id = hashlib.sha256((session_id + "\n" + turn_id).encode("utf-8")).hexdigest()
        conn.execute(
            "INSERT OR REPLACE INTO tombstones (id, record_kind, erased_at, counts_json) "
            "VALUES (?, ?, ?, ?)",
            (
                tomb_id,
                RECORD_KIND_PENDING,
                _utc_now(),
                json.dumps(
                    {"pending_rows": pending_removed, "episode_rows": episode_removed},
                    separators=(",", ":"),
                ),
            ),
        )
        _audit(conn, "take_back", {"removed": removed})
    return {
        "ok": True,
        "state": "complete",
        "reason": "taken_back",
        "removed": removed,
        "disclosure": "",
    }


def journaled_apply(conn: sqlite3.Connection, spec: Dict[str, Any], hermes_home: Path) -> Dict[str, Any]:
    """Intent, then the store commit, then the committed marker, then render."""
    forget_id = new_id()
    home = Path(hermes_home)
    if not _journal_append(home, _intent_fields(spec, forget_id)):
        return {
            "ok": False,
            "state": "steps_pending",
            "step": "journal",
            "reason": "journal",
            "guidance": "Do not say it is done. The forget is not recorded yet.",
        }
    if _JOURNAL_CRASH == "after_intent":
        raise RuntimeError("journal_crash")
    try:
        result = apply_scope(conn, spec, skip_render=True)
    except Exception:
        result = {"ok": False, "state": "nothing_committed", "reason": "db_error"}
    state = str(result.get("state") or "")
    if state == "steps_pending":
        # The store commit started. A cancelled marker would stop replay from finishing it.
        result["guidance"] = result.get("disclosure") or "That removal is still finishing."
        return result
    if not result.get("ok") or state in ("nothing_committed", "refused"):
        if not _journal_append(home, {"marker": "cancelled", "forget_id": forget_id}):
            return {
                "ok": False,
                "state": "steps_pending",
                "step": "journal",
                "reason": "cancel_unwritten",
                "guidance": "Do not say nothing was removed. The forget is still pending.",
            }
        result["state"] = state or "nothing_committed"
        result["guidance"] = "Say that nothing was removed."
        return result
    if _JOURNAL_CRASH == "after_commit":
        raise RuntimeError("journal_crash")
    if not _journal_append(home, {"marker": "committed", "forget_id": forget_id}):
        return {
            "ok": True,
            "state": "steps_pending",
            "step": "journal",
            "reason": "committed_unwritten",
            "guidance": "Do not say it is done. The notebook update is still finishing.",
        }
    if _JOURNAL_CRASH == "after_committed":
        raise RuntimeError("journal_crash")
    try:
        from .world import notebook as _notebook
    except ImportError:
        from world import notebook as _notebook
    rendered = _notebook.render(conn, home)
    if not rendered.get("ok"):
        return {
            "ok": True,
            "state": "steps_pending",
            "step": "render",
            "reason": rendered.get("status") or "render",
            "guidance": "Do not say the notebook is updated. Memory is not ready.",
            "render": rendered,
        }
    if _JOURNAL_CRASH == "after_reply":
        raise RuntimeError("journal_crash")
    result["state"] = "complete"
    result["guidance"] = _done_guidance(spec, result)
    return result


_LIFT_BACK = (
    "That name is back. Ask whether he wants you to save the earlier thing now; "
    "don't save anything in this turn unless he asks again."
)


def _done_guidance(spec: Dict[str, Any], result: Dict[str, Any]) -> str:
    """What she may say. A removal word only when this result removed something."""
    kind = str(spec.get("scope_kind") or "")
    reason = str(result.get("reason") or "")
    if kind in ("lift_name", "lift"):
        brought = int(result.get("lifted") or 0) or int(result.get("restored") or 0)
        if kind == "lift_name" and not brought:
            return "Say you cannot bring that back. Do not say it returned."
        if kind == "lift" and reason != "lifted":
            return "Say you cannot bring that back. Do not say it returned."
        return _LIFT_BACK
    if kind == "set_aside":
        guidance = "You may say those notes are set aside, and that this can be undone."
        if spec.get("also_suppress"):
            guidance += (
                " Say you won't keep anything new that mentions it. "
                "Say you haven't removed anything you already have."
            )
        return guidance
    if kind == "name_suppress" or reason == "suppressed":
        return (
            "Say you won't keep anything new that mentions it. "
            "Say you haven't removed anything you already have."
        )
    if kind == "source":
        word = "text" if str(spec.get("channel") or "") == "text" else "email"
        return (
            "Say that %s is removed from what you keep; "
            "it is still in his mail and in this conversation."
        ) % word
    return "You may say this is done. Do not promise anything the state does not show."


def replay_journal(conn: sqlite3.Connection, hermes_home: Path) -> int:
    """Apply intent records that have no cancelled marker. Idempotent."""
    try:
        from .world import journal as _journal
    except ImportError:
        from world import journal as _journal
    applied = 0
    for intent in _journal.open_intents(_journal.journal_path(hermes_home)):
        spec = {
            "scope_kind": intent.get("scope_kind") or "",
            "entity_id": intent.get("entity_id") or "",
            "item_id": intent.get("item_id") or "",
            "name_key": intent.get("name_key") or "",
            "import_keys": intent.get("import_keys") or [],
            "claim_ids": intent.get("claim_ids") or [],
            "session_id": intent.get("session_id") or "",
            "turn_id": intent.get("turn_id") or "",
            "confirmed": True,
        }
        if intent.get("also_suppress"):
            spec["also_suppress"] = True
        if spec["scope_kind"] == "name_suppress" or (
            spec["scope_kind"] == "suppress" and spec["name_key"] and not spec["entity_id"]
        ):
            spec["scope_kind"] = "name_suppress"
        apply_scope(conn, spec, skip_render=True)
        applied += 1
    memlog.write_event("zola_memory.journal_replay", ok=True, count=applied)
    return applied


def insert_pending_confirm(conn: sqlite3.Connection, row: Dict[str, Any]) -> None:
    """The bound ask. Not a forget, and not journaled."""
    # P11-T6: phrase_scope decides; forget.py is the only writer of this table.
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        _insert_pending_confirm_locked(conn, row)


def _insert_pending_confirm_locked(conn: sqlite3.Connection, row: Dict[str, Any]) -> None:
    conn.execute(
        "INSERT INTO pending_confirms (id, scope_kind, session_hash, generation, target_ids_json, "
        "source_key_hash, import_keys_json, question_kind, name_hint, note_count, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            row["id"],
            row["scope_kind"],
            row["session_hash"],
            int(row.get("generation") or 0),
            row.get("target_ids_json") or "[]",
            row.get("source_key_hash") or "",
            row.get("import_keys_json") or "[]",
            row["question_kind"],
            row.get("name_hint") or "",
            int(row.get("note_count") or 0),
            row.get("created_at") or _now_stamp(),
        ),
    )
    conn.commit()


def delete_pending_confirm(conn: sqlite3.Connection, confirm_id: str) -> None:
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        conn.execute("DELETE FROM pending_confirms WHERE id = ?", (confirm_id,))
        conn.commit()


def clear_pending_confirms(conn: sqlite3.Connection) -> None:
    """Awaiting rows are not forgets. Plugin load drops them."""
    # P11-T6: a restart asks again and removes nothing.
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        _clear_pending_confirms_locked(conn)


def _clear_pending_confirms_locked(conn: sqlite3.Connection) -> None:
    try:
        # P11-T6: file-level lock for the startup clear.
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM pending_confirms")
        conn.commit()
    except sqlite3.Error:
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        memlog.write_event("zola_memory.confirm_clear_failed", reason="db")


def save_name_blocked(conn: sqlite3.Connection, text: str) -> bool:
    try:
        from . import store as _store
        from .world import notebook as _notebook
    except ImportError:
        import store as _store
        from world import notebook as _notebook
    with _store.locked(conn):
        blocked = {
            str(row["name_key"])
            for row in conn.execute(
                "SELECT name_key FROM suppression WHERE lifted_at IS NULL AND name_key IS NOT NULL AND name_key != ''"
            )
        }
        for row in conn.execute(
            "SELECT entities.name AS name FROM suppression "
            "JOIN entities ON entities.id = suppression.entity_id "
            "WHERE suppression.record_kind = 'archive' AND suppression.lifted_at IS NULL"
        ):
            blocked.add(_notebook.name_key(str(row["name"] or "")))
        hits = [key for key in _notebook.match_keys(text) if key in blocked]
        if not hits:
            return False
        form = "ambiguous" if len(hits) > 1 else _notebook.match_form(text, hits[0])
        memlog.write_event("zola_memory.name_key_match", form=form, count=len(hits))
        return True


def active_claim_texts(conn: sqlite3.Connection) -> list:
    """Active claims as (id, value_text). The claim read stays in this module."""
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        return list(conn.execute("SELECT id, value_text FROM claims WHERE record_state = 'active'"))


def claim_is_active(conn: sqlite3.Connection, claim_id: str) -> bool:
    try:
        from . import store as _store
    except ImportError:
        import store as _store
    with _store.locked(conn):
        row = conn.execute(
            "SELECT record_state FROM claims WHERE id = ?",
            (str(claim_id),),
        ).fetchone()
        return row is not None and str(row["record_state"]) == "active"

