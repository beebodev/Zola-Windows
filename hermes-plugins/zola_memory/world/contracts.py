"""Predicate contracts and freshness constants. One list, beside the vocabulary."""

from __future__ import annotations

try:
    from .. import vocabulary
except ImportError:
    import vocabulary

_DAY = 86400
_MONTH = 30 * _DAY

NO_NEWS_DAYS = 3
VEHICLE_CONDITION = 10 * _DAY
SENSITIVE_CONDITION = 7 * _DAY
WHERE_NOW = 6 * 3600
JOB = 18 * _MONTH
HOME = 24 * _MONTH
OWNERSHIP = 36 * _MONTH

_PERSON = ("principal", "person")
_PARTY = ("principal", "person", "organisation")
_PLACE = ("place",)
_ASSET = ("vehicle", "device", "object", "pet")
_ALL = vocabulary.CANONICAL_KINDS


def _row(
    predicate,
    subjects,
    objects,
    value_type,
    cardinality,
    contradiction,
    channel=None,
    freshness=None,
    sensitivity=None,
):
    return {
        "predicate": predicate,
        "subject_kinds": subjects,
        "object_kinds": objects,
        "value_type": value_type,
        "cardinality": cardinality,
        "contradiction": contradiction,
        "authoritative_channel": channel,
        "freshness": freshness,
        "sensitivity": sensitivity,
    }


def _contracts():
    rows = [
        _row("parent_of", _PERSON, ("person", "principal"), "entity", "many", "excess_parents"),
        _row("partner_of", _PERSON, ("person", "principal"), "entity", "one", "one_current"),
        _row("friend_of", _PERSON, ("person",), "entity", "many", "none"),
        _row("knows", _PERSON, ("person",), "entity", "many", "none"),
        _row("neighbour_of", _PERSON, ("person",), "entity", "many", "none"),
        _row("works_for", _PERSON, ("organisation",), "entity", "one", "one_current", freshness=JOB),
        _row("reports_to", _PERSON, ("person", "organisation"), "entity", "many", "none"),
        _row("colleague_of", _PERSON, ("person",), "entity", "many", "none"),
        _row("client_of", _PERSON, ("person", "organisation"), "entity", "many", "none"),
        _row("member_of", _PERSON, ("organisation",), "entity", "many", "none", freshness=JOB),
        _row("lives_at", _PERSON, _PLACE, "place", "one", "one_current", freshness=HOME),
        _row("household_member_of", _PERSON, _PLACE, "place", "many", "none"),
        _row("owns", _PARTY, _ASSET, "entity", "many", "none", freshness=OWNERSHIP),
        _row("uses", _PERSON, ("vehicle", "device"), "entity", "many", "none", freshness=OWNERSHIP),
        _row("leases", _PERSON, ("vehicle", "place"), "entity", "many", "none", freshness=OWNERSHIP),
        _row(
            "located_at",
            ("principal", "person", "vehicle", "device"),
            _PLACE,
            "place",
            "one",
            "one_current",
            freshness=WHERE_NOW,
        ),
        _row("works_at", _PERSON, _PLACE, "place", "many", "none"),
        _row("frequents", _PERSON, _PLACE, "place", "many", "none"),
        _row("involved_in", _PARTY, ("project",), "entity", "many", "none"),
        _row("leads", _PARTY, ("project",), "entity", "one", "one_current"),
        _row("blocked_by", _PARTY, ("project",), "entity", "many", "none"),
        _row("attends", _PERSON, ("event",), "entity", "many", "none"),
        _row("organises", _PERSON, ("event",), "entity", "many", "none"),
        _row("held_at", ("event",), _PLACE, "place", "one", "one_current", channel="calendar"),
        _row("occurs_at", ("event",), (), "date", "one", "one_current", channel="calendar"),
        _row("about", ("event", "topic"), _ALL, "entity", "many", "none"),
        _row("cares_for", _PARTY, ("person", "pet"), "entity", "many", "none"),
        _row("pet_of", _PARTY, ("pet",), "entity", "many", "none"),
        # P11-T4: doctor and health service. A proposal cannot store this below sensitive.
        _row(
            "provides_service_to",
            _PARTY,
            ("person", "pet"),
            "entity",
            "many",
            "none",
            sensitivity="sensitive",
        ),
        _row("device_of", ("device",), ("person", "principal"), "entity", "one", "one_current"),
        _row("paired_with", ("device",), ("device",), "entity", "many", "none"),
        _row("endpoint_of", ("device",), ("person", "principal", "device"), "entity", "many", "none"),
        _row("why_it_matters", _ALL, (), "text", "one", "none"),
        _row(
            "running_state",
            ("vehicle", "device", "object", "person", "principal"),
            (),
            "text",
            "one",
            "one_current",
            freshness=VEHICLE_CONDITION,
        ),
        _row(
            "in_shop",
            ("vehicle", "device", "object", "person", "principal"),
            (),
            "text",
            "one",
            "one_current",
            freshness=VEHICLE_CONDITION,
        ),
    ]
    return {row["predicate"]: row for row in rows}


CONTRACTS = _contracts()

# P11-T5: health is a sensitivity class, not one of these groups.
PREDICATE_GROUPS = {
    "vehicle_condition": ("running_state", "in_shop"),
    "ownership": ("owns", "uses", "leases"),
    "job": ("works_for", "works_at", "reports_to"),
}

# Design §13: health is sensitive. The stored predicate for medical care is
# cares_for. Mood and a named condition are not in the pinned predicate list,
# so they are not selectable. provides_service_to is sensitive and is not health.
HEALTH_PREDICATES = ("cares_for",)


def contract(predicate: str):
    return CONTRACTS.get(predicate)


def freshness_seconds(predicate: str):
    row = CONTRACTS.get(predicate)
    if row is None:
        return None
    return row["freshness"]


def predicates():
    return tuple(CONTRACTS)
