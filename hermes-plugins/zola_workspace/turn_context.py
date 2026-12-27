"""Per-turn context store — keyed only by turn_id (P8-D02 / HD-G1)."""

from __future__ import annotations

import logging
import sys
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

_origin_logger = logging.getLogger("zola_workspace")

# P8-HARDEN: authority TTL; missing/expired = not authorized — P8-D02
AUTHORITY_GRANT_TTL_SECONDS = 900

PLATFORM_TUI = "tui"

# P8-HARDEN: records keyed by turn_id only — no per-session "latest" pointer — P8-D02
_records_by_turn_id: Dict[str, "TurnRecord"] = {}


@dataclass(frozen=True)
class TurnRecord:
    turn_id: str
    task_id: str
    session_id: str
    platform: str
    parent_session_id: str
    user_message: str  # in memory only — never logged or persisted
    created_at: float
    zola_context: int = 0  # 1 when this turn's pre_llm_call returned an injection block


def _origin():
    try:
        from . import origin
    except ImportError:
        import origin  # type: ignore
    return origin


def clear_all_for_tests() -> None:
    """Drop all authority records (simulates restart / fresh module)."""
    _records_by_turn_id.clear()
    # P9-FIX-ARM: a restart drops client-origin tickets with the turn records — P8-D02
    try:
        _origin().clear_for_tests()
    except Exception:
        pass


def _prune_expired(now: Optional[float] = None) -> None:
    """Remove expired authority records so the store stays bounded."""
    # P8-HARDEN: prune on insert — P8-D02
    clock = time.monotonic() if now is None else now
    expired = [
        key
        for key, rec in _records_by_turn_id.items()
        if (clock - rec.created_at) > AUTHORITY_GRANT_TTL_SECONDS
    ]
    for key in expired:
        _records_by_turn_id.pop(key, None)


def record_pre_llm_call(
    *,
    turn_id: str,
    task_id: str = "",
    session_id: str = "",
    platform: str = "",
    parent_session_id: str = "",
    user_message: str = "",
    zola_context: int = 0,
) -> None:
    """Store this turn's record. Keyed only by turn_id. Prunes expired entries first."""
    # P8-HARDEN: turn_id is the sole join key (TUI task_id == session_key) — P8-D02
    tid = str(turn_id or "")
    now = time.monotonic()
    _prune_expired(now)
    message = user_message if isinstance(user_message, str) else ""
    try:
        from . import loops
    except ImportError:
        import loops  # type: ignore
    loops.note_turn(str(session_id or ""), message)
    if not tid:
        return
    _records_by_turn_id[tid] = TurnRecord(
        turn_id=tid,
        task_id=str(task_id or ""),
        session_id=str(session_id or ""),
        platform=str(platform or ""),
        parent_session_id=str(parent_session_id or ""),
        user_message=user_message if isinstance(user_message, str) else "",
        created_at=now,
        zola_context=1 if zola_context else 0,
    )


def get_record(turn_id: str) -> Optional[TurnRecord]:
    """Return the record for turn_id if present and not expired; else None."""
    tid = str(turn_id or "")
    if not tid:
        return None
    rec = _records_by_turn_id.get(tid)
    if rec is None:
        return None
    if (time.monotonic() - rec.created_at) > AUTHORITY_GRANT_TTL_SECONDS:
        # P8-HARDEN: expiry only removes authority — P8-D02
        _records_by_turn_id.pop(tid, None)
        return None
    return rec


def current_turn_id_from_context() -> str:
    """Read the Hermes observability ContextVar bound around tool dispatch."""
    try:
        from tools.approval_context import _approval_turn_id

        return str(_approval_turn_id.get() or "")
    except Exception:
        return ""


def log_origin_unresolved(path: str, reason: str) -> None:
    """WARN for a failed origin resolution. path and reason only.

    No message text and no token.
    """
    # P9-STORE: a silent empty origin is how the four-day miss hid — P8-D02
    try:
        _origin_logger.warning("origin_unresolved path=%s reason=%s", path, reason)
    except Exception:
        pass


def resolve_turn_from_permit(message_text: str) -> Optional[str]:
    """Turn id for the one unexpired sync permit matching this text, or None.

    Non-consuming. Zero or several matches fail closed. is_brian_turn is the
    only origin judge after the unique match.
    """
    # P9-STORE: on_turn_start and retrieve run after the pre_llm worker returns — P8-D02
    message = message_text if isinstance(message_text, str) else ""
    try:
        ids = list(_origin().unexpired_sync_turn_ids(message))
    except Exception:
        log_origin_unresolved("permit", "lookup_error")
        return None
    if len(ids) != 1:
        log_origin_unresolved("permit", "zero" if len(ids) == 0 else "several")
        return None
    tid = ids[0]
    if not is_brian_turn(tid):
        log_origin_unresolved("permit", "not_brian")
        return None
    return tid


def _log_brian_block(reason: str) -> None:
    """One reason code for a branch that used to return False with no line."""
    try:
        _origin_logger.warning("brian_turn reason=%s", reason)
    except Exception:
        pass


def brian_turn_block_reason(turn_id: Optional[str] = None) -> str:
    """Empty string when this turn may write. Otherwise a reason code.

    A missing argument reads the tool ContextVar. forget_memory does not set
    that variable; callers that have the turn id pass it in.
    """
    # P8-HARDEN: "this turn" means the approved turn_id correlation only — P8-D02
    tid = str(turn_id or "") if turn_id is not None else current_turn_id_from_context()
    if not tid:
        _log_brian_block("empty_turn_id")
        return "empty_turn_id"
    rec = get_record(tid)
    if rec is None:
        _log_brian_block("no_turn_record")
        return "no_turn_record"
    if (rec.platform or "").lower() != PLATFORM_TUI:
        _log_brian_block("platform")
        return "platform"
    if rec.parent_session_id:
        _log_brian_block("parent_session")
        return "parent_session"
    # P9-FIX-ARM: tui + empty parent is not origin; the prompt.submit ticket is — P8-D02
    try:
        reason = _origin().refusal_reason(tid)
    except Exception:
        reason = "origin_check_error"
    if reason:
        try:
            _origin().log_refuse(reason, tid)
        except Exception:
            pass
        return str(reason)
    return ""


# P11-T7: this hook consumes the ticket, then runs memory recall. Not directory order.
RECALL_OWNER = True


def _recall_once(kwargs):
    """The same owner the memory hook calls. Nothing is kept for the next turn."""
    for name, mod in list(sys.modules.items()):
        if str(name).split(".")[-1] != "command_forward":
            continue
        recall = getattr(mod, "recall_once", None)
        if not callable(recall):
            continue
        try:
            result = recall(**kwargs)
        except Exception:
            continue
        if isinstance(result, dict):
            text = str(result.get("context") or "")
        elif isinstance(result, str):
            text = result
        else:
            text = ""
        if text.strip():
            return {"context": text}
    return None


def is_user_turn(turn_id: Optional[str] = None) -> bool:
    """True only for this exact turn_id, platform tui, empty parent, unexpired."""
    return is_brian_turn(turn_id)


def is_brian_turn(turn_id: Optional[str] = None) -> bool:
    """True only for this exact turn_id, platform tui, empty parent, unexpired.

    Missing, stale, mismatched, or absent key → False. No session/latest fallback.
    """
    return brian_turn_block_reason(turn_id) == ""


def pre_llm_call_hook(**kwargs: Any) -> None:
    """Hermes pre_llm_call: store turn context; re-mark tip after compression."""
    session_id = str(kwargs.get("session_id") or "")
    task_id = str(kwargs.get("task_id") or "")
    try:
        record_pre_llm_call(
            turn_id=str(kwargs.get("turn_id") or ""),
            task_id=task_id,
            session_id=session_id,
            platform=str(kwargs.get("platform") or ""),
            parent_session_id=str(kwargs.get("parent_session_id") or ""),
            user_message=kwargs.get("user_message") if isinstance(kwargs.get("user_message"), str) else "",
        )
    except Exception:
        pass
    # P9-FIX-ARM: bind the ticket before send authorization; a miss fails closed — P8-D02
    try:
        reason = _origin().consume_for_hook(
            str(kwargs.get("turn_id") or ""),
            kwargs.get("user_message") if isinstance(kwargs.get("user_message"), str) else "",
        )
        if reason:
            _origin().log_refuse(reason, str(kwargs.get("turn_id") or ""))
    except Exception:
        try:
            _origin().log_refuse("origin_check_error", str(kwargs.get("turn_id") or ""))
        except Exception:
            pass
    # P9-RANK: the ranker sees this turn on its own thread — P9-D08
    try:
        try:
            from . import ranker
        except ImportError:
            import ranker
        ranker.note_turn_started()
    except Exception:
        pass
    # P8-SEND: authorization is created here only, and only for a reviewed draft — P8-D02
    try:
        try:
            from . import send_gate
        except ImportError:
            import send_gate  # type: ignore
        send_gate.on_pre_llm_call(
            session_id=session_id,
            turn_id=str(kwargs.get("turn_id") or ""),
            user_message=kwargs.get("user_message") if isinstance(kwargs.get("user_message"), str) else "",
        )
    except Exception:
        pass
    # P8-CONNECT: post-compression tip inherits taint via lineage; also re-mark tip — P8-D09
    try:
        from . import taint
    except ImportError:
        try:
            import taint  # type: ignore
        except Exception:
            taint = None  # type: ignore
    try:
        if taint is not None and taint.is_tainted(session_id=session_id or None, task_id=task_id or None):
            if session_id:
                taint.mark_tainted(session_id, task_id=task_id or None)
    except Exception:
        pass
    # P9-SURFACE: after the ticket is consumed and the ranker has seen the turn — P9-D10
    try:
        try:
            from . import surface
        except ImportError:
            import surface  # type: ignore
        block = surface.pre_llm_call_hook(**kwargs)
    except Exception:
        block = None
    # P11-T4: her opener is hook context. The flag marks the turn; it is not user_message.
    if block:
        tid = str(kwargs.get("turn_id") or "")
        rec = _records_by_turn_id.get(tid)
        if rec is not None:
            _records_by_turn_id[tid] = TurnRecord(
                turn_id=rec.turn_id,
                task_id=rec.task_id,
                session_id=rec.session_id,
                platform=rec.platform,
                parent_session_id=rec.parent_session_id,
                user_message=rec.user_message,
                created_at=rec.created_at,
                zola_context=1,
            )
    recalled = _recall_once(kwargs)
    extra = ""
    if isinstance(recalled, dict):
        extra = str(recalled.get("context") or "")
    elif isinstance(recalled, str):
        extra = recalled
    if extra:
        if isinstance(block, dict):
            base = str(block.get("context") or "")
        else:
            base = str(block or "")
        combined = "\n\n".join(part for part in (base, extra) if part)
        return {"context": combined}
    return block or None


# P9-SURFACE: load surface (and its config binding) at import, before any test patches get_hermes_home — P9-D10
try:
    from . import surface as _surface_at_import  # noqa: F401
except ImportError:
    import surface as _surface_at_import  # type: ignore  # noqa: F401
