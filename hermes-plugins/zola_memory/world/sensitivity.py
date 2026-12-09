"""Sensitivity policy keyed by caller and purpose (P11-T3, N-1)."""

from __future__ import annotations

from typing import Optional

# P11-T3: episodes are ordinary by kind; claims carry a stored class.
EPISODE_DEFAULT_CLASS = "ordinary"

_SENSITIVE = frozenset({"sensitive"})
_ORDINARY = frozenset({"ordinary", "personal", "sensitive"})


def item_sensitivity_class(kind: str, stored: Optional[str]) -> Optional[str]:
    if kind == "episode":
        return EPISODE_DEFAULT_CLASS
    return stored


def policy_allows(
    *,
    caller: str,
    purpose: str,
    sensitivity_class: Optional[str],
    policy_ok: bool = True,
) -> bool:
    if not policy_ok:
        if sensitivity_class in _SENSITIVE:
            return False
        if sensitivity_class is None:
            return False
        return sensitivity_class in _ORDINARY
    if sensitivity_class in _SENSITIVE:
        return False
    if purpose == "judgment":
        # N-1: judgment is fail-closed for sensitive only; ordinary recall is allowed.
        if sensitivity_class is None:
            return False
        return True
    if sensitivity_class is None:
        return False
    return True