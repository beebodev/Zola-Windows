"""Closed caller and purpose registry for read_context (P11-T3)."""

from __future__ import annotations

from typing import Optional, Tuple

# P11-T3: only these pairs may read; recall_tool is registered but has no pair in T3.
ALLOWED_PAIRS = frozenset(
    {
        ("hermes_turn", "conversation"),
        ("background", "judgment"),
    }
)

KNOWN_CALLERS = frozenset({c for c, _ in ALLOWED_PAIRS})
KNOWN_PURPOSES = frozenset({p for _, p in ALLOWED_PAIRS})


def pair_allowed(caller: str, purpose: str) -> bool:
    return (str(caller or ""), str(purpose or "")) in ALLOWED_PAIRS


def refuse_pair(caller: str, purpose: str) -> Tuple[bool, Optional[str]]:
    caller_s = str(caller or "")
    purpose_s = str(purpose or "")
    if not caller_s or caller_s not in KNOWN_CALLERS:
        return True, "unknown_caller"
    if not purpose_s or purpose_s not in KNOWN_PURPOSES:
        return True, "unknown_purpose"
    if not pair_allowed(caller_s, purpose_s):
        return True, "pair_not_allowed"
    return False, None