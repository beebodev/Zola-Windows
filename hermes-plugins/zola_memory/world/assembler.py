"""Single context assembler (P11-T3, DQ-8)."""

from __future__ import annotations

import json
import re
import sqlite3
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set

try:
    from .. import forget
    from .. import identity
    from .. import log as memlog
    from .. import retrieve
    from .. import store
    from .. import time_context
    from .. import vocabulary
    from . import believed
    from . import generation as read_gen
    from . import sensitivity
    from . import stages
except ImportError:
    import forget
    import identity
    import log as memlog
    import retrieve
    import store
    import time_context
    import vocabulary
    from world import believed
    from world import generation as read_gen
    from world import sensitivity
    from world import stages

LOG_ASSEMBLE = "zola_memory.assemble"
# Appended to the user message by Hermes. Bare lines there look like what he just said.
NOTES_HEADING = (
    "[Background from earlier. Already kept. Not his current message.]"
)
EPISODE_HEADING = (
    "[Past conversation. Not a saved note. A save he asks for now still goes ahead.]"
)
RECALL_BANNER = NOTES_HEADING
WHICH_X_STAGE = "identity_ask_which"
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
    turn_id: str = "",
    policy_ok: bool = True,
    resumed_note: str = "",
    session_id: str = "",
) -> AssembleResult:
    t0 = time.perf_counter()
    gen = read_gen.current_read_generation(conn)
    items: List[AssembledItem] = []
    withheld = 0

    episode_text, _probable_ids = retrieve.retrieve_episodes_for_assembler(
        conn,
        query or "",
        platform=platform,
        parent_session_id=parent_session_id,
        turn_id=turn_id or "",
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

    try:
        from . import save_gate
    except ImportError:
        from world import save_gate
    pending = save_gate.take_ask(conn)
    if pending:
        items.append(
            AssembledItem(
                kind="which_x",
                text="Ask once: %s" % pending,
                state="unknown",
                reason="which_vehicle",
                sensitivity_class="ordinary",
            )
        )

    claim_items, claim_withheld = _claim_items(
        conn,
        caller=caller,
        purpose=purpose,
        query=query or "",
        policy_ok=policy_ok,
        episode_text=episode_text or "",
        session_id=session_id or "",
    )
    withheld += claim_withheld
    items.extend(claim_items)
    pronoun = _pronoun_referent(conn, query or "", session_id)
    note_items, note_withheld = _notebook_items(
        conn,
        caller=caller,
        purpose=purpose,
        query=query or "",
        policy_ok=policy_ok,
        referent=pronoun.get("name") or "",
    )
    withheld += note_withheld
    items.extend(note_items)
    for name in dict.fromkeys(_named_people(conn, query or "")):
        if _about_the_speaker(conn, query or ""):
            break
        if _person_set_aside(conn, name):
            continue
        same = conn.execute(
            "SELECT COUNT(*) FROM entities WHERE status = 'active' AND kind = 'person' AND name = ?",
            (name,),
        ).fetchone()[0]
        if int(same or 0) > 1:
            items.append(
                AssembledItem(
                    kind="which_x",
                    text=_shared_name_ask(conn, name),
                    state="unknown",
                    reason="ambiguous_name",
                    sensitivity_class="ordinary",
                )
            )
            break
        said = _said_pronoun(conn, name)
        if said:
            items.append(
                AssembledItem(
                    kind="entity_anchor",
                    text="%s — %s" % (name, said),
                    state="recalled",
                    reason="said_pronoun",
                    sensitivity_class="ordinary",
                )
            )
    if pronoun.get("ask"):
        items.append(
            AssembledItem(
                kind="which_x",
                text="More than one person matches. Name each one, or ask which.",
                state="unknown",
                reason="ambiguous_pronoun",
                sensitivity_class="ordinary",
            )
        )
    elif pronoun.get("name"):
        items.append(
            AssembledItem(
                kind="entity_anchor",
                text="He means %s." % pronoun["name"] if _he_pronoun(query or "") else "She means %s." % pronoun["name"],
                state="recalled",
                reason="clear_pronoun",
                sensitivity_class="ordinary",
            )
        )
        for line in _facts_for_name(conn, pronoun["name"]):
            items.append(
                AssembledItem(
                    kind="entity_anchor",
                    text=line,
                    state="recalled",
                    reason="clear_pronoun",
                    sensitivity_class="ordinary",
                )
            )

    read_gen.invoke_assemble_mid_hook(conn)
    if read_gen.is_stale(conn, gen):
        return AssembleResult(
            generation=read_gen.current_read_generation(conn),
            items=[],
            text="",
            item_count=0,
            withheld_sensitive=withheld,
        )

    entity_lines = _entity_anchored_lines(conn, query)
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
    body = _recall_text(items, budget_chars)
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


def _recall_text(items: Sequence[AssembledItem], budget: int) -> str:
    """Notes and episodes get separate headings. Only notes are called kept."""
    groups: List[tuple] = []
    kind = ""
    bucket: List[AssembledItem] = []

    def flush() -> None:
        if bucket:
            groups.append((kind, list(bucket)))

    for item in items:
        group = (
            "episode" if item.kind == "episode_block"
            else "note" if item.kind == "notebook"
            else "other"
        )
        if group != kind:
            flush()
            bucket = []
            kind = group
        bucket.append(item)
    flush()
    out: List[str] = []
    used = 0
    for group, rows in groups:
        room = budget - used if budget > 0 else 0
        body = _render_items(rows, room if budget > 0 else 0)
        if not body:
            continue
        if group == "episode":
            chunk = EPISODE_HEADING + "\n" + body
        elif group == "note":
            chunk = NOTES_HEADING + "\n" + body
        else:
            chunk = body
        if budget > 0 and used + len(chunk) > budget and out:
            break
        out.append(chunk)
        used += len(chunk) + 2
    return "\n\n".join(out)


def _render_items(items: Sequence[AssembledItem], budget: int) -> str:
    out: List[str] = []
    used = 0
    for item in items:
        chunk = item.text
        if not chunk:
            continue
        if used + len(chunk) + 2 > budget and budget > 0:
            break
        out.append(chunk)
        used += len(chunk) + 2
    return "\n\n".join(out)


def _subjects_for_query(conn: sqlite3.Connection, query: str, session_id: str = "") -> List[str]:
    subjects = [vocabulary.ANCHOR_PRINCIPAL_ID]
    text = (query or "").strip().lower()
    if not text:
        return subjects
    pronoun = _pronoun_referent(conn, query or "", session_id)
    if pronoun.get("name"):
        row = conn.execute(
            "SELECT id FROM entities WHERE status = 'active' AND kind = 'person' AND name = ?",
            (pronoun["name"],),
        ).fetchone()
        if row is not None:
            subjects.append(str(row[0]))
            subjects.extend(_vehicles_of(conn, str(row[0])))
    named = []
    shared = [] if _about_the_speaker(conn, query) else _shared_names(conn, query)
    for row in conn.execute("SELECT id, name, kind FROM entities"):
        name = str(row[1] or "").lower()
        if name and _name_said(name, text):
            if str(row[2] or "") == "person" and str(row[1] or "") in shared:
                continue
            subjects.append(str(row[0]))
            if str(row[2] or "") == "person":
                named.append(str(row[0]))
    for person_id in named:
        subjects.extend(_vehicles_of(conn, person_id))
    subjects.extend(_vehicles_named_in(conn, text))
    return list(dict.fromkeys(subjects))


def _name_said(name: str, text: str) -> bool:
    try:
        from . import notebook
    except ImportError:
        from world import notebook
    return notebook.name_spoken(name, text)


def _vehicles_named_in(conn: sqlite3.Connection, text: str) -> List[str]:
    """A car named by its own word, when only one car has that word."""
    try:
        from . import bound
    except ImportError:
        from world import bound
    heads: Dict[str, List[str]] = {}
    for row in conn.execute(
        "SELECT id, name FROM entities WHERE status = 'active' AND kind = 'vehicle'"
    ):
        bare = " ".join(
            part
            for part in str(row[1] or "").casefold().split()
            if part not in {"a", "an", "the", "my", "his", "her"}
        )
        parts = bare.split()
        if not parts:
            continue
        if parts[-1] in {name.casefold() for name in bound._SKIP_NAME}:
            continue
        heads.setdefault(parts[-1], []).append(str(row[0]))
        if bare and _name_said(bare, text):
            heads.setdefault(bare, []).append(str(row[0]))
    found = []
    for head, ids in heads.items():
        unique = list(dict.fromkeys(ids))
        if len(unique) == 1 and _name_said(head, text):
            found.append(unique[0])
    return found


def _vehicles_of(conn: sqlite3.Connection, person_id: str) -> List[str]:
    found = []
    moment = time_context.capture_now()
    for predicate in ("owns", "uses"):
        if not stages.allows(predicate):
            continue
        held = believed.believed(conn, person_id, predicate, at=moment)
        rows = held if isinstance(held, list) else [held]
        for row in rows:
            if not isinstance(row, dict):
                continue
            if str(row.get("reason") or "") in {"ended", "no_evidence"}:
                continue
            if str(row.get("state") or "") == "ended":
                continue
            vehicle_id = _claim_object_id(conn, row)
            if vehicle_id:
                found.append(vehicle_id)
    return found


def _shared_name_ask(conn: sqlite3.Connection, name: str) -> str:
    """Name each person who shares the name, so the question can ask which."""
    labels = []
    for row in conn.execute(
        "SELECT id FROM entities WHERE status = 'active' AND kind = 'person' AND name = ?",
        (name,),
    ):
        labels.append(_person_role(conn, str(row[0]), name))
    if labels:
        return "More than one person matches: " + "; ".join(labels) + ". Name each one, or ask which."
    return "More than one person matches. Name each one, or ask which."


def _person_role(conn: sqlite3.Connection, entity_id: str, name: str) -> str:
    parent = conn.execute(
        "SELECT 1 FROM claims WHERE predicate = 'parent_of' AND object_entity_id = ? "
        "AND record_state = 'active' AND (valid_to IS NULL OR valid_to = '')",
        (entity_id,),
    ).fetchone()
    if parent is not None:
        return name + ", your son"
    try:
        from . import notebook
    except ImportError:
        from world import notebook
    for row in conn.execute(
        "SELECT text FROM notebook_entries WHERE record_state = 'active'"
    ):
        text = str(row[0] or "")
        if name and notebook.name_spoken(name, text) and "brother" in text.casefold():
            return name + ", your brother"
    return name


_HE_SAID = frozenset({
    "son", "brother", "husband", "father", "dad", "nephew", "boyfriend",
    "father-in-law",
})
_SHE_SAID = frozenset({
    "daughter", "sister", "wife", "mother", "mom", "mum", "niece", "girlfriend",
    "mother-in-law",
})
_SAID_WORD = re.compile(r"[A-Za-z]+(?:-[A-Za-z]+)?")


def _person_set_aside(conn: sqlite3.Connection, name: str) -> bool:
    """True when every stored person with this name is archived."""
    if not name:
        return False
    try:
        from . import notebook
    except ImportError:
        from world import notebook
    archived = notebook._archived_ids(conn)
    rows = conn.execute(
        "SELECT id FROM entities WHERE status = 'active' AND kind = 'person' AND name = ?",
        (name,),
    ).fetchall()
    if not rows:
        return False
    return all(str(row[0]) in archived for row in rows)


def _said_pronoun(conn: sqlite3.Connection, name: str) -> str:
    """The pronoun that follows from what he said about this person."""
    if not name or _person_set_aside(conn, name):
        return ""
    same = conn.execute(
        "SELECT COUNT(*) FROM entities WHERE status = 'active' AND kind = 'person' AND name = ?",
        (name,),
    ).fetchone()[0]
    if int(same or 0) != 1:
        return ""
    try:
        from . import notebook
    except ImportError:
        from world import notebook
    he = False
    she = False
    for row in conn.execute(
        "SELECT text, source_party_id FROM notebook_entries WHERE record_state = 'active'"
    ):
        party = str(row[1] or "")
        if party and party != vocabulary.ANCHOR_PRINCIPAL_ID:
            continue
        text = str(row[0] or "")
        if not notebook.name_spoken(name, text):
            continue
        words = set()
        for token in _SAID_WORD.findall(text.casefold()):
            words.add(token)
        if words & _HE_SAID:
            he = True
        if words & _SHE_SAID:
            she = True
    if he and not she:
        return "he"
    if she and not he:
        return "she"
    return ""


def _named_with_pronoun(conn: sqlite3.Connection, name: str) -> str:
    said = _said_pronoun(conn, name)
    if said:
        return "%s — %s" % (name, said)
    return name


def _shared_names(conn: sqlite3.Connection, query: str) -> List[str]:
    shared = []
    for name in dict.fromkeys(_named_people(conn, query)):
        count = conn.execute(
            "SELECT COUNT(*) FROM entities WHERE status = 'active' AND kind = 'person' AND name = ?",
            (name,),
        ).fetchone()[0]
        if int(count or 0) > 1:
            shared.append(name)
    return shared


def _about_the_speaker(conn: sqlite3.Connection, query: str) -> bool:
    """A question about him, not about a person whose name happens to appear."""
    text = (query or "").strip().lower()
    words = set(text.replace("'", " ").split())
    if "my" not in words:
        return False
    if words & {"son", "daughter", "child", "kid", "brother", "sister"}:
        return False
    if _vehicles_named_in(conn, text):
        return False
    return True


def _named_people(conn: sqlite3.Connection, query: str) -> List[str]:
    text = (query or "").strip().lower()
    if not text:
        return []
    found = []
    for row in conn.execute("SELECT name, kind FROM entities WHERE status = 'active'"):
        name = str(row[0] or "")
        if str(row[1] or "") == "person" and name and _name_said(name, text):
            found.append(name)
    return found


def _kinship_query(query: str) -> bool:
    q = (query or "").lower()
    return any(token in q for token in ("son", "daughter", "child", "kid"))


def _claim_items(
    conn: sqlite3.Connection,
    *,
    caller: str,
    purpose: str,
    query: str,
    policy_ok: bool,
    episode_text: str = "",
    session_id: str = "",
) -> tuple[List[AssembledItem], int]:
    items: List[AssembledItem] = []
    withheld = 0
    predicates = list(vocabulary.STORED_PREDICATES) + list(vocabulary.CONDITIONS)
    kinship = _kinship_query(query)
    moment = time_context.capture_now()
    for subject_id in _subjects_for_query(conn, query, session_id):
        for predicate in predicates:
            if not stages.allows(predicate):
                continue
            if kinship and predicate == "parent_of" and subject_id == vocabulary.ANCHOR_PRINCIPAL_ID:
                continue
            result = believed.believed(conn, subject_id, predicate, at=moment)
            rows = result if isinstance(result, list) else [result]
            if not isinstance(rows, list):
                rows = [rows] if rows else []
            for row in rows:
                if not isinstance(row, dict):
                    continue
                if str(row.get("reason") or "") == "no_evidence":
                    continue
                object_id = _claim_object_id(conn, row)
                if forget.claim_withheld(
                    conn,
                    subject_id,
                    predicate,
                    str(row.get("sensitivity") or ""),
                    object_id,
                    str(row.get("source_party_id") or ""),
                ):
                    continue
                cls = sensitivity.item_sensitivity_class("claim", row.get("sensitivity"))
                if not sensitivity.policy_allows(
                    caller=caller,
                    purpose=purpose,
                    sensitivity_class=cls,
                    policy_ok=policy_ok,
                ):
                    withheld += 1
                    continue
                value = row.get("value")
                if episode_text and value is not None and str(value) in episode_text:
                    continue
                if (
                    predicate == "running_state"
                    and (str(row.get("state") or "") == "ended" or str(row.get("reason") or "") == "ended")
                    and _report_open_elsewhere(conn, subject_id, str(row.get("value") or ""))
                ):
                    continue
                text = _render_claim(conn, row, predicate, subject_id)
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


_ENTITY_ID = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def _claim_object_id(conn: sqlite3.Connection, row: dict) -> str:
    named = str(row.get("object_entity_id") or "")
    if named:
        return named
    value = str(row.get("value") or "")
    if not value:
        return ""
    found = conn.execute("SELECT id FROM entities WHERE id = ?", (value,)).fetchone()
    return str(found[0]) if found else ""


def _vehicle_head(name: str) -> str:
    bare = " ".join(
        part for part in str(name or "").casefold().split()
        if part not in {"a", "an", "the", "my", "his", "her"}
    )
    parts = bare.split()
    return parts[-1] if parts else ""


def _shown_running_value(conn: sqlite3.Connection, subject_id: str, value) -> str:
    """A moved report is about the car it is on. The words that were said stay."""
    shown = _shown_claim_value(conn, value)
    vehicle = _entity_name(conn, subject_id)
    head = _vehicle_head(vehicle)
    if not shown or not head:
        return shown
    words = set(shown.casefold().replace("'", " ").split())
    if head in words:
        return shown
    other = _other_vehicle_phrase(conn, shown, subject_id)
    if other:
        return _replace_phrase(shown, other, head)
    return shown


def _other_vehicle_phrase(conn: sqlite3.Connection, text: str, subject_id: str) -> str:
    words = set(str(text or "").casefold().replace("'", " ").split())
    found = ""
    for row in conn.execute(
        "SELECT id, name FROM entities WHERE status = 'active' AND kind = 'vehicle'"
    ):
        if str(row[0]) == str(subject_id):
            continue
        name = str(row[1] or "")
        head = _vehicle_head(name)
        if head and head in words:
            if found:
                return ""
            found = head
    return found


def _replace_phrase(text: str, head: str, vehicle: str) -> str:
    parts = str(text or "").split()
    out = []
    replaced = False
    for part in parts:
        bare = part.strip(".,!?;:").casefold()
        if not replaced and bare == head:
            out.append(vehicle)
            replaced = True
        elif replaced and bare in {"a", "an", "the"}:
            continue
        else:
            out.append(part)
    return " ".join(out)


def _report_open_elsewhere(conn: sqlite3.Connection, subject_id: str, value: str) -> bool:
    folded = " ".join(str(value or "").casefold().split())
    if not folded:
        return False
    moment = time_context.capture_now()
    for row in conn.execute(
        "SELECT id FROM entities WHERE status = 'active' AND kind = 'vehicle'"
    ):
        if str(row[0]) == str(subject_id):
            continue
        held = believed.believed(conn, str(row[0]), "running_state", at=moment)
        rows = held if isinstance(held, list) else [held]
        for item in rows:
            if not isinstance(item, dict):
                continue
            if str(item.get("reason") or "") in {"ended", "no_evidence"}:
                continue
            if str(item.get("state") or "") == "ended":
                continue
            values = []
            if item.get("value"):
                values.append(str(item.get("value") or ""))
            for side in item.get("disputed_sides") or []:
                values.append(str(side.get("value") or ""))
            if any(" ".join(part.casefold().split()) == folded for part in values if part):
                return True
    return False


def _shown_claim_value(conn: sqlite3.Connection, value) -> str:
    text = "" if value is None else str(value)
    if not text:
        return ""
    name = _entity_name(conn, text)
    if name:
        kind = conn.execute("SELECT kind FROM entities WHERE id = ?", (text,)).fetchone()
        if kind and str(kind[0] or "") == "person":
            return _named_with_pronoun(conn, name)
        return name
    if _ENTITY_ID.match(text):
        return ""
    return text


def _render_claim(conn: sqlite3.Connection, row: dict, predicate: str, subject_id: str = "") -> str:
    state = row.get("state") or "unknown"
    reason = row.get("reason") or ""
    value = row.get("value")
    if value is None and not row.get("named"):
        return ""
    if predicate in {"running_state", "in_shop"}:
        shown = _shown_running_value(conn, subject_id, value) if value is not None else ""
    else:
        shown = _shown_claim_value(conn, value) if value is not None else ""
    if value is not None and not shown:
        return ""
    vehicle = ""
    if predicate in {"running_state", "in_shop"} and subject_id:
        vehicle = _entity_name(conn, subject_id)
    if vehicle and shown:
        core = f"{predicate} of {vehicle}: {shown}"
    elif vehicle:
        core = f"{predicate} of {vehicle}"
    else:
        core = f"{predicate}: {shown}" if shown else predicate
    channel = str(row.get("channel") or "").strip()
    observed = str(row.get("observed_at") or "").strip()
    if state == "disputed":
        sides = row.get("disputed_sides") or []
        side_bits = []
        for side in sides:
            if predicate in {"running_state", "in_shop"}:
                shown_side = _shown_running_value(conn, subject_id, side.get("value"))
            else:
                shown_side = _shown_claim_value(conn, side.get("value"))
            channel_side = str(side.get("channel") or "").strip()
            observed_side = str(side.get("observed_at") or "").strip()
            party = str(side.get("source_party_id") or "")
            who_side = ""
            if party and party != vocabulary.ANCHOR_PRINCIPAL_ID:
                who_side = _named_with_pronoun(conn, _entity_name(conn, party))
            bits = [part for part in (shown_side, who_side, channel_side, observed_side) if part]
            if bits:
                side_bits.append(", ".join(bits))
        if side_bits:
            if vehicle:
                core = f"{predicate} of {vehicle}: {'; '.join(side_bits)}"
            else:
                core = f"{predicate}: {'; '.join(side_bits)}"
        return f"{core} (these reports do not agree)"
    party = str(row.get("source_party_id") or "")
    who = ""
    if party and party != vocabulary.ANCHOR_PRINCIPAL_ID:
        who = _named_with_pronoun(conn, _entity_name(conn, party))
    if who and channel and observed:
        core = f"{core} — {who}, {channel}, {observed}"
    elif channel and observed:
        core = f"{core} — {channel}, {observed}"
    if predicate == "parent_of" and state == "uncertain":
        return core
    if state == "ended" or reason == "ended":
        return f"{core} (ended)"
    if state == "uncertain" and str(reason).startswith("no_news"):
        return f"{core} (unknown whether this is still so)"
    if state == "uncertain":
        return core
    if state == "expired":
        return f"{core} (as of last evidence)"
    if state == "established":
        return core
    return core


def _he_pronoun(query: str) -> bool:
    try:
        from . import bound
    except ImportError:
        from world import bound
    words = bound.words(query)
    return bool(words) and words[0] in {"he", "him", "his"}


def _query_pronoun(query: str) -> bool:
    try:
        from . import bound
    except ImportError:
        from world import bound
    words = set(bound.words(query))
    return bool(words & {"he", "she", "him", "her", "his"})


def _previous_row(conn, session_id: str):
    if not session_id:
        return None
    try:
        return conn.execute(
            "SELECT user_text, assistant_text FROM pending_turns "
            "WHERE session_id = ? ORDER BY turn_index DESC LIMIT 1",
            (session_id,),
        ).fetchone()
    except sqlite3.Error:
        return None


def _previous_exchange(conn, session_id: str) -> str:
    row = _previous_row(conn, session_id)
    if row is None:
        return ""
    return (str(row["user_text"] or "") + "\n" + str(row["assistant_text"] or "")).strip()


def _known_people(conn, names: list) -> list:
    found = []
    for name in names:
        row = conn.execute(
            "SELECT id FROM entities WHERE name = ? LIMIT 1",
            (name,),
        ).fetchone()
        if row is not None and name not in found:
            found.append(name)
    return found


_QUESTION_WORDS = frozenset({"what", "who", "where", "when", "why", "how", "which"})


def _line_people(bound, text: str) -> list:
    return [name for name in bound._people(text) if name.casefold() not in _QUESTION_WORDS]


def _pronoun_referent(conn, query: str, session_id: str) -> dict:
    """One person named in the line just before. Two people ask once."""
    if not _query_pronoun(query):
        return {}
    try:
        from . import bound
    except ImportError:
        from world import bound
    row = _previous_row(conn, session_id)
    if row is None:
        return {}
    said = str(row["user_text"] or "")
    said_people = _line_people(bound, said)
    if len(said_people) > 1:
        return {"ask": True}
    people = _known_people(conn, said_people)
    if len(people) == 1:
        return {"name": people[0]}
    reply = str(row["assistant_text"] or "")
    reply_people = _line_people(bound, reply)
    if len(reply_people) > 1:
        return {"ask": True}
    named = _known_people(conn, reply_people)
    if len(named) == 1:
        return {"name": named[0]}
    return {}


def _facts_for_name(conn, name: str) -> List[str]:
    lines: List[str] = []
    if not name:
        return lines
    row = conn.execute(
        "SELECT id FROM entities WHERE name = ? ORDER BY created_at DESC LIMIT 1",
        (name,),
    ).fetchone()
    if row is None:
        return lines
    entity_id = str(row[0])
    moment = time_context.capture_now()
    for predicate in ("uses", "owns", "parent_of"):
        if not stages.allows(predicate):
            continue
        held = believed.believed(conn, entity_id, predicate, at=moment)
        held_rows = held if isinstance(held, list) else [held]
        for held_row in held_rows:
            if not isinstance(held_row, dict):
                continue
            if str(held_row.get("reason") or "") in {"ended", "no_evidence"}:
                continue
            other_id = str(held_row.get("value") or held_row.get("object_entity_id") or "")
            if forget.claim_withheld(conn, entity_id, predicate, str(held_row.get("sensitivity") or ""), other_id):
                continue
            other = _entity_name(conn, other_id)
            if other:
                lines.append("%s %s %s." % (name, predicate, other))
    return lines


def _notebook_items(conn, *, caller: str, purpose: str, query: str, policy_ok: bool, referent: str = ""):
    """Notebook lines are recalled when the question matches. Sensitive stays off the file."""
    # P11-T6: a sensitive save is served only on a matching question, under the disclosure policy.
    try:
        from . import notebook
    except ImportError:
        from world import notebook
    items: List[AssembledItem] = []
    withheld = 0
    try:
        rows = notebook.active_entries(conn)
        archived = notebook._archived_ids(conn)
        archived_names = {
            _entity_name(conn, entity_id).casefold()
            for entity_id in archived
            if _entity_name(conn, entity_id)
        }
    except sqlite3.Error:
        return items, withheld
    for row in rows:
        subject = str(row["subject_entity_id"] or "")
        if subject and subject in archived:
            continue
        party = str(row["source_party_id"] or "")
        if party and party in archived:
            continue
        text = str(row["text"] or "")
        folded = text.casefold()
        if any(name and name in folded for name in archived_names):
            continue
        label = str(row["source_label"] or "")
        if label.startswith("shown:"):
            label = label[len("shown:"):]
        if label and label.casefold() in archived_names:
            continue
        people = [] if _about_the_speaker(conn, query) else _named_people(conn, query)
        shared = [] if _about_the_speaker(conn, query) else _shared_names(conn, query)
        vehicles = _vehicles_named_in(conn, query)
        if shared and _note_about_people(conn, text, shared):
            continue
        speaker = _about_the_speaker(conn, query)
        identity = text.strip().casefold().startswith("[identity]")
        if speaker and identity:
            pass
        elif people:
            if not _note_about_people(conn, text, people):
                continue
        elif vehicles:
            if not _note_about_vehicles(conn, text, vehicles):
                continue
        elif not notebook.entry_matches_query(text, query) and not notebook.entry_matches_query(label, query):
            continue
        channel = str(row["source_channel"] or "")
        if (
            speaker
            and channel
            and label.casefold() == channel.casefold()
            and not notebook.entry_matches_query(text, query)
        ):
            continue
        if speaker and str(row["source_label"] or "").startswith("shown:"):
            if not (label and notebook.name_spoken(label, query)):
                continue
        if referent and _query_pronoun(query):
            try:
                from . import bound
            except ImportError:
                from world import bound
            words = bound.words(text)
            if words and words[0] in {"he", "she", "him", "her", "his"} and referent.casefold() not in text.casefold():
                continue
        text = notebook.recalled_line(row)
        moved = _note_current_vehicle(conn, str(row["text"] or ""))
        if moved:
            text = "About " + moved + ". " + text
        if _note_restates_disagreement(conn, str(row["text"] or "")):
            text = text + " (these reports do not agree)"
        sens = str(row["sensitivity"] or "ordinary")
        if sens == "sensitive" and not policy_ok:
            withheld += 1
            continue
        items.append(
            AssembledItem(
                kind="notebook",
                text=text,
                state="recalled",
                reason="notebook",
                sensitivity_class=sens,
                provenance_id=str(row["import_key"] or ""),
            )
        )
    return items, withheld


def _candidate_mention_count(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM identity_mention_candidates WHERE state = 'open'"
    ).fetchone()
    return int(row[0]) if row else 0


def _child_fits_role(conn: sqlite3.Connection, name: str, role: str) -> bool:
    """A child fits when his words tied that name to the role, or the name itself does."""
    folded = (name or "").lower()
    if role in folded:
        return True
    try:
        from . import notebook
    except ImportError:
        from world import notebook
    try:
        rows = notebook.active_entries(conn)
    except sqlite3.Error:
        return False
    for row in rows:
        text = str(row["text"] or "").lower()
        if folded and folded in text and role in text:
            return True
    return False


def _note_about_vehicles(conn: sqlite3.Connection, text: str, vehicles: List[str]) -> bool:
    folded = (text or "").casefold()
    words = set(folded.replace("'", " ").split())
    for vehicle_id in vehicles:
        vehicle = _entity_name(conn, vehicle_id)
        bare = " ".join(
            part for part in vehicle.casefold().split()
            if part not in {"a", "an", "the", "my", "his", "her"}
        )
        if bare and bare in folded:
            return True
        parts = bare.split()
        if parts and parts[-1] in words:
            return True
        for row in conn.execute(
            "SELECT subject_id FROM claims WHERE predicate IN ('owns', 'uses') "
            "AND object_entity_id = ? AND record_state = 'active'",
            (vehicle_id,),
        ):
            owner = _entity_name(conn, str(row[0] or ""))
            if owner and _name_said(owner, folded):
                return True
    return False


def _note_about_people(conn: sqlite3.Connection, text: str, people: List[str]) -> bool:
    folded = (text or "").casefold()
    for name in people:
        if _name_said(name, folded):
            return True
        row = conn.execute(
            "SELECT id FROM entities WHERE name = ? AND kind = 'person' AND status = 'active'",
            (name,),
        ).fetchone()
        if row is None:
            continue
        heads = []
        for vehicle_id in _vehicles_of(conn, str(row[0])):
            vehicle = _entity_name(conn, vehicle_id)
            bare = " ".join(
                part for part in vehicle.casefold().split()
                if part not in {"a", "an", "the", "my", "his", "her"}
            )
            if bare and bare in folded:
                return True
            parts = bare.split()
            if parts:
                heads.append(parts[-1])
        note_words = set(folded.replace("'", " ").split())
        for head in heads:
            if head and heads.count(head) == 1 and head in note_words:
                return True
    return False


def _note_current_vehicle(conn: sqlite3.Connection, text: str) -> str:
    """The car a report is on now, when that car is not the one the words named."""
    folded = " ".join(str(text or "").casefold().split())
    if not folded:
        return ""
    moment = time_context.capture_now()
    found = []
    for row in conn.execute(
        "SELECT id, name FROM entities WHERE status = 'active' AND kind = 'vehicle'"
    ):
        held = believed.believed(conn, str(row[0]), "running_state", at=moment)
        rows = held if isinstance(held, list) else [held]
        values = []
        for item in rows:
            if not isinstance(item, dict):
                continue
            if str(item.get("reason") or "") in {"ended", "no_evidence"}:
                continue
            if str(item.get("state") or "") == "ended":
                continue
            if item.get("value"):
                values.append(str(item.get("value") or ""))
            for side in item.get("disputed_sides") or []:
                values.append(str(side.get("value") or ""))
        if any(" ".join(value.casefold().split()) == folded for value in values if value):
            name = str(row[1] or "")
            bare = " ".join(
                part for part in name.casefold().split()
                if part not in {"a", "an", "the", "my", "his", "her"}
            )
            head = bare.split()[-1] if bare else ""
            note_words = set(folded.replace("'", " ").split())
            if name and head and head not in note_words:
                found.append(name)
    if len(found) == 1:
        return found[0]
    return ""


def _note_restates_disagreement(conn: sqlite3.Connection, text: str) -> bool:
    """A note that repeats one side of a disputed report is not the current fact."""
    folded = " ".join(str(text or "").casefold().split())
    if not folded:
        return False
    moment = time_context.capture_now()
    for row in conn.execute(
        "SELECT id FROM entities WHERE status = 'active' AND kind = 'vehicle'"
    ):
        held = believed.believed(conn, str(row[0]), "running_state", at=moment)
        sides = []
        if isinstance(held, dict) and str(held.get("state") or "") == "disputed":
            sides = held.get("disputed_sides") or []
        elif isinstance(held, list):
            for item in held:
                if isinstance(item, dict) and str(item.get("state") or "") == "disputed":
                    sides.extend(item.get("disputed_sides") or [])
        for side in sides:
            value = " ".join(str(side.get("value") or "").casefold().split())
            if value and (value in folded or folded in value):
                return True
    return False


def _entity_name(conn: sqlite3.Connection, entity_id: Optional[str]) -> str:
    eid = str(entity_id or "")
    if not eid:
        return ""
    row = conn.execute("SELECT name FROM entities WHERE id = ?", (eid,)).fetchone()
    return str(row[0]) if row and row[0] else ""


def _entity_anchored_lines(conn: sqlite3.Connection, query: str) -> List[str]:
    if not stages.allows("parent_of") or not _kinship_query(query):
        return []
    q = (query or "").lower()
    result = believed.believed(
        conn, vocabulary.ANCHOR_PRINCIPAL_ID, "parent_of", at=time_context.capture_now()
    )
    rows = result if isinstance(result, list) else [result]
    if not isinstance(rows, list):
        rows = [rows] if rows else []
    lines: List[str] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        child_id = row.get("value")
        if forget.claim_withheld(
            conn,
            vocabulary.ANCHOR_PRINCIPAL_ID,
            "parent_of",
            str(row.get("sensitivity") or ""),
            str(child_id or ""),
        ):
            continue
        name = _entity_name(conn, str(child_id) if child_id is not None else "")
        if "son" in q and name and not _child_fits_role(conn, name, "son"):
            continue
        if "daughter" in q and name and not _child_fits_role(conn, name, "daughter"):
            continue
        if name:
            # parent_of has no freshness window. A current link is not stale.
            state = str(row.get("state") or "unknown")
            if state in {"disputed", "ended", "expired", "unknown"}:
                lines.append(f"Related: {name} ({state})")
            else:
                lines.append("Related: %s" % _named_with_pronoun(conn, name))
        child_id = str(child_id) if child_id is not None else ""
        if child_id and any(token in q for token in ("drive", "drives", "car", "truck", "van")):
            for predicate in ("uses", "owns"):
                if not stages.allows(predicate):
                    continue
                held = believed.believed(conn, child_id, predicate, at=time_context.capture_now())
                held_rows = held if isinstance(held, list) else [held]
                for held_row in held_rows:
                    if not isinstance(held_row, dict):
                        continue
                    if str(held_row.get("reason") or "") in {"ended", "no_evidence"}:
                        continue
                    vehicle = _entity_name(conn, str(held_row.get("value") or held_row.get("object_entity_id") or ""))
                    if vehicle:
                        lines.append("%s %s %s." % (name or "He", "uses" if predicate == "uses" else "owns", vehicle))
    named = [line for line in lines if line.startswith("Related: ")]
    if len(named) > 1:
        lines.insert(
            0,
            "More than one person matches. Name each one, or ask which.",
        )
    return lines