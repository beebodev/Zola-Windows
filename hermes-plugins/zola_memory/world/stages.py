"""Stage table. Every predicate is off. Tests opt in through the harness."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

try:
    from .. import vocabulary
except ImportError:
    import vocabulary

# P11-T2: nothing is switched on. STAGE_SWITCHES stays empty so the zero-caller check holds.
PREDICATE_STAGE = {
    predicate: None
    for predicate in vocabulary.STORED_PREDICATES + vocabulary.CONDITIONS
}

_HARNESS: ContextVar = ContextVar("p11_t2_stage_harness", default=frozenset())


@contextmanager
def use_harness(predicates):
    """Test-only. Production code must not call this."""
    token = _HARNESS.set(frozenset(predicates))
    try:
        yield
    finally:
        _HARNESS.reset(token)


def allows(predicate: str) -> bool:
    if predicate in _HARNESS.get():
        return True
    return PREDICATE_STAGE.get(predicate) is not None


def allows_feature(feature: str) -> bool:
    """Non-predicate features (e.g. identity ask) are harness-only in T3."""
    return feature in _HARNESS.get()
