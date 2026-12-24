"""Stage table. Stage 1 predicates are on. Tests may still opt in through the harness."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

try:
    from .. import vocabulary
except ImportError:
    import vocabulary

# Stage 1: family, ownership, use, and vehicle condition. leases stays off; lease and rent are uses.
_STAGE_ONE = frozenset({
    "parent_of", "partner_of", "owns", "uses", "running_state", "in_shop",
})
PREDICATE_STAGE = {
    predicate: (1 if predicate in _STAGE_ONE else None)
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
