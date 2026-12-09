"""Single context assembler (P11-T3, DQ-8)."""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set

try:
    from .. import identity
    from .. import log as memlog
    from .. import retrieve
    from .. import store
    from .. import vocabulary
    from . import believed
    from . import generation as read_gen
    from . import sensitivity
    from . import stages
except ImportError:
    import identity
    import log as memlog
    import retrieve
    import store
    import vocabulary
    from world import believed
    from world import generation as read_gen
    from world import sensitivity
    from world import stages

LOG_ASSEMBLE = "zola_memory.assemble"
WHICH_X_STAGE = "identity_ask_which"
PROBABLE_PREFIX = "[Probably about this person, not certain] "


@dataclass
class AssembledItem:
    kind: str
    text: str
    state: str = ""
    reason: str = ""
    source_id: str = ""
    sensitivity_class: str = ""
    provenance_id: str = ""


@dataclass
class AssembleResult:
    generation: int
    items: List[AssembledItem] = field(default_factory=list)
    text: str = ""
    item_count: int = 0
    withheld_sensitive: int = 0


def assemble(
    conn: sqlite3.Connection,
    *,
    caller: str,
    purpose: str,
    query: str,
    budget_chars: int,
    platform: str = "",
    parent_session_id: str = "",
    policy_ok: bool = True,
    resumed_note: str = "",
) -> AssembleResult:
    t0 = time.perf_counter()
    gen = read_gen.current_read_generation(conn)
    items: List[AssembledItem] = []
    withheld = 0

    episode_text, probable_ids = retrieve.retrieve_episodes_for_assembler(
        conn,
        query or "",
        platform=platform,
        parent_session_id=parent_session_id,
        background_judgment=(caller == "background" and purpose == "judgment"),
    )
    if episode_text:
        cls = sensitivity.item_sensitivity_class("episode", None)
        if sensitivity.policy_allows(
            caller=caller, purpose=purpose, sensitivity_class=cls, policy_ok=policy_ok
        ):
            items.append(
                AssembledItem(
                    kind="episode_block",
                    text=episode_text,
                    state="recalled",
                    reason="episode_recall",
                    sensitivity_class=cls or "",
                    provenance_id="episodes",
                )
            )
        else:
            withheld += 1

    if stages.allows_feature(WHICH_X_STAGE):
        mention_count = _candidate_mention_count(conn)
        if mention_count:
            items.append(
                AssembledItem(
                    kind="which_x",
                    text=f"There are {mention_count} unresolved name mentions to clarify.",
                    state="unknown",
                    reason="ambiguous_mention",
                    sensitivity_class="ordinary",
                )
            )

    claim_items, claim_withheld = _claim_items(
        conn, caller=caller, purpose=purpose, policy_ok=policy_ok
    )
    withheld += claim_withheld
    items.extend(claim_items)

    entity_lines = _entity_anchored_lines(conn)
    for line in entity_lines:
        items.append(
            AssembledItem(
                kind="entity_anchor",
                text=line,
                state="unknown",
                reason="derived_off",
                sensitivity_class="ordinary",
            )
        )

    text_parts: List[str] = []
    if resumed_note:
        text_parts.append(resumed_note)
    body = _render_items(items, probable_ids, budget_chars)
    if body:
        text_parts.append(body)
    text = "\n\n".join(text_parts)

    memlog.write_event(
        LOG_ASSEMBLE,
        ok=True,
        caller=caller,
        purpose=purpose,
        item_count=len(items),
        withheld_sensitive=withheld,
        returned_len=len(text),
        generation=gen,
        elapsed_ms=int((time.perf_counter() - t0) * 1000),
    )
    return AssembleResult(
        generation=gen,
        items=items,
        text=text,
        item_count=len(items),
        withheld_sensitive=withheld,
    )


def _render_items(
    items: Sequence[AssembledItem], probable_ids: Set[str], budget: int
) -> str:
    out: List[str] = []
    used = 0
    for item in items:
        chunk = item.text
        if item.kind == "episode_block" and probable_ids:
            chunk = _apply_probable_prefix(chunk, probable_ids)
        if not chunk:
            continue
        if used + len(chunk) + 2 > budget and budget > 0:
            break
        out.append(chunk)
        used += len(chunk) + 2
    return "\n\n".join(out)


def _apply_probable_prefix(block: str, probable_ids: Set[str]) -> str:
    if not probable_ids:
        return block
    return PROBABLE_PREFIX + block


def _claim_items(
    conn: sqlite3.Connection, *, caller: str, purpose: str, policy_ok: bool
) -> tuple[List[AssembledItem], int]:
    items: List[AssembledItem] = []
    withheld = 0
    for predicate in vocabulary.STORED_PREDICATES:
        if not stages.allows(predicate):
            continue
        result = believed.believed(conn, vocabulary.ANCHOR_PRINCIPAL_ID, predicate)
        rows = result if isinstance(result, list) else [result]
        for row in rows:
            cls = sensitivity.item_sensitivity_class(
                "claim", row.get("sensitivity") or "ordinary"
            )
            if not sensitivity.policy_allows(
                caller=caller,
                purpose=purpose,
                sensitivity_class=cls,
                policy_ok=policy_ok,
            ):
                withheld += 1
                continue
            text = _render_claim(row, predicate)
            if not text:
                continue
            items.append(
                AssembledItem(
                    kind="claim",
                    text=text,
                    state=str(row.get("state") or ""),
                    reason=str(row.get("reason") or ""),
                    sensitivity_class=cls or "",
                    provenance_id=",".join(row.get("named") or [])[:80],
                )
            )
    return items, withheld


def _render_claim(row: dict, predicate: str) -> str:
    state = row.get("state") or "unknown"
    reason = row.get("reason") or ""
    value = row.get("value")
    if value is None and not row.get("named"):
        return ""
    core = f"{predicate}: {value!s}" if value is not None else predicate
    if state == "uncertain":
        return f"{core} (uncertain — {reason})"
    if state == "disputed":
        return f"{core} (disputed — {reason})"
    if state == "expired":
        return f"{core} (as of last evidence — {reason})"
    if state == "established":
        return f"{core} ({reason})"
    if state == "ended":
        return f"{core} (ended — {reason})"
    return f"{core} (unknown — {reason})"


def _candidate_mention_count(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM identity_mention_candidates WHERE state = 'open'"
    ).fetchone()
    return int(row[0]) if row else 0


def _entity_anchored_lines(conn: sqlite3.Connection) -> List[str]:
    if not stages.allows("parent_of"):
        return []
    edges = believed.derived(conn, vocabulary.ANCHOR_PRINCIPAL_ID)
    if not edges:
        return []
    lines = []
    for edge in edges:
        token = edge.get("token") or edge.get("predicate") or "related"
        lines.append(f"Related: {token} ({edge.get('state', 'unknown')})")
    return lines