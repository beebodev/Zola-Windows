"""The only place a claim's knowledge state is computed."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

try:
    from .. import time_context
    from .. import vocabulary
    from . import contracts
except ImportError:
    import time_context
    import vocabulary
    from world import contracts

_COLUMNS = (
    "id",
    "subject_id",
    "predicate",
    "object_kind",
    "object_entity_id",
    "value_text",
    "value_number",
    "value_date",
    "claim_kind",
    "source_party_id",
    "channel",
    "source_ref",
    "lineage_root",
    "observed_at",
    "event_time",
    "valid_from",
    "valid_to",
    "record_state",
    "sensitivity",
    "direct_knowledge",
    "independence_evidence",
)

# P11-T2: weakest derived state. Established is strongest. Unknown is weakest.
_RANK = {
    "unknown": 0,
    "expired": 1,
    "disputed": 2,
    "uncertain": 3,
    "established": 4,
}


def believed(conn, subject_id: str, predicate: str, at=None) -> dict:
    moment = _moment(at)
    rows = _active(conn, subject_id, predicate)
    rows = [row for row in rows if not _retracts(conn, row["id"]) and _in_force(row, moment)]
    return _judge(conn, rows, predicate, moment, subject_id)


def history(conn, subject_id: str, predicate: str) -> list:
    """Stored rows for one subject and predicate. This does not assign a state."""
    found = []
    for row in conn.execute(
        "SELECT id, subject_id, predicate, object_kind, object_entity_id, "
        "value_text, value_number, value_date, claim_kind, source_party_id, "
        "channel, source_ref, lineage_root, observed_at, event_time, valid_from, "
        "valid_to, record_state, sensitivity, direct_knowledge, independence_evidence "
        "FROM claims WHERE subject_id = ? AND predicate = ? ORDER BY observed_at, id",
        (subject_id, predicate),
    ):
        item = {key: row[key] for key in row.keys()}
        item["value"] = _value(item)
        found.append(item)
    return found


def derived(conn, subject_id: str, at=None) -> list:
    """Read-time relationships. Nothing here is written back."""
    moment = _moment(at)
    parents = _edges(conn, "parent_of")
    owns = _edges(conn, "owns") + _edges(conn, "uses")
    results = []
    results.extend(_family(conn, subject_id, parents, moment))
    results.extend(_other_vehicles(conn, subject_id, owns, moment))
    return results


def pr2_promotes(_row) -> bool:
    """Gate closed. A Brian statement stays attributed."""
    return False


def pr3_promotes(_rows) -> bool:
    return False


def pr5_weight(_row):
    return None


def pr6_promotes(_rows) -> bool:
    return False


def pr7_promotes(_row) -> bool:
    return False


def pr8_promotes(_row) -> bool:
    return False


def e1_adds_lineage(_link) -> bool:
    """An echo confirms and does not add a lineage."""
    return False


def _judge(conn, rows, predicate, moment, subject_id) -> dict:
    if not rows:
        return _result("unknown", "no_evidence", None, [], None, 0)
    rule = contracts.contract(predicate) or {}
    groups = {}
    for row in rows:
        groups.setdefault(_key(row), []).append(row)
    authority = rule.get("authoritative_channel")
    authoritative = [row for row in rows if authority and row["channel"] == authority]
    direct = [
        row
        for row in rows
        if row["direct_knowledge"] and row["source_party_id"] == vocabulary.ANCHOR_PRINCIPAL_ID
    ]
    confirmed = [row for row in rows if _confirmed(conn, row)]
    lineages = _lineages(rows)

    if len(groups) > 1 and authoritative:
        winner = _latest(authoritative)
        others = [row["id"] for row in rows if _key(row) != _key(winner)]
        if subject_id == vocabulary.ANCHOR_PRINCIPAL_ID and not pr7_promotes(winner):
            return _from_rows("uncertain", "pr7_never", [winner], others)
        return _from_rows("established", "pr4_outranks", [winner], others)

    if len(groups) == 1 and authoritative and not _blocks_promotion(rows, subject_id):
        return _finish(conn, rows, predicate, moment, "established", "pr4_outranks", lineages)

    if direct and not pr2_promotes(direct[0]):
        winner = _latest(direct)
        others = [row["id"] for row in rows if row["id"] != winner["id"]]
        return _from_rows("uncertain", "pr2_gate_closed", [winner], others)

    if len(groups) > 1 and (
        rule.get("cardinality") == "one" or rule.get("contradiction") == "one_current"
    ):
        named = [row["id"] for row in rows]
        return _result("disputed", "disputed", None, named, _about(rows), lineages)
    if len(groups) > 1 and rule.get("cardinality") == "many":
        named = [row["id"] for row in rows]
        return _result("uncertain", "many_current", None, named, _about(rows), lineages)

    if confirmed and not _blocks_promotion(confirmed, subject_id):
        return _finish(conn, confirmed, predicate, moment, "established", "pr1_confirmed", lineages)

    if len(groups) == 1:
        return _finish(conn, rows, predicate, moment, None, None, lineages)

    named = [row["id"] for row in rows]
    return _result("disputed", "disputed", None, named, _about(rows), lineages)


def _finish(conn, rows, predicate, moment, promoted, promoted_reason, lineages):
    del conn
    expired, days, about = _expiry(rows, predicate, moment)
    if expired:
        return _from_rows("expired", "window_elapsed", rows, [])
    if promoted:
        return _from_rows(promoted, promoted_reason, rows, [])
    if days is not None and days > contracts.NO_NEWS_DAYS:
        return _result(
            "uncertain",
            f"no_news_days={days}",
            _value(rows[0]) if len({_key(row) for row in rows}) == 1 else None,
            [row["id"] for row in rows],
            about,
            lineages,
        )
    if len(rows) > 1 and not pr3_promotes(rows):
        reason = "agreed_not_independent" if lineages < 2 else "pr3_gate_closed"
        return _from_rows("uncertain", reason, rows, [])
    if not pr6_promotes(rows):
        return _from_rows("uncertain", "single_source", rows, [])
    return _from_rows("uncertain", "single_source", rows, [])


def _blocks_promotion(rows, subject_id) -> bool:
    if any(row["claim_kind"] == "inference" and not pr8_promotes(row) for row in rows):
        # A confirmation is handled by the caller passing only confirmed rows.
        if not all(_row_confirmed_flag(row) for row in rows):
            return True
    if subject_id == vocabulary.ANCHOR_PRINCIPAL_ID and any(
        row["source_party_id"] != vocabulary.ANCHOR_PRINCIPAL_ID and not pr7_promotes(row)
        for row in rows
    ):
        return True
    return False


def _row_confirmed_flag(_row) -> bool:
    return False


def _expiry(rows, predicate, moment):
    window = contracts.freshness_seconds(predicate)
    if window is None:
        return False, None, _about(rows)
    days, about = _age(rows, moment)
    if days * 86400 > window:
        return True, days, about
    return False, days, about


def _age(rows, moment):
    principals = [
        row for row in rows if row["source_party_id"] == vocabulary.ANCHOR_PRINCIPAL_ID
    ]
    pool = principals or rows
    news = max(_news(row) for row in pool)
    seconds = (moment - news).total_seconds()
    if seconds < 0:
        seconds = 0
    return int(seconds // 86400), news.astimezone(timezone.utc).replace(microsecond=0)


def _confirmed(conn, row) -> bool:
    for link in conn.execute(
        "SELECT from_claim_id, support_role FROM claim_links "
        "WHERE to_claim_id = ? AND link_kind = 'supports'",
        (row["id"],),
    ):
        if link["support_role"] not in ("confirmation", "echo"):
            continue
        source = conn.execute(
            "SELECT source_party_id, lineage_root, record_state FROM claims WHERE id = ?",
            (link["from_claim_id"],),
        ).fetchone()
        if source is None or source["record_state"] != "active":
            continue
        if source["source_party_id"] != vocabulary.ANCHOR_PRINCIPAL_ID:
            continue
        if link["support_role"] == "echo" and e1_adds_lineage(link):
            continue
        if source["lineage_root"] != row["lineage_root"]:
            continue
        return True
    return False


def _lineages(rows) -> int:
    found = set()
    for row in rows:
        if row["lineage_root"] in (None, "", "unknown"):
            continue
        if not row["independence_evidence"]:
            continue
        found.add((row["source_party_id"], row["lineage_root"]))
    return len(found)


def _family(conn, subject_id, edges, moment):
    by_child = {}
    for edge in edges:
        if not _in_force(edge, moment):
            continue
        by_child.setdefault(edge["object_entity_id"], []).append(edge)
    results = []
    for parent_id, claim_id, row in _parents_of(subject_id, edges, moment):
        state = _one_state(conn, row, moment)
        results.append(
            _derived("child_of", parent_id, "inverse", [claim_id], state)
        )
    children = [
        child
        for child, group in by_child.items()
        if any(edge["subject_id"] == subject_id for edge in group)
    ]
    others = set()
    for child in children:
        for other, group in by_child.items():
            if other != child:
                others.add(other)
    # Sibling results are about the subject when the subject is a child.
    if subject_id in by_child:
        for other, detail, claim_ids, states in _sibling_pairs(conn, subject_id, by_child, moment):
            predicate = "half_sibling_of" if detail == "half" else "sibling_of"
            results.append(
                _derived(predicate, other, detail if detail != "half" else "half", claim_ids, _weakest(states))
            )
    for grandchild, claim_ids, states in _grandchildren(conn, subject_id, by_child, moment):
        results.append(
            _derived("grandparent_of", grandchild, "chain", claim_ids, _weakest(states))
        )
    for grandparent, claim_ids, states in _grandparents(conn, subject_id, by_child, moment):
        results.append(
            _derived("grandchild_of", grandparent, "chain", claim_ids, _weakest(states))
        )
    return results


def _parents_of(subject_id, edges, moment):
    found = []
    for edge in edges:
        if edge["object_entity_id"] == subject_id and _in_force(edge, moment):
            found.append((edge["subject_id"], edge["id"], edge))
    return found


def _sibling_pairs(conn, subject_id, by_child, moment):
    mine = by_child.get(subject_id) or []
    my_parents = {edge["subject_id"]: edge for edge in mine}
    found = []
    for other, group in by_child.items():
        if other == subject_id:
            continue
        their_parents = {edge["subject_id"]: edge for edge in group}
        shared = set(my_parents) & set(their_parents)
        if not shared:
            continue
        only_mine = set(my_parents) - set(their_parents)
        only_theirs = set(their_parents) - set(my_parents)
        used = [my_parents[parent] for parent in shared]
        used += [their_parents[parent] for parent in shared]
        if len(my_parents) >= 2 and set(my_parents) == set(their_parents):
            detail = "full"
        elif len(shared) == 1 and only_mine and only_theirs:
            detail = "half"
            used += [my_parents[parent] for parent in only_mine]
            used += [their_parents[parent] for parent in only_theirs]
        else:
            detail = "full_or_half_unknown"
        found.append(
            (
                other,
                detail,
                [edge["id"] for edge in used],
                [_one_state(conn, edge, moment) for edge in used],
            )
        )
    return found


def _grandchildren(conn, subject_id, by_child, moment):
    found = []
    for child, group in by_child.items():
        for edge in group:
            if edge["subject_id"] != subject_id:
                continue
            for grandchild, hops in by_child.items():
                for hop in hops:
                    if hop["subject_id"] == child:
                        found.append(
                            (
                                grandchild,
                                [edge["id"], hop["id"]],
                                [_one_state(conn, edge, moment), _one_state(conn, hop, moment)],
                            )
                        )
    return found


def _grandparents(conn, subject_id, by_child, moment):
    found = []
    for edge in by_child.get(subject_id) or []:
        parent = edge["subject_id"]
        for hop in by_child.get(parent) or []:
            found.append(
                (
                    hop["subject_id"],
                    [edge["id"], hop["id"]],
                    [_one_state(conn, edge, moment), _one_state(conn, hop, moment)],
                )
            )
    return found


def _other_vehicles(conn, subject_id, edges, moment):
    mine = [
        edge
        for edge in edges
        if edge["subject_id"] == subject_id and _in_force(edge, moment)
    ]
    if len(mine) < 2:
        return []
    states = [_one_state(conn, edge, moment) for edge in mine]
    claim_ids = [edge["id"] for edge in mine]
    results = []
    for edge in mine:
        results.append(
            _derived(
                "other_owned_vehicle",
                edge["object_entity_id"],
                "other",
                [item for item in claim_ids if item != edge["id"]],
                _weakest(states),
            )
        )
    return results


def _edges(conn, predicate):
    rows = []
    for row in conn.execute(
        "SELECT id, subject_id, predicate, object_kind, object_entity_id, "
        "value_text, value_number, value_date, claim_kind, source_party_id, "
        "channel, source_ref, lineage_root, observed_at, event_time, valid_from, "
        "valid_to, record_state, sensitivity, direct_knowledge, independence_evidence "
        "FROM claims WHERE predicate = ? AND record_state = 'active'",
        (predicate,),
    ):
        item = {key: row[key] for key in row.keys()}
        if _retracts(conn, item["id"]):
            continue
        rows.append(item)
    return rows


def _one_state(conn, row, moment):
    judged = _judge(conn, [row], row["predicate"], moment, row["subject_id"])
    return judged["state"]


def _weakest(states) -> str:
    return min(states, key=lambda state: _RANK[state])


def _derived(predicate, object_id, detail, claim_ids, state):
    return {
        "predicate": predicate,
        "object_id": object_id,
        "detail": detail,
        "from_claim_ids": list(dict.fromkeys(claim_ids)),
        "state": state,
    }


def _active(conn, subject_id, predicate):
    rows = []
    for row in conn.execute(
        "SELECT id, subject_id, predicate, object_kind, object_entity_id, "
        "value_text, value_number, value_date, claim_kind, source_party_id, "
        "channel, source_ref, lineage_root, observed_at, event_time, valid_from, "
        "valid_to, record_state, sensitivity, direct_knowledge, independence_evidence "
        "FROM claims WHERE subject_id = ? AND predicate = ? AND record_state = 'active'",
        (subject_id, predicate),
    ):
        rows.append({key: row[key] for key in row.keys()})
    return rows


def _retracts(conn, claim_id: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM claim_links WHERE from_claim_id = ? AND link_kind = 'retracts'",
        (claim_id,),
    ).fetchone()
    return row is not None


def _in_force(row, moment) -> bool:
    if _parse(row["observed_at"]) > moment:
        return False
    if row["valid_from"] and _parse(row["valid_from"]) > moment:
        return False
    if row["valid_to"] and moment > _parse(row["valid_to"]):
        return False
    return True


def _news(row) -> datetime:
    for name in ("event_time", "valid_from", "observed_at"):
        if row[name]:
            return _parse(row[name])
    return _parse(row["observed_at"])


def _about(rows):
    if not rows:
        return None
    news = max(_news(row) for row in rows)
    return news.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _moment(at):
    if at is None:
        return _parse(time_context.utc_stamp())
    if isinstance(at, datetime):
        return at if at.tzinfo else at.replace(tzinfo=timezone.utc)
    return _parse(at)


def _parse(value) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    text = str(value)
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _key(row):
    return (
        row["object_kind"],
        row["object_entity_id"],
        row["value_text"],
        row["value_number"],
        row["value_date"],
    )


def _value(row):
    if row["object_kind"] in ("entity", "place"):
        return row["object_entity_id"]
    if row["object_kind"] == "text":
        return row["value_text"]
    if row["object_kind"] == "number":
        return row["value_number"]
    return row["value_date"]


def _latest(rows):
    return max(rows, key=lambda row: (row["observed_at"], row["id"]))


def _from_rows(state, reason, rows, extra_ids):
    value = _value(rows[0]) if rows and len({_key(row) for row in rows}) == 1 else None
    if state == "disputed":
        value = None
    named = [row["id"] for row in rows] + list(extra_ids)
    return _result(state, reason, value, named, _about(rows), _lineages(rows))


def _result(state, reason, value, named, about, lineages):
    return {
        "state": state,
        "reason": reason,
        "value": value,
        "named": named,
        "about_time": about.isoformat().replace("+00:00", "Z") if isinstance(about, datetime) else about,
        "independent_lineages": lineages,
    }
