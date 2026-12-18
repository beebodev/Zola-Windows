"""The message he just sent, and the one before it. She does not supply either."""

from __future__ import annotations

_CURRENT: dict = {}
_PREVIOUS: dict = {}


def note(session_id: str, message: str) -> None:
    """Remember this turn's message. A repeat does not move the previous one."""
    session_id = str(session_id or "")
    message = str(message or "")
    if not session_id or not message:
        return
    prior = _CURRENT.get(session_id, "")
    if message == prior:
        return
    _PREVIOUS[session_id] = prior
    _CURRENT[session_id] = message


def previous(session_id: str) -> str:
    return str(_PREVIOUS.get(str(session_id or ""), "") or "")


def clear_for_tests() -> None:
    _CURRENT.clear()
    _PREVIOUS.clear()
