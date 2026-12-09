"""Read generation for stale-context withholding (P11-T3)."""

from __future__ import annotations

import sqlite3
from typing import Optional

try:
    from .. import forget
    from .. import store
except ImportError:
    import forget
    import store


def current_read_generation(conn: sqlite3.Connection) -> int:
    return forget.get_consolidation_generation(conn)


def is_stale(conn: sqlite3.Connection, generation: Optional[int]) -> bool:
    return store.memory_read_stale(conn, generation)