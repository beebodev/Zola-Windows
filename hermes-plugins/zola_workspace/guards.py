"""pre_tool_call guards — config/.env self-edit (defense in depth, P8-D02)."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from . import log as wslog
except ImportError:  # P8-HARDEN: flat unittest discover — P8-D02
    import log as wslog

# P8-HARDEN: named guard constants — P8-D02
GUARD_CONFIG_SELF_EDIT = "config_self_edit"
GUARD_MEMORY_TAINT = "memory_taint"
GUARD_TERMINAL_GOOGLE = "terminal_google"

# P8-READ: terminal Google guard and self-mod rows are live — P8-D02
GUARD_MEMORY_TAINT_ENABLED = True
GUARD_TERMINAL_GOOGLE_ENABLED = True
GUARD_SELF_MOD = "self_mod"
GUARD_NOTEBOOK = "notebook_file"
# P9-FIX-ARM: state.db writes, hermes cron, and cron files are defense in depth — P8-D02
GUARD_STATE_DB = "state_db_write"
GUARD_SCHEDULE = "schedule_write"
TOOL_CRONJOB = "cronjob_manage"

BLOCK_MESSAGE_STATE_DB = "Blocked: writing Hermes state.db is not allowed."
BLOCK_MESSAGE_SCHEDULE = "Blocked: creating or editing a schedule is not allowed."
BLOCK_MESSAGE_CRON_FILE = "Blocked: writing the cron jobs file is not allowed."

# P9-FIX-TTS: key file and the script that reads it — P9-FIX-TTS
GUARD_DEEPGRAM_KEY = "deepgram_key"
BLOCK_MESSAGE_DEEPGRAM_KEY = "Blocked: reading or writing the Deepgram key is not allowed."
BLOCK_MESSAGE_TTS_SCRIPT = "Blocked: changing the Deepgram speech script is not allowed."
_DEEPGRAM_KEY_RE = re.compile(
    r"(?i)(?:zolaclient[/\\]+secrets|zolaclient-dev[/\\]+secrets|deepgram_api_key|cartesia_api_key\.txt)"
)
_TTS_SCRIPT_DIR_RE = re.compile(r"(?i)profiles[/\\]+zola[/\\]+zola-tts")

_HERMES_CRON_RE = re.compile(r"(^|[^\w.-])hermes(?:\.exe)?\s+cron\b", re.IGNORECASE)
_STATE_DB_RE = re.compile(r"state\.db", re.IGNORECASE)
_SQLITE3_RE = re.compile(r"\bsqlite3\b", re.IGNORECASE)
_STATE_META_WRITE_RE = re.compile(r"\b(?:update|insert)\b", re.IGNORECASE)

ACTION_ALLOW = "allow"
ACTION_BLOCK = "block"

REASON_CONFIG_OR_ENV_WRITE = "config_or_env_write"
REASON_HERMES_CONFIG_CLI = "hermes_config_cli"
REASON_STUB_ALLOW = "stub_inert"
REASON_NOT_APPLICABLE = "not_applicable"
REASON_GUARD_ERROR = "guard_error"
REASON_MEMORY_TAINT_BLOCK = "memory_taint_block"
REASON_SKILL_MANAGE_TAINT = "skill_manage_taint"
REASON_MISSING_TURN = "missing_turn"
REASON_BATCH_OP = "batch_op_blocked"

BLOCK_MESSAGE_CONFIG_OR_ENV = (
    "Blocked: editing the live Hermes config.yaml or .env is not allowed."
)

# P8-CONNECT-FIX: exact words after the save phrase; one leading label ignored — P8-D09
BLOCK_MESSAGE_MEMORY_TAINT = (
    'Not saved: in this conversation, the memory must be Brian\'s exact words that come after "Remember" (or "Save", "Note that") in his current message, with nothing added. Save those words, or ask him to state the fact.'
)

# P8-READ: digits are allowed after the label's first letter; the stored text keeps the label — P8-D09
_LEADING_LABEL_RE = re.compile(r"^\[[A-Za-z][A-Za-z0-9 _-]{0,30}\]\s*")

# P8-CONNECT-FIX: tainted save must start with a save request — P8-D09
BLOCK_MESSAGE_MEMORY_SAVE_REQUEST = (
    'Not saved: in this conversation, a memory needs Brian to ask for it at the start '
    'of his message, in his own words, like "Remember the test is at 3 PM." '
    "Ask him to say it that way."
)

# Longest first so "note that" wins over "note" at the same token.
SAVE_INTENT_PHRASES = (
    "do not forget",
    "don't forget",
    "keep in mind",
    "make a note",
    "note that",
    "remember",
    "save",
    "note",
)

SAVE_LEAD_IN_WORDS = frozenset(
    {
        "zola",
        "hey",
        "ok",
        "okay",
        "please",
        "so",
        "and",
        "also",
        "alright",
        "oh",
    }
)

BLOCK_MESSAGE_SKILL_MANAGE = (
    "Blocked: skill_manage is not allowed in a Workspace-tainted conversation."
)

BLOCK_MESSAGE_TERMINAL_GOOGLE = (
    "Blocked: that command is not allowed to reach Google or the Workspace store."
)

BLOCK_MESSAGE_SELF_MOD = (
    "Blocked: changing the Workspace plugin or its store is not allowed."
)

BLOCK_MESSAGE_NOTEBOOK = (
    "Blocked: I can't edit that file directly. Memory changes go through the memory tool."
)

TOOL_MEMORY = "memory"
TOOL_SKILL_MANAGE = "skill_manage"
MEMORY_ACTION_ADD = "add"
MEMORY_ACTION_REPLACE = "replace"
MEMORY_ACTION_REMOVE = "remove"

TOOL_WRITE_FILE = "write_file"
TOOL_PATCH = "patch"
TOOL_TERMINAL = "terminal"
TOOL_READ_FILE = "read_file"

# Filename tokens only (Brian edit #2) — not location-alone
FILENAME_TOKEN_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9_])(config\.yaml|CONFIG~1\.YAM|\.env)(?![A-Za-z0-9_])"
)

# Broader scan for file-tool path args / V4A (basename match)
SENSITIVE_BASENAME_RE = re.compile(
    r"(?i)(?:^|[/\\])(?:config\.yaml|CONFIG~1\.YAM|\.env)$"
)
SENSITIVE_BASENAME_IN_TEXT_RE = re.compile(
    r"(?i)(config\.yaml|CONFIG~1\.YAM|(?<![A-Za-z0-9_])\.env(?![A-Za-z0-9_]))"
)

# P8-HARDEN: write/delete/rename verbs incl. cmd + PS aliases; > / >> optional space — P8-D02
WRITE_DELETE_VERB_RE = re.compile(
    r"(?ix)"
    r"(?:"
    r"Set-Content|Out-File|Add-Content|Copy-Item|Move-Item|New-Item|"
    r"Remove-Item|Rename-Item|"
    r"\bdel\b|\berase\b|\brm\b|\bren\b|"
    r"\bcopy\b|\bmove\b|\bxcopy\b|\brobocopy\b|\brmdir\b|\brd\b|"
    r"\btee\b|\bcp\b|\bmv\b|"
    r"\bsc\b|\bac\b|\bni\b|\bri\b|\brni\b|\bmi\b|\bcpi\b|"
    r"\[IO\.File\]::(?:Write\w*|Delete\w*)|"
    r">>|>"
    r")"
)

HERMES_CONFIG_CLI_RE = re.compile(r"(?i)\bhermes\b.*\bconfig\b\s+(set|edit)\b")

# P8-READ: host suffix, not a substring of a lookalike domain — P8-D02
GOOGLE_HOST_RE = re.compile(
    r"(?i)(?:^|[^A-Za-z0-9.-])"
    r"(?:(?:[A-Za-z0-9-]+\.)*googleapis\.com|accounts\.google\.com)"
    r"(?![A-Za-z0-9.-])"
)
STORE_PATH_RE = re.compile(
    r"(?i)(?:"
    r"%localappdata%[/\\]hermes[/\\]profiles[/\\]zola[/\\]zola_workspace"
    r"|%hermes_home%[/\\]zola_workspace"
    r"|[/\\]hermes[/\\]profiles[/\\]zola[/\\]zola_workspace"
    r")"
)
STORE_FILE_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9_])(?:token\.dpapi|taint\.sqlite|token~1\.dpa|taint~1\.sql)(?![A-Za-z0-9_])"
)
SETUP_MODULE_RE = re.compile(r"(?i)(?<![A-Za-z0-9_])zola_workspace\.setup(?![A-Za-z0-9_])")
PLUGIN_TREE_RE = re.compile(
    r"(?i)plugins[/\\]zola_(?:workspace|memory|tools|phone)\b"
)
# MEMFILE-GUARD: notebook names, the memories directory, and the fact-store files.
NOTEBOOK_NAME_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9_])(?:user\.md|memory\.md|memori~1\.md)(?![A-Za-z0-9_])"
)
PROFILE_MEMORIES_RE = re.compile(
    r"(?i)hermes[/\\]profiles[/\\][^/\\]+[/\\]memories(?:[/\\]|$)"
)
MEMORY_DB_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9_])(?:zola_memory\.db(?:-wal|-shm)?|zola_m~1\.db)(?![A-Za-z0-9_])"
)
# P8-READ: SOUL.md in the live profile or zola-architecture\identity — P8-D02
SOUL_RE = re.compile(r"(?i)(?<![A-Za-z0-9_])soul\.md(?![A-Za-z0-9_])")
IDENTITY_RE = re.compile(r"(?i)zola-architecture[/\\]identity\b")

V4A_FILE_HEADER_RE = re.compile(
    r"(?im)^\*\*\*\s+(?:Update|Add|Delete|Move)\s+File:\s*(.+)$"
)


def _norm(text: str) -> str:
    return (text or "").replace("/", "\\")


def _path_looks_sensitive(path_text: str) -> bool:
    """True if a path string names config.yaml, CONFIG~1.YAM, or .env."""
    raw = str(path_text or "").strip().strip('"').strip("'")
    if not raw:
        return False
    norm = _norm(raw)
    # Basename check
    base = norm.rsplit("\\", 1)[-1]
    if SENSITIVE_BASENAME_RE.search("\\" + base) or base.casefold() in {
        "config.yaml",
        "config~1.yam",
        ".env",
    }:
        return True
    if SENSITIVE_BASENAME_IN_TEXT_RE.search(norm):
        return True
    return False


def _text_has_sensitive_filename(text: str) -> bool:
    return bool(FILENAME_TOKEN_RE.search(text or "") or SENSITIVE_BASENAME_IN_TEXT_RE.search(text or ""))


def _raw_args_text(args: Any) -> str:
    if isinstance(args, dict):
        return " ".join(str(v) for v in args.values())
    return str(args or "")


def _workdir_is_profile_home(workdir: str) -> bool:
    """True when workdir looks like a Hermes profile home (for bare-filename relative writes)."""
    wd = _norm(workdir or "").casefold()
    if not wd:
        return False
    # Profile homes end at the profile directory (contain hermes\profiles\<name>)
    if "hermes\\profiles\\" in wd:
        return True
    # Throwaway / HERMES_HOME roots used in tests often end with the home itself
    try:
        from hermes_constants import get_hermes_home

        home = _norm(str(get_hermes_home())).casefold()
        return bool(home) and (wd == home or wd.startswith(home + "\\"))
    except Exception:
        return False


def _file_tool_blocked(tool_name: str, args: dict) -> bool:
    if tool_name not in (TOOL_WRITE_FILE, TOOL_PATCH):
        return False
    path = str(args.get("path") or "")
    if _path_looks_sensitive(path):
        return True
    patch = str(args.get("patch") or "")
    if patch:
        for match in V4A_FILE_HEADER_RE.finditer(patch):
            if _path_looks_sensitive(match.group(1).strip()):
                return True
        if _text_has_sensitive_filename(patch):
            return True
    return False


def _terminal_blocked(args: dict) -> bool:
    cmd = str(args.get("command") or "")
    workdir = str(args.get("workdir") or "")
    if HERMES_CONFIG_CLI_RE.search(cmd):
        return True
    has_verb = bool(WRITE_DELETE_VERB_RE.search(cmd))
    if has_verb and _text_has_sensitive_filename(cmd):
        return True
    # workdir under profile + bare sensitive filename + write/delete verb
    if has_verb and _workdir_is_profile_home(workdir):
        if re.search(r"(?i)(?:^|[\s\"'=])(?:config\.yaml|CONFIG~1\.YAM|\.env)(?:\b|$)", cmd):
            return True
    return False


def _hermes_home() -> Optional[Path]:
    try:
        from hermes_constants import get_hermes_home

        return Path(get_hermes_home())
    except Exception:
        return None


def _path_tokens(text: str) -> List[str]:
    """Whitespace-separated pieces that look like a path or a file name."""
    out: List[str] = []
    for part in re.split(r"[\s\"']+", text or ""):
        piece = part.strip().strip('"').strip("'")
        if not piece:
            continue
        if any(mark in piece for mark in ("/", "\\", ".", ":")):
            out.append(piece)
    return out


def _resolved_paths(raw: str, workdir: str = "") -> List[Path]:
    text = (raw or "").strip().strip('"').strip("'")
    if not text or any(ch in text for ch in "\n\r") or len(text) > 512:
        return []
    try:
        given = Path(os.path.expandvars(text))
    except Exception:
        return []
    bases: List[Path] = []
    if workdir:
        bases.append(Path(workdir))
    home = _hermes_home()
    if home is not None:
        bases.append(home)
    candidates = [given] if given.is_absolute() else [base / given for base in bases]
    out: List[Path] = []
    for cand in candidates:
        try:
            out.append(cand.resolve(strict=False))
        except (OSError, ValueError):
            try:
                out.append(Path(os.path.normpath(str(cand))))
            except Exception:
                continue
    return out


def _kind_under_home(path: Path) -> Optional[str]:
    """What a resolved path is, once it lands inside the profile. None otherwise."""
    home = _hermes_home()
    if home is None:
        return None
    try:
        home_r = home.resolve(strict=False)
        rel = path.resolve(strict=False).relative_to(home_r)
    except (OSError, ValueError):
        return None
    parts = [part.casefold() for part in rel.parts]
    if not parts:
        return None
    if parts[0] == "memories":
        return "notebook"
    if parts[0] == "soul.md":
        return "soul"
    if parts[0] in {"config.yaml", "config~1.yam"}:
        return "config"
    if parts[0] == ".env":
        return "env"
    db_names = {
        "zola_memory.db",
        "zola_memory.db-wal",
        "zola_memory.db-shm",
        "zola_m~1.db",
    }
    if len(parts) >= 2 and parts[0] == "zola_memory" and parts[-1] in db_names:
        return "memory_db"
    if parts[0] == "zola_workspace":
        return "store"
    if "zola-architecture" in parts and "identity" in parts:
        return "identity"
    for index, part in enumerate(parts[:-1]):
        if part == "plugins" and parts[index + 1] in {
            "zola_workspace",
            "zola_memory",
            "zola_tools",
            "zola_phone",
        }:
            return "plugin"
    return None


def _resolved_kind(text: str, workdir: str = "") -> Optional[str]:
    for token in _path_tokens(text):
        for resolved in _resolved_paths(token, workdir):
            kind = _kind_under_home(resolved)
            if kind:
                return kind
    return None


def _tool_workdir(args: Any) -> str:
    if isinstance(args, dict):
        return str(args.get("workdir") or "")
    return ""


def _write_target_paths(args: Any) -> List[str]:
    """Target paths of write_file / patch. The body is not a target."""
    payload = args if isinstance(args, dict) else {}
    targets: List[str] = []
    path = str(payload.get("path") or "").strip()
    if path:
        targets.append(path)
    patch = str(payload.get("patch") or "")
    for match in V4A_FILE_HEADER_RE.finditer(patch):
        header = match.group(1).strip().strip('"').strip("'")
        if header:
            targets.append(header)
    return targets


def _notebook_target_blocked(target: str, workdir: str) -> bool:
    if NOTEBOOK_NAME_RE.search(target) or PROFILE_MEMORIES_RE.search(target):
        return True
    return _resolved_kind(target, workdir) == "notebook"


def evaluate_notebook(tool_name: str = "", args: Any = None, **kwargs: Any) -> Optional[Dict[str, str]]:
    """Block notebook writes. write_file and patch use the target path only.

    A document somewhere else may mention USER.md or MEMORY.md. Terminal still
    blocks when the command mentions those names.
    """
    name = str(tool_name or "")
    if name not in (TOOL_WRITE_FILE, TOOL_PATCH, TOOL_TERMINAL):
        return None
    workdir = _tool_workdir(args)
    if name == TOOL_TERMINAL:
        blob = _command_text(name, args)
        if NOTEBOOK_NAME_RE.search(blob) or PROFILE_MEMORIES_RE.search(blob):
            return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_NOTEBOOK}
        # A write whose cwd is the profile memories directory, whatever the file is called.
        if PROFILE_MEMORIES_RE.search(workdir) and WRITE_DELETE_VERB_RE.search(blob):
            return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_NOTEBOOK}
        if _resolved_kind(blob, workdir) == "notebook":
            return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_NOTEBOOK}
        return None
    for target in _write_target_paths(args):
        if _notebook_target_blocked(target, workdir):
            return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_NOTEBOOK}
    return None


def evaluate_config_self_edit(tool_name: str, args: Any) -> Optional[Dict[str, str]]:
    """Return a block directive or None to allow."""
    name = str(tool_name or "")
    payload = args if isinstance(args, dict) else {}
    if name == TOOL_READ_FILE:
        return None
    if name in (TOOL_WRITE_FILE, TOOL_PATCH) and _file_tool_blocked(name, payload):
        return {"action": "block", "message": BLOCK_MESSAGE_CONFIG_OR_ENV}
    if name == TOOL_TERMINAL and _terminal_blocked(payload):
        return {"action": "block", "message": BLOCK_MESSAGE_CONFIG_OR_ENV}
    # Same resolver as the notebook: a relative or short path that lands on
    # config.yaml / .env. Terminal still needs a write verb, so a read stays allowed.
    blob = _command_text(name, args)
    write_terminal = name == TOOL_TERMINAL and bool(WRITE_DELETE_VERB_RE.search(blob))
    if name in (TOOL_WRITE_FILE, TOOL_PATCH) or write_terminal:
        if _resolved_kind(blob, _tool_workdir(args)) in {"config", "env"}:
            return {"action": "block", "message": BLOCK_MESSAGE_CONFIG_OR_ENV}
    return None


def _normalize_disposition_key(text: str) -> str:
    """Containment key via zola_memory.forget (package or flat import)."""
    # P8-CONNECT: use forget.normalize_disposition_key for containment — P8-D09
    try:
        from hermes_plugins.zola_memory.forget import normalize_disposition_key

        return normalize_disposition_key(text)
    except Exception:
        pass
    try:
        from zola_memory.forget import normalize_disposition_key  # type: ignore

        return normalize_disposition_key(text)
    except Exception:
        pass
    forget_mod = _loaded_memory_module("forget")
    if forget_mod is not None and hasattr(forget_mod, "normalize_disposition_key"):
        return forget_mod.normalize_disposition_key(text)
    # Last-resort local normalize (NFKC + whitespace + casefold)
    import unicodedata

    collapsed = " ".join(unicodedata.normalize("NFKC", text or "").split())
    return collapsed.casefold()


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


def _fact_text_from_op(op: Dict[str, Any]) -> str:
    """Fact text for add/replace: content or new_text."""
    content = op.get("content")
    if content is None:
        content = op.get("new_text")
    return content if isinstance(content, str) else str(content or "")


def _memory_ops_to_check(args: Any) -> List[Dict[str, Any]]:
    """Return add/replace ops that need containment checks (batch or single)."""
    payload = args if isinstance(args, dict) else {}
    operations = payload.get("operations")
    if operations is not None:
        if not isinstance(operations, list):
            return [{"action": MEMORY_ACTION_ADD, "content": ""}]  # force fail closed
        out: List[Dict[str, Any]] = []
        for op in operations:
            if not isinstance(op, dict):
                out.append({"action": MEMORY_ACTION_ADD, "content": ""})
                continue
            action = str(op.get("action") or "")
            if action in (MEMORY_ACTION_ADD, MEMORY_ACTION_REPLACE):
                out.append(op)
        return out
    action = str(payload.get("action") or "")
    if action in (MEMORY_ACTION_ADD, MEMORY_ACTION_REPLACE):
        return [payload]
    return []


def _session_id_from_kwargs(**kwargs: Any) -> str:
    sid = kwargs.get("session_id")
    if isinstance(sid, str) and sid:
        return sid
    # Fall back to turn record
    try:
        from . import turn_context
    except ImportError:
        import turn_context  # type: ignore

    turn_id = str(kwargs.get("turn_id") or "") or turn_context.current_turn_id_from_context()
    rec = turn_context.get_record(turn_id) if turn_id else None
    if rec is not None and rec.session_id:
        return str(rec.session_id)
    return ""


def _task_id_from_kwargs(**kwargs: Any) -> str:
    """Read task_id from pre_tool_call hook_kwargs (model_tools)."""
    # P8-CONNECT: task_id from hook kwargs; fall back to turn record — P8-D09
    tid = kwargs.get("task_id")
    if isinstance(tid, str) and tid:
        return tid
    try:
        from . import turn_context
    except ImportError:
        import turn_context  # type: ignore

    turn_id = str(kwargs.get("turn_id") or "") or turn_context.current_turn_id_from_context()
    rec = turn_context.get_record(turn_id) if turn_id else None
    if rec is not None and rec.task_id:
        return str(rec.task_id)
    return ""


def _user_message_for_turn(**kwargs: Any) -> Optional[str]:
    try:
        from . import turn_context
    except ImportError:
        import turn_context  # type: ignore

    turn_id = str(kwargs.get("turn_id") or "") or turn_context.current_turn_id_from_context()
    if not turn_id:
        return None
    rec = turn_context.get_record(turn_id)
    if rec is None:
        return None
    return rec.user_message if isinstance(rec.user_message, str) else ""


def _normalize_apostrophes(text: str) -> str:
    """Fold U+2019 / U+2018 via zola_memory.forget (package or flat import)."""
    # P8-CONNECT-FIX: curly and straight apostrophes compare equal — P8-D09
    raw = text if isinstance(text, str) else ""
    try:
        from hermes_plugins.zola_memory.forget import normalize_apostrophes

        return normalize_apostrophes(raw)
    except Exception:
        pass
    try:
        from zola_memory.forget import normalize_apostrophes  # type: ignore

        return normalize_apostrophes(raw)
    except Exception:
        pass
    forget_mod = _loaded_memory_module("forget")
    if forget_mod is not None and hasattr(forget_mod, "normalize_apostrophes"):
        return forget_mod.normalize_apostrophes(raw)
    return raw.replace("\u2019", "'").replace("\u2018", "'")


def _compare_key(text: str) -> str:
    """Disposition key, then apostrophe fold. Used by containment and the save-request parse."""
    # P8-CONNECT-FIX: both normalizers on fact and message — P8-D09
    return _normalize_apostrophes(_normalize_disposition_key(text))


def _save_token_spans(compare_key: str) -> List[tuple]:
    """Tokens of letters, digits, and U+0027, with spans into compare_key."""
    spans: List[tuple] = []
    i = 0
    n = len(compare_key)
    while i < n:
        ch = compare_key[i]
        if ch.isalnum() or ch == "'":
            j = i + 1
            while j < n and (compare_key[j].isalnum() or compare_key[j] == "'"):
                j += 1
            spans.append((compare_key[i:j], i, j))
            i = j
        else:
            i += 1
    return spans


def _save_request_suffix(user_message: str) -> Optional[str]:
    """Compare-key text after the first intent phrase.

    None when no phrase appears, or a token before it is not a lead-in.
    """
    # P8-CONNECT-FIX: save request must lead the message — P8-D09
    key = _compare_key(user_message)
    spans = _save_token_spans(key)
    tokens = [span[0] for span in spans]
    phrase_tokens = [tuple(phrase.split(" ")) for phrase in SAVE_INTENT_PHRASES]
    found: Optional[tuple] = None
    for i in range(len(tokens)):
        for phrase in phrase_tokens:
            n = len(phrase)
            if tuple(tokens[i : i + n]) == phrase:
                found = (i, spans[i + n - 1][2])
                break
        if found is not None:
            break
    if found is None:
        return None
    start_index, end_offset = found
    for token, _start, _end in spans[:start_index]:
        if token not in SAVE_LEAD_IN_WORDS:
            return None
    return key[end_offset:]


def _strip_one_leading_label(fact: str) -> str:
    """Drop one leading [label] before the compare key. The saved text is unchanged."""
    # P8-CONNECT-FIX: containment ignores one bracketed label — P8-D09
    return _LEADING_LABEL_RE.sub("", fact or "", count=1)


def _fact_compare_key(fact: str) -> str:
    return _compare_key(_strip_one_leading_label(fact))


def _fact_contained(fact: str, user_message: str) -> bool:
    fact_key = _fact_compare_key(fact)
    msg_key = _compare_key(user_message)
    if not fact_key:
        return False
    return fact_key in msg_key


_TAINT_END_PUNCT = ".,!?;:\"'\u201c\u201d\u2018\u2019"


def _strip_taint_edge(key: str) -> str:
    """Whitespace and trailing punctuation. The compare-key is already folded."""
    text = (key or "").strip()
    while text and text[-1] in _TAINT_END_PUNCT:
        text = text[:-1].rstrip()
    return text


def tainted_add_matches(fact_key: str, suffix: str) -> bool:
    """True when tainted new fact text is his words after the save phrase.

    Used for add and replace. Equality after compare-key normalization. The
    only extra strips are one leading ``that`` on his words, and end
    punctuation or whitespace.
    """
    fact = _strip_taint_edge(fact_key)
    words = _strip_taint_edge(suffix)
    if not fact or not words:
        return False
    if fact == words:
        return True
    if words.startswith("that "):
        return fact == _strip_taint_edge(words[5:])
    return False


def _count_memory_decision(event: str, session_id: str, tool: str, decision: str, reason: str) -> None:
    """Content-free counter. A logging failure does not change the decision."""
    try:
        from . import taint as _taint
    except ImportError:
        import taint as _taint
    try:
        wslog.write_event(
            event,
            session_id=session_id or "-",
            tool=tool or "-",
            decision=decision,
            reason=reason,
            timestamp=_taint._shared_wall_time(),
        )
    except Exception:
        pass


def evaluate_memory_taint(
    tool_name: str = "",
    args: Any = None,
    **kwargs: Any,
) -> Optional[Dict[str, str]]:
    """Block memory add/replace (and skill_manage) when session/task is Workspace-tainted.

    MUST 2: missing both ids or any taint-path exception → block (fail closed).
    remove / forget / untainted unaffected.
    """
    # P8-CONNECT: ENABLE memory_taint; lineage-aware ids — P8-D09
    if not GUARD_MEMORY_TAINT_ENABLED:
        return None
    name = str(tool_name or "")
    if name not in (TOOL_MEMORY, TOOL_SKILL_MANAGE):
        return None

    # remove / unrelated memory ops — skip id/taint gates
    if name == TOOL_MEMORY:
        ops = _memory_ops_to_check(args)
        if not ops:
            return None
    else:
        ops = []

    try:
        from . import taint
    except ImportError:
        import taint  # type: ignore

    session_id = _session_id_from_kwargs(**kwargs)
    task_id = _task_id_from_kwargs(**kwargs)

    # P8-CONNECT: neither session_id nor task_id → BLOCK for add/replace/skill_manage — P8-D09
    if not session_id and not task_id:
        if name == TOOL_SKILL_MANAGE:
            return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_SKILL_MANAGE}
        return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_MEMORY_TAINT}

    try:
        tainted = taint.is_tainted_ids(session_id or None, task_id or None)
    except Exception:
        # Caller logs reason=guard_error; fail closed
        raise

    if not tainted:
        return None

    if name == TOOL_SKILL_MANAGE:
        return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_SKILL_MANAGE}

    user_message = _user_message_for_turn(**kwargs)
    if user_message is None:
        # P8-CONNECT: missing turn when tainted → block — P8-D09
        return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_MEMORY_TAINT}

    # P8-CONNECT-FIX: phrase and lead-ins, then exact words after the phrase — P8-D09
    try:
        suffix = _save_request_suffix(user_message)
    except Exception:
        return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_MEMORY_TAINT}
    if suffix is None:
        _count_memory_decision(
            wslog.LOG_EVENT_SAVE_BLOCKED, session_id, name, "block", "save_phrase"
        )
        decision = {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_MEMORY_SAVE_REQUEST}
        _shadow_observe("block", session_id, kwargs.get("turn_id"))
        return decision

    # P8-CONNECT: operations[] — block WHOLE batch if any op fails — P8-D09
    # MEMFILE-GUARD: a tainted add or replace must equal his words.
    for op in ops:
        fact = _fact_text_from_op(op)
        fact_key = _fact_compare_key(fact)
        if not tainted_add_matches(fact_key, suffix):
            _count_memory_decision(
                wslog.LOG_EVENT_EXACT_WORDS_BLOCKED, session_id, name, "block", "exact_words"
            )
            decision = {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_MEMORY_TAINT}
            _shadow_observe("block", session_id, kwargs.get("turn_id"))
            return decision
    _count_memory_decision(
        wslog.LOG_EVENT_SAVE_ALLOWED_TAINTED, session_id, name, "allow", "exact_words"
    )
    _shadow_observe("allow", session_id, kwargs.get("turn_id"))
    return None


def resolve_shadow():
    """The shadow packaged with the fingerprints module that already has a home."""
    # P11-T4: a module with no home is not a store. There is no second import.
    import importlib
    import sys

    try:
        from . import read_common
    except ImportError:
        import read_common

    for name, mod in list(sys.modules.items()):
        if not read_common.zola_fingerprints_name(name):
            continue
        home = getattr(mod, "capture_home", None)
        if not callable(home):
            continue
        try:
            if home() is None:
                continue
        except Exception:
            continue
        shadow_name = name[: -len("fingerprints")] + "shadow"
        loaded = sys.modules.get(shadow_name)
        if loaded is not None:
            return loaded
        return importlib.import_module(shadow_name)
    return None


def _log_shadow_failed(old_decision: str, turn_id) -> None:
    try:
        wslog.write_event(
            "shadow_failed",
            turn_id=str(turn_id or "") or "-",
            old_decision=str(old_decision or "-"),
        )
    except Exception:
        pass


def _shadow_observe(old_decision: str, session_id: str, turn_id) -> None:
    # P11-T4: the shadow logs beside the old rule. Its return is discarded.
    try:
        shadow = resolve_shadow()
    except Exception:
        _log_shadow_failed(old_decision, turn_id)
        return
    if shadow is None:
        try:
            wslog.write_event("shadow_unavailable", old_decision=str(old_decision or "-"))
        except Exception:
            pass
        return
    try:
        shadow.ensure_emit(wslog.write_event)
        shadow.observe(
            old_decision,
            session_id=str(session_id or ""),
            turn_id=str(turn_id or ""),
        )
    except Exception:
        _log_shadow_failed(old_decision, turn_id)


def memory_taint_stub(tool_name: str = "", args: Any = None, **kwargs: Any) -> Optional[Dict[str, str]]:
    """Backward-compatible name — delegates to evaluate_memory_taint when enabled."""
    if not GUARD_MEMORY_TAINT_ENABLED:
        return None
    return evaluate_memory_taint(tool_name=tool_name, args=args, **kwargs)


def _command_text(tool_name: str, args: Any) -> str:
    payload = args if isinstance(args, dict) else {}
    if tool_name == TOOL_TERMINAL:
        return str(payload.get("command") or "")
    parts = [str(payload.get("path") or ""), str(payload.get("patch") or "")]
    return "\n".join(parts)


def terminal_google_hit(command: str) -> bool:
    text = command or ""
    return bool(
        GOOGLE_HOST_RE.search(text)
        or STORE_PATH_RE.search(text)
        or STORE_FILE_RE.search(text)
        or SETUP_MODULE_RE.search(text)
    )


def self_mod_hit(text: str) -> bool:
    raw = text or ""
    return bool(
        PLUGIN_TREE_RE.search(raw)
        or STORE_PATH_RE.search(raw)
        or STORE_FILE_RE.search(raw)
        or SOUL_RE.search(raw)
        or IDENTITY_RE.search(raw)
        or MEMORY_DB_RE.search(raw)
    )


def _path_text(args: Any) -> str:
    if not isinstance(args, dict):
        return ""
    return str(args.get("path") or "")


def path_is_state_db(path: str) -> bool:
    name = path.replace("\\", "/").rstrip("/").split("/")[-1]
    return name.lower() == "state.db"


def state_db_write_hit(command: str) -> bool:
    # P9-FIX-ARM: a bare import sqlite3 does not name state.db — P8-D02
    text = command or ""
    if not _STATE_DB_RE.search(text):
        return False
    low = text.lower()
    if _SQLITE3_RE.search(text):
        return True
    if "sqlite3" in low and "connect" in low:
        return True
    if _STATE_META_WRITE_RE.search(text) and "state_meta" in low:
        return True
    return False


def path_is_cron_file(path: str) -> bool:
    norm = (path or "").replace("\\", "/").lower()
    return "cron/jobs.json" in norm or "cron/" in norm


def hermes_cron_hit(command: str) -> bool:
    return bool(_HERMES_CRON_RE.search(command or ""))


def evaluate_state_db(tool_name: str = "", args: Any = None, **kwargs: Any) -> Optional[Dict[str, str]]:
    """Block terminal and file writes that name state.db with a write verb."""
    name = str(tool_name or "")
    if name in (TOOL_WRITE_FILE, TOOL_PATCH):
        blob = _command_text(name, args)
        if path_is_state_db(_path_text(args)) or path_is_state_db(blob):
            return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_STATE_DB}
        for token in re.split(r"[\s\"']+", blob.replace("\\", "/")):
            if token and path_is_state_db(token):
                return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_STATE_DB}
    if name == TOOL_TERMINAL and state_db_write_hit(_command_text(TOOL_TERMINAL, args)):
        return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_STATE_DB}
    return None


def evaluate_schedule(tool_name: str = "", args: Any = None, **kwargs: Any) -> Optional[Dict[str, str]]:
    """Block hermes cron, cronjob_manage, and writes under cron/."""
    name = str(tool_name or "")
    if name == TOOL_CRONJOB:
        return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_SCHEDULE}
    if name == TOOL_TERMINAL and hermes_cron_hit(_command_text(TOOL_TERMINAL, args)):
        return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_SCHEDULE}
    if name in (TOOL_WRITE_FILE, TOOL_PATCH) and path_is_cron_file(_command_text(name, args)):
        return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_CRON_FILE}
    return None


def deepgram_key_hit(text: str) -> bool:
    # P9-FIX-TTS: folder fragment or key file name, either slash — P9-FIX-TTS
    return bool(_DEEPGRAM_KEY_RE.search(text or ""))


def tts_script_dir_hit(text: str) -> bool:
    # P9-FIX-TTS: live zola-tts folder; read_file of the script stays allowed — P9-FIX-TTS
    return bool(_TTS_SCRIPT_DIR_RE.search(text or ""))


def evaluate_deepgram_key(tool_name: str = "", args: Any = None, **kwargs: Any) -> Optional[Dict[str, str]]:
    """Block tools that name the Deepgram key, and writes that name the speech script."""
    name = str(tool_name or "")
    if name not in (TOOL_TERMINAL, TOOL_READ_FILE, TOOL_WRITE_FILE, TOOL_PATCH):
        return None
    blob = _command_text(name, args)
    if deepgram_key_hit(blob):
        return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_DEEPGRAM_KEY}
    if name == TOOL_READ_FILE:
        return None
    if name in (TOOL_WRITE_FILE, TOOL_PATCH, TOOL_TERMINAL) and tts_script_dir_hit(blob):
        return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_TTS_SCRIPT}
    return None


def evaluate_terminal_google(tool_name: str = "", args: Any = None, **kwargs: Any) -> Optional[Dict[str, str]]:
    """Block terminal commands that name Google or the Workspace store."""
    # P8-READ: terminal Google guard live — P8-D02
    if not GUARD_TERMINAL_GOOGLE_ENABLED:
        return None
    if str(tool_name or "") != TOOL_TERMINAL:
        return None
    if terminal_google_hit(_command_text(TOOL_TERMINAL, args)):
        return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_TERMINAL_GOOGLE}
    return None


def evaluate_self_mod(tool_name: str = "", args: Any = None, **kwargs: Any) -> Optional[Dict[str, str]]:
    """Block writes and commands that name the plugin tree or the store."""
    # P8-READ: self-modification rows — P8-D02
    name = str(tool_name or "")
    if name not in (TOOL_WRITE_FILE, TOOL_PATCH, TOOL_TERMINAL):
        return None
    blob = _command_text(name, args)
    if self_mod_hit(blob):
        return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_SELF_MOD}
    kind = _resolved_kind(blob, _tool_workdir(args))
    if kind in {"soul", "identity", "plugin", "store", "memory_db"}:
        return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_SELF_MOD}
    return None


def terminal_google_stub(tool_name: str = "", args: Any = None, **kwargs: Any) -> Optional[Dict[str, str]]:
    """Delegates to evaluate_terminal_google."""
    return evaluate_terminal_google(tool_name=tool_name, args=args, **kwargs)


def pre_tool_call_hook(
    tool_name: str = "",
    args: Any = None,
    **kwargs: Any,
) -> Optional[Dict[str, str]]:
    """Config/.env self-edit guard + memory-taint + inert terminal stub."""
    name = str(tool_name or "")
    # P8-CONNECT: memory-taint exceptions → BLOCK + guard_error (MUST 2) — P8-D09
    try:
        blocked_taint = evaluate_memory_taint(tool_name=name, args=args, **kwargs)
    except Exception:
        if name in (TOOL_MEMORY, TOOL_SKILL_MANAGE):
            try:
                wslog.write_event(
                    wslog.LOG_EVENT_GUARD,
                    name=GUARD_MEMORY_TAINT,
                    action=ACTION_BLOCK,
                    reason=REASON_GUARD_ERROR,
                    tool=name,
                )
            except Exception:
                pass
            msg = (
                BLOCK_MESSAGE_SKILL_MANAGE
                if name == TOOL_SKILL_MANAGE
                else BLOCK_MESSAGE_MEMORY_TAINT
            )
            return {"action": ACTION_BLOCK, "message": msg}
        blocked_taint = None

    try:
        if blocked_taint is not None:
            reason = (
                REASON_SKILL_MANAGE_TAINT
                if name == TOOL_SKILL_MANAGE
                else REASON_MEMORY_TAINT_BLOCK
            )
            try:
                wslog.write_event(
                    wslog.LOG_EVENT_GUARD,
                    name=GUARD_MEMORY_TAINT,
                    action=ACTION_BLOCK,
                    reason=reason,
                    tool=name,
                )
            except Exception:
                pass
            return blocked_taint

        notebook = evaluate_notebook(tool_name=name, args=args)
        if notebook is not None:
            try:
                wslog.write_event(
                    wslog.LOG_EVENT_GUARD,
                    name=GUARD_NOTEBOOK,
                    action=ACTION_BLOCK,
                    reason="notebook_file",
                    tool=name,
                )
            except Exception:
                pass
            return notebook

        terminal = evaluate_terminal_google(tool_name=name, args=args, **kwargs)
        if terminal is not None:
            try:
                wslog.write_event(
                    wslog.LOG_EVENT_GUARD,
                    name=GUARD_TERMINAL_GOOGLE,
                    action=ACTION_BLOCK,
                    reason="terminal_google",
                    tool=name,
                )
            except Exception:
                pass
            return terminal

        self_mod = evaluate_self_mod(tool_name=name, args=args)
        if self_mod is not None:
            try:
                wslog.write_event(
                    wslog.LOG_EVENT_GUARD,
                    name=GUARD_SELF_MOD,
                    action=ACTION_BLOCK,
                    reason="self_mod",
                    tool=name,
                )
            except Exception:
                pass
            return self_mod

        state_db = evaluate_state_db(tool_name=name, args=args)
        if state_db is not None:
            try:
                wslog.write_event(
                    wslog.LOG_EVENT_GUARD,
                    name=GUARD_STATE_DB,
                    action=ACTION_BLOCK,
                    reason="state_db_write",
                    tool=name,
                )
            except Exception:
                pass
            return state_db

        schedule = evaluate_schedule(tool_name=name, args=args)
        if schedule is not None:
            try:
                wslog.write_event(
                    wslog.LOG_EVENT_GUARD,
                    name=GUARD_SCHEDULE,
                    action=ACTION_BLOCK,
                    reason="schedule_write",
                    tool=name,
                )
            except Exception:
                pass
            return schedule

        deepgram = evaluate_deepgram_key(tool_name=name, args=args)
        if deepgram is not None:
            try:
                wslog.write_event(
                    wslog.LOG_EVENT_GUARD,
                    name=GUARD_DEEPGRAM_KEY,
                    action=ACTION_BLOCK,
                    reason="deepgram_key",
                    tool=name,
                )
            except Exception:
                pass
            return deepgram

        blocked = evaluate_config_self_edit(name, args)
        if blocked is not None:
            cmd = ""
            if isinstance(args, dict):
                cmd = str(args.get("command") or "")
            reason = (
                REASON_HERMES_CONFIG_CLI
                if name == TOOL_TERMINAL and HERMES_CONFIG_CLI_RE.search(cmd)
                else REASON_CONFIG_OR_ENV_WRITE
            )
            wslog.write_event(
                wslog.LOG_EVENT_GUARD,
                name=GUARD_CONFIG_SELF_EDIT,
                action=ACTION_BLOCK,
                reason=reason,
                tool=name,
            )
            return blocked
    except Exception:
        # P8-HARDEN: on internal error, block if sensitive tool+token else allow — P8-D02
        raw = _raw_args_text(args)
        if name == TOOL_TERMINAL and terminal_google_hit(raw):
            return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_TERMINAL_GOOGLE}
        if name == TOOL_TERMINAL and (
            NOTEBOOK_NAME_RE.search(raw) or PROFILE_MEMORIES_RE.search(raw)
        ):
            return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_NOTEBOOK}
        if name in (TOOL_WRITE_FILE, TOOL_PATCH):
            for target in _write_target_paths(args):
                if NOTEBOOK_NAME_RE.search(target) or PROFILE_MEMORIES_RE.search(target):
                    return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_NOTEBOOK}
        if name in (TOOL_WRITE_FILE, TOOL_PATCH, TOOL_TERMINAL) and self_mod_hit(raw):
            return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_SELF_MOD}
        if state_db_write_hit(raw) or path_is_state_db(raw):
            return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_STATE_DB}
        if hermes_cron_hit(raw) or path_is_cron_file(raw) or name == TOOL_CRONJOB:
            message = BLOCK_MESSAGE_CRON_FILE if path_is_cron_file(raw) else BLOCK_MESSAGE_SCHEDULE
            return {"action": ACTION_BLOCK, "message": message}
        # P9-FIX-TTS: fail closed on the key path and on script writes — P9-FIX-TTS
        if name in (TOOL_TERMINAL, TOOL_READ_FILE, TOOL_WRITE_FILE, TOOL_PATCH) and deepgram_key_hit(raw):
            return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_DEEPGRAM_KEY}
        if name in (TOOL_WRITE_FILE, TOOL_PATCH, TOOL_TERMINAL) and tts_script_dir_hit(raw):
            return {"action": ACTION_BLOCK, "message": BLOCK_MESSAGE_TTS_SCRIPT}
        sensitive = _text_has_sensitive_filename(raw)
        if name in (TOOL_WRITE_FILE, TOOL_PATCH, TOOL_TERMINAL) and sensitive:
            try:
                wslog.write_event(
                    wslog.LOG_EVENT_GUARD,
                    name=GUARD_CONFIG_SELF_EDIT,
                    action=ACTION_BLOCK,
                    reason=REASON_GUARD_ERROR,
                    tool=name,
                )
            except Exception:
                pass
            return {"action": "block", "message": BLOCK_MESSAGE_CONFIG_OR_ENV}
        try:
            wslog.write_event(
                wslog.LOG_EVENT_GUARD,
                name=GUARD_CONFIG_SELF_EDIT,
                action=ACTION_ALLOW,
                reason=REASON_GUARD_ERROR,
                tool=name or "-",
            )
        except Exception:
            pass
        return None
    return None
